package com.socialextreme.app.navigation

import android.net.Uri

data class DeepLink(val route: String, val id: String? = null)

object DeepLinkRouter {
    fun parse(uri: Uri): DeepLink? {
        if (uri.scheme != "https" || uri.host != "socialextreme.example") return null
        val parts = uri.pathSegments.filter { it.isNotBlank() }
        if (parts.isEmpty()) return DeepLink("home")
        return when (parts.first()) {
            "post", "profile", "podcast", "radio", "live", "event", "exchange" -> DeepLink(parts.first(), parts.getOrNull(1))
            else -> DeepLink("home")
        }
    }
}
