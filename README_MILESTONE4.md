# CareerCast Milestone 4: Settings (Account + Security) and Help & Support

Additive feature on top of Milestones 1 + 2 + 3 + Notifications. **No existing file was changed.** Everything new is in
`milestone4/`, `run_milestone4.py`, `tests/test_milestone4.py` and this file.

## Run (VS Code terminal, Windows)
```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-milestone3.txt
python -m spacy download en_core_web_sm
copy .env.example .env
python run_milestone4.py
```
Open http://127.0.0.1:5000, sign in, then use **Settings** and **Help & Support** in the sidebar
(`/dashboard/settings`, `/dashboard/settings?tab=security`, `/dashboard/support`).
`python run_milestone4.py --all` also starts the REST API (8000) and the Streamlit UI (8501).
`app.py`, `run_milestone2.py`, `run_milestone3.py` and `run_notifications.py` still work exactly as before.

## Run the tests
```
python -m pytest tests/test_milestone4.py -v
```

## Account Settings
* **Profile picture**: upload PNG/JPG/WEBP up to 2 MB (the file content is checked, not just the extension); remove it any time. Pictures sit in `user_uploads/avatars/` and are served only to their owner.
* **Profile details**: name, preferred role, preferred location, education, mobile number. They update the same data as *My profile* (name, career interest, education) and the Milestone 2 location, so recommendations and job alerts follow your choice immediately.
* **Email address**: change it after confirming your current password; duplicates are refused.

## Security Settings
* **Change password** with new + confirm fields, a live strength indicator and the same rule as registration (10+ characters, letters and numbers). The current password is required; 5 wrong attempts lock the check for 15 minutes.
* **Login session management**: lists every device that is signed in (browser, OS, IP, last active). End one device, end all other devices, or **Log out everywhere**. Changing the password signs out all other devices.
* **Log out** of this device.

## Help & Support
FAQ accordion (5 questions with links to the right page), three guide cards, **Email support** button, the contact form (topic + message of 5-3000 characters with live counter, max 5 requests per hour) and **Your recent requests** with status and a Refresh button. Set `CAREERCAST_SUPPORT_EMAIL` in `.env` to change the support address.

## New tables (created automatically, existing tables untouched)
`m4_user_settings`, `m4_sessions`, `m4_support_requests`.

## Honest notes
* Support requests are stored in the database and shown to the user; nothing is emailed automatically (no mail server is configured). Statuses start as *Open*; to mark one resolved, update `m4_support_requests.status` in the database.
* Sessions are tracked from the first page a signed-in user opens after this milestone is running, so everyone is listed from then on.
* Notification, Privacy and Appearance tabs from the reference screenshots were intentionally left out (this milestone covers Account and Security only).
* Tests were run against a throw-away database; the build environment had no spaCy, so the full app was exercised with a stand-in for spaCy. Please run the tests and click through the pages once on your machine.
