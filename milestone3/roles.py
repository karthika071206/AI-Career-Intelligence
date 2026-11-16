"""Job roles shared by the skill-gap report, the REST API and interview practice."""
from collections import OrderedDict

from milestone2.catalog import CAREER_CATALOG, CAREERS

DISPLAY = {"Cybersecurity Analyst": "Cyber Security Analyst"}

ROLES = OrderedDict()
ROLES["Python Developer"] = {
    "catalog": None,
    "skills": ["Python", "Object-Oriented Programming", "Data Structures and Algorithms", "Flask", "REST API", "SQL", "Git", "Testing"],
    "summary": "Builds applications, scripts and services in Python.",
}
for _career in CAREERS:
    ROLES[DISPLAY.get(_career, _career)] = {
        "catalog": _career,
        "skills": list(CAREER_CATALOG[_career]["skills"]),
        "summary": CAREER_CATALOG[_career]["summary"],
    }

ROLE_NAMES = list(ROLES)


def resolve_role(value):
    """Accept a display name, a catalogue name or a loose spelling. Returns the display name or None."""
    text = str(value or "").strip().casefold().replace(" ", "")
    for name, info in ROLES.items():
        if text in (name.casefold().replace(" ", ""), str(info["catalog"] or "").casefold().replace(" ", "")):
            return name
    return None
