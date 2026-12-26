package com.socialextreme.app.ui.home

import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.socialextreme.app.data.AppContainer
import org.json.JSONObject

@Composable fun HomeScreen(onNavigate:(String)->Unit) {
    var loading by remember { mutableStateOf(true) }; var items by remember { mutableStateOf(listOf<Pair<Int,String>>()) }
    var composer by remember { mutableStateOf("") }; var publishing by remember { mutableStateOf(false) }; var message by remember { mutableStateOf<String?>(null) }
    fun reload() { loading = true; AppContainer.repository().feed { result -> result.onSuccess { body -> try { val arr=JSONObject(body).getJSONArray("items"); items=(0 until arr.length()).map { i -> val o=arr.getJSONObject(i); o.getInt("id") to "@${o.optString("username")}  ${o.optString("body")}" } } catch(_:Exception){} }; loading=false } }
    LaunchedEffect(Unit) { reload() }
    LazyColumn(Modifier.fillMaxSize().padding(16.dp), verticalArrangement=Arrangement.spacedBy(12.dp)) {
        item { Text("Social Extreme", style=MaterialTheme.typography.headlineMedium); Text("Your social world", style=MaterialTheme.typography.bodyMedium) }
        item {
            Card { Column(Modifier.padding(12.dp), verticalArrangement=Arrangement.spacedBy(8.dp)) {
                Text("Create a post", style=MaterialTheme.typography.titleMedium)
                OutlinedTextField(composer, { composer=it }, Modifier.fillMaxWidth(), minLines=3, label={Text("What's happening?")})
                Row(horizontalArrangement=Arrangement.spacedBy(8.dp)) {
                    Button(enabled=!publishing && composer.isNotBlank(), onClick={ publishing=true; message=null; AppContainer.repository().createPost(composer,"public") { r -> r.onSuccess { composer=""; message="Published"; reload() }.onFailure { message=it.message ?: "Publish failed" }; publishing=false } }) { if(publishing) CircularProgressIndicator(Modifier.size(18.dp)) else Text("Post") }
                    message?.let { Text(it, modifier=Modifier.padding(top=12.dp)) }
                }
            }}
        }
        item { OutlinedButton(onClick={onNavigate("discover")}, Modifier.fillMaxWidth()){Text("Explore people, trends and communities")} }
        item { Row(horizontalArrangement=Arrangement.spacedBy(8.dp), modifier=Modifier.fillMaxWidth()) { listOf("live" to "Live","podcast" to "Podcast","radio" to "Radio").forEach { (r,l)->Button(onClick={onNavigate(r)},modifier=Modifier.weight(1f)){Text(l)} } } }
        item { Text("Latest Feed", style=MaterialTheme.typography.titleLarge) }
        if(loading) item { LinearProgressIndicator(Modifier.fillMaxWidth()) }
        items(items, key={it.first}) { FeedCard(it.first,it.second) }
        item { Text("More", style=MaterialTheme.typography.titleLarge); listOf("messages" to "Messages","exchange" to "Exchange Zone","happening" to "Happening","creator" to "Creator Studio").forEach { (r,l)->TextButton(onClick={onNavigate(r)}){Text(l)} } }
    }
}
@Composable private fun FeedCard(id:Int,text:String){ var liked by remember { mutableStateOf(false) }; Card(Modifier.fillMaxWidth()){ Column(Modifier.padding(16.dp)){Text(text); Spacer(Modifier.height(8.dp)); Row(horizontalArrangement=Arrangement.spacedBy(8.dp)){TextButton(onClick={AppContainer.repository().like(id){liked=!liked}}){Text(if(liked) "Liked" else "Like")};TextButton(onClick={}){Text("Comment")};TextButton(onClick={}){Text("Share")}}} } }
