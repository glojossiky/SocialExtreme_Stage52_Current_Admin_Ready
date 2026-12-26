# Social Extreme — Stage 31 Native Client Foundation

Stage 31 is built **directly from the verified Stage 30 ZIP**. The Flask backend remains the source of truth and exposes the versioned `/api/v1/` contract.

## Clients
- Android: Kotlin + Jetpack Compose
- iOS: Swift + SwiftUI
- Existing PWA/Web clients remain supported

## Included
- Login/session architecture
- Secure-token storage abstractions
- Feed and notifications API integration
- Device registration
- Navigation shells for major Social Extreme features
- Deep-link configuration guidance
- Store-release checklist

## Validation boundary
The backend integration files are Python-compiled and the package is structurally tested in this build environment. Android/iOS source is checked for expected files, package identifiers, imports, and configuration structure; a full Gradle/Xcode device build requires the Android SDK/Gradle toolchain or macOS/Xcode respectively.

## API base URL
Development defaults should point to the host running Flask. For a physical phone, do not use `127.0.0.1`; use the development machine's LAN address. Production must use HTTPS.

## Stage 32 — Native Media, Push, Offline & Deep Links

Stage 32 extends the Stage 31 clients without changing the versioned API contract. The backend now exposes authenticated bootstrap, device unregister, and mobile analytics endpoints.

### Android
- Camera/microphone permission foundation.
- Provider-neutral push registration interface.
- Non-sensitive offline cache.
- HTTPS deep-link parser.

### iOS
- AVFoundation permission foundation.
- Provider-neutral APNs registration interface.
- Non-sensitive offline cache.
- HTTPS deep-link parser.
- SwiftUI URL opening hook.

Production setup still requires real APNs/FCM credentials, verified domains, signing, privacy disclosures, and an authenticated media upload/transcoding service.
