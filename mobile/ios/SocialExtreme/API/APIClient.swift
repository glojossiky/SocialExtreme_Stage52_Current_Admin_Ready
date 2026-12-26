import Foundation

final class APIClient {
    let baseURL: URL
    private let tokenStore: TokenStore
    init(baseURL: URL, tokenStore: TokenStore) { self.baseURL = baseURL; self.tokenStore = tokenStore }
    func get(path: String) async throws -> Data { try await request(path: path, method: "GET") }
    func post(path: String, body: [String: Any]) async throws -> Data {
        var request = try makeRequest(path: path, method: "POST")
        request.httpBody = try JSONSerialization.data(withJSONObject: body)
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        return try await execute(request)
    }
    private func makeRequest(path: String, method: String) throws -> URLRequest {
        guard let url = URL(string: path, relativeTo: baseURL) else { throw URLError(.badURL) }
        var request = URLRequest(url: url); request.httpMethod = method
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        if let token = tokenStore.accessToken { request.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization") }
        return request
    }
    private func request(path: String, method: String) async throws -> Data { try await execute(makeRequest(path: path, method: method)) }
    private func execute(_ request: URLRequest) async throws -> Data {
        let (data, response) = try await URLSession.shared.data(for: request)
        guard let http = response as? HTTPURLResponse, 200..<300 ~= http.statusCode else { throw URLError(.badServerResponse) }
        return data
    }
}
