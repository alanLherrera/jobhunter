"""
Lesson 3 — Search many companies, keep only the jobs that genuinely fit Alan.

Run this with:   ./.venv/bin/python find_jobs.py
"""

import httpx

# ---------------------------------------------------------------------------
# YOUR CONTROL PANEL — edit these lists freely
# ---------------------------------------------------------------------------

COMPANIES = [
    "databricks", "stripe", "anthropic", "datadog", "mongodb", "brex",
    "cloudflare", "verkada", "samsara", "elastic", "scaleai", "affirm",
    "coinbase", "figma", "twilio", "flexport", "asana", "robinhood",
    "intercom", "instacart", "postman", "nuro", "smartsheet", "gusto",
    "vercel", "duolingo", "mixpanel", "chime", "checkr", "cloudbeds",
    "apolloio", "gofundme", "salesloft", "algolia", "amplitude", "webflow",
    "airtable", "calendly", "contentful", "doximity", "lattice", "motive",
]

# A title must contain ONE of these. Note how specific the engineering ones are:
# "software engineer" alone would match every senior role on earth.
ROLE_KEYWORDS = [
    # Sales development
    "sales development", "business development representative",
    "account development", "sdr", "bdr",
    # Support
    "technical support", "support engineer", "customer support",
    "technical account", "solutions engineer",
    # IT
    "help desk", "helpdesk", "it support", "service desk", "it specialist",
    # Explicitly-junior engineering only
    "software engineer i", "software engineer 1", "junior software",
    "associate software", "new grad", "entry level", "early career",
    "apprentice", "graduate engineer",
]

# If the title contains ANY of these, it's above our level.
EXCLUDE_KEYWORDS = [
    "senior", "sr.", "staff", "principal", "lead", "manager", "director",
    "head of", "vp ", "vice president", "architect", "intern",
]

# Standalone "level" markers meaning level 3 or higher.
SENIOR_LEVELS = {"iii", "iv", "v", "l3", "l4", "l5", "l6", "3", "4", "5"}

# Location must contain one of these...
LOCATION_KEYWORDS = ["san diego", "remote", "united states", "usa", "u.s."]

# ...and must NOT contain any of these. THIS is the bug fix: "Remote" alone
# does not mean "remote in the US".
NOT_MY_COUNTRY = [
    "benelux", "dach", "nordics", "emea", "apac", "latam", "anz",
    "mexico", "canada", "ireland", "dublin", "united kingdom", "london",
    "germany", "berlin", "munich", "france", "paris", "italy", "milan",
    "netherlands", "amsterdam", "sweden", "stockholm", "denmark", "spain",
    "madrid", "portugal", "lisbon", "poland", "krakow", "warsaw", "japan",
    "tokyo", "singapore", "australia", "sydney", "melbourne", "india",
    "bengaluru", "bangalore", "brazil", "sao paulo", "israel", "tel aviv",
    "korea", "china", "hong kong", "philippines", "dutch", "german speaking",
    "french speaking", "spanish speaking - spain", "nordic", "belgium",
    "switzerland", "austria", "norway", "finland", "czech", "romania",
]


# ---------------------------------------------------------------------------
# THE LOGIC
# ---------------------------------------------------------------------------

def fetch_jobs(company):
    """Ask Greenhouse for every job at `company`. Returns [] if anything fails."""
    url = f"https://boards-api.greenhouse.io/v1/boards/{company}/jobs"
    try:
        response = httpx.get(url, timeout=30)
        response.raise_for_status()
        return response.json()["jobs"]
    except Exception as error:
        print(f"  !! couldn't reach {company}: {error}")
        return []


def split_into_words(text):
    """Break a title into lowercase words, dropping punctuation."""
    cleaned = text.lower()
    for junk in "(),-–—/":
        cleaned = cleaned.replace(junk, " ")
    return cleaned.split()


def as_padded_words(text):
    """
    ' Software Engineer II, Backend '  ->  ' software engineer ii backend '

    Wrapping in spaces lets us search for ' software engineer i ' and NOT
    match 'software engineer ii'. Substring matching alone can't tell them apart.
    """
    return " " + " ".join(split_into_words(text)) + " "


def title_is_interesting(title):
    """True if the title matches a role we want and isn't too senior."""
    lowered = title.lower()
    padded = as_padded_words(title)

    wanted = any(f" {keyword} " in padded for keyword in ROLE_KEYWORDS)
    too_senior = any(keyword in lowered for keyword in EXCLUDE_KEYWORDS)
    high_level = any(word in SENIOR_LEVELS for word in split_into_words(title))

    return wanted and not too_senior and not high_level


def location_is_good(title, location):
    """True if this job is realistically in San Diego or remote-in-the-US."""
    lowered = location.lower()

    # The country hint often hides in the TITLE, not the location.
    haystack = lowered + " " + title.lower()
    if any(country in haystack for country in NOT_MY_COUNTRY):
        return False

    return any(keyword in lowered for keyword in LOCATION_KEYWORDS)


# ---------------------------------------------------------------------------
# THE PROGRAM
# ---------------------------------------------------------------------------

matches = []
already_seen = set()          # a set remembers things and rejects duplicates

print(f"Searching {len(COMPANIES)} companies...\n")

for company in COMPANIES:
    for job in fetch_jobs(company):
        title = job["title"].strip()
        location = job["location"]["name"].strip()

        if not title_is_interesting(title):
            continue                      # skip to the next job
        if not location_is_good(title, location):
            continue

        fingerprint = (company, title.lower(), location.lower())
        if fingerprint in already_seen:
            continue                      # we've already got this exact job
        already_seen.add(fingerprint)

        matches.append({
            "company": company,
            "title": title,
            "location": location,
            "url": job["absolute_url"],
        })

matches.sort(key=lambda job: (job["company"], job["title"]))

print(f"\nFound {len(matches)} matching jobs:\n")

for match in matches:
    print(f"[{match['company']}] {match['title']}")
    print(f"    {match['location']}")
    print(f"    {match['url']}\n")
