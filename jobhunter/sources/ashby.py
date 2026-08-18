"""Translator for Ashby boards."""

import httpx
from jobhunter.job import Job
from jobhunter.text import to_text

API = "https://api.ashbyhq.com/posting-api/job-board/{company}"


def fetch(company):
    response = httpx.get(API.format(company=company), timeout=30)
    response.raise_for_status()

    jobs = []
    for raw in response.json().get("jobs", []):
        location = raw.get("location") or "Unknown"
        jobs.append(Job(
            source="ashby",
            company=company,
            job_id=raw["id"],
            title=raw["title"].strip(),
            location=location.strip(),
            # Ashby quirk: applyUrl goes straight to the form. Prefer it.
            url=raw.get("applyUrl") or raw["jobUrl"],
            # Ashby quirk #2: a real boolean, no guessing.
            remote=bool(raw.get("isRemote")),
            # Free here too.
            description=to_text(raw.get("descriptionPlain")
                                or raw.get("descriptionHtml", "")),
        ))
    return jobs
