"""
The registry, plus the two things we do with it: fetch listings, and fill in
descriptions.

Both are done CONCURRENTLY. Fetching a web page is almost entirely waiting --
your computer sends a request and then sits idle for a few hundred
milliseconds. Doing 60 of those one after another means 60 waits in a row.
Threads let us wait on all of them at the same time.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed

from jobhunter.sources import greenhouse, lever, ashby, workday, simplify

SOURCES = {
    "greenhouse": greenhouse.fetch,
    "lever": lever.fetch,
    "ashby": ashby.fetch,
    "workday": workday.fetch,
    "simplify": simplify.fetch,
}

# Only these two need an extra request per job. Lever and Ashby give us
# the description for free in the listing.
DESCRIPTION_FETCHERS = {
    "greenhouse": greenhouse.fetch_description,
    "workday": workday.fetch_description,
}

WORKERS = 12          # how many requests may be in flight at once


def fetch_all(companies_by_source, quiet=False):
    """Fetch every company's listing, all at once. Returns one flat list."""
    tasks = [(source, company)
             for source, companies in companies_by_source.items()
             for company in companies]

    all_jobs = []

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        # submit() starts a job and hands back a "future" -- a receipt you
        # redeem later for the result. We keep a dict of receipt -> what it was for.
        pending = {pool.submit(SOURCES[source], company): (source, company)
                   for source, company in tasks}

        # as_completed() yields each receipt the moment ITS work finishes,
        # in whatever order they finish -- not the order we submitted them.
        for future in as_completed(pending):
            source, company = pending[future]
            try:
                found = future.result()      # raises here if that task failed
                all_jobs.extend(found)
                if not quiet:
                    print(f"  {source:11} {company.split('/')[0]:20} "
                          f"{len(found):4} jobs")
            except Exception as error:
                print(f"  {source:11} {company.split('/')[0]:20}  !! {error}")

    return all_jobs


def enrich(jobs, quiet=False):
    """
    Fill in the description for any job still missing one.

    This is the payoff of filtering first: we do this for ~80 jobs,
    not ~9,000.
    """
    todo = [job for job in jobs
            if not job.description and job.source in DESCRIPTION_FETCHERS]

    if not todo:
        return jobs

    if not quiet:
        print(f"\nFetching {len(todo)} full descriptions...")

    failed = 0
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        pending = {pool.submit(DESCRIPTION_FETCHERS[job.source], job): job
                   for job in todo}

        for future in as_completed(pending):
            job = pending[future]
            try:
                job.description = future.result()
            except Exception:
                failed += 1                  # a missing description isn't fatal

    if not quiet and failed:
        print(f"  ({failed} descriptions unavailable)")

    return jobs
