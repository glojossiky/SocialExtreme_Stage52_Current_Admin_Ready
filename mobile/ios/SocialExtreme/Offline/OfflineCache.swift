import Foundation

/// Non-sensitive cache only. Never store access/refresh tokens here.
final class OfflineCache {
    private let defaults = UserDefaults.standard
    func save(_ value: String, for key: String) { defaults.set(value, forKey: "offline.\(key)") }
    func read(_ key: String) -> String? { defaults.string(forKey: "offline.\(key)") }
    func remove(_ key: String) { defaults.removeObject(forKey: "offline.\(key)") }
}
