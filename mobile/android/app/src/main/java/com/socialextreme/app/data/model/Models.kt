package com.socialextreme.app.data.model

data class User(val id: Int, val username: String, val displayName: String?, val avatarUrl: String?, val emailVerified: Boolean, val role: String)
data class FeedItem(val id: Int, val username: String, val displayName: String?, val body: String?, val mediaType: String?, val mediaUrl: String?, val createdAt: String, val likes: Int, val comments: Int)
data class NotificationItem(val id: Int, val kind: String, val message: String, val read: Boolean, val createdAt: String)
data class AuthSession(val accessToken: String, val refreshToken: String, val expiresIn: Int, val user: User)
