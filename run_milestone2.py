"""Run CareerCast with Milestone 1 + Milestone 2.

    python run_milestone2.py

`python app.py` still starts the untouched Milestone 1 app on its own.
This launcher imports that same app, adds the Milestone 2 pages and starts it.
On the first run it trains the Milestone 2 models from data/jobs.csv (a few minutes).
"""
import os

from app import app            # Milestone 1 application (unchanged)
from milestone2.routes import init_milestone2

init_milestone2(app)

if __name__ == "__main__":
    if os.environ.get("WERKZEUG_RUN_MAIN") != "true":   # skip in the debug reloader's child process
        from milestone2.bootstrap import ensure_models
        ensure_models()
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "5000")), debug=os.getenv("FLASK_DEBUG") == "1")
