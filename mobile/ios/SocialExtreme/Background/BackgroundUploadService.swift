import Foundation

final class BackgroundUploadService {
    private lazy var session: URLSession = {
        let configuration = URLSessionConfiguration.background(withIdentifier: "com.socialextreme.mobile.uploads")
        configuration.isDiscretionary = false
        configuration.sessionSendsLaunchEvents = true
        return URLSession(configuration: configuration)
    }()

    func enqueue(fileURL: URL, endpoint: URL, accessToken: String) {
        var request = URLRequest(url: endpoint)
        request.httpMethod = "POST"
        request.setValue("Bearer \(accessToken)", forHTTPHeaderField: "Authorization")
        _ = session.uploadTask(with: request, fromFile: fileURL).resume()
    }
}
