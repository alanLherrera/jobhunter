"""
Your control panel. Everything you'd want to tweak lives here and nowhere else.
"""

# Which companies to search, grouped by which platform they use.
COMPANIES = {
    "greenhouse": [
        "databricks", "stripe", "anthropic", "datadog", "mongodb", "brex",
        "cloudflare", "verkada", "samsara", "elastic", "scaleai", "affirm",
        "coinbase", "figma", "twilio", "flexport", "asana", "robinhood",
        "intercom", "instacart", "postman", "nuro", "smartsheet", "gusto",
        "vercel", "duolingo", "mixpanel", "chime", "checkr", "cloudbeds",
        "apolloio", "gofundme", "salesloft", "algolia", "amplitude",
        "webflow", "airtable", "calendly", "contentful", "doximity",
        "lattice", "motive",
        "soci", "airspace", "lpl", "elementbiosciences",   # San Diego
    ],
    "lever": [
        "shieldai",      # San Diego, 400+ jobs
        "gohighlevel",
        "outreach",
        "zeta",
    ],
    "ashby": [
        "drata",         # San Diego
        "tekion", "notion", "ramp", "vanta", "cohere", "supabase",
        "linear", "render", "modal", "weave", "oyster", "zapier",
        "anyscale", "chilipiper", "hightouch",
        "clickup",       # San Diego
    ],
    # One entry, one feed: the SimplifyJobs internship index covers
    # every company at once.
    "simplify": ["internships"],
    "workday": [
        # "tenant/wd-number/site"
        "sharp/wd1/External",              # Sharp HealthCare, San Diego
        "dexcom/wd1/Dexcom",               # San Diego
        "illumina/wd1/illumina-careers",   # San Diego
    ],
}

ROLE_KEYWORDS = [
    "sales development", "business development representative",
    "account development", "sdr", "bdr",
    "technical support", "support engineer", "customer support",
    "technical account", "solutions engineer", "support specialist",
    "help desk", "helpdesk", "it support", "service desk", "it specialist",
    "software engineer i", "software engineer 1", "junior software",
    "associate software", "new grad", "entry level", "early career",
    "apprentice", "graduate engineer",
]

EXCLUDE_KEYWORDS = [
    "senior", "sr.", "staff", "principal", "lead", "manager", "director",
    "head of", "vp ", "vice president", "architect", "intern",
]

SENIOR_LEVELS = {"iii", "iv", "v", "l3", "l4", "l5", "l6", "3", "4", "5"}

LOCATION_KEYWORDS = [
    "san diego", "remote", "united states", "usa", "u.s.", "california",
]

NOT_MY_COUNTRY = [
    "benelux", "dach", "nordics", "emea", "apac", "latam", "anz",
    "mexico", "canada", "toronto", "ireland", "dublin", "united kingdom",
    "london", "germany", "berlin", "munich", "france", "paris", "italy",
    "milan", "netherlands", "amsterdam", "sweden", "stockholm", "denmark",
    "spain", "madrid", "portugal", "lisbon", "poland", "krakow", "warsaw",
    "japan", "tokyo", "singapore", "australia", "sydney", "melbourne",
    "india", "bengaluru", "bangalore", "brazil", "sao paulo", "israel",
    "tel aviv", "korea", "china", "hong kong", "philippines", "dutch",
    "german speaking", "french speaking", "nordic", "belgium",
    "switzerland", "austria", "norway", "finland", "czech", "romania",
]


# ---------------------------------------------------------------------------
# Internships (the SimplifyJobs feed)
# ---------------------------------------------------------------------------

# Which seasons make sense for Alan (graduates Jun 2027). Edit as terms pass.
INTERNSHIP_TERMS = ["Summer 2027", "Spring 2027", "Fall 2026"]

# Which of the feed's categories to keep.
INTERNSHIP_CATEGORIES = [
    "Software", "Software Engineering",
    "AI/ML/Data", "Data Science, AI & Machine Learning",
    "Product", "Product Management",
]
