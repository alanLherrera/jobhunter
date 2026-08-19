"""
How well does this job fit Alan?

Returns a number AND the reasons behind it. A score you can't explain is a
score you can't fix.
"""

import tomllib
from pathlib import Path

from jobhunter.filters import as_padded_words, split_into_words

PROFILE_PATH = Path("profile.toml")


def load_profile(path=PROFILE_PATH):
    # TOML must be opened in binary mode ("rb") -- it handles its own encoding.
    with open(path, "rb") as handle:
        return tomllib.load(handle)


def matches_any(phrases, padded_title):
    """True if any phrase appears as whole words in the title."""
    return any(f" {phrase} " in padded_title for phrase in phrases)


def score(job, profile):
    """Return (total_points, ['+40 bullseye role', '+20 remote', ...])."""
    weights = profile["weights"]
    roles = profile["roles"]
    location_prefs = profile["location"]
    edges = profile["edges"]

    padded = as_padded_words(job.title)
    where = job.location.lower()
    everything = (job.title + " " + job.location).lower()

    awarded = []          # list of (points, why)

    # --- internships are their own category, not a seniority tier ---
    from jobhunter.filters import is_internship
    if is_internship(job.title):
        awarded.append((weights.get("internship_role", 30), "internship"))
    # --- what kind of role is it? best tier wins, they don't stack ---
    elif matches_any(roles["bullseye"], padded):
        awarded.append((weights["bullseye_role"], "bullseye role"))
    elif matches_any(roles["good"], padded):
        awarded.append((weights["good_role"], "good-fit role"))
    elif matches_any(roles["stretch"], padded):
        awarded.append((weights["stretch_role"], "stretch role"))

    # --- where is it? again, best one wins ---
    if location_prefs["home"] in where:
        awarded.append((weights["home_city"], "in San Diego"))
    elif any(city in where for city in location_prefs["nearby"]):
        awarded.append((weights["nearby_city"], "near San Diego"))
    elif job.remote and location_prefs["remote_ok"]:
        awarded.append((weights["remote"], "remote"))

    # --- your unfair advantages ---
    if any(phrase in everything for phrase in edges["bilingual"]):
        awarded.append((weights["bilingual_bonus"], "wants Spanish/bilingual"))

    if any(phrase in everything for phrase in edges["entry"]):
        awarded.append((weights["entry_signal"], "entry-level signal"))

    # --- penalties ---
    words = split_into_words(job.title)
    if "ii" in words or "2" in words:
        awarded.append((weights["level_two"], "level 2, not entry"))

    total = sum(points for points, _ in awarded)
    reasons = [f"{points:+d} {why}" for points, why in awarded]
    return total, reasons


# ---------------------------------------------------------------------------
# Everything below reads the full job DESCRIPTION, not just the title.
# ---------------------------------------------------------------------------

import re

# Matches "5+ years", "3-5 years", "minimum of 2 years", "2 yrs"
YEARS_PATTERN = re.compile(r"(\d+)\s*(?:\+|-|–|\s+to\s+)?\s*(?:\d+)?\s*(?:\+)?\s*(?:years?|yrs?)\b",
                           re.IGNORECASE)


def years_required(text):
    """
    Smallest number of years the posting asks for, or None if it never says.

    We take the MINIMUM because postings list several numbers ("2 years
    support experience, 5 years preferred") and the smallest is the real bar.
    """
    found = [int(match) for match in YEARS_PATTERN.findall(text)]
    plausible = [n for n in found if 0 <= n <= 15]     # ignore "401k" noise
    return min(plausible) if plausible else None


def score_description(job, profile):
    """Extra points (and penalties) from reading the actual posting."""
    if not job.description:
        return []

    weights = profile["description_weights"]
    body = job.description.lower()
    awarded = []

    # --- how many of your skills does it name? ---
    all_skills = (profile["skills"]["technical"]
                  + profile["skills"]["tools"]
                  + profile["skills"]["sales"])
    hits = sorted({skill for skill in all_skills if skill in body})
    if hits:
        points = min(len(hits) * weights["skill_hit"], weights["skill_cap"])
        shown = ", ".join(hits[:4]) + ("..." if len(hits) > 4 else "")
        awarded.append((points, f"skills: {shown}"))

    # --- experience bar ---
    years = years_required(job.description)
    if years is not None:
        if years <= 2:
            awarded.append((weights["years_0_2"], f"only {years}y experience"))
        elif years <= 4:
            awarded.append((weights["years_3_4"], f"wants {years}y experience"))
        else:
            awarded.append((weights["years_5_plus"], f"wants {years}y experience"))

    # --- Spanish named in the body, not just the title ---
    if any(word in body for word in ("spanish", "bilingual", "español")):
        awarded.append((weights["spanish_in_text"], "Spanish in description"))

    if re.search(r"(bachelor|b\.?s\.?|b\.?a\.?)\s*(degree|'s)?\s*(is\s*)?(required|need)",
                 body):
        awarded.append((weights["degree_required"], "degree required"))

    return awarded


def full_score(job, profile):
    """Title score + description score, combined."""
    base, reasons = score(job, profile)
    extra = score_description(job, profile)

    total = base + sum(points for points, _ in extra)
    reasons = reasons + [f"{points:+d} {why}" for points, why in extra]
    return total, reasons
