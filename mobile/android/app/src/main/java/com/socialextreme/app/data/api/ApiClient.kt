package com.socialextreme.app.data.api

import com.socialextreme.app.data.auth.TokenStore
import okhttp3.*
import org.json.JSONObject
import java.io.IOException
import android.os.Handler
import android.os.Looper

class ApiClient(private val baseUrl: String, private val tokenStore: TokenStore) {
    private val main = Handler(Looper.getMainLooper())
    private fun deliver(cb: (Result<String>) -> Unit, value: Result<String>) = main.post { cb(value) }
    private val client = OkHttpClient.Builder().addInterceptor { chain ->
        val request = chain.request().newBuilder().apply { tokenStore.accessToken()?.let { header("Authorization", "Bearer $it") } }.build()
        chain.proceed(request)
    }.build()
    fun get(path: String, callback: (Result<String>) -> Unit) = request(path, "GET", null, callback)
    fun post(path: String, body: JSONObject, callback: (Result<String>) -> Unit) = request(path, "POST", body.toString(), callback)
    private fun request(path: String, method: String, json: String?, callback: (Result<String>) -> Unit) {
        val builder = Request.Builder().url(baseUrl.trimEnd('/') + path)
            .header("Accept", "application/json")
        if (json != null) builder.header("Content-Type", "application/json")
        val req = when (method) { "POST" -> builder.post((json ?: "{}").toRequestBody("application/json".toMediaType())).build(); else -> builder.get().build() }
        client.newCall(req).enqueue(object : Callback {
            override fun onFailure(call: Call, e: IOException) = deliver(callback, Result.failure(e))
            override fun onResponse(call: Call, response: Response) { response.use { val text = it.body?.string().orEmpty(); if (it.isSuccessful) deliver(callback, Result.success(text)) else deliver(callback, Result.failure(IOException("HTTP ${it.code}: $text"))) } }
        })
    }
}
