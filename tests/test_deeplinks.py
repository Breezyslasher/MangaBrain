"""The mangabrain:// links: both apps register the scheme and parse the
same routes, so one link opens the same screen on either phone."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KOTLIN = (ROOT / "android/app/src/main/java/com/mangabrain/app/data/DeepLink.kt").read_text()
SWIFT = (ROOT / "ios/MangaBrain/Core/DeepLink.swift").read_text()
MANIFEST = (ROOT / "android/app/src/main/AndroidManifest.xml").read_text()
PROJECT = (ROOT / "ios/project.yml").read_text()
DOCS = (ROOT / "docs/DEEPLINKS.md").read_text()
ANDROID_UI = ROOT / "android/app/src/main/java/com/mangabrain/app/ui"

ROUTES = {
    "title",
    "media",
    "recommend",
    "search",
    "describe",
    "browse",
    "foryou",
    "for-you",
    "random",
    "surprise",
    "mix",
    "discover",
    "filters",
    "settings",
    "server",
}


def kotlin_routes() -> set[str]:
    # The labels of the `when (route)` branches: `"a", "b" ->` at a line start.
    labels = re.findall(r'^\s+((?:"[a-z-]+",?\s*)+)->', KOTLIN, re.M)
    return {name for line in labels for name in re.findall(r'"([a-z-]+)"', line)}


def swift_routes() -> set[str]:
    # The `case "a", "b":` labels of `switch route`.
    labels = re.findall(r'^\s+case ((?:"[a-z-]+",?\s*)+):', SWIFT, re.M)
    return {name for line in labels for name in re.findall(r'"([a-z-]+)"', line)}


def test_both_apps_register_the_scheme():
    assert '<data android:scheme="mangabrain" />' in MANIFEST
    assert "android.intent.category.BROWSABLE" in MANIFEST
    assert 'android:launchMode="singleTask"' in MANIFEST, "a link reuses the open app"
    assert "CFBundleURLSchemes:\n              - mangabrain" in PROJECT


def test_both_apps_parse_the_same_routes():
    assert kotlin_routes() == ROUTES
    assert swift_routes() == ROUTES


def test_every_route_is_documented():
    routes = (
        "title/",
        "search?",
        "describe?",
        "browse",
        "foryou",
        "random",
        "mix?ids=",
        "server?url=",
    )
    for route in routes:
        assert f"mangabrain://{route}" in DOCS


def test_a_server_link_asks_and_never_carries_a_token():
    for source in (KOTLIN, SWIFT):
        assert 'query("url")' in source
        assert "token" not in source.lower().split("never smuggle in a token")[1][:200]
    settings = (ANDROID_UI / "settings/SettingsFragment.kt").read_text()
    assert "fun confirmServer" in settings and "prefs.token = null" in settings
    app_model = (ROOT / "ios/MangaBrain/Core/AppModel.swift").read_text()
    assert "pendingServer = address" in app_model
    assert 'token: normalised == serverURL ? token : ""' in app_model


def test_a_rebuild_does_not_reopen_the_link():
    main = (ANDROID_UI / "MainActivity.kt").read_text()
    assert "if (savedInstanceState == null) pendingLink = DeepLink.parse(intent?.data)" in main
    assert "override fun onNewIntent" in main
