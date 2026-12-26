import Foundation
import SocketIO

final class RealtimeClient: ObservableObject {
    private var manager: SocketManager?
    private var socket: SocketIOClient?

    func connect(baseURL: URL, accessToken: String) {
        disconnect()
        manager = SocketManager(socketURL: baseURL, config: [
            .log(false), .compress, .connectParams(["access_token": accessToken])
        ])
        socket = manager?.defaultSocket
        socket?.on(clientEvent: .connect) { _, _ in }
        socket?.on(clientEvent: .disconnect) { _, _ in }
        ["new_message", "typing", "messages_read", "notification", "live_chat_message", "live_reaction"].forEach { event in
            socket?.on(event) { data, _ in NotificationCenter.default.post(name: .socialExtremeRealtime, object: data, userInfo: ["event": event]) }
        }
        socket?.connect()
    }

    func joinConversation(_ id: Int) { socket?.emit("join_conversation", ["conversation_id": id]) }
    func sendMessage(_ id: Int, body: String) { socket?.emit("send_message", ["conversation_id": id, "body": body]) }
    func typing(_ id: Int, value: Bool) { socket?.emit("typing", ["conversation_id": id, "typing": value]) }
    func markRead(_ id: Int) { socket?.emit("mark_read", ["conversation_id": id]) }
    func joinLive(_ id: Int) { socket?.emit("join_live_broadcast", ["broadcast_id": id]) }
    func liveChat(_ id: Int, body: String) { socket?.emit("live_chat", ["broadcast_id": id, "body": body]) }
    func reactLive(_ id: Int, reaction: String) { socket?.emit("live_reaction", ["broadcast_id": id, "reaction_type": reaction]) }
    func disconnect() { socket?.disconnect(); socket = nil; manager = nil }
}

extension Notification.Name {
    static let socialExtremeRealtime = Notification.Name("SocialExtremeRealtimeEvent")
}
