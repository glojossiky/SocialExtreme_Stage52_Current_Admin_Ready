package com.socialextreme.app.data.sync

/** Stage 35: bounded reconnect sync. Keep private/authenticated data out of disk caches. */
interface BackgroundSync { suspend fun sync(sinceIso8601: String?): SyncResult }
data class SyncResult(val serverTime: String, val notificationCount: Int, val feedCount: Int)
