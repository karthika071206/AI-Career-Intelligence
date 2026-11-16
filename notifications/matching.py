"""Which careers a user is being recommended, and whether a job posting belongs to one of them."""
import json
import re
from urllib.parse import quote, quote_plus

from milestone2.catalog import CAREERS

from . import config

# Words that identify each catalogue career in a job title. Matching is on whole words, case-insensitive.
KEYWORDS = {
    "Software Developer": ["software developer", "software engineer", "sde", "application developer"],
    "Backend Developer": ["backend developer", "back-end developer", "back end developer", "backend engineer", "back-end engineer"],
    "Frontend Developer": ["frontend developer", "front-end developer", "front end developer", "frontend engineer", "react developer", "ui developer"],
    "Full Stack Developer": ["full stack", "full-stack", "fullstack"],
    "Data Analyst": ["data analyst", "bi analyst", "business intelligence analyst", "analytics analyst"],
    "Data Scientist": ["data scientist"],
    "AI / ML Engineer": ["machine learning", "ml engineer", "ai engineer", "ai/ml", "deep learning engineer"],
    "AI Researcher": ["ai researcher", "research scientist", "research engineer", "ai research"],
    "Data Engineer": ["data engineer", "etl developer", "big data engineer"],
    "DevOps Engineer": ["devops", "site reliability", "sre"],
    "Cloud Engineer": ["cloud engineer", "cloud architect", "cloud developer", "aws engineer", "azure engineer"],
    "Cybersecurity Analyst": ["security analyst", "cybersecurity", "cyber security", "security engineer", "soc analyst", "infosec"],
    "Product Manager": ["product manager", "product owner", "associate product manager"],
    "QA Automation Engineer": ["qa automation", "test automation", "sdet", "qa engineer", "quality assurance engineer", "automation tester"],
    "Mobile Developer": ["mobile developer", "android developer", "ios developer", "flutter developer", "react native", "mobile engineer"],
}
# Plain search phrase used when asking a job board for openings of a career.
SEARCH_TERM = {"AI / ML Engineer": "machine learning engineer", "Cybersecurity Analyst": "cyber security analyst"}


def search_term(career):
    return SEARCH_TERM.get(career, career)


def _pattern(words):
    return re.compile(r"(?<![a-z0-9])(?:" + "|".join(re.escape(w) for w in words) + r")(?![a-z0-9])", re.I)


_PATTERNS = {career: _pattern(KEYWORDS[career] + [career]) for career in CAREERS if career in KEYWORDS}


def match_career(title, careers, tags=""):
    """First career of ``careers`` (the user's ranking order) whose keywords appear in the job title (or tags)."""
    text = f"{title} {tags}"
    for career in careers:
        pattern = _PATTERNS.get(career)
        if pattern and pattern.search(text):
            return career
    return None


def user_careers(db, user_id, k=None):
    """Top recommended careers saved by the Milestone 2 recommendation page, best first.
    Falls back to the career interest typed on the profile."""
    k = k or config.TOP_CAREERS
    row = db.execute("SELECT payload_json FROM m2_recommendation_log WHERE user_id=? ORDER BY id DESC LIMIT 1", (user_id,)).fetchone()
    careers = []
    if row and row["payload_json"]:
        try:
            careers = [r["career"] for r in json.loads(row["payload_json"]) if r.get("career") in CAREERS]
        except (ValueError, TypeError, KeyError):
            careers = []
    if not careers:
        prof = db.execute("SELECT career_interest FROM profiles WHERE user_id=?", (user_id,)).fetchone()
        interest = ((prof["career_interest"] if prof else "") or "").casefold().replace("/", " ")
        tokens = [t for t in interest.split() if len(t) > 2]
        careers = [c for c in CAREERS if tokens and any(t in c.casefold() for t in tokens)]
    return list(dict.fromkeys(careers))[:k]


# --------------------------------------------------------------- job board links ----
def board_links(career, city):
    """Real job-search pages for a career. These are the fallback 'apply here' pages."""
    term = search_term(career)
    remote = (not city) or "remote" in city.casefold()
    place = "India" if remote else city
    slug = re.sub(r"[^a-z0-9]+", "-", term.casefold()).strip("-")
    city_slug = re.sub(r"[^a-z0-9]+", "-", city.casefold()).strip("-") if not remote else ""
    return [
        ("LinkedIn", f"https://www.linkedin.com/jobs/search/?keywords={quote_plus(term)}&location={quote_plus(place)}"),
        ("Naukri", f"https://www.naukri.com/{slug}-jobs" + (f"-in-{city_slug}" if city_slug else "")),
        ("Indeed", f"https://in.indeed.com/jobs?q={quote_plus(term)}&l={quote(place)}"),
    ]
