<div align="center">

# 🧭 CareerCast

### AI Career Intelligence — turn your resume into a clear career direction

*Analyze your resume · Get Top-K career matches · Close your skill gaps · Practice interviews · Get job alerts · Manage your account*

<br>

[![Status](https://img.shields.io/badge/STATUS-LIVE%20DEMO-2dd4bf?style=for-the-badge&labelColor=1a1024)](https://ai-career-intelligence-b5wl.onrender.com)
[![Python](https://img.shields.io/badge/PYTHON-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white&labelColor=1a1024)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/FLASK-3.x-000000?style=for-the-badge&logo=flask&logoColor=white&labelColor=1a1024)](https://flask.palletsprojects.com/)
[![scikit-learn](https://img.shields.io/badge/SCIKIT--LEARN-ML-F7931E?style=for-the-badge&logo=scikitlearn&logoColor=white&labelColor=1a1024)](https://scikit-learn.org/)
[![XGBoost](https://img.shields.io/badge/XGBOOST-ENSEMBLE-189AB4?style=for-the-badge&labelColor=1a1024)](https://xgboost.ai/)
[![Docker](https://img.shields.io/badge/DOCKER-READY-2496ED?style=for-the-badge&logo=docker&logoColor=white&labelColor=1a1024)](#-option-b--docker)
[![CI](https://img.shields.io/github/actions/workflow/status/karthika071206/AI-Career-Intelligence/ci.yml?style=for-the-badge&label=CI&labelColor=1a1024)](https://github.com/karthika071206/AI-Career-Intelligence/actions)

<br>

[![🚀 LIVE DEMO](https://img.shields.io/badge/🚀_LIVE_DEMO-CAREERCAST-6d5dfc?style=for-the-badge&labelColor=1a1024)](https://ai-career-intelligence-b5wl.onrender.com)
[![▶ RUN LOCALLY](https://img.shields.io/badge/▶_RUN_LOCALLY-ONE_CLICK-2dd4bf?style=for-the-badge&labelColor=1a1024)](#-quick-start--one-click)
[![GITHUB](https://img.shields.io/badge/GITHUB-KARTHIKA071206-000000?style=for-the-badge&logo=github&logoColor=white)](https://github.com/karthika071206)

<br>

<img src="assets/screenshots/02-dashboard.png" alt="CareerCast dashboard" width="900">

</div>

---

## 📌 About

**CareerCast** is an AI-powered career guidance platform. Upload your resume and it extracts your skills, ranks the careers that fit you best, shows exactly which skills you are missing, builds a course path to close the gap, lets you practice interviews for your target role, and alerts you when matching jobs appear. A settings area lets you manage your profile and account security, and a help page gets you support.

It is built in four milestones plus a notifications module, and **every part runs from one command**:

```
Resume  →  Skills  →  Top-K Careers  →  Skill Gap  →  Learning Path  →  Interview Practice  →  Job Alerts  →  Settings & Support
```

---

## ✨ Features

| Feature | Description |
| --- | --- |
| 📄 **Resume Analyzer** | Upload a PDF/DOCX. Extracts technical & soft skills, certifications, education, job titles and spaCy named entities |
| 🎯 **Top-K Career Recommendations** | Logistic Regression + Random Forest + XGBoost ensemble, blended with skill alignment, local demand and salary fit |
| 🧩 **Skill Gap Report** | Missing skills per role, ranked by priority, with practice tasks, courses, time estimate, CSV & PDF export |
| 🛤️ **Learning Path** | Staged courses (Beginner → Advanced + capstone). Completing a course adds the skill, unlocks the next step and raises your salary outlook |
| 🎤 **Interview Practice** | 16 roles, Technical / HR / Aptitude / Coding / Mixed, 25–35 questions, timer, scoring 0–10 with feedback and model answers |
| 🔔 **Job Alerts** | Background checks for openings that match your recommended careers (Adzuna, Remote OK, Arbeitnow) with an unread counter |
| ⚙️ **Account & Security Settings** | Profile picture, profile details, email change, password change with strength meter, login session management (end one / all other devices) |
| 💬 **Help & Support** | FAQ, guide cards, a rate-limited contact form and a list of your recent support requests |
| 📊 **Model Dashboard** | Macro-F1 comparison of every model, Top-3 / Top-5 accuracy, cross-validation and best parameters |
| 🔌 **REST API + Streamlit UI** | FastAPI service (`/predict`, `/recommend`, `/gap-report`) and a Streamlit review UI |
| 🗂️ **MLflow Model Registry** | Models registered as `CareerCast_Recommender`, best one aliased `production` |
| ✅ **CI Accuracy Gate** | GitHub Actions fails the build if macro F1 drops below 78% |

---

## 📸 Screenshots

<table>
  <tr>
    <td width="50%"><img src="assets/screenshots/01-login.png" alt="Login"><br><sub><b>Sign in</b> — clean, secure entry point</sub></td>
    <td width="50%"><img src="assets/screenshots/02-dashboard.png" alt="Dashboard"><br><sub><b>Dashboard</b> — profile completion, skills and resume status</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="assets/screenshots/03-profile.png" alt="Profile"><br><sub><b>Professional profile</b> — education, interests and skills</sub></td>
    <td width="50%"><img src="assets/screenshots/04-resume-analyzer.png" alt="Resume analyzer"><br><sub><b>Resume Analyzer</b> — skills, certifications, education and entities</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="assets/screenshots/05-top-k-recommendations.png" alt="Top-K recommendations"><br><sub><b>Top-K Recommendations</b> — location, experience and salary goals</sub></td>
    <td width="50%"><img src="assets/screenshots/06-recommendation-details.png" alt="Recommendation details"><br><sub><b>Career detail</b> — skills you have vs skills to develop</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="assets/screenshots/07-learning-path.png" alt="Learning path"><br><sub><b>Learning Path</b> — staged courses and salary levels</sub></td>
    <td width="50%"><img src="assets/screenshots/08-model-dashboard.png" alt="Model dashboard"><br><sub><b>Model Dashboard</b> — macro-F1 for every model</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="assets/screenshots/09-notifications.png" alt="Notifications"><br><sub><b>Job Alerts</b> — matches for your recommended careers</sub></td>
    <td width="50%"><img src="assets/screenshots/10-interview-practice.png" alt="Interview practice"><br><sub><b>Interview Practice</b> — role, type and question count</sub></td>
  </tr>
  <tr>
    <td colspan="2" align="center"><img src="assets/screenshots/11-skill-gap-report.png" alt="Skill gap report" width="50%"><br><sub><b>Skill Gap Report</b> — alignment, time to close the gap and readiness</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="assets/screenshots/12-settings-account.png" alt="Account settings"><br><sub><b>Account Settings</b> — profile picture, role, location and education</sub></td>
    <td width="50%"><img src="assets/screenshots/13-help-support.png" alt="Help and support"><br><sub><b>Help & Support</b> — FAQ, guides and contact form</sub></td>
  </tr>
</table>

---

## 🚀 Quick Start — One Click

No manual setup. The launcher creates a virtual environment, installs everything, downloads the spaCy model, creates your `.env` with a random secret key, trains the models (first run only) and opens the app in your browser.

### 🅰️ Option A — Run on your computer

**1️⃣ Get the code**

```bash
git clone https://github.com/karthika071206/AI-Career-Intelligence.git
cd AI-Career-Intelligence
```

**2️⃣ Start it with one click**

| Your system | What to do |
| --- | --- |
| 🪟 **Windows** | Double-click **`run.bat`** |
| 🍎 **macOS / Linux / Git Bash** | Run `./run.sh` |
| 🐍 **Any system** | Run `python start.py` |

**3️⃣ Use the app**

Your browser opens at **http://127.0.0.1:5000**. Create an account and start with **Resume analyzer**.

> ⏱️ The **first run takes several minutes** (installing packages and training the models). Every run after that starts in seconds.
> Requires **Python 3.10 or newer** ([download](https://www.python.org/downloads/); on Windows tick *"Add python.exe to PATH"*).

Want the REST API and Streamlit UI too?

```bash
python start.py --all       # web app + API docs on :8000/docs + Streamlit on :8501
```

**Want Settings and Help & Support (Milestone 4)?** Start the app with its own runner once the environment is set up:

```bash
python run_milestone4.py            # everything above + Settings and Help & Support
python run_milestone4.py --all      # plus the REST API and Streamlit UI
```

Then open **Settings** and **Help & Support** in the sidebar (`/dashboard/settings`, `/dashboard/support`).

### 🅱️ Option B — Docker

```bash
docker compose up --build
```

Then open **http://localhost:5000**.

### 🅲 Option C — Deploy your own live demo

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/karthika071206/AI-Career-Intelligence)

Render reads [`render.yaml`](render.yaml), builds the [`Dockerfile`](Dockerfile) and gives you a public URL. Interview-code execution is switched **off** on the hosted version (`CAREERCAST_RUN_CODE=0`).

---

## ⚙️ Run Options

| Command | What runs |
| --- | --- |
| `python start.py` | **Everything in the browser** (Milestones 1 + 2 + 3 + 4 + Notifications) |
| `python start.py --all` | The above + REST API (`:8000/docs`) + Streamlit UI (`:8501`) |
| `python start.py --no-browser` | Same, without opening a browser tab |
| `python run_milestone4.py` | **Everything above + Milestone 4** (Settings, Help & Support) |
| `python run_milestone4.py --all` | Milestone 4 + REST API + Streamlit UI |
| `python app.py` | Milestone 1 only |
| `python run_milestone2.py` | Milestones 1 + 2 |
| `python run_milestone3.py` | Milestones 1 + 2 + 3 |
| `python run_notifications.py` | Milestones 1 + 2 + 3 + Notifications |

### 🔑 Optional settings (`.env`)

| Variable | Purpose |
| --- | --- |
| `ANTHROPIC_API_KEY` | Turns on AI mode for Interview Practice (questions and answer scoring by Claude). Without it, the built-in offline engine is used |
| `ADZUNA_APP_ID` / `ADZUNA_APP_KEY` | Real job postings for Job Alerts (free keys from developer.adzuna.com) |
| `CAREERCAST_SUPPORT_EMAIL` | Address shown on the Help & Support page's **Email support** button |
| `CAREERCAST_RUN_CODE=0` | Stops running submitted coding answers (recommended on public servers) |
| `PORT` | Change the web port (default `5000`) |

---

## 🏗️ Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│                     Flask web app  (:5000)                       │
│  Milestone 1  Auth · Profile · Resume Analyzer · Skill Gap       │
│  Milestone 2  Top-K Ranking · Learning Path · Model Dashboard    │
│  Milestone 3  Interview Practice · Skill Gap Report · Registry   │
│  Milestone 4  Account & Security Settings · Help & Support       │
│  Notifications  Job alerts + background scheduler                │
└───────┬──────────────────────┬──────────────────────┬────────────┘
        │                      │                      │
        ▼                      ▼                      ▼
┌───────────────┐   ┌─────────────────────┐   ┌──────────────────┐
│  SQLite       │   │  ML layer           │   │  Side services   │
│  users        │   │  LogReg + RandomFor │   │  FastAPI  :8000  │
│  profiles     │   │  + XGBoost ensemble │   │  Streamlit :8501 │
│  alerts       │   │  Skill embeddings   │   │  MLflow registry │
│  sessions     │   │                     │   │                  │
│  support      │   │                     │   │                  │
└───────────────┘   └─────────────────────┘   └──────────────────┘
```

| Module | Folder | Role |
| --- | --- | --- |
| Milestone 1 | `app.py`, `ml/`, `templates/` | Accounts, profile, resume parsing, baseline recommendations |
| Milestone 2 | `milestone2/` | Training, ensemble, Top-K ranking, market data, learning path |
| Milestone 3 | `milestone3/` | Interview practice, skill-gap report, REST API, registry, Streamlit |
| Milestone 4 | `milestone4/` | Account and security settings, session management, help & support |
| Notifications | `notifications/` | Job sources, matching, scheduler, alert center |

---

## 📈 Model Results

Measured on a held-out split (183 rows, 15 careers) from `data/jobs.csv` (915 usable rows).

| Model | Macro F1 |
| --- | :---: |
| Logistic Regression (baseline) | 0.82 |
| Random Forest | 0.79 |
| Gradient Boosting / XGBoost | 0.83 |
| **Ensemble (all combined)** | **0.83** |

Top-5 accuracy is **1.00**. Exact numbers for your machine are on the **Model Dashboard** page.

---

## ⚙️ Milestone 4: Settings and Help & Support

An additive module: no existing file was changed. Everything new lives in `milestone4/`, `run_milestone4.py` and `tests/test_milestone4.py`.

**Account settings**
- Profile picture upload (PNG/JPG/WEBP, up to 2 MB). The file content is checked, not just the extension, and pictures are served only to their owner.
- Profile details (name, preferred role and location, education, mobile). These feed the same data as *My profile* and the Milestone 2 location, so recommendations and job alerts follow your changes.
- Email change after confirming your current password. Duplicate emails are refused.

**Security settings**
- Change password with new + confirm fields, a live strength indicator and the same rule as registration (10+ characters, letters and numbers). Five wrong attempts lock the check for 15 minutes.
- Login session management: see every signed-in device (browser, OS, IP, last active), end one, end all others, or log out everywhere. Changing the password signs out all other devices.

**Help & Support**
- FAQ accordion, guide cards, an email-support button, a contact form (5–3000 characters, max 5 requests per hour) and a list of your recent requests with status.

New tables (created automatically, existing tables untouched): `m4_user_settings`, `m4_sessions`, `m4_support_requests`.

Full details: [README_MILESTONE4.md](README_MILESTONE4.md)

---

## 📁 Repository Structure

```
AI-Career-Intelligence/
├── start.py                 # ⭐ one-click launcher
├── run.bat / run.sh         # double-click / shell wrappers for start.py
├── run_milestone4.py        # launcher including Milestone 4 (Settings, Support)
├── Dockerfile · docker-compose.yml · render.yaml
├── app.py                   # Milestone 1 Flask app
├── ml/                      # Milestone 1 prediction code
├── milestone2/              # training, ranking, learning path, market data
├── milestone3/              # interview, skill gap, FastAPI, MLflow, Streamlit
├── milestone4/              # settings, security sessions, help & support
├── notifications/           # job alerts
├── templates/ · static/     # UI
├── models/                  # trained models + metrics
├── data/                    # jobs.csv and benchmark samples
├── tests/                   # automated tests for every milestone
├── ci/ · .github/workflows/ # accuracy gate + GitHub Actions
├── assets/screenshots/      # README images
├── requirements-run.txt     # lean dependencies used by start.py / Docker
└── requirements-milestone3.txt   # everything (API, Streamlit, MLflow, tests)
```

---

## 🧪 Tests

```bash
pip install -r requirements-milestone3.txt
python -m pytest tests -q                         # Milestone 2, 3, 4 and Notifications tests
python -m pytest tests/test_milestone4.py -v      # Milestone 4 only
python ci/accuracy_gate.py                        # the check GitHub Actions runs
```

---

## 🔒 Security Notes

- Set a strong `SECRET_KEY` (the launcher generates one for you). Never commit `.env`.
- Interview **Coding** answers run in a separate time-limited process with blocked imports. That is a safeguard for a *local* practice tool, not a hardened sandbox. Keep `CAREERCAST_RUN_CODE=0` on any public server.
- Passwords are stored as salted hashes. Account data lives in a local SQLite file that is not committed.
- Uploaded profile pictures are stored locally in `user_uploads/` and are not committed.

---

## ⚠️ Honest Notes

- Skill-gap requirements come from a curated checklist, not live job postings. Course hours and salary figures are **indicative estimates**.
- Interview scores measure answer quality against key concepts. They do not predict hiring outcomes.
- Live job sources need internet access. If a source changes its format, it simply returns nothing and the reason is shown on the page.
- Suitability scores are ranking indicators, not probabilities of getting a job.
- Support requests are stored in the database and shown to the user. Nothing is emailed automatically because no mail server is configured.
- Milestone 4 covers Account and Security settings only. Notification, Privacy and Appearance tabs are not included.

More detail: [Milestone 2](README_MILESTONE2.md) · [Milestone 3](README_MILESTONE3.md) · [Milestone 4](README_MILESTONE4.md) · [Notifications](README_NOTIFICATIONS.md)

---

## 👩‍💻 Developer

| Name | Role | GitHub |
| --- | --- | --- |
| Karthika Yadala | Designer & Developer | [@karthika071206](https://github.com/karthika071206) |

<div align="center">

🧭 **CareerCast** — © Karthika Yadala 2026

Built with Flask, scikit-learn, XGBoost, spaCy, FastAPI, Streamlit & MLflow

</div>
