package com.socialextreme.app.data.realtime

import io.socket.client.IO
import io.socket.client.Socket
import org.json.JSONObject

/** Stage 33 Socket.IO client. The access token is short-lived and never persisted here. */
class RealtimeClient(private val baseUrl: String) {
    private var socket: Socket? = null

    fun connect(accessToken: String, onEvent: (String, JSONObject) -> Unit) {
        disconnect()
        val options = IO.Options.builder()
            .setAuth(mapOf("access_token" to accessToken))
            .setReconnection(true)
            .setReconnectionAttempts(5)
            .build()
        socket = IO.socket(baseUrl, options).apply {
            on(Socket.EVENT_CONNECT) { onEvent("connected", JSONObject()) }
            on(Socket.EVENT_DISCONNECT) { onEvent("disconnected", JSONObject()) }
            on("new_message") { args -> args.firstOrNull()?.let { onEvent("new_message", JSONObject(it.toString())) } }
            on("typing") { args -> args.firstOrNull()?.let { onEvent("typing", JSONObject(it.toString())) } }
            on("messages_read") { args -> args.firstOrNull()?.let { onEvent("messages_read", JSONObject(it.toString())) } }
            on("notification") { args -> args.firstOrNull()?.let { onEvent("notification", JSONObject(it.toString())) } }
            on("live_chat_message") { args -> args.firstOrNull()?.let { onEvent("live_chat_message", JSONObject(it.toString())) } }
            on("live_reaction") { args -> args.firstOrNull()?.let { onEvent("live_reaction", JSONObject(it.toString())) } }
            connect()
        }
    }

    fun joinConversation(id: Int) = socket?.emit("join_conversation", JSONObject().put("conversation_id", id))
    fun sendMessage(id: Int, body: String) = socket?.emit("send_message", JSONObject().put("conversation_id", id).put("body", body))
    fun typing(id: Int, value: Boolean) = socket?.emit("typing", JSONObject().put("conversation_id", id).put("typing", value))
    fun markRead(id: Int) = socket?.emit("mark_read", JSONObject().put("conversation_id", id))
    fun joinLive(id: Int) = socket?.emit("join_live_broadcast", JSONObject().put("broadcast_id", id))
    fun liveChat(id: Int, body: String) = socket?.emit("live_chat", JSONObject().put("broadcast_id", id).put("body", body))
    fun reactLive(id: Int, reaction: String) = socket?.emit("live_reaction", JSONObject().put("broadcast_id", id).put("reaction_type", reaction))
    fun disconnect() { socket?.disconnect(); socket?.off(); socket = null }
}
