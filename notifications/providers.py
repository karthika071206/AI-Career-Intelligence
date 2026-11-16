"""Job sources. Each returns a list of normalised jobs:

    {source, external_id, title, company, location, remote, url, posted_at, tags}

Network errors never propagate: a provider that fails returns [] and the reason is reported.
Live providers need internet access; they have been written against the providers' public
documentation and are covered by mocked tests only.
"""
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from . import config
from .matching import board_links, search_term

USER_AGENT = "CareerCast/4.0 (job alerts; educational project)"
_CACHE = {}


def _get_json(url, headers=None):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json", **(headers or {})})
    with urllib.request.urlopen(request, timeout=config.HTTP_TIMEOUT_S) as resp:     # noqa: S310 (fixed https endpoints)
        return json.loads(resp.read(5_000_000).decode("utf-8", "replace"))


def _iso(value):
    """Epoch seconds or ISO text -> 'YYYY-MM-DD HH:MM:SS' (UTC). None when unknown."""
    try:
        if isinstance(value, (int, float)) or str(value).isdigit():
            dt = datetime.fromtimestamp(int(value), tz=timezone.utc)
        else:
            dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
            dt = dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    except (ValueError, TypeError, OSError):
        return None


def _http_url(value):
    value = str(value or "").strip()
    return value if value.lower().startswith(("http://", "https://")) else ""


def _cached(name, loader):
    hit = _CACHE.get(name)
    if hit and time.time() - hit[0] < config.FEED_CACHE_S:
        return hit[1]
    jobs = loader()
    _CACHE[name] = (time.time(), jobs)
    return jobs


def clear_cache():
    _CACHE.clear()


# ----------------------------------------------------------------------- feeds ----
def fetch_arbeitnow():
    def load():
        data = _get_json("https://www.arbeitnow.com/api/job-board-api")
        jobs = []
        for item in data.get("data", []):
            url = _http_url(item.get("url"))
            if not url or not item.get("title"):
                continue
            jobs.append({"source": "Arbeitnow", "external_id": str(item.get("slug") or url), "title": item["title"],
                         "company": item.get("company_name", ""), "location": item.get("location", ""), "remote": bool(item.get("remote")),
                         "url": url, "posted_at": _iso(item.get("created_at")), "tags": " ".join(item.get("tags") or [])})
        return jobs
    return _cached("arbeitnow", load)


def fetch_remoteok():
    def load():
        data = _get_json("https://remoteok.com/api")
        jobs = []
        for item in data if isinstance(data, list) else []:
            if not isinstance(item, dict) or not item.get("position"):
                continue
            url = _http_url(item.get("apply_url") or item.get("url"))
            if not url:
                continue
            jobs.append({"source": "Remote OK", "external_id": str(item.get("id") or url), "title": item["position"],
                         "company": item.get("company", ""), "location": item.get("location") or "Remote", "remote": True,
                         "url": url, "posted_at": _iso(item.get("epoch") or item.get("date")), "tags": " ".join(item.get("tags") or [])})
        return jobs
    return _cached("remoteok", load)


def fetch_adzuna(careers, city):
    """Adzuna searches per career (and city), newest first. Needs ADZUNA_APP_ID and ADZUNA_APP_KEY."""
    if not (config.ADZUNA_APP_ID and config.ADZUNA_APP_KEY):
        raise RuntimeError("Adzuna keys not set")
    remote = (not city) or "remote" in city.casefold()
    jobs = []
    for career in careers:
        params = {"app_id": config.ADZUNA_APP_ID, "app_key": config.ADZUNA_APP_KEY, "results_per_page": 15, "what": search_term(career),
                  "sort_by": "date", "max_days_old": config.MAX_JOB_AGE_DAYS, "content-type": "application/json"}
        if not remote:
            params["where"] = city
        key = "adzuna:" + urllib.parse.urlencode(sorted(params.items()))
        data = _cached(key, lambda p=params: _get_json(f"https://api.adzuna.com/v1/api/jobs/{config.ADZUNA_COUNTRY}/search/1?" + urllib.parse.urlencode(p)))
        for item in data.get("results", []) if isinstance(data, dict) else []:
            url = _http_url(item.get("redirect_url"))
            if not url or not item.get("title"):
                continue
            jobs.append({"source": "Adzuna", "external_id": str(item.get("id") or url), "title": item["title"],
                         "company": (item.get("company") or {}).get("display_name", ""), "location": (item.get("location") or {}).get("display_name", ""),
                         "remote": False, "url": url, "posted_at": _iso(item.get("created")), "tags": "", "searched_for": career})
    return jobs


# ------------------------------------------------------------------------ demo ----
def demo_jobs(careers, city, stamp=None):
    """Clearly labelled simulated postings, for trying the feature offline. The apply link opens a real job-search page."""
    stamp = stamp or str(int(time.time()))
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    jobs = []
    for career in careers[:3]:
        link = board_links(career, city)[0][1]
        jobs.append({"source": "Demo", "external_id": f"demo-{career}-{stamp}", "title": f"{career} (simulated opening)", "company": "Demo Company",
                     "location": city or "Remote", "remote": True, "url": link, "posted_at": now, "tags": ""})
    return jobs


FEEDS = {"arbeitnow": fetch_arbeitnow, "remoteok": fetch_remoteok}


def collect(careers, city, names=None):
    """Run every configured provider. Returns (jobs, problems) where problems explains any failed source."""
    jobs, problems = [], []
    for name in names or config.PROVIDERS:
        try:
            if name == "adzuna":
                jobs += fetch_adzuna(careers, city)
            elif name in FEEDS:
                jobs += FEEDS[name]()
        except RuntimeError as exc:
            if name != "adzuna":           # a missing Adzuna key is normal, not a problem worth showing
                problems.append(f"{name}: {exc}")
        except (urllib.error.URLError, TimeoutError, ValueError, OSError) as exc:
            problems.append(f"{name}: {getattr(exc, 'reason', exc)}")
    return jobs, problems
