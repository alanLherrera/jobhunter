# jobhunter

Finds jobs I'd actually want, scores them against my resume, writes a tailored
cover letter, and pre-fills the application. I read it and hit submit myself.

## Daily use

```bash
cd "/Users/alanherrera/VscCode folder/jobhunter"
./.venv/bin/python hunt.py
```

That searches ~65 companies, scores everything, drafts letters for the best
matches, then walks me through them one at a time.

Useful flags:

| Command | What it does |
|---|---|
| `hunt.py --min 70` | lower the score threshold (default 85) |
| `hunt.py --draft 5` | write up to 5 cover letters |
| `hunt.py --no-search` | skip the search, work the existing queue |
| `hunt.py --draft-only` | write letters, never open a browser |

## The individual pieces

| Command | What it does |
|---|---|
| `search.py` | find + score jobs, save new ones |
| `review.py --min 60` | flip through the queue, mark applied/skipped |
| `review.py --stats` | what have I applied to? |
| `draft.py --top 3` | write cover letters for the top 3 |
| `draft.py --show` | re-read letters already written |
| `apply.py --rank 2` | fill in the form for the 2nd-best job |

## Files I edit

- **`profile.toml`** — everything about me and what I want. Roles, cities,
  scoring weights, resume, and the answers used to fill in forms.
- **`jobhunter/config.py`** — which companies to search.
- **`jobhunter/letters.py`** — the `SYSTEM` prompt that writes the letters.
- **`.env`** — my Anthropic API key. Never committed.
- **`documents/`** — my resume PDF, uploaded to applications.

## How it's put together

```
hunt.py           one command: search -> draft -> fill
search.py         find and score jobs
review.py         work the queue
draft.py          write cover letters
apply.py          fill one application form
jobhunter/
  config.py       which companies
  job.py          the one shape every job takes (7 fields)
  sources/        one translator per job board
    greenhouse.py   GET, per-job descriptions
    lever.py        GET, descriptions included free
    ashby.py        GET, descriptions included free
    workday.py      POST, paginated, lies about totals
  filters.py      is this job worth showing me?
  scoring.py      how well does it fit? (returns reasons, not just a number)
  letters.py      ask Claude for a cover letter
  apply.py        drive a real browser and fill the form
  storage.py      SQLite: remember jobs, letters, what I applied to
  pipeline.py     the search sequence, shared by search.py and hunt.py
data/jobs.db      the database
```

## Setup on a new machine

```bash
python3.13 -m venv .venv
./.venv/bin/pip install httpx anthropic python-dotenv playwright
./.venv/bin/playwright install chromium
cp .env.example .env      # then paste the real key in
```

## Notes to self

- Descriptions are cached in the database; re-runs only fetch new jobs.
- The form filler only understands Greenhouse forms so far.
- It never clicks Submit. That's on purpose.
- Demographic questions (gender, race, veteran, disability) are never
  auto-answered.
