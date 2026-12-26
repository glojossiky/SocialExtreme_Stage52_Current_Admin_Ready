import Foundation

enum LiveMode { case video, radio }
struct LiveSessionPolicy {
    static func canPublish(_ mode: LiveMode, authenticated: Bool) -> Bool { authenticated }
}
