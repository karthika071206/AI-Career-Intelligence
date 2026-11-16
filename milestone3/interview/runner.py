"""Run a candidate's Python solution against test cases in a separate, time-limited process.

IMPORTANT: this is a best-effort safeguard for a LOCAL practice tool (blocked imports, isolated mode, timeout,
CPU/memory limits on Linux/macOS). It is not a hardened sandbox. Do not expose it to untrusted users on a
public server. Set CAREERCAST_RUN_CODE=0 to disable code execution entirely.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

from .. import config

BLOCKED = re.compile(
    r"\b(import\s+(os|sys|subprocess|socket|shutil|pathlib|ctypes|importlib|builtins|requests|urllib|http|multiprocessing|threading|signal|resource)\b"
    r"|from\s+(os|sys|subprocess|socket|shutil|pathlib|ctypes|importlib|builtins|requests|urllib|http|multiprocessing|threading|signal|resource)\b)"
    r"|__import__|\beval\s*\(|\bexec\s*\(|\bopen\s*\(|\bcompile\s*\(|\bglobals\s*\(|\bgetattr\s*\(|__builtins__|__subclasses__"
)

HARNESS = r'''
import json, sys
__tests = json.loads(sys.argv[1])
__func = sys.argv[2]
__out = []
try:
    __f = globals()[__func]
except KeyError:
    print(json.dumps({"error": "Function '%s' is not defined." % __func})); sys.exit(0)
for __args, __expected in __tests:
    try:
        __got = json.loads(json.dumps(__f(*json.loads(json.dumps(__args)))))
        __out.append({"ok": __got == __expected, "got": __got})
    except Exception as __e:
        __out.append({"ok": False, "error": type(__e).__name__ + ": " + str(__e)[:120]})
print(json.dumps({"results": __out}))
'''


def _limits():  # pragma: no cover - POSIX only
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_CPU, (4, 4))
        resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
    except Exception:
        pass


def run_tests(code, func, tests, timeout=6):
    """Return {"ran": bool, "passed": int, "total": int, "details": [...], "message": str}."""
    total = len(tests)
    if not config.RUN_CODE:
        return {"ran": False, "passed": 0, "total": total, "details": [], "message": "Code execution is disabled (CAREERCAST_RUN_CODE=0)."}
    code = code or ""
    if not code.strip():
        return {"ran": True, "passed": 0, "total": total, "details": [], "message": "No code was submitted."}
    if len(code) > 8000:
        return {"ran": True, "passed": 0, "total": total, "details": [], "message": "Solution is too long (8000 character limit)."}
    if BLOCKED.search(code):
        return {"ran": True, "passed": 0, "total": total, "details": [],
                "message": "Your code uses imports or functions that are blocked in practice mode (os, sys, open, eval, exec ...). Solve it with plain Python."}
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "solution.py")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(code + "\n\n" + HARNESS)
        env = {k: v for k, v in os.environ.items() if k in ("SYSTEMROOT", "PATH", "TEMP", "TMP", "LANG")}
        env["PYTHONIOENCODING"] = "utf-8"
        try:
            proc = subprocess.run([sys.executable, "-I", path, json.dumps(tests), func], cwd=tmp, env=env, capture_output=True,
                                  text=True, timeout=timeout, preexec_fn=_limits if os.name == "posix" else None)
        except subprocess.TimeoutExpired:
            return {"ran": True, "passed": 0, "total": total, "details": [], "message": f"Time limit of {timeout}s exceeded. Check for infinite loops or an inefficient algorithm."}
    if proc.returncode != 0:
        last = (proc.stderr.strip().splitlines() or ["Unknown error"])[-1][:200]
        return {"ran": True, "passed": 0, "total": total, "details": [], "message": f"Your code could not run: {last}"}
    try:
        data = json.loads(proc.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"ran": True, "passed": 0, "total": total, "details": [], "message": "Your code printed unexpected output. Return the value instead of printing it."}
    if "error" in data:
        return {"ran": True, "passed": 0, "total": total, "details": [], "message": data["error"]}
    details = data["results"]
    passed = sum(1 for d in details if d["ok"])
    return {"ran": True, "passed": passed, "total": total, "details": details,
            "message": f"{passed} of {total} test cases passed."}
