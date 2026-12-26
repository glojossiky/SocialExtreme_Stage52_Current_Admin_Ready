# Social Extreme — Stage 44: Advanced Mobile Application UX

Stage 44 upgrades the Android and iOS clients from a navigation foundation into a multi-surface application shell.

## Mobile surfaces
- Home / personalized feed
- Discover and search entry point
- Real-time Messages
- Notifications
- Profile and security
- Exchange Zone
- Happening
- Podcast
- Radio
- Live broadcasting/viewing
- Creator Studio

## Android
- Jetpack Compose navigation shell
- Bottom navigation
- API-backed feed, profile and notifications
- Feature routing
- Build-time API base URL (`BuildConfig.API_BASE_URL`)

## iOS
- SwiftUI TabView navigation
- API-backed feed, profile and notifications
- Feature navigation
- Camera/microphone/background capabilities preserved

## Backend
New endpoint: `GET /api/v1/mobile/dashboard` — authenticated mobile dashboard aggregation.

## Production notes
Replace development API URLs with HTTPS production endpoints. Android/iOS builds still require their native SDK/toolchains and real signing credentials. No financial state is trusted from the client.
