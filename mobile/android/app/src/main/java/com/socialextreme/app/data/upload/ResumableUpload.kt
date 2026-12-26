package com.socialextreme.app.data.upload

/** Provider-neutral resumable upload state machine for /api/v1/media/resumable. */
data class UploadState(val uploadId: String, val offset: Long, val total: Long, val complete: Boolean)
interface ResumableUploader { suspend fun start(filename: String, mediaType: String, totalBytes: Long): UploadState; suspend fun sendChunk(state: UploadState, bytes: ByteArray): UploadState; suspend fun complete(state: UploadState): String }
