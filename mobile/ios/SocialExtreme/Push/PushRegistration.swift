import Foundation

/// Provider-neutral push contract. APNs/Firebase provider setup belongs in the app target.
protocol PushRegistration {
    func register(deviceToken: Data) async throws
    func unregister() async throws
}
