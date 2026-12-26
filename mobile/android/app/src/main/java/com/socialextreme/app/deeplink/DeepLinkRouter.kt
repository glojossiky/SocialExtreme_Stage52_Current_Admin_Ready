package com.socialextreme.app.deeplink

import android.net.Uri

data class MobileRoute(val type: String, val id: String?)

object DeepLinkRouter {
    fun route(uri: Uri): MobileRoute? {
        if (uri.scheme != "https" || uri.host != "socialextreme.app") return null
        val parts = uri.pathSegments
        if (parts.isEmpty()) return null
        val id = parts.getOrNull(1)
        return when (parts[0]) {
            "post" -> MobileRoute("post", id)
            "live" -> MobileRoute("live", id)
            "podcast" -> MobileRoute("podcast", id)
            "radio" -> MobileRoute("radio", id)
            "happening" -> MobileRoute("event", id)
            "exchange" -> MobileRoute("exchange", id)
            "profile" -> MobileRoute("profile", id)
            else -> null
        }
    }
}
