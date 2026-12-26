package com.socialextreme.app.ui.wallet

import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.foundation.layout.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.socialextreme.app.data.AppContainer
import org.json.JSONObject

@Composable
fun WalletScreen() {
    var loading by remember { mutableStateOf(true) }
    var balance by remember { mutableStateOf("—") }
    var pending by remember { mutableStateOf("—") }
    var message by remember { mutableStateOf<String?>(null) }
    fun load() { loading=true; AppContainer.repository().financialDashboard { r -> r.onSuccess { body -> try { val a=JSONObject(body).getJSONObject("account"); balance=a.getLong("available_minor").toString(); pending=a.getLong("pending_minor").toString(); message=null } catch(e:Exception) { message="Unable to read wallet" } }.onFailure { message="Financial account unavailable" }; loading=false } }
    LaunchedEffect(Unit) { load() }
    Column(Modifier.fillMaxSize().padding(16.dp), verticalArrangement=Arrangement.spacedBy(14.dp)) {
        Text("Wallet & Payments", style=MaterialTheme.typography.headlineMedium)
        Text("NGN balances are server-authoritative. Never send card PIN, CVV or full card details to Social Extreme.")
        Card(Modifier.fillMaxWidth()) { Column(Modifier.padding(18.dp), verticalArrangement=Arrangement.spacedBy(8.dp)) {
            Text("Available balance", style=MaterialTheme.typography.titleMedium)
            Text(if(balance=="—") balance else "₦${balance.toLong()/100.0}", style=MaterialTheme.typography.headlineSmall)
            Text(if(pending=="—") "Pending —" else "Pending ₦${pending.toLong()/100.0}")
        }}
        Button(onClick={load}, enabled=!loading, modifier=Modifier.fillMaxWidth()) { Text(if(loading) "Refreshing…" else "Refresh balance") }
        OutlinedButton(onClick={ { message="Use the provider's secure checkout to add funds. The app never collects raw card credentials." } }, modifier=Modifier.fillMaxWidth()) { Text("Add money securely") }
        message?.let { Text(it) }
    }
}
