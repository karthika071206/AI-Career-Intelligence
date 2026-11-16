"""Run CareerCast with Milestones 1 + 2 + 3 on the same URL (http://127.0.0.1:5000).

    python run_milestone3.py            # web app only
    python run_milestone3.py --all      # web app + REST API (port 8000) + Streamlit review UI (port 8501)

`python app.py` (Milestone 1) and `python run_milestone2.py` (Milestones 1+2) still work unchanged.
"""
import os
import subprocess
import sys

from app import app                                   # Milestone 1 application (unchanged)
from milestone2.routes import init_milestone2        # Milestone 2 pages
from milestone3.routes import init_milestone3        # Milestone 3 pages

init_milestone2(app)
init_milestone3(app)


def start_side_services():
    """Launch the FastAPI service and the Streamlit UI as child processes."""
    children = []
    env = dict(os.environ)
    children.append(subprocess.Popen([sys.executable, "-m", "uvicorn", "milestone3.api:app", "--host", "127.0.0.1", "--port", "8000"], env=env))
    children.append(subprocess.Popen([sys.executable, "-m", "streamlit", "run", "milestone3/streamlit_app.py", "--server.port", "8501",
                                      "--server.address", "127.0.0.1", "--server.headless", "true"], env=env))
    print("[CareerCast] REST API docs:  http://127.0.0.1:8000/docs")
    print("[CareerCast] Streamlit UI:   http://127.0.0.1:8501")
    return children


if __name__ == "__main__":
    children = []
    if os.environ.get("WERKZEUG_RUN_MAIN") != "true":     # skip in the debug reloader's child process
        from milestone2.bootstrap import ensure_models
        ensure_models()
        from milestone3.registry import ensure_registry
        ensure_registry()
        if "--all" in sys.argv:
            children = start_side_services()
    try:
        app.run(host="127.0.0.1", port=int(os.getenv("PORT", "5000")), debug=os.getenv("FLASK_DEBUG") == "1")
    finally:
        for child in children:
            child.terminate()
