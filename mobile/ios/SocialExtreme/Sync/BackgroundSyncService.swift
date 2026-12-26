import Foundation

/// Stage 35 bounded reconnect sync. Authenticated/private payloads should remain memory-only.
struct SyncResult: Codable { let serverTime: String; let notificationCount: Int; let feedCount: Int }
protocol BackgroundSyncService { func sync(since: Date?) async throws -> SyncResult }
