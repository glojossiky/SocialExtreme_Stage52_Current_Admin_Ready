package com.socialextreme.app.data.background

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

/** Queue hook for resumable media upload. Actual HTTP upload is injected by the repository. */
class UploadWork(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        val uploadId = inputData.getString("upload_id") ?: return Result.failure()
        // Repository implementation should upload using a short-lived access token and retry safely.
        return if (uploadId.isNotBlank()) Result.success() else Result.failure()
    }
}
