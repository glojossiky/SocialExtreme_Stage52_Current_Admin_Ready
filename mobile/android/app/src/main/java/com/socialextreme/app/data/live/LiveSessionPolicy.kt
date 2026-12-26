package com.socialextreme.app.data.live

/** Client-side policy: the app controls sessions; actual media transport remains provider/CDN based. */
object LiveSessionPolicy {
    enum class Mode { VIDEO, RADIO }
    fun canPublish(mode: Mode, isAuthenticated: Boolean) = isAuthenticated && (mode == Mode.VIDEO || mode == Mode.RADIO)
}
