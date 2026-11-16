"""Optional real-AI mode through the Anthropic Messages API (standard library only).

Set ANTHROPIC_API_KEY to turn it on. Every call has a safe fallback: when the key is missing, the request fails
or the reply is not valid JSON, callers use the built-in offline generator/evaluator instead.
"""
import json
import logging
import os
import re
import urllib.error
import urllib.request

from .. import config

log = logging.getLogger(__name__)
API_URL = "https://api.anthropic.com/v1/messages"


def available():
    return bool(os.getenv("ANTHROPIC_API_KEY"))


def call_llm(system, user, max_tokens=6000):
    """Return the model's text or None when AI mode is off or the call fails."""
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key:
        return None
    body = json.dumps({"model": config.LLM_MODEL, "max_tokens": max_tokens, "system": system,
                       "messages": [{"role": "user", "content": user}]}).encode("utf-8")
    req = urllib.request.Request(API_URL, data=body, method="POST", headers={
        "content-type": "application/json", "x-api-key": key, "anthropic-version": "2023-06-01"})
    try:
        with urllib.request.urlopen(req, timeout=config.LLM_TIMEOUT_S) as resp:  # nosec - fixed https URL
            data = json.loads(resp.read().decode("utf-8"))
        return "".join(block.get("text", "") for block in data.get("content", []) if block.get("type") == "text")
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        log.exception("LLM request failed; using the offline engine")
        return None


def extract_json(text):
    """Parse the first JSON array/object in a model reply (tolerates code fences)."""
    if not text:
        return None
    cleaned = re.sub(r"```(?:json)?", "", text).strip()
    for opener, closer in (("[", "]"), ("{", "}")):
        start, end = cleaned.find(opener), cleaned.rfind(closer)
        if start != -1 and end > start:
            try:
                return json.loads(cleaned[start:end + 1])
            except ValueError:
                continue
    return None
