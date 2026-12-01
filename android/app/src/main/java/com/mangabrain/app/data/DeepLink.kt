package com.mangabrain.app.data

import android.net.Uri

/**
 * A mangabrain:// link, parsed. The routes match the iOS app's DeepLink
 * (ios/MangaBrain/Core/DeepLink.swift) and docs/DEEPLINKS.md, so one link
 * opens the same screen on either phone:
 *
 *   mangabrain://title/21              recommendations for title 21
 *   mangabrain://search?q=dune         title search
 *   mangabrain://describe?q=...        description search
 *   mangabrain://browse                browse with the saved filters
 *   mangabrain://foryou                the For you feed
 *   mangabrain://random                Surprise me
 *   mangabrain://mix?ids=1,2,3         recommendations blending those titles
 *   mangabrain://discover | filters | mix | settings   open that tab
 *   mangabrain://server?url=http://... use that server (asks first)
 *
 * Every route but server takes ?medium=anime|manga|light_novel|one_shot|
 * book|movie|tv to switch the medium first. A link that names nothing
 * known opens the app and does nothing else.
 */
sealed interface DeepLink {
    val medium: String?

    data class Title(val id: Int, override val medium: String?) : DeepLink
    data class Search(val query: String, override val medium: String?) : DeepLink
    data class Describe(val query: String, override val medium: String?) : DeepLink
    data class Browse(override val medium: String?) : DeepLink
    data class ForYou(override val medium: String?) : DeepLink
    data class Random(override val medium: String?) : DeepLink
    data class Mix(val ids: List<Int>, override val medium: String?) : DeepLink
    data class Tab(val tab: String, override val medium: String?) : DeepLink
    data class Server(val url: String) : DeepLink {
        override val medium: String? get() = null
    }

    companion object {
        const val SCHEME = "mangabrain"

        /** The server's min_length for a description. */
        private const val MIN_DESCRIPTION = 3

        fun parse(uri: Uri?): DeepLink? {
            if (uri == null || !uri.scheme.equals(SCHEME, ignoreCase = true) || uri.isOpaque) return null
            // mangabrain://title/21 has "title" as its host; mangabrain:///title/21
            // has it as the first path segment. Both are read the same way.
            val parts = (listOfNotNull(uri.host) + uri.pathSegments).filter { it.isNotBlank() }
            fun query(name: String): String? = uri.getQueryParameter(name)?.trim()?.takeIf { it.isNotEmpty() }
            val medium = query("medium")?.lowercase()?.takeIf { it in FilterState.MEDIUM_LABELS }
            val route = parts.firstOrNull()?.lowercase() ?: return Tab("discover", medium)
            val arg = parts.getOrNull(1)
            return when (route) {
                "title", "media", "recommend" ->
                    (arg ?: query("id"))?.toIntOrNull()?.let { Title(it, medium) }
                "search" -> query("q")?.let { Search(it, medium) }
                "describe" -> query("q")?.takeIf { it.length >= MIN_DESCRIPTION }?.let { Describe(it, medium) }
                "browse" -> Browse(medium)
                "foryou", "for-you" -> ForYou(medium)
                "random", "surprise" -> Random(medium)
                "mix" -> Mix(
                    query("ids").orEmpty().split(',')
                        .mapNotNull { it.trim().toIntOrNull() }
                        .distinct()
                        .take(MixStore.MAX),
                    medium
                )
                "discover", "filters", "settings" -> Tab(route, medium)
                // Only a web address: a link must never smuggle in a token.
                "server" -> query("url")
                    ?.takeIf { it.startsWith("http://") || it.startsWith("https://") }
                    ?.let { Server(it) }
                else -> null
            }
        }
    }
}
