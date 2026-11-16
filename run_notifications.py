"""Run CareerCast with Milestones 1 + 2 + 3 + Notifications on the same URL (http://127.0.0.1:5000).

    python run_notifications.py            # web app (job alerts included)
    python run_notifications.py --all      # also the REST API (port 8000) and the Streamlit review UI (port 8501)

`python app.py`, `python run_milestone2.py` and `python run_milestone3.py` still work unchanged.
"""
import os
import sys

from run_milestone3 import app, start_side_services     # Milestones 1 + 2 + 3 (unchanged), already wired together
from notifications.routes import init_notifications
from notifications import service

init_notifications(app)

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
