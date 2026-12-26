Social Extreme — Stage 12
=========================
Account Security & Identity Protection

New capabilities:
- Password change
- Password reset token workflow (local-development preview)
- Email verification token workflow (local-development preview)
- Login attempt tracking and temporary lockout after 5 failed attempts
- Security events
- Authenticator-app 2FA foundation using PyOTP
- Security settings page
- Additional account security fields

Run:
  py -m venv venv
  venv\\Scripts\\activate
  pip install -r requirements.txt
  py upgrade_db.py
  py run.py

Open:
  http://127.0.0.1:5000/auth/security

Production note:
The reset/verification token is shown only as a local development preview. A production deployment must send one-time links through a verified email provider, use HTTPS, protect secrets, add session/device management, recovery codes, and use a proper migration system such as Alembic/Flask-Migrate.
