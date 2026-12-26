package com.socialextreme.app.ui.notifications
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.foundation.lazy.*
import androidx.compose.foundation.layout.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.socialextreme.app.data.AppContainer
import org.json.JSONObject
@Composable fun NotificationsScreen(){var rows by remember{mutableStateOf(listOf<String>())};LaunchedEffect(Unit){AppContainer.repository.notifications{r->r.onSuccess{b->try{val a=JSONObject(b).getJSONArray("items");rows=(0 until a.length()).map{i->a.getJSONObject(i).optString("message")}}catch(_:Exception){}}}};Column(Modifier.fillMaxSize().padding(16.dp)){Text("Notifications",style=MaterialTheme.typography.headlineMedium);if(rows.isEmpty())Text("You're all caught up.");else LazyColumn{items(rows){Card(Modifier.fillMaxWidth().padding(vertical=4.dp)){Text(it,Modifier.padding(16.dp))}}}}}
