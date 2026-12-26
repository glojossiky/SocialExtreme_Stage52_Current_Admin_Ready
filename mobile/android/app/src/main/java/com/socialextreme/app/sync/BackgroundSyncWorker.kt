package com.socialextreme.app.sync

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import okhttp3.OkHttpClient
import okhttp3.Request
import java.util.concurrent.TimeUnit

class BackgroundSyncWorker(appContext: Context, params: WorkerParameters) : CoroutineWorker(appContext, params) {
    override suspend fun doWork(): Result {
        val baseUrl = inputData.getString("base_url") ?: return Result.failure()
        val accessToken = inputData.getString("access_token") ?: return Result.retry()
        val cursor = inputData.getString("cursor") ?: ""
        val url = baseUrl.trimEnd('/') + "/api/v1/mobile/sync" + if (cursor.isBlank()) "" else "?since=$cursor"
        val request = Request.Builder().url(url).header("Authorization", "Bearer $accessToken").get().build()
        return try {
            OkHttpClient.Builder().connectTimeout(15, TimeUnit.SECONDS).readTimeout(20, TimeUnit.SECONDS).build().newCall(request).execute().use { response ->
                when { response.isSuccessful -> Result.success(); response.code == 401 -> Result.failure(); response.code in 500..599 -> Result.retry(); else -> Result.failure() }
            }
        } catch (_: Exception) { Result.retry() }
    }
}
