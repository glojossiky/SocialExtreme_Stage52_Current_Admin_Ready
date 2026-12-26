import Foundation
import Combine
import LocalAuthentication

@MainActor
final class BiometricLockManager: ObservableObject {
    @Published private(set) var isLocked = true
    @Published private(set) var available = false

    init() {
        let context = LAContext()
        var error: NSError?
        available = context.canEvaluatePolicy(.deviceOwnerAuthentication, error: &error)
    }

    func unlock() async -> Bool {
        let context = LAContext()
        context.localizedCancelTitle = "Cancel"
        do {
            let ok = try await context.evaluatePolicy(.deviceOwnerAuthentication, localizedReason: "Unlock Social Extreme")
            isLocked = !ok
            return ok
        } catch {
            return false
        }
    }
}
