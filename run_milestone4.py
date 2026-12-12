"""Run CareerCast with Milestones 1 + 2 + 3 + Notifications + Milestone 4 on the same URL (http://127.0.0.1:5000).

    python run_milestone4.py            # web app (Settings and Help & Support included)
    python run_milestone4.py --all      # also the REST API (port 8000) and the Streamlit review UI (port 8501)

`python app.py`, `python run_milestone2.py`, `python run_milestone3.py` and `python run_notifications.py` still work unchanged.
"""
import os
import sys

from run_notifications import app, start_side_services, service     # Milestones 1-3 + Notifications (unchanged), already wired together
from milestone4.routes import init_milestone4

init_milestone4(app)

if __name__ == "__main__":
    children = []
    if os.environ.get("WERKZEUG_RUN_MAIN") != "true":     # skip in the debug reloader's child process
        from milestone2.bootstrap import ensure_models
        ensure_models()
        from milestone3.registry import ensure_registry
        ensure_registry()
        service.start_scheduler(app.logger)               # background job-alert checks
        if "--all" in sys.argv:
            children = start_side_services()
    try:
        app.run(host="127.0.0.1", port=int(os.getenv("PORT", "5000")), debug=os.getenv("FLASK_DEBUG") == "1")
    finally:
        for child in children:
            child.terminate()
