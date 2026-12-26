# Social Extreme — Stage 45: Advanced Mobile Applications

Stage 45 converts the native clients from navigation foundations into authenticated, server-connected application workflows.

## Android
- Android Keystore-backed AES-GCM token storage.
- Real mobile login against `/api/v1/auth/login`.
- Persistent session detection on app launch.
- Server-backed post composer using `/api/v1/mobile/posts`.
- Like action using the mobile API.
- Main-thread delivery for network callbacks.
- Existing background upload, offline sync, deep links, Media3, push and biometric foundations preserved.

## iOS
- Keychain session storage preserved.
- Real mobile login against `/api/v1/auth/login`.
- Authenticated app shell after login.
- Server-backed text post composer.
- Existing AVPlayer, Now Playing, background tasks, push, deep links and resumable upload foundations preserved.

## Backend
New mobile endpoints:
- `POST /api/v1/auth/register`
- `POST /api/v1/mobile/posts`
- `POST /api/v1/mobile/posts/<id>/like`
- `POST /api/v1/mobile/posts/<id>/comments`
- `POST /api/v1/mobile/notifications/read`
- `GET /api/v1/mobile/search?q=`
- `GET /api/v1/mobile/profile/<username>`
- `GET /api/v1/mobile/events`
- `POST /api/v1/mobile/events/<id>/rsvp`

The server remains authoritative for identity, posts, permissions, payments and token balances. No mobile client can directly edit financial state.

## Production configuration
Change the Android `BuildConfig.API_BASE_URL` and iOS `MobileAPI` base URL to the HTTPS production API before release. Do not ship local development URLs.

Native Gradle/Xcode device builds require Android Studio/SDK and Xcode respectively; static validation does not constitute an app-store/device build.
