import Foundation

final class SecureSettings {
    private let defaults = UserDefaults.standard
    private let biometricKey = "socialextreme.biometric_lock_enabled"

    var biometricLockEnabled: Bool { defaults.bool(forKey: biometricKey) }
    func setBiometricLockEnabled(_ enabled: Bool) { defaults.set(enabled, forKey: biometricKey) }
}
