package com.socialextreme.app.data

import android.content.Context
import com.socialextreme.app.data.api.ApiClient
import com.socialextreme.app.data.auth.SecureTokenStore
import com.socialextreme.app.data.repository.SocialRepository

object AppContainer {
    private lateinit var tokenStore: SecureTokenStore
    private lateinit var apiClient: ApiClient
    private lateinit var repo: SocialRepository
    fun initialize(context: Context) {
        if (!::tokenStore.isInitialized) {
            tokenStore = SecureTokenStore(context.applicationContext)
            apiClient = ApiClient(BuildConfig.API_BASE_URL, tokenStore)
            repo = SocialRepository(apiClient)
        }
    }
    fun repository() = repo
    fun tokenStore() = tokenStore
    fun api() = apiClient
}
