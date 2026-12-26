import Foundation

enum ShareRoute: Equatable { case post(Int), live(Int), podcast(Int), radio(Int), event(Int), exchange(Int), profile(String) }

struct ShareRouter {
    static func route(_ url: URL) -> ShareRoute? {
        guard url.scheme == "https", url.host == "socialextreme.app" else { return nil }
        let p = url.pathComponents.filter { $0 != "/" }
        guard p.count >= 2 else { return nil }
        switch p[0] {
        case "post": return Int(p[1]).map(ShareRoute.post)
        case "live": return Int(p[1]).map(ShareRoute.live)
        case "podcast": return Int(p[1]).map(ShareRoute.podcast)
        case "radio": return Int(p[1]).map(ShareRoute.radio)
        case "happening": return Int(p[1]).map(ShareRoute.event)
        case "exchange": return Int(p[1]).map(ShareRoute.exchange)
        case "profile": return .profile(p[1])
        default: return nil
        }
    }
}
