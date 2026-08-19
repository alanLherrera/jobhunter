"""
Translator for the SimplifyJobs internship aggregator.

Different beast from the other sources: not one company's board but a
community-maintained index of internships across EVERY company, updated
daily on GitHub. One request returns everything.
"""

import time

import httpx

from jobhunter.config import INTERNSHIP_CATEGORIES, INTERNSHIP_TERMS
from jobhunter.job import Job

URL = ("https://raw.githubusercontent.com/SimplifyJobs/Summer2027-Internships"
       "/dev/.github/scripts/listings.json")

MAX_AGE_DAYS = 120        # active listings older than this are usually stale


def fetch(_ignored):
    """The registry passes a company name; this feed has no such concept."""
    response = httpx.get(URL, timeout=90, follow_redirects=True)
    response.raise_for_status()

    now = time.time()
    jobs = []

    for raw in response.json():
        if not (raw.get("active") and raw.get("is_visible")):
            continue
        if raw.get("category") not in INTERNSHIP_CATEGORIES:
            continue

        # Wrong season = wrong listing. Listings with no term stay in.
        terms = raw.get("terms") or []
        if terms and not any(term in INTERNSHIP_TERMS for term in terms):
            continue

        if now - raw.get("date_posted", 0) > MAX_AGE_DAYS * 86400:
            continue

        title = (raw.get("title") or "").strip()
        url = raw.get("url") or ""
        if not title or not url:
            continue

        locations = raw.get("locations") or ["Unknown"]
        location = " | ".join(locations)

        jobs.append(Job(
            source="simplify",
            company=(raw.get("company_name") or "?").strip(),
            job_id=raw["id"],
            title=title,
            location=location,
            url=url,
            remote="remote" in location.lower(),
        ))

    return jobs
