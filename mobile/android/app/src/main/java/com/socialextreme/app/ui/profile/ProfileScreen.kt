package com.socialextreme.app.ui.profile
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.foundation.layout.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.socialextreme.app.data.AppContainer
@Composable fun ProfileScreen(onNavigate:(String)->Unit = {}){var text by remember{mutableStateOf("Loading profile…")};LaunchedEffect(Unit){AppContainer.repository.me{r->text=r.getOrElse{"Sign in to load your profile"}}};Column(Modifier.fillMaxSize().padding(16.dp),verticalArrangement=Arrangement.spacedBy(12.dp)){Text("Profile",style=MaterialTheme.typography.headlineMedium);Text(text.take(1200));Button(onClick={},Modifier.fillMaxWidth()){Text("Edit profile")};Button(onClick={},Modifier.fillMaxWidth()){Text("Security & privacy")};Button(onClick={},Modifier.fillMaxWidth()){Text("Mobile settings")}; OutlinedButton(onClick={onNavigate("wallet")},Modifier.fillMaxWidth()){Text("Wallet & Payments")}}}
