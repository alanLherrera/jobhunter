"""Translator for Greenhouse boards."""

import httpx
from jobhunter.job import Job
from jobhunter.text import to_text

API = "https://boards-api.greenhouse.io/v1/boards/{company}/jobs"
ONE_JOB = "https://boards-api.greenhouse.io/v1/boards/{company}/jobs/{job_id}"


def fetch(company):
    """Return a list of Job objects for this company."""
    response = httpx.get(API.format(company=company), timeout=30)
    response.raise_for_status()

    jobs = []
    for raw in response.json()["jobs"]:
        location = raw["location"]["name"]
        jobs.append(Job(
            source="greenhouse",
            company=company,
            job_id=str(raw["id"]),
            title=raw["title"].strip(),
            location=location.strip(),
            url=raw["absolute_url"],
            remote="remote" in location.lower(),
        ))
    return jobs


def fetch_description(job):
    """One extra request, for ONE job. Only called for jobs that matched."""
    url = ONE_JOB.format(company=job.company, job_id=job.job_id)
    response = httpx.get(url, timeout=30)
    response.raise_for_status()
    return to_text(response.json().get("content", ""))
