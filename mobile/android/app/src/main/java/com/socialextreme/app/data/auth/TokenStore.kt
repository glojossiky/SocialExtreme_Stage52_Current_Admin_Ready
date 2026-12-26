package com.socialextreme.app.data.auth

import android.content.Context
import android.util.Base64
import java.nio.charset.StandardCharsets
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec
import java.security.KeyStore

interface TokenStore { fun accessToken(): String?; fun refreshToken(): String?; fun save(access: String, refresh: String); fun clear() }

class SecureTokenStore(private val context: Context) : TokenStore {
    private val prefs = context.getSharedPreferences("social_extreme_secure_session", Context.MODE_PRIVATE)
    private val alias = "social_extreme_mobile_session"
    private val key: SecretKey
        get() {
            val ks = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
            (ks.getKey(alias, null) as? SecretKey)?.let { return it }
            val generator = KeyGenerator.getInstance("AES", "AndroidKeyStore")
            generator.init(android.security.keystore.KeyGenParameterSpec.Builder(
                alias, android.security.keystore.KeyProperties.PURPOSE_ENCRYPT or android.security.keystore.KeyProperties.PURPOSE_DECRYPT
            ).setBlockModes(android.security.keystore.KeyProperties.BLOCK_MODE_GCM)
             .setEncryptionPaddings(android.security.keystore.KeyProperties.ENCRYPTION_PADDING_NONE).build())
            return generator.generateKey()
        }
    private fun encrypt(value: String): String {
        val cipher = Cipher.getInstance("AES/GCM/NoPadding").apply { init(Cipher.ENCRYPT_MODE, key) }
        val encrypted = cipher.doFinal(value.toByteArray(StandardCharsets.UTF_8))
        return Base64.encodeToString(cipher.iv, Base64.NO_WRAP) + "." + Base64.encodeToString(encrypted, Base64.NO_WRAP)
    }
    private fun decrypt(value: String?): String? = try {
        if (value.isNullOrBlank()) return null
        val parts = value.split(".", limit = 2); if (parts.size != 2) return null
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.DECRYPT_MODE, key, GCMParameterSpec(128, Base64.decode(parts[0], Base64.NO_WRAP)))
        String(cipher.doFinal(Base64.decode(parts[1], Base64.NO_WRAP)), StandardCharsets.UTF_8)
    } catch (_: Exception) { null }
    override fun accessToken() = decrypt(prefs.getString("access", null))
    override fun refreshToken() = decrypt(prefs.getString("refresh", null))
    override fun save(access: String, refresh: String) = prefs.edit().putString("access", encrypt(access)).putString("refresh", encrypt(refresh)).apply()
    override fun clear() = prefs.edit().clear().apply()
}
