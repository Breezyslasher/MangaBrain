"""/recommend's candidate query goes through the HNSW index.

Left to itself the planner read every embedding of every medium and
sorted: a parallel sequential scan, 277 s for one manga recommendation on
a NAS once the books arrived. configure_ann_scan keeps it on the index
(pgvector 0.8+), and these check that it does, end to end, on a real
server. Skipped unless MANGABRAIN_TEST_PG names one.
"""

import os
import time
import uuid

import numpy as np
import pytest

BASE = os.environ.get("MANGABRAIN_TEST_PG")
pytestmark = pytest.mark.skipif(not BASE, reason="MANGABRAIN_TEST_PG not set")

BOOKS = 3000
MANGA = 300
MANGA_FIRST_ID = 100_000


@pytest.fixture
def url(monkeypatch):
    import psycopg
    from pgvector.psycopg import register_vector

    import api.db
    from api.config import embed_model_id, settings

    name = f"mb_test_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(f"{BASE}/postgres", autocommit=True) as admin:
        admin.execute(f"CREATE DATABASE {name}")
        # Price a sequential read as nearly free, the mistake the planner
        # makes on the NAS: it does not count fetching the out-of-line
        # vectors. A test catalogue small enough to build in seconds would
        # otherwise pick the index on its own, and pass without the fix.
        admin.execute(f"ALTER DATABASE {name} SET seq_page_cost = 0.0001")
        admin.execute(f"ALTER DATABASE {name} SET cpu_tuple_cost = 0.000001")
    url = f"{BASE}/{name}"
    monkeypatch.setattr(settings, "database_url", url)
    monkeypatch.setattr(settings, "auth_token", "")
    monkeypatch.setattr(settings, "rate_limit_per_minute", 0)
    api.db.close_pool()
    api.db._hnsw_iterative_scan = None
    api.db.ensure_schema()

    rng = np.random.default_rng(3)
    topics = rng.standard_normal((40, 768)).astype(np.float32)
    with psycopg.connect(url) as c:
        register_vector(c)
        rows = [(i, "BOOK", "book") for i in range(1, BOOKS + 1)]
        rows += [(MANGA_FIRST_ID + i, "MANGA", "manga") for i in range(MANGA)]
        with c.cursor().copy(
            "COPY media (id, source, source_id, media_type, medium, title_romaji, genres)"
            " FROM STDIN"
        ) as copy:
            for media_id, media_type, medium in rows:
                copy.write_row(
                    (media_id, "x", str(media_id), media_type, medium, f"T{media_id}", "{Drama}")
                )
        with c.cursor().copy(
            "COPY embeddings (media_id, embed_model, embedding) FROM STDIN WITH (FORMAT BINARY)"
        ) as copy:
            copy.set_types(["int4", "text", "vector"])
            for media_id, _, _ in rows:
                v = topics[media_id % 40] + 0.5 * rng.standard_normal(768).astype(np.float32)
                copy.write_row((media_id, embed_model_id(), v / np.linalg.norm(v)))
        c.execute("ANALYZE")
        c.commit()
    yield url
    api.db.close_pool()
    api.db._hnsw_iterative_scan = None
    with psycopg.connect(f"{BASE}/postgres", autocommit=True) as admin:
        admin.execute(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)")


def pgvector_supports_iterative_scan(url):
    import psycopg

    with psycopg.connect(url) as c:
        version = c.execute(
            "SELECT extversion FROM pg_extension WHERE extname = 'vector'"
        ).fetchone()
    major, minor = (int(p) for p in version[0].split(".")[:2])
    return (major, minor) >= (0, 8)


def hnsw_scans(url):
    import psycopg

    with psycopg.connect(url) as c:
        row = c.execute(
            "SELECT idx_scan FROM pg_stat_user_indexes"
            " WHERE indexrelname = 'idx_embeddings_hnsw_768'"
        ).fetchone()
    return row[0]


def test_a_manga_recommendation_is_answered_from_the_hnsw_index(url):
    if not pgvector_supports_iterative_scan(url):
        pytest.skip("the index is only forced on pgvector 0.8+")
    from fastapi.testclient import TestClient

    import api.main as main

    main._rate_windows.clear()
    before = hnsw_scans(url)
    with TestClient(main.app) as http:
        response = http.get(f"/recommend/{MANGA_FIRST_ID}?limit=20")
    assert response.status_code == 200, response.text
    results = response.json()["results"]
    assert len(results) == 20
    assert {r["media"]["medium"] for r in results} == {"manga"}, "a manga seed recommends manga"
    # Index statistics are flushed when the API's connection goes idle,
    # within about a second.
    for _ in range(30):
        if hnsw_scans(url) > before:
            break
        time.sleep(0.2)
    assert hnsw_scans(url) > before, "the candidate query did not use idx_embeddings_hnsw_768"


def test_the_exact_plan_is_restored_after_the_query(url):
    import psycopg
    from psycopg.rows import dict_row

    from api.db import configure_ann_scan, restore_exact_plan

    with psycopg.connect(url, row_factory=dict_row) as c:
        forced = configure_ann_scan(c, 500)
        assert forced == pgvector_supports_iterative_scan(url)
        seqscan = c.execute("SELECT current_setting('enable_seqscan') AS v").fetchone()["v"]
        assert seqscan == ("off" if forced else "on")
        if forced:
            restore_exact_plan(c)
        assert c.execute("SELECT current_setting('enable_seqscan') AS v").fetchone()["v"] == "on"
        assert c.execute("SELECT current_setting('enable_sort') AS v").fetchone()["v"] == "on"


def test_old_pgvector_keeps_the_exact_plan(url, monkeypatch):
    """Without iterative scans the index returns the ef_search nearest of
    every medium and the filters drop most of them; forcing it there would
    leave a manga seed with few or no manga."""
    import psycopg
    from psycopg.rows import dict_row

    import api.db

    monkeypatch.setattr(api.db, "_hnsw_iterative_scan", False)
    with psycopg.connect(url, row_factory=dict_row) as c:
        assert api.db.configure_ann_scan(c, 500) is False
        assert c.execute("SELECT current_setting('enable_seqscan') AS v").fetchone()["v"] == "on"
        assert c.execute("SELECT current_setting('hnsw.ef_search') AS v").fetchone()["v"] == "500"
