SOCIAL EXTREME — STAGE 30
Mobile API & Native-App Strategy

Windows development:
  py -m venv venv
  venv\Scripts\activate
  pip install -r requirements.txt
  py upgrade_db.py
  py run.py

Web/PWA remains available.

Mobile API:
  /api/v1/config
  /api/v1/auth/login
  /api/v1/auth/refresh
  /api/v1/auth/logout
  /api/v1/me
  /api/v1/feed
  /api/v1/notifications
  /api/v1/devices/register

Native client architecture:
  Android: Kotlin + Jetpack Compose
  iOS: Swift + SwiftUI

Store tokens in Android Keystore/iOS Keychain. Never hard-code production secrets.
