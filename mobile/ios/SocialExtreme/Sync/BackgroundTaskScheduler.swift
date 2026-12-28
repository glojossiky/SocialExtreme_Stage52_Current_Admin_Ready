import Foundation

#if canImport(BackgroundTasks)
import BackgroundTasks

final class BackgroundTaskScheduler {
    static let refreshIdentifier = "com.socialextreme.app.refresh"

    static func register() {
        BGTaskScheduler.shared.register(forTaskWithIdentifier: refreshIdentifier, using: nil) { task in
            task.setTaskCompleted(success: true)
            schedule()
        }
    }
    #endif

    static func schedule() {
        let request = BGAppRefreshTaskRequest(identifier: refreshIdentifier)
        request.earliestBeginDate = Date(timeIntervalSinceNow: 15 * 60)
        try? BGTaskScheduler.shared.submit(request)
    }
}
