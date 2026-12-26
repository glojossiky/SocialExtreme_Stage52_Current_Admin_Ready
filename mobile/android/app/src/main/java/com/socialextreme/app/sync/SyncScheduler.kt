package com.socialextreme.app.sync

import android.content.Context
import androidx.work.Constraints
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import java.util.concurrent.TimeUnit

object SyncScheduler {
    fun schedule(context: Context, baseUrl: String, accessToken: String, cursor: String = "") {
        val data = androidx.work.workDataOf("base_url" to baseUrl, "access_token" to accessToken, "cursor" to cursor)
        val request = PeriodicWorkRequestBuilder<BackgroundSyncWorker>(15, TimeUnit.MINUTES)
            .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
            .setInputData(data).build()
        WorkManager.getInstance(context).enqueueUniquePeriodicWork("social-extreme-sync", ExistingPeriodicWorkPolicy.UPDATE, request)
    }
}
