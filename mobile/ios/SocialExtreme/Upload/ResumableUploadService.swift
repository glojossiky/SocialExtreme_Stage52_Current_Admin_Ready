import Foundation

struct UploadState: Codable { let uploadId: String; let offset: Int64; let total: Int64; let complete: Bool }
protocol ResumableUploadService { func start(filename: String, mediaType: String, totalBytes: Int64) async throws -> UploadState; func sendChunk(_ state: UploadState, bytes: Data) async throws -> UploadState; func complete(_ state: UploadState) async throws -> Int }
