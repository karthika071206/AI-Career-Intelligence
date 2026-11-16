"""Location, salary and demand signals used by the ranking and learning paths.

IMPORTANT: every number here is an *indicative planning estimate* curated for this
project (INR, lakhs per annum). They are NOT live job-market data. Replace or refresh
them from a real job-posting source (planned for Milestone 3) before relying on them.
"""

CITIES = {
    # city: salary multiplier vs. Bengaluru baseline
    "Bengaluru": 1.00, "Hyderabad": 0.97, "Mumbai": 0.98, "Delhi NCR": 0.96,
    "Pune": 0.92, "Chennai": 0.90, "Kolkata": 0.80, "Remote (India)": 0.95,
}
DEFAULT_CITY = "Remote (India)"

# career: (fresher, ~3 yrs, ~7 yrs) in LPA at the Bengaluru baseline
SALARY_BANDS = {
    "Software Developer": (5, 12, 24), "Backend Developer": (6, 14, 28), "Frontend Developer": (5, 12, 24),
    "Full Stack Developer": (6, 14, 28), "Data Analyst": (4.5, 9, 18), "Data Scientist": (7, 16, 32),
    "AI / ML Engineer": (8, 18, 38), "AI Researcher": (10, 22, 45), "Data Engineer": (7, 16, 32),
    "DevOps Engineer": (6.5, 15, 30), "Cloud Engineer": (6, 14, 28), "Cybersecurity Analyst": (5.5, 12, 26),
    "Product Manager": (10, 22, 45), "QA Automation Engineer": (4.5, 10, 20), "Mobile Developer": (5, 12, 24),
}

# Base hiring-demand index (0-100) per career.
BASE_DEMAND = {
    "Software Developer": 85, "Backend Developer": 82, "Frontend Developer": 70, "Full Stack Developer": 80,
    "Data Analyst": 78, "Data Scientist": 74, "AI / ML Engineer": 88, "AI Researcher": 55, "Data Engineer": 84,
    "DevOps Engineer": 83, "Cloud Engineer": 86, "Cybersecurity Analyst": 80, "Product Manager": 68,
    "QA Automation Engineer": 65, "Mobile Developer": 66,
}

# City-specific adjustments to the demand index (points added/subtracted).
CITY_DEMAND_ADJUST = {
    "Hyderabad": {"Cloud Engineer": 6, "Data Engineer": 5, "Cybersecurity Analyst": 5, "Data Scientist": 3, "AI / ML Engineer": 3},
    "Bengaluru": {"AI / ML Engineer": 6, "Backend Developer": 4, "Product Manager": 6, "Data Scientist": 4, "AI Researcher": 8},
    "Pune": {"Software Developer": 4, "QA Automation Engineer": 6, "DevOps Engineer": 4, "Mobile Developer": 3},
    "Mumbai": {"Data Analyst": 6, "Product Manager": 4, "Full Stack Developer": 3},
    "Delhi NCR": {"Product Manager": 4, "Full Stack Developer": 4, "Frontend Developer": 3, "Software Developer": 2},
    "Chennai": {"Software Developer": 3, "Cybersecurity Analyst": 3, "Mobile Developer": 2, "QA Automation Engineer": 3},
    "Kolkata": {"Data Analyst": 2, "Software Developer": -2, "AI Researcher": -6, "AI / ML Engineer": -4},
    "Remote (India)": {"Full Stack Developer": 3, "Frontend Developer": 3, "Cloud Engineer": 2},
}

# Expected salary uplift after completing each learning stage (cumulative, indicative).
LEVEL_UPLIFT = {0: 0.00, 1: 0.06, 2: 0.14, 3: 0.24}
LEVEL_NAMES = {0: "Starter", 1: "Foundation", 2: "Practitioner", 3: "Job-ready"}


def normalise_city(city):
    return city if city in CITIES else DEFAULT_CITY


def salary_estimate(career, city, experience_years, level=0):
    """Return an indicative salary (LPA) for a career, city, experience and learning level."""
    fresher, mid, senior = SALARY_BANDS.get(career, (5, 11, 22))
    years = max(0.0, min(float(experience_years or 0), 15.0))
    if years <= 3:
        base = fresher + (mid - fresher) * (years / 3.0)
    elif years <= 7:
        base = mid + (senior - mid) * ((years - 3) / 4.0)
    else:
        base = senior + senior * 0.04 * (years - 7)
    value = base * CITIES[normalise_city(city)] * (1 + LEVEL_UPLIFT.get(level, 0))
    return round(value, 1)


def demand_index(career, city):
    value = BASE_DEMAND.get(career, 60) + CITY_DEMAND_ADJUST.get(normalise_city(city), {}).get(career, 0)
    return max(0, min(100, value))


def market_snapshot(career, city, experience_years, level=0):
    est = salary_estimate(career, city, experience_years, level)
    return {
        "demand": demand_index(career, city),
        "salary_lpa": est,
        "salary_low": round(est * 0.85, 1),
        "salary_high": round(est * 1.15, 1),
        "city": normalise_city(city),
    }


def salary_fit(expected_lpa, estimate_lpa):
    """1.0 when the expected salary is within the market estimate, falling as the gap grows."""
    if not expected_lpa or expected_lpa <= 0:
        return None
    return round(min(1.0, estimate_lpa / expected_lpa), 3)
