CAREERCAST — MILESTONE 1 UPDATED PROJECT
========================================

Included:
- Flask registration/login, profile, dashboard, resume analyzer, recommendations, skill-gap and CSV export routes from the supplied app.
- PDF/DOCX text extraction.
- Expanded certification/course matching, including common Infosys, Guvi and upGrad terms.
- Certifications passed into the Resume Analyzer result template.
- Recommendations template uses suitability-score wording.
- SQLite database copied from the supplied project.
- Fallback ranking modules so imports work without missing trained model files.

IMPORTANT LIMITATIONS
---------------------
The ranking modules included here are transparent keyword baselines, not trained predictive models.
Suitability scores are heuristic indicators, not probabilities of getting a job.
Scanned image-only PDFs need OCR, which is not included.
spaCy named entities are optional; if the English model is not installed, entity extraction is disabled.

WINDOWS / VS CODE SETUP
-----------------------
1. Extract this ZIP to a new folder.
2. Open the extracted folder in VS Code.
3. Open Terminal > New Terminal.
4. Create and activate an environment using Python 3.13:
   py -3.13 -m venv .venv
   .\.venv\Scripts\Activate.ps1
5. Install dependencies:
   python -m pip install --upgrade pip
   python -m pip install -r requirements.txt
6. Copy .env.example to .env and replace SECRET_KEY with a long random value.
7. Run:
   python app.py
8. Open http://127.0.0.1:5000
9. Test register/login, profile, resume analyzer, recommendations, skill gap, and CSV export.

DATABASE
--------
The supplied career_intelligence.db is included to preserve the uploaded local data.
Keep a backup before testing or migrating. If the DB schema differs, the app's init_db()
creates missing tables but does not erase existing rows.

SECURITY
--------
Do not publish .env, credentials, or database files containing personal information.
The .env uploaded during the chat contained a SECRET_KEY; rotate it before using this
project outside your local computer.
