package com.socialextreme.app.ui.creator

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.socialextreme.app.data.AppContainer
import org.json.JSONObject

@Composable
fun CreatorStudioScreen(){
    var text by remember { mutableStateOf("Loading Creator Studio…") }
    var busy by remember { mutableStateOf(false) }
    val api=AppContainer.api()
    fun refresh(){ busy=true; api.get("/creator-studio/api/dashboard"){ r -> busy=false; text=r.getOrElse{"Creator Studio unavailable: ${it.message}"} } }
    LaunchedEffect(Unit){ refresh() }
    LazyColumn(Modifier.fillMaxSize().padding(16.dp),verticalArrangement=Arrangement.spacedBy(12.dp)){
        item{Text("Creator Studio Pro",style=MaterialTheme.typography.headlineMedium);Text("One control center for memberships, paid content, live monetization and earnings.")}
        item{Button(onClick={refresh()},enabled=!busy,modifier=Modifier.fillMaxWidth()){Text(if(busy)"Refreshing…" else "Refresh dashboard")}}
        item{Card(Modifier.fillMaxWidth()){Text(text,Modifier.padding(16.dp))}}
        item{StudioAction("Membership tiers","Create and manage supporter tiers") { api.post("/creator-studio/api/tiers",JSONObject(mapOf("name" to "Supporter","price_minor" to 500000,"benefits" to listOf("Supporter badge","Exclusive posts"))){ refresh() } }}
        item{StudioAction("Exclusive content","Gate posts for members or a tier") { text="Use /creator-studio/exclusive-content to attach access rules to an existing post." }}
        item{StudioAction("Offers","Create promotional creator offers") { api.post("/creator-studio/api/offer",JSONObject(mapOf("code" to "WELCOME10","title" to "Welcome supporter offer","discount_bps" to 1000))){ refresh() } }}
        item{StudioAction("Analytics","Revenue, members and monetization activity") { api.get("/creator-studio/api/analytics"){ r -> text=r.getOrElse{"Analytics unavailable"} } }}
        item{Text("Financial actions remain server-authoritative. Payment providers, token ledgers and payouts are never modified directly by the mobile client.",style=MaterialTheme.typography.bodySmall)}
    }
}
@Composable private fun StudioAction(title:String,subtitle:String,onClick:()->Unit){Card(Modifier.fillMaxWidth()){Column(Modifier.padding(16.dp),verticalArrangement=Arrangement.spacedBy(6.dp)){Text(title,style=MaterialTheme.typography.titleMedium);Text(subtitle,style=MaterialTheme.typography.bodyMedium);Button(onClick=onClick){Text("Open")}}}}
