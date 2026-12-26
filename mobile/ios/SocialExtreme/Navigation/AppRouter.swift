import SwiftUI
struct AppRouter: View {
    var body: some View {
        TabView {
            NavigationStack { HomeView() }.tabItem { Label("Home",systemImage:"house") }
            NavigationStack { DiscoverView() }.tabItem { Label("Discover",systemImage:"sparkle.magnifyingglass") }
            NavigationStack { MessagesView() }.tabItem { Label("Messages",systemImage:"message") }
            NavigationStack { NotificationsView() }.tabItem { Label("Alerts",systemImage:"bell") }
            NavigationStack { ProfileView() }.tabItem { Label("Profile",systemImage:"person") }
            NavigationStack { WalletView() }.tabItem { Label("Wallet",systemImage:"wallet.pass") }
        }
    }
}
