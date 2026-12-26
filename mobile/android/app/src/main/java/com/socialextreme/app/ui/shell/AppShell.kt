package com.socialextreme.app.ui.shell

import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.foundation.layout.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.socialextreme.app.ui.home.HomeScreen
import com.socialextreme.app.ui.discover.DiscoverScreen
import com.socialextreme.app.ui.messages.MessagesScreen
import com.socialextreme.app.ui.notifications.NotificationsScreen
import com.socialextreme.app.ui.profile.ProfileScreen
import com.socialextreme.app.ui.marketplace.ExchangeZoneScreen
import com.socialextreme.app.ui.events.HappeningScreen
import com.socialextreme.app.ui.media.PodcastScreen
import com.socialextreme.app.ui.media.RadioScreen
import com.socialextreme.app.ui.live.LiveScreen
import com.socialextreme.app.ui.creator.CreatorStudioScreen
import com.socialextreme.app.ui.wallet.WalletScreen

private data class Tab(val route:String, val label:String, val icon: @Composable () -> Unit)

@Composable fun AppShell(initialRoute:String? = null) {
    var route by remember { mutableStateOf(initialRoute ?: "home") }
    val tabs = listOf(
        Tab("home","Home"){ Text("⌂") },
        Tab("discover","Discover"){ Text("⌕") },
        Tab("messages","Messages"){ Text("✉") },
        Tab("notifications","Alerts"){ Text("●") },
        Tab("profile","Profile"){ Text("◎") }
    )
    Scaffold(bottomBar={ NavigationBar { tabs.forEach { t -> NavigationBarItem(selected=route==t.route,onClick={route=t.route},icon=t.icon,label={Text(t.label)}) } } }) { p ->
        Box(Modifier.padding(p)) {
            when(route) {
                "home" -> HomeScreen(onNavigate={route=it})
                "discover" -> DiscoverScreen(onNavigate={route=it})
                "messages" -> MessagesScreen()
                "notifications" -> NotificationsScreen()
                "profile" -> ProfileScreen(onNavigate={route=it})
                "wallet" -> WalletScreen()
                "exchange" -> ExchangeZoneScreen()
                "happening" -> HappeningScreen()
                "podcast" -> PodcastScreen()
                "radio" -> RadioScreen()
                "live" -> LiveScreen()
                "creator" -> CreatorStudioScreen()
                else -> HomeScreen(onNavigate={route=it})
            }
        }
    }
}
