import Foundation

enum NotificationActionRouter {
    static func destination(userInfo: [AnyHashable: Any]) -> URL? {
        guard let type = userInfo["type"] as? String, let id = userInfo["id"] else { return nil }
        return URL(string: "https://socialextreme.app/\(type)/\(id)")
    }
}
