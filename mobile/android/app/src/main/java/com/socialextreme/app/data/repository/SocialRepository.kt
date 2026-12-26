package com.socialextreme.app.data.repository

import com.socialextreme.app.data.api.ApiClient
import com.socialextreme.app.data.auth.TokenStore
import org.json.JSONObject

class SocialRepository(private val api: ApiClient, private val tokenStore: TokenStore? = null) {
    fun config(cb: (Result<String>) -> Unit) = api.get("/api/v1/config", cb)
    fun me(cb: (Result<String>) -> Unit) = api.get("/api/v1/me", cb)
    fun feed(cb: (Result<String>) -> Unit) = api.get("/api/v1/feed", cb)
    fun notifications(cb: (Result<String>) -> Unit) = api.get("/api/v1/notifications", cb)
    fun dashboard(cb: (Result<String>) -> Unit) = api.get("/api/v1/mobile/dashboard", cb)
    fun login(identifier: String, password: String, fingerprint: String, cb: (Result<String>) -> Unit) =
        api.post("/api/v1/auth/login", JSONObject().put("identifier", identifier).put("password", password)
            .put("device_fingerprint", fingerprint).put("device_name", "Android app").put("platform", "android"), cb)
    fun register(username: String, email: String, password: String, cb: (Result<String>) -> Unit) =
        api.post("/api/v1/auth/register", JSONObject().put("username", username).put("email", email).put("password", password).put("device_fingerprint", fingerprint()), cb)
    fun createPost(body: String, visibility: String, cb: (Result<String>) -> Unit) =
        api.post("/api/v1/mobile/posts", JSONObject().put("body", body).put("visibility", visibility).put("media_type", "text"), cb)
    fun like(postId: Int, cb: (Result<String>) -> Unit) = api.post("/api/v1/mobile/posts/$postId/like", JSONObject(), cb)
    fun comment(postId: Int, body: String, cb: (Result<String>) -> Unit) = api.post("/api/v1/mobile/posts/$postId/comments", JSONObject().put("body", body), cb)
    fun readNotification(id: Int? = null, cb: (Result<String>) -> Unit) = api.post("/api/v1/mobile/notifications/read", JSONObject().apply { if (id != null) put("id", id) }, cb)
    fun fingerprint() = "android-${android.os.Build.MANUFACTURER}-${android.os.Build.MODEL}-${android.os.Build.VERSION.SDK_INT}"
    fun financialDashboard(callback: (Result<String>) -> Unit) = api.get("/financial/api/dashboard", callback)
    fun paymentMethods(callback: (Result<String>) -> Unit) = api.get("/financial/api/methods", callback)
    fun addPaymentMethod(provider: String, providerRef: String, label: String, callback: (Result<String>) -> Unit) {
        val o=org.json.JSONObject().put("provider",provider).put("provider_method_ref",providerRef).put("label",label)
        api.post("/financial/api/methods",o,callback)
    }
    fun createCheckout(amount: String, idempotency: String, callback: (Result<String>) -> Unit) {
        val o=org.json.JSONObject().put("amount",amount).put("kind","deposit").put("idempotency_key",idempotency)
        api.post("/financial/api/checkout",o,callback)
    }

}

