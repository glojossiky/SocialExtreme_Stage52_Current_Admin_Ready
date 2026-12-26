"""Promote an existing Social Extreme account to the platform administrator.

Run from the project root:
    python promote_admin.py

This script does not create a default password or expose credentials.
It promotes only the existing account whose registered email you enter.
"""
from datetime import datetime
from pathlib import Path
import shutil

from app import create_app, db
from app.models import User


def backup_sqlite_database():
    """Create a timestamped copy of the current SQLite database, if applicable."""
    try:
        url = db.engine.url
        if url.get_backend_name() != "sqlite" or not url.database:
            return None

        database_path = Path(url.database)
        if not database_path.is_absolute():
            database_path = Path(app.instance_path) / database_path

        if not database_path.exists() or database_path.name == ":memory:":
            return None

        backup_dir = Path(app.instance_path) / "admin_backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = backup_dir / f"{database_path.stem}_{stamp}{database_path.suffix}"
        shutil.copy2(database_path, backup_path)
        return backup_path
    except Exception as exc:
        print(f"Note: automatic database backup was not created: {exc}")
        return None


app = create_app()

with app.app_context():
    print("\nSocial Extreme — Administrator Account Setup")
    email = input("Enter the email address of your existing account: ").strip().lower()

    if not email or "@" not in email:
        raise SystemExit("Please enter a valid registered email address.")

    user = User.query.filter_by(email=email).first()
    if user is None:
        raise SystemExit(
            "No account was found with that email. Register an account on the website "
            "first, then run this script again."
        )

    if not user.is_active_account:
        raise SystemExit(
            "This account is disabled. Enable it through the proper account recovery "
            "or administrator process before promoting it."
        )

    print(f"\nAccount found: {user.username} ({user.email})")
    print(f"Current role: {user.role}")
    confirm = input("Promote this account to the main admin role? Type YES to confirm: ").strip()

    if confirm != "YES":
        raise SystemExit("No changes made.")

    backup_path = backup_sqlite_database()
    user.role = "admin"
    db.session.commit()

    print("\nSUCCESS: this existing account now has the 'admin' role.")
    print(f"Username: {user.username}")
    print(f"Email: {user.email}")
    print("Password: unchanged — use the password you already registered with.")
    if backup_path:
        print(f"Database backup: {backup_path}")
    print("\nNext:")
    print("1. Start the site with: python run.py")
    print("2. Log out of the website and log back in.")
    print("3. Open: http://127.0.0.1:5000/admin/")
