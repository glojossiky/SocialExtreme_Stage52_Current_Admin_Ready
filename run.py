"""Social Extreme local launcher.

Run with ``python run.py``. On first launch this script creates the project
virtual environment and installs requirements once, then relaunches itself inside
that environment. It also creates a local .env file if one does not exist.
"""
from __future__ import annotations

import hashlib
import os
import secrets
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REQUIREMENTS = ROOT / "requirements.txt"
VENV_DIR = ROOT / "venv"
IS_WINDOWS = os.name == "nt"
VENV_PYTHON = VENV_DIR / ("Scripts/python.exe" if IS_WINDOWS else "bin/python")


def _normal_path(value: str | Path) -> str:
    return os.path.normcase(os.path.realpath(str(value)))


def _running_in_project_venv() -> bool:
    return _normal_path(sys.prefix) == _normal_path(VENV_DIR)


def _requirements_digest() -> str:
    if not REQUIREMENTS.is_file():
        raise SystemExit(f"Missing requirements file: {REQUIREMENTS}")
    return hashlib.sha256(REQUIREMENTS.read_bytes()).hexdigest()


def _install_requirements(python_executable: Path) -> None:
    expected = _requirements_digest()
    marker = VENV_DIR / ".social_extreme_requirements.sha256"
    try:
        if marker.is_file() and marker.read_text(encoding="utf-8").strip() == expected:
            return
    except OSError:
        pass

    print("\n[Social Extreme] Preparing Python packages for this project.")
    print("This may take several minutes on the first launch; keep your internet connection on.\n")
    result = subprocess.run(
        [str(python_executable), "-m", "pip", "install", "-r", str(REQUIREMENTS)],
        cwd=ROOT,
        check=False,
    )
    if result.returncode != 0:
        raise SystemExit(
            "\nPackage installation did not complete. Check your internet connection, "
            "then run `python run.py` again. If the same error returns, send the full "
            "terminal output for troubleshooting."
        )
    marker.write_text(expected, encoding="utf-8")


def _ensure_environment() -> None:
    if _running_in_project_venv():
        _install_requirements(Path(sys.executable))
        return

    if not VENV_PYTHON.is_file():
        print("[Social Extreme] Creating the project virtual environment...")
        result = subprocess.run(
            [sys.executable, "-m", "venv", str(VENV_DIR)],
            cwd=ROOT,
            check=False,
        )
        if result.returncode != 0 or not VENV_PYTHON.is_file():
            raise SystemExit(
                "Could not create the virtual environment. Verify that Python is installed "
                "and try `python -m venv venv` from this project folder."
            )

    _install_requirements(VENV_PYTHON)
    print("\n[Social Extreme] Restarting inside the project environment...\n")
    os.execv(str(VENV_PYTHON), [str(VENV_PYTHON), str(Path(__file__).resolve()), *sys.argv[1:]])


def _ensure_local_env_file() -> None:
    env_file = ROOT / ".env"
    if env_file.exists() or os.getenv("APP_ENV", "development").lower() == "production":
        return

    sample = ROOT / ".env.example"
    if sample.is_file():
        contents = sample.read_text(encoding="utf-8")
        contents = contents.replace("SECRET_KEY=replace-in-production", f"SECRET_KEY={secrets.token_urlsafe(48)}")
        env_file.write_text(contents, encoding="utf-8")
    else:
        env_file.write_text(
            "APP_ENV=development\n"
            f"SECRET_KEY={secrets.token_urlsafe(48)}\n"
            "DATABASE_URL=sqlite:///social_extreme.db\n"
            "SESSION_COOKIE_SECURE=false\n",
            encoding="utf-8",
        )
    print("[Social Extreme] Created a local .env configuration file.")


def _open_browser_when_ready(url: str) -> None:
    for _ in range(40):
        try:
            with urllib.request.urlopen(url, timeout=0.5):
                webbrowser.open(url)
                return
        except (OSError, urllib.error.URLError):
            time.sleep(0.5)
    webbrowser.open(url)


def main() -> None:
    os.chdir(ROOT)
    _ensure_environment()
    _ensure_local_env_file()

    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env", override=False)
    except Exception as exc:
        raise SystemExit(f"Could not load local environment settings: {exc}") from exc

    # Import only after bootstrapping dependencies and loading environment variables.
    try:
        from app import create_app
        from app.realtime import socketio
        app = create_app()
    except Exception:
        import traceback
        print("\n[Social Extreme] Startup failed. Full error follows:\n", file=sys.stderr)
        traceback.print_exc()
        raise SystemExit(1)

    host = os.getenv("FLASK_RUN_HOST", "127.0.0.1").strip() or "127.0.0.1"
    try:
        port = int(os.getenv("PORT", "5000"))
        if not 1 <= port <= 65535:
            raise ValueError
    except ValueError:
        raise SystemExit("PORT must be a number between 1 and 65535.")
    debug = os.getenv("FLASK_DEBUG", "false").lower() == "true"
    local_url = f"http://127.0.0.1:{port}"

    print("\n======================================================")
    print(" Social Extreme is starting")
    print(f" Website: {local_url}")
    print(" Stop the server with Ctrl+C in this terminal")
    print("======================================================\n")

    if os.getenv("SOCIAL_EXTREME_OPEN_BROWSER", "true").lower() == "true":
        threading.Thread(target=_open_browser_when_ready, args=(local_url,), daemon=True).start()

    socketio.run(
        app,
        host=host,
        port=port,
        debug=debug,
        use_reloader=False,
        allow_unsafe_werkzeug=True,  # local development launcher only; not production hosting
    )


if __name__ == "__main__":
    main()
