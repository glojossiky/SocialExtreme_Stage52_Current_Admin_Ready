package com.socialextreme.app.data.push

/** Maps push payloads to app destinations without putting private content in notifications. */
object PushEventRouter {
    fun destination(type: String?, id: String?): String = when (type) {
        "message" -> "/messages/${id ?: ""}"
        "live" -> "/live/${id ?: ""}"
        "podcast" -> "/podcast/${id ?: ""}"
        "radio" -> "/radio/${id ?: ""}"
        "event" -> "/happening/${id ?: ""}"
        else -> "/notifications"
    }
}
