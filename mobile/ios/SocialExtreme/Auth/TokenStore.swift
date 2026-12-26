import Foundation
import Security

final class TokenStore {
    private let service = "com.socialextreme.app.tokens"
    var accessToken: String? { read("access") }
    var refreshToken: String? { read("refresh") }
    func save(access: String, refresh: String) { write(access, key: "access"); write(refresh, key: "refresh") }
    func clear() { delete("access"); delete("refresh") }
    private func write(_ value: String, key: String) { delete(key); var q = base(key); q[kSecValueData as String] = Data(value.utf8); SecItemAdd(q as CFDictionary, nil) }
    private func read(_ key: String) -> String? { var q = base(key); q[kSecReturnData as String] = true; q[kSecMatchLimit as String] = kSecMatchLimitOne; var item: CFTypeRef?; guard SecItemCopyMatching(q as CFDictionary, &item) == errSecSuccess, let data = item as? Data else { return nil }; return String(data: data, encoding: .utf8) }
    private func delete(_ key: String) { SecItemDelete(base(key) as CFDictionary) }
    private func base(_ key: String) -> [String: Any] { [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: service, kSecAttrAccount as String: key] }
}
