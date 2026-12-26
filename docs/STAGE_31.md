# Social Extreme — Stage 31

## Native client foundation
Stage 31 is rebuilt from Stage 30 and adds source trees for Android and iOS.

### Android
- Kotlin
- Jetpack Compose
- Navigation Compose
- OkHttp API client
- TokenStore abstraction with Android Keystore production guidance
- Application ID: `com.socialextreme.app`

### iOS
- Swift
- SwiftUI
- URLSession API client
- Keychain-backed token storage using Security.framework
- Swift Package source structure

### Shared backend contract
The clients use the Stage 30 versioned endpoints:
- `GET /api/v1/config`
- `POST /api/v1/auth/login`
- `POST /api/v1/auth/refresh`
- `POST /api/v1/auth/logout`
- `GET /api/v1/me`
- `GET /api/v1/feed`
- `GET /api/v1/notifications`
- `POST /api/v1/devices/register`

## Validation
The Python backend is compiled with `py_compile`. The archive is tested with `unzip -tq`, and required Android/iOS source/configuration files are checked by the build script. Native compilation itself requires the platform toolchain (Android SDK/Gradle and, for iOS, macOS/Xcode).

## Production TODO
- Replace placeholder production domains.
- Configure Android signing and Play App Bundle.
- Configure iOS bundle ID, signing, entitlements, App Store metadata.
- Add Firebase/APNs push credentials through managed secrets.
- Implement full native API JSON decoding and refresh/retry interceptor.
- Connect live media, podcast/radio playback, uploads and WebSocket features.
- Use HTTPS only and never embed secrets in the apps.
