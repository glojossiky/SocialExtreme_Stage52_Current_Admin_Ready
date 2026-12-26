package com.socialextreme.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.runtime.*
import com.socialextreme.app.data.AppContainer
import com.socialextreme.app.deeplink.DeepLinkRouter
import com.socialextreme.app.ui.auth.LoginScreen
import com.socialextreme.app.ui.shell.AppShell

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        AppContainer.initialize(applicationContext)
        val initial = intent?.data?.let(DeepLinkRouter::route)?.type
        setContent {
            var authenticated by remember { mutableStateOf(AppContainer.tokenStore().accessToken() != null) }
            if (authenticated) AppShell(initialRoute = initial)
            else LoginScreen(onSuccess = { authenticated = true })
        }
    }
}
