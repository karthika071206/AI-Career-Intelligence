"""Top-K career ranking: ensemble probabilities + skill alignment + market signals."""
import numpy as np

from .catalog import CAREERS, CAREER_CATALOG, normalise_skill_set, norm_skill
from .config import DEFAULT_K, WEIGHTS
from .market import market_snapshot, salary_fit
from .models import member_probabilities, member_display_name


def skill_alignment(user_skills, career):
    required = CAREER_CATALOG[career]["skills"]
    have = normalise_skill_set(user_skills)
    matched = [s for s in required if norm_skill(s) in have]
    missing = [s for s in required if norm_skill(s) not in have]
    pct = round(len(matched) / len(required) * 100, 1) if required else 0.0
    return pct, matched, missing


def rank_careers(skills, certifications="", city=None, experience_years=0, expected_salary_lpa=None,
                 levels=None, k=DEFAULT_K, interest_text=""):
    """Rank catalogue careers.

    composite = weighted blend of (a) ensemble probability scaled to the top career,
    (b) skill alignment, (c) city-adjusted demand index and (d) salary fit (only when the
    user gave an expected salary; weights are renormalised otherwise).

    ``confidence`` is the mean probability across ensemble members; ``range`` is the
    min-max spread across members (model agreement), not a statistical confidence interval.
    ``levels`` maps career -> learning level so completed courses raise the salary estimate.
    """
    skills = [s for s in skills if str(s).strip()]
    skills_text = ", ".join(dict.fromkeys(str(s).strip() for s in skills))
    members = member_probabilities(skills_text, certifications)

    if members:
        stack = np.vstack(list(members.values()))
        mean, low, high = stack.mean(axis=0), stack.min(axis=0), stack.max(axis=0)
        top = mean.max() if mean.max() > 0 else 1.0
    else:  # no model available: rank on alignment + market only
        mean = low = high = np.zeros(len(CAREERS))
        top = 1.0

    interest = str(interest_text or "").casefold()
    rows = []
    for i, career in enumerate(CAREERS):
        align, matched, missing = skill_alignment(skills, career)
        level = (levels or {}).get(career, 0)
        snap = market_snapshot(career, city, experience_years, level)
        fit = salary_fit(expected_salary_lpa, snap["salary_lpa"])
        signals = {"model": (mean[i] / top) if members else None, "alignment": align / 100.0,
                   "demand": snap["demand"] / 100.0, "salary": fit}
        active = {k_: w for k_, w in WEIGHTS.items() if signals[k_] is not None}
        norm = sum(active.values())
        composite = sum(signals[k_] * w for k_, w in active.items()) / norm
        interest_hit = any(tok and tok in career.casefold() for tok in interest.replace("/", " ").split())
        rows.append({
            "career": career, "summary": CAREER_CATALOG[career]["summary"],
            "confidence": round(float(mean[i]) * 100, 1), "range_low": round(float(low[i]) * 100, 1),
            "range_high": round(float(high[i]) * 100, 1),
            "member_scores": {member_display_name(n): round(float(v[i]) * 100, 1) for n, v in members.items()},
            "alignment": align, "matched": matched, "missing": missing,
            "demand": snap["demand"], "salary_lpa": snap["salary_lpa"], "salary_low": snap["salary_low"],
            "salary_high": snap["salary_high"], "salary_fit": fit, "city": snap["city"], "level": level,
            "interest_match": interest_hit,
            "composite": round(composite * 100, 1),
        })
    rows.sort(key=lambda r: (r["composite"], r["confidence"], r["alignment"]), reverse=True)
    for rank, row in enumerate(rows, 1):
        row["rank"] = rank
    return rows[:max(1, int(k))], list(members)
