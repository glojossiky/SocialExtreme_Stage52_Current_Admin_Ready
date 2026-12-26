# Stage 43 — Advanced iOS Application

Added on top of Stage 42.

## Capabilities
- Face ID/Touch ID/device-passcode app lock via LocalAuthentication.
- Background refresh scheduling using BackgroundTasks.
- Authenticated incremental synchronization through `/api/v1/mobile/sync`.
- AVPlayer + MPNowPlayingInfoCenter foundation for podcast/radio/live playback and lock-screen media controls.
- Universal-link/share routing for posts, live broadcasts, podcasts, radio, events, Exchange Zone and profiles.
- Notification action routing foundation.

## Security
Biometric unlock is only a local app-lock convenience. Server authorization remains mandatory. Tokens must remain in Keychain and are never placed in background-task payloads.

## Build boundary
Full iOS signing/device builds require macOS/Xcode and the app's Apple Developer configuration.
