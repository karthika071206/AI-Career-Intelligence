#!/usr/bin/env python3
"""CareerCast one-click launcher (standard library only).

    python start.py              # set everything up (first run only) and open the app
    python start.py --all        # also start the REST API (:8000) and Streamlit UI (:8501)
    python start.py --no-browser # do not open a browser tab

What it does, in order:
  1. creates a private virtual environment in ./.venv (skipped inside Docker / an active venv)
  2. installs the dependencies (only when requirements change)
  3. downloads the spaCy English model if it is missing
  4. creates .env with a fresh random SECRET_KEY if you do not have one
  5. trains the Milestone 2 models if the saved ones cannot be loaded (first run only)
  6. starts Milestones 1 + 2 + 3 + Notifications and opens http://127.0.0.1:5000

Environment: HOST (default 127.0.0.1; Docker uses 0.0.0.0), PORT (default 5000).
"""
import hashlib
import os
import secrets
import subprocess
import sys
import threading
import time
import venv
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
STAMP = VENV / ".careercast_deps"
ARGS = set(sys.argv[1:])


def say(msg):
    print(f"[CareerCast] {msg}", flush=True)


def in_venv():
    return sys.prefix != sys.base_prefix or os.environ.get("CAREERCAST_NO_VENV") == "1"


def venv_python():
    return VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def requirements_file():
    name = "requirements-milestone3.txt" if "--all" in ARGS else "requirements-run.txt"
    return ROOT / name


def ensure_venv_and_relaunch():
    if in_venv():
        return
    if sys.version_info < (3, 10):
        sys.exit("CareerCast needs Python 3.10 or newer. Download it from https://www.python.org/downloads/")
    if not venv_python().exists():
        say("Creating a private Python environment (.venv) ...")
        venv.EnvBuilder(with_pip=True).create(VENV)
    sys.exit(subprocess.call([str(venv_python()), str(Path(__file__).resolve()), *sys.argv[1:]]))


def pip_install():
    req = requirements_file()
    digest = hashlib.sha256(req.read_bytes()).hexdigest()
    if STAMP.exists() and STAMP.read_text().strip() == digest:
        return
    say(f"Installing dependencies from {req.name} (first run only, a few minutes) ...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "--upgrade", "pip", "-q"])
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", str(req)])
    if VENV.exists():
        STAMP.write_text(digest)


def ensure_spacy_model():
    probe = "import spacy; spacy.load('en_core_web_sm')"
    if subprocess.call([sys.executable, "-c", probe], stderr=subprocess.DEVNULL) == 0:
        return
    say("Downloading the spaCy English model ...")
    code = subprocess.call([sys.executable, "-m", "spacy", "download", "en_core_web_sm"])
    if code != 0:
        say("Could not download the spaCy model. The app still runs; named-entity extraction is just disabled.")


def ensure_env_file():
    env, example = ROOT / ".env", ROOT / ".env.example"
    if env.exists() or os.environ.get("SECRET_KEY"):
        return
    text = example.read_text() if example.exists() else "SECRET_KEY=replace-me\nFLASK_DEBUG=0\nPORT=5000\n"
    text = text.replace("replace-with-a-long-random-secret", secrets.token_hex(32))
    env.write_text(text)
    say("Created .env with a fresh random SECRET_KEY.")


def open_browser_when_ready(host, port):
    def wait_and_open():
        import socket
        for _ in range(240):
            with socket.socket() as s:
                s.settimeout(0.5)
                if s.connect_ex(("127.0.0.1", port)) == 0:
                    webbrowser.open(f"http://127.0.0.1:{port}")
                    return
            time.sleep(0.5)
    threading.Thread(target=wait_and_open, daemon=True).start()


def serve():
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "5000"))

    from run_notifications import app, service, start_side_services   # Milestones 1+2+3 + Notifications
    from milestone2.bootstrap import ensure_models
    from milestone3.registry import ensure_registry

    ensure_models()
    ensure_registry()
    service.start_scheduler(app.logger)
    children = start_side_services() if "--all" in ARGS else []

    say(f"Ready  ->  http://127.0.0.1:{port}   (press Ctrl+C to stop)")
    if "--no-browser" not in ARGS and host in ("127.0.0.1", "localhost"):
        open_browser_when_ready(host, port)
    try:
        app.run(host=host, port=port, debug=False, threaded=True)
    finally:
        for child in children:
            child.terminate()


if __name__ == "__main__":
    ensure_venv_and_relaunch()
    pip_install()
    ensure_spacy_model()
    ensure_env_file()
    serve()
