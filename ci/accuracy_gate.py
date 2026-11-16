"""CI entry point:  python ci/accuracy_gate.py [--update-baseline]

Fails the pipeline (exit code 1) when the freshly trained models score below the macro F1 threshold (78%) or
regress against the stored baseline. Identical to ``python -m milestone3.registry --gate``.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from milestone3.registry import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main(["--gate"] + sys.argv[1:]))
