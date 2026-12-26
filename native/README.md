# Social Extreme Native Clients — Stage 30

The native Android and iOS applications use the versioned `/api/v1/` backend. Do not duplicate business rules in each app.

Recommended production clients:
- Android: Kotlin + Jetpack Compose
- iOS: Swift + SwiftUI

The existing PWA remains a supported client.

## API authentication

1. POST `/api/v1/auth/login` with `identifier`, `password`, `platform`, `device_name`, and a stable device fingerprint.
2. Store access/refresh tokens in Android Keystore or iOS Keychain.
3. Send `Authorization: Bearer <access_token>`.
4. Refresh expired access tokens through `/api/v1/auth/refresh`.
5. Revoke the current token with `/api/v1/auth/logout`.

Never store passwords or raw API credentials in the mobile application.
