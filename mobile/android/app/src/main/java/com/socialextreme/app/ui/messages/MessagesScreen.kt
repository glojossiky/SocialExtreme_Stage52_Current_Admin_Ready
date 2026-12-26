package com.socialextreme.app.ui.messages
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.foundation.layout.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
@Composable fun MessagesScreen(){Column(Modifier.fillMaxSize().padding(16.dp),verticalArrangement=Arrangement.spacedBy(12.dp)){Text("Messages",style=MaterialTheme.typography.headlineMedium);Text("Private conversations, live chat and read receipts.");OutlinedTextField(value="", onValueChange={}, label={Text("Search messages")},modifier=Modifier.fillMaxWidth());Button(onClick={},modifier=Modifier.fillMaxWidth()){Text("Start conversation")};Text("No conversations loaded yet. Pull-to-refresh and real-time Socket.IO are supported by the data layer.")}}
