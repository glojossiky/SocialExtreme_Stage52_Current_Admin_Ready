import Foundation
struct User: Codable { let id: Int; let username: String; let display_name: String?; let avatar_url: String?; let email_verified: Bool; let role: String }
struct FeedItem: Codable { let id: Int; let username: String; let display_name: String?; let body: String?; let media_type: String?; let media_url: String?; let created_at: String; let likes: Int; let comments: Int }
struct NotificationItem: Codable { let id: Int; let kind: String; let message: String; let read: Bool; let created_at: String }
