# Stage 33 — Native Real-Time Messaging, Push & Live Integration

Stage 33 extends the Stage 32 mobile foundation with authenticated native Socket.IO,
real-time messaging/live events, push-navigation routing, and live-session policy.

## Native real-time authentication
Native Android/iOS clients send:
```json
{"access_token":"<short-lived-access-token>"}
```
in the Socket.IO auth payload. The server validates it against the existing Stage 30
`MobileSessionToken` records. Refresh tokens are never accepted by Socket.IO.

## Events
Messaging: `new_message`, `typing`, `messages_read`.
Notifications: `notification`.
Live: `live_chat_message`, `live_reaction`, presence.

## Media transport boundary
The app does not transport raw video/audio through Flask. It joins the existing live
control plane while the configured streaming provider/CDN carries media.

## Push boundary
The app contains destination routing only. FCM/APNs credentials and delivery workers
belong in the production provider layer and must not be committed to source control.

## Production requirements
HTTPS/WSS, Redis-backed Socket.IO state, origin restrictions, distributed rate limiting,
managed secrets, APNs/FCM provider credentials, observability, and abuse controls are
required before public scale deployment.
