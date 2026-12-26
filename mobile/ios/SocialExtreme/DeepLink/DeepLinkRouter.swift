import Foundation

enum DeepLinkRoute: Equatable { case home, post(String), profile(String), podcast(String), radio(String), live(String), event(String), exchange(String) }

struct DeepLinkRouter {
    static func route(_ url: URL) -> DeepLinkRoute? {
        guard url.scheme == "https", url.host == "socialextreme.example" else { return nil }
        let parts = url.pathComponents.filter { $0 != "/" && !$0.isEmpty }
        guard let first = parts.first else { return .home }
        let id = parts.dropFirst().first ?? ""
        switch first {
        case "post": return .post(id)
        case "profile": return .profile(id)
        case "podcast": return .podcast(id)
        case "radio": return .radio(id)
        case "live": return .live(id)
        case "event": return .event(id)
        case "exchange": return .exchange(id)
        default: return .home
        }
    }
}
