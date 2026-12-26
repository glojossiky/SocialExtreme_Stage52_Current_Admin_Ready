import Foundation

enum PushEventRouter {
    static func destination(type: String?, id: String?) -> URL? {
        guard let id else { return URL(string: "socialextreme://notifications") }
        switch type {
        case "message": return URL(string: "socialextreme://messages/\(id)")
        case "live": return URL(string: "socialextreme://live/\(id)")
        case "podcast": return URL(string: "socialextreme://podcast/\(id)")
        case "radio": return URL(string: "socialextreme://radio/\(id)")
        case "event": return URL(string: "socialextreme://happening/\(id)")
        default: return URL(string: "socialextreme://notifications")
        }
    }
}
