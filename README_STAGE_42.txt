SOCIAL EXTREME — STAGE 42
Interactive Live Community

Adds:
- Live viewer page at /live-engagement/<broadcast_id>
- Live subscriptions
- Interactive polls with one vote per viewer and live vote updates
- Viewer Q&A with broadcaster pin/answer/dismiss controls
- Chat deletion and existing mute controls
- Live engagement analytics endpoint
- Socket.IO live poll and question events

APIs:
GET  /live-engagement/<broadcast_id>
POST /live-engagement/<broadcast_id>/subscribe
POST /live-engagement/<broadcast_id>/polls
POST /live-engagement/poll/<poll_id>/vote
POST /live-engagement/poll/<poll_id>/close
POST /live-engagement/<broadcast_id>/questions
POST /live-engagement/question/<question_id>/action
POST /live-engagement/<broadcast_id>/chat/<message_id>/delete
GET  /live-engagement/<broadcast_id>/analytics

Production notes:
- Socket.IO should use Redis message queue in multi-instance deployments.
- Poll/Q&A persistence is database-backed; live delivery is Socket.IO.
- Real payment/gift settlement remains subject to the existing payment/token architecture and compliance controls.
- Run database migrations in production; create_all is only a development fallback.

## Stage 43
See `mobile/README_STAGE_43.md` for the advanced native mobile application layer added after Stage 42.
