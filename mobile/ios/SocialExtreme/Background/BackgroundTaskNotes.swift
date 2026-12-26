import Foundation

/// Stage 34 integration notes: register BGProcessingTask/BGAppRefreshTask in the host app,
/// and never place access or refresh tokens in background task payloads.
enum BackgroundTaskNotes {
    static let uploadIdentifier = "com.socialextreme.mobile.uploads"
    static let refreshIdentifier = "com.socialextreme.mobile.refresh"
}
