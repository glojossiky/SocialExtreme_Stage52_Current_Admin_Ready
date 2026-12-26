import Foundation

actor AdvancedSyncService {
    private let baseURL: URL
    private let session: URLSession
    private var cursor: String?

    init(baseURL: URL, session: URLSession = .shared) {
        self.baseURL = baseURL; self.session = session
    }

    func sync(accessToken: String) async throws -> Data {
        var components = URLComponents(url: baseURL.appendingPathComponent("api/v1/mobile/sync"), resolvingAgainstBaseURL: false)!
        if let cursor { components.queryItems = [URLQueryItem(name: "since", value: cursor)] }
        var request = URLRequest(url: components.url!)
        request.httpMethod = "GET"
        request.setValue("Bearer \(accessToken)", forHTTPHeaderField: "Authorization")
        let (data, response) = try await session.data(for: request)
        guard let http = response as? HTTPURLResponse else { throw URLError(.badServerResponse) }
        guard (200..<300).contains(http.statusCode) else { throw URLError(.init(rawValue: http.statusCode)) }
        if let payload = try? JSONSerialization.jsonObject(with: data) as? [String: Any], let serverCursor = payload["cursor"] as? String { cursor = serverCursor }
        return data
    }
}
