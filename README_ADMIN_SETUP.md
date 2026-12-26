# Social Extreme Stage 52 — Current Package

This package contains the repaired Stage 52 project and a safe local administrator
setup helper.

## Run on Windows

1. Open this folder in Visual Studio Code.
2. Open Terminal > New Terminal.
3. Run:

   ```powershell
   python run.py
   ```

The launcher creates/uses the project's `venv`, installs `requirements.txt`, and
starts the application. Keep the terminal open while using the website.

4. Open `http://127.0.0.1:5000/` in your browser.
5. Register your own account and log in.

## Promote your existing account to administrator

Stop the server with Ctrl+C in the terminal. Then run:

```powershell
python promote_admin.py
```

Enter the email address of the account you registered on this local installation.
Review the username/email shown, then type `YES` to confirm.

The script:
- does not create a default admin username or password;
- does not reveal or change your existing password;
- changes only the selected existing account's role to `admin`;
- attempts to create a timestamped SQLite database backup before the change.

Then start the site again with `python run.py`, log out and log back in, and visit:

`http://127.0.0.1:5000/admin/`

## Important

Keep this project in a folder you control. Do not publish your `.env`, database,
uploads, passwords, secret keys, or administrator account details. Before production
deployment, configure a strong secret key, HTTPS, database migrations, backups,
and production-grade payment and security integrations.
