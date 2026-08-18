"""Translator for Lever boards."""

import httpx
from jobhunter.job import Job
from jobhunter.text import to_text

API = "https://api.lever.co/v0/postings/{company}?mode=json"


def fetch(company):
    response = httpx.get(API.format(company=company), timeout=30)
    response.raise_for_status()

    jobs = []
    for raw in response.json():
        categories = raw.get("categories") or {}

        # Lever quirk: the headline location is often vague ("United States"),
        # but allLocations holds the real list. Keep them all.
        every_location = categories.get("allLocations") or []
        if not every_location:
            every_location = [categories.get("location") or "Unknown"]
        location = " | ".join(every_location)

        jobs.append(Job(
            source="lever",
            company=company,
            job_id=raw["id"],
            title=raw["text"].strip(),
            location=location.strip(),
            url=raw["hostedUrl"],
            # Lever quirk #2: it tells us outright.
            remote=raw.get("workplaceType") == "remote" or "remote" in location.lower(),
            # Lever hands us the description for free -- no extra request.
            description=to_text(raw.get("descriptionPlain")
                                or raw.get("description", "")),
        ))
    return jobs
