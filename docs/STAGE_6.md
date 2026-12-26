# Stage 6 — Messaging

Social Extreme now has a database-backed private messaging layer.

## Features
- Direct conversations and participant membership tables
- Message history and unread/read state
- Conversation list
- Message notifications
- Block/unblock messaging
- Message reporting foundation for moderation
- JSON endpoints for conversations and messages
- Analytics event for sent messages

## Security baseline
Every conversation route checks membership. Messaging blocks are checked in both directions. Message reports cannot be filed against the reporter's own message. CSRF remains enabled for browser POST forms.

## Next enhancement
Add WebSocket real-time delivery, typing indicators, online presence, attachments, delivery receipts, pagination, rate limiting and message retention controls.
