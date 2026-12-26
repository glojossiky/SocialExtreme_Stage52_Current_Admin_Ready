# Social Extreme — Stage 33

## Native real-time, push routing and live-session integration

Stage 33 extends Stage 32 without replacing the existing Flask control plane.

### Real-time
- Native Android/iOS clients use Socket.IO.
- Native clients pass the short-lived Stage 30 access token in the Socket.IO auth payload.
- Browser clients continue using Flask-Login cookie authentication.
- Messaging events: `new_message`, `typing`, `messages_read`.
- Notification event: `notification`.
- Live events: `live_chat_message`, `live_reaction`, presence.

### Push
Push payload routing is intentionally separated from provider credentials. FCM/APNs credentials belong in the production push provider layer, never in the app source tree.

### Live media
The mobile client controls a live session and joins the existing Live Video/Radio control plane. Raw audio/video transport remains the responsibility of the configured streaming provider/CDN from Stages 19–20.

### Security
- Access tokens are short-lived.
- Refresh tokens are not sent over the Socket.IO connection.
- Do not place message bodies, private media URLs, or secrets in push notification payloads.
- Production Socket.IO should use HTTPS/WSS, Redis/shared state, origin restrictions, and distributed rate limiting.
