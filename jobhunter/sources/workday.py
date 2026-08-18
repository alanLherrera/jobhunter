"""
Translator for Workday boards — where most big, non-tech employers live.

Workday is the awkward one:
  * you POST instead of GET
  * it hands back 20 jobs at a time, so we have to page through
  * every company has its own subdomain, so we identify one as
    "tenant/wd-number/site", e.g. "sharp/wd1/External"
"""

import httpx
from jobhunter.job import Job
from jobhunter.text import to_text

HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json",
    "User-Agent": "Mozilla/5.0",
}
PAGE_SIZE = 20
MAX_JOBS = 400          # be polite; don't hammer anyone's server


def fetch(company):
    tenant, wd, site = company.split("/")
    api = f"https://{tenant}.{wd}.myworkdayjobs.com/wday/cxs/{tenant}/{site}/jobs"

    jobs = []
    offset = 0
    total = None          # Workday only tells the truth about this ONCE

    while offset < MAX_JOBS:
        response = httpx.post(
            api,
            json={"appliedFacets": {}, "limit": PAGE_SIZE,
                  "offset": offset, "searchText": ""},
            headers=HEADERS,
            timeout=30,
        )
        response.raise_for_status()
        payload = response.json()

        # Workday reports the real total on page 1, then reports 0 forever
        # after. Believing it on page 2 ends the loop early. Trust page 1.
        if total is None:
            total = payload.get("total", 0)

        postings = payload.get("jobPostings", [])
        if not postings:
            break                                # ran out of jobs

        for raw in postings:
            # Workday occasionally returns a stub with no title or path.
            # One malformed record must not cost us the whole employer.
            title = (raw.get("title") or "").strip()
            path = raw.get("externalPath") or ""
            if not title or not path:
                continue

            location = raw.get("locationsText") or "Unknown"
            detail_url = (f"https://{tenant}.{wd}.myworkdayjobs.com"
                          f"/wday/cxs/{tenant}/{site}{path}")
            jobs.append(Job(
                source="workday",
                company=tenant,
                job_id=detail_url,     # the detail URL doubles as the id
                title=title,
                location=location.strip(),
                url=f"https://{tenant}.{wd}.myworkdayjobs.com/{site}{path}",
                # stash what fetch_description() will need later
                description="",
                remote="remote" in location.lower(),
            ))

        offset += PAGE_SIZE
        if offset >= total:
            break                                # that was the last page

    return jobs


def fetch_description(job):
    """Workday keeps descriptions on a separate page. job_id IS that URL."""
    response = httpx.get(job.job_id, headers=HEADERS, timeout=30)
    response.raise_for_status()
    info = response.json().get("jobPostingInfo", {})
    return to_text(info.get("jobDescription", ""))
