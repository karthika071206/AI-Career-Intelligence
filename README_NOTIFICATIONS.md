# CareerCast: Notifications (job alerts)

Additive feature on top of Milestones 1 + 2 + 3. **No existing file was changed**; everything new is in
`notifications/`, `run_notifications.py`, `tests/test_notifications.py` and this file.

## Run
```
python run_notifications.py            # Milestones 1+2+3 + Notifications, http://127.0.0.1:5000
python run_notifications.py --all      # plus REST API and Streamlit UI
```
`python app.py`, `run_milestone2.py` and `run_milestone3.py` still work exactly as before (without the Notifications link).
No new packages are needed (only the Python standard library is used for HTTP).

## What the user sees
* A new sidebar link **🔔 Notifications** with a red unread counter on every page (the counter updates every minute, and a small pop-up appears when a new job arrives).
* The **Notifications** page lists alerts such as *"Data Analyst, Acme · Hyderabad, Matches your recommendation: Data Analyst"*.
* **Apply now ↗** marks the alert read and redirects to the job's application page. Dismiss, Mark all as read, Unread filter and on/off settings are included.
* "Careers we are watching for you" shows the user's top 5 recommended careers with direct LinkedIn / Naukri / Indeed search links for each.

## How it works
1. The careers watched are the user's latest **Top-K Career Recommendations** (saved by the Milestone 2 page; if none exist yet the page computes them from the profile skills). The profile's career interest is the last fallback.
2. Every 30 minutes (`CAREERCAST_NOTIFY_INTERVAL_MIN`) while the app runs, and when the user presses *Check for new jobs now*, the job sources are queried.
3. A posting becomes an alert only if its title matches one of those careers (`notifications/matching.py`), it is at most 14 days old, it is remote or in the user's city (switchable), and the user has not been told about it before. At most 3 alerts per career and 12 per check, so nobody is flooded.
4. New tables (created automatically): `notif_settings`, `notif_jobs`, `notif_items`.

## Job sources (set in `.env`, all optional)
| Source | Needs | Notes |
|---|---|---|
| `adzuna` | free `ADZUNA_APP_ID` + `ADZUNA_APP_KEY` from developer.adzuna.com | best option for India; real postings, apply link = Adzuna redirect |
| `remoteok` | nothing | remote jobs, attribution to Remote OK is shown on the page |
| `arbeitnow` | nothing | mostly Europe; only remote jobs pass the default location filter |

`CAREERCAST_JOB_PROVIDERS=adzuna,remoteok,arbeitnow` chooses/reorders them. Without internet the page says so and **Add a demo alert** creates a clearly labelled simulated alert whose Apply button opens a real job-search page.

## Honest notes
* The three live sources need internet and have **not been run against the real services** (the build environment had no network). They are covered by mocked tests; please try *Check for new jobs now* once on your machine. If a source changes its format, that source simply returns nothing and the reason is shown under "Last check".
* Matching is by job title keywords, not by reading the full description.
* Alerts are in-app only (no email/SMS/push).

## Tests
```
python -m pytest tests/test_notifications.py -q      # 10 tests; earlier test files are unchanged and still pass
```
