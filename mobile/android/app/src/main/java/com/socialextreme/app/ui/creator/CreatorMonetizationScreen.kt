package com.socialextreme.app.ui.creator

import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun CreatorMonetizationScreen(summary: CreatorSummaryUi = CreatorSummaryUi()) {
    Column(Modifier.fillMaxSize().padding(20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text("Creator Monetization", style = MaterialTheme.typography.headlineSmall)
        Text("Available earnings: ₦${summary.availableMinor / 100.0}")
        Text("Settled: ₦${summary.settledMinor / 100.0}")
        Text("Pending: ₦${summary.pendingMinor / 100.0}")
        Text("Active supporters: ${summary.activeSubscribers}")
        Button(onClick = { /* Open provider checkout; server remains authoritative. */ }, modifier = Modifier.fillMaxWidth()) { Text("Manage subscriptions") }
        OutlinedButton(onClick = { /* Open payout flow after server balance/risk checks. */ }, modifier = Modifier.fillMaxWidth()) { Text("Request payout") }
        Text("Live gifts and tips are settled through the Social Extreme server; never trust client balances.", style = MaterialTheme.typography.bodySmall)
    }
}
data class CreatorSummaryUi(val settledMinor: Long=0,val pendingMinor: Long=0,val availableMinor: Long=0,val activeSubscribers: Int=0)
