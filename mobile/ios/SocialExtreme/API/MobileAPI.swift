import Foundation

struct MobileAPI {
    static let shared = MobileAPI()
    private let tokenStore: TokenStore
    private let client: APIClient
    private init() {
        let store = TokenStore(); self.tokenStore = store
        let configured = (Bundle.main.object(forInfoDictionaryKey: "API_BASE_URL") as? String) ?? "https://api.socialextreme.app"
        self.client = APIClient(baseURL: URL(string: configured)!, tokenStore: store)
    }
    func login(identifier: String, password: String) async throws -> Data {
        try await client.post(path: "/api/v1/auth/login", body: ["identifier":identifier,"password":password,"device_fingerprint":"ios-device","device_name":"iOS app","platform":"ios"])
    }
    func register(username: String, email: String, password: String) async throws -> Data {
        try await client.post(path: "/api/v1/auth/register", body: ["username":username,"email":email,"password":password,"device_fingerprint":"ios-device","device_name":"iOS app","platform":"ios"])
    }
    func storeSession(_ data: Data) throws { let json = try JSONSerialization.jsonObject(with: data) as! [String:Any]; tokenStore.save(access: json["access_token"] as! String, refresh: json["refresh_token"] as! String) }
    func authenticated() -> Bool { tokenStore.accessToken != nil }
    func logout() { tokenStore.clear() }
    func feed() async throws -> Data { try await client.get(path: "/api/v1/feed") }
    func notifications() async throws -> Data { try await client.get(path: "/api/v1/notifications") }
    func me() async throws -> Data { try await client.get(path: "/api/v1/me") }
    func dashboard() async throws -> Data { try await client.get(path: "/api/v1/mobile/dashboard") }
    func get(path: String) async throws -> Data { try await client.get(path: path) }
    func post(path: String, body: [String: Any]) async throws -> Data { try await client.post(path: path, body: body) }
    func createPost(body: String, visibility: String = "public") async throws -> Data { try await client.post(path: "/api/v1/mobile/posts", body: ["body":body,"visibility":visibility,"media_type":"text"]) }
    func financialDashboard() async throws -> Data { try await client.get(path: "/financial/api/dashboard") }
    func paymentMethods() async throws -> Data { try await client.get(path: "/financial/api/methods") }
    func createCheckout(amount: String, idempotency: String) async throws -> Data { try await client.post(path: "/financial/api/checkout", body: ["amount":amount,"kind":"deposit","idempotency_key":idempotency]) }
}
