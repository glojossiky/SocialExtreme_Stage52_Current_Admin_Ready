package com.socialextreme.app.ui.discover
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.foundation.layout.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.socialextreme.app.data.AppContainer

@Composable fun DiscoverScreen(onNavigate:(String)->Unit){ var query by remember{mutableStateOf("")}; var result by remember{mutableStateOf("")}; Column(Modifier.fillMaxSize().padding(16.dp),verticalArrangement=Arrangement.spacedBy(12.dp)){Text("Discover",style=MaterialTheme.typography.headlineMedium);OutlinedTextField(query,{query=it},label={Text("Search Social Extreme")},modifier=Modifier.fillMaxWidth());Button(onClick={AppContainer.api.get("/trending/"){r->result=r.getOrElse{"Unable to load trends"}}},Modifier.fillMaxWidth()){Text("Load trending")}; if(result.isNotBlank())Text(result.take(1000)); Text("Explore",style=MaterialTheme.typography.titleLarge);listOf("Live broadcasts","Podcasts","Radio stations","Communities","Organisational Hubs","Happening events","Exchange Zone").forEach{TextButton(onClick={onNavigate(it.lowercase().replace(" ","_"))}){Text(it)}}}}
