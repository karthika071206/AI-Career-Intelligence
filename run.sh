#!/usr/bin/env bash
# CareerCast one-click launcher for macOS / Linux / Git Bash:  ./run.sh
cd "$(dirname "$0")"
if command -v python3 >/dev/null 2>&1; then python3 start.py "$@"; else python start.py "$@"; fi
