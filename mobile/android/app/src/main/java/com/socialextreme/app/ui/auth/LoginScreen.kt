package com.socialextreme.app.ui.auth

import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.socialextreme.app.data.AppContainer
import org.json.JSONObject

@Composable
fun LoginScreen(onSuccess: () -> Unit) {
    var identifier by remember { mutableStateOf("") }
    var password by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    Column(Modifier.padding(24.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text("Social Extreme", style = MaterialTheme.typography.headlineMedium)
        Text("Sign in securely to your mobile account.")
        OutlinedTextField(identifier, { identifier = it }, label = { Text("Email or username") }, singleLine = true)
        OutlinedTextField(password, { password = it }, label = { Text("Password") }, singleLine = true)
        error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
        Button(enabled = !busy && identifier.isNotBlank() && password.isNotBlank(), onClick = {
            busy = true; error = null
            AppContainer.repository().login(identifier, password, AppContainer.repository().fingerprint()) { result ->
                // OkHttp callback is off the Compose thread; token persistence is safe, UI callback is posted by the activity layer in production.
                result.onSuccess { raw ->
                    val json = JSONObject(raw)
                    AppContainer.tokenStore().save(json.getString("access_token"), json.getString("refresh_token"))
                    busy = false; onSuccess()
                }.onFailure { busy = false; error = it.message ?: "Unable to sign in" }
            }
        }) { if (busy) CircularProgressIndicator(Modifier.size(20.dp)) else Text("Sign in") }
    }
}
