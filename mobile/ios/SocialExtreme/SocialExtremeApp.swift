#if os(iOS)
import SwiftUI

@main
struct SocialExtremeApp: App {
    @State private var authenticated = MobileAPI.shared.authenticated()
    @State private var pendingRoute: DeepLinkRoute?
    init() { BackgroundTaskScheduler.register(); BackgroundTaskScheduler.schedule() }
    var body: some Scene {
        WindowGroup {
            if authenticated { AppRouter() }
            else { NavigationStack { LoginView { authenticated = true } } }
        }
    }
    #endif
}
