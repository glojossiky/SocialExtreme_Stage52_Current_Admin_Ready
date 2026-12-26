package com.socialextreme.app.data.cache

import android.content.Context

/** Non-sensitive cache only. Never store access/refresh tokens here. */
class OfflineCache(context: Context) {
    private val prefs = context.getSharedPreferences("social_extreme_cache", Context.MODE_PRIVATE)
    fun save(key: String, value: String) { prefs.edit().putString(key, value).apply() }
    fun read(key: String): String? = prefs.getString(key, null)
    fun remove(key: String) { prefs.edit().remove(key).apply() }
}
