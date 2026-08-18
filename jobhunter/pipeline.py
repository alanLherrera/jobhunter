"""
The search pipeline, in one place.

search.py and hunt.py both need this exact sequence, so it lives here rather
than being copy-pasted into two files that slowly drift apart.
"""

import time

from jobhunter import storage
from jobhunter.config import COMPANIES
from jobhunter.filters import keep
from jobhunter.scoring import full_score, load_profile
from jobhunter.sources import enrich, fetch_all


def run_search(connection, quiet=False):
    """
    Fetch -> filter -> fill in descriptions -> score -> save.

    Returns a dict of counts so the caller can report however it likes.
    """
    started = time.time()
    profile = load_profile()

    if not quiet:
        total = sum(len(names) for names in COMPANIES.values())
        print(f"Searching {total} companies across {len(COMPANIES)} platforms...\n")

    all_jobs = fetch_all(COMPANIES, quiet=quiet)
    matches = [job for job in all_jobs if keep(job)]

    # Drop duplicates inside this run.
    seen = set()
    unique = []
    for job in matches:
        fingerprint = (job.company, job.title.lower(), job.location.lower())
        if fingerprint not in seen:
            seen.add(fingerprint)
            unique.append(job)

    # --- reuse descriptions we already downloaded on a previous run ------
    cached = storage.known_descriptions(connection)
    reused = 0
    for job in unique:
        if job.key() in cached:
            job.description = cached[job.key()]
            reused += 1

    enrich(unique, quiet=quiet)          # only fetches what's still missing

    for job in unique:
        points, reasons = full_score(job, profile)
        job.score = points
        job.reasons = "  ".join(reasons)

    stamp = storage.now()
    brand_new = storage.save(connection, unique, stamp)
    closed = storage.close_missing(connection, stamp)

    return {
        "scanned": len(all_jobs),
        "matched": len(unique),
        "reused": reused,
        "new": len(brand_new),
        "closed": closed,
        "seconds": time.time() - started,
    }
