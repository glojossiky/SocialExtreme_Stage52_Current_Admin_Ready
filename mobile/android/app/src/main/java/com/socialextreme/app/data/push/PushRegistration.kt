package com.socialextreme.app.data.push

/** Provider-neutral push abstraction. Connect FCM/APNs through a production provider. */
interface PushRegistration {
    suspend fun register(pushToken: String, deviceFingerprint: String, appVersion: String): Result<Unit>
    suspend fun unregister(): Result<Unit>
}
