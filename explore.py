"""
Lesson 1 — Fetch real job listings from a real company.

Run this with:   ./.venv/bin/python explore.py
"""

import httpx


def fetch_jobs(company):
    """Ask Greenhouse for every job posted by `company`. Returns a list of jobs."""
    url = f"https://boards-api.greenhouse.io/v1/boards/{company}/jobs"

    response = httpx.get(url, timeout=30)
    response.raise_for_status()   # blow up loudly if the site returned an error

    data = response.json()        # turn the text we got back into Python data
    return data["jobs"]


# --- the actual program starts here ---

jobs = fetch_jobs("figma")

print(f"Figma has {len(jobs)} open jobs. Here are the first 10:\n")

for job in jobs[:10]:
    title = job["title"]
    location = job["location"]["name"]
    print(f"  {title}  --  {location}")
