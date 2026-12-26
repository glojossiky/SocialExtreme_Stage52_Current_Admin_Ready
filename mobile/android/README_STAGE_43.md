# Stage 43 — Advanced Android Application

Added on top of Stage 42.

## Capabilities
- Biometric/device-credential app lock using AndroidX Biometric.
- Local security preference storage with DataStore.
- Periodic background sync with WorkManager and authenticated `/api/v1/mobile/sync`.
- Media3 playback controller for podcast/radio/live audio with system media-session controls.
- HTTPS deep-link routing for posts, live broadcasts, podcasts, radio, events, Exchange Zone and profiles.
- Notification action routing foundation.
- Camera, microphone and notification permissions remain available from prior stages.

## Security
Biometric state is local convenience security. It never replaces server authentication and never stores passwords. Access/refresh tokens must remain in Android Keystore-backed storage in the production app.

## Build boundary
The source is structured for Android Studio/Gradle. A full device build requires the Android SDK/toolchain and network access to resolve Gradle dependencies.
