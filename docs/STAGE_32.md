# Social Extreme — Stage 32

## Native Mobile Media, Push, Offline & Deep-Link Foundation

Stage 32 builds on the verified Stage 31 native clients and Stage 30 versioned mobile API.

### Added
- Android camera/microphone permission and media-capture abstractions.
- Android offline cache abstraction for non-sensitive feed/bootstrap data.
- Android push-notification registration abstraction; provider configuration is intentionally external.
- Android deep-link router for `https://socialextreme.example/...` placeholders.
- iOS AVFoundation media-capture service and PhotosPicker import foundation.
- iOS Keychain-backed session continuity remains from Stage 31.
- iOS offline cache abstraction using UserDefaults for non-sensitive cached data only.
- iOS push-registration abstraction and deep-link routing foundation.
- Shared native app configuration/bootstrap model.
- Backend `/api/v1/bootstrap`, device unregister, and mobile analytics endpoints.
- Mobile release/security checklist updates.

### Security boundaries
- Access/refresh tokens are never written to the offline cache.
- Media capture does not upload automatically; an authenticated upload pipeline must be connected before production release.
- Push provider credentials are not stored in source control.
- Production deep links must use the real domain, verified Android asset links, and Apple association files.

### Validation
The Stage 32 package is source-validated in this environment. Python backend compilation is performed during packaging. Android/iOS source trees are structurally validated; an Android SDK/Gradle or Xcode toolchain is required for platform-native compilation.
