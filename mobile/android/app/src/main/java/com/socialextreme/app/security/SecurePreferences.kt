package com.socialextreme.app.security

import android.content.Context
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map

private val Context.securityStore by preferencesDataStore("security_settings")

class SecurePreferences(private val context: Context) {
    private val biometricKey = booleanPreferencesKey("biometric_lock_enabled")
    suspend fun biometricEnabled(): Boolean = context.securityStore.data.map { it[biometricKey] ?: false }.first()
    suspend fun setBiometricEnabled(enabled: Boolean) { context.securityStore.edit { it[biometricKey] = enabled } }
}
