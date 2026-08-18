"""
Lesson 8 — Draft a tailored cover letter for your best-matching jobs.

    ./.venv/bin/python draft.py            the single top-scoring new job
    ./.venv/bin/python draft.py --top 3    the top 3
    ./.venv/bin/python draft.py --show     re-read letters already written
"""

import sys

from jobhunter import storage
from jobhunter.letters import write_letter
from jobhunter.scoring import load_profile

flags = sys.argv[1:]
connection = storage.connect()

# --- just show me what I've already got ---------------------------------
if "--show" in flags:
    for row in storage.load(connection):
        if row["letter"]:
            print(f"\n{'=' * 72}")
            print(f"{row['score']} pts  [{row['company']}] {row['title']}")
            print(f"{row['url']}")
            print(f"{'=' * 72}\n{row['letter']}\n")
    sys.exit()

how_many = 1
if "--top" in flags:
    how_many = int(flags[flags.index("--top") + 1])

profile = load_profile()
queue = storage.load(connection, status=storage.NEW)[:how_many]

if not queue:
    print("No jobs in the queue. Run search.py first.")
    sys.exit()

for row in queue:
    print(f"\n{'=' * 72}")
    print(f"{row['score']} pts  [{row['company']}] {row['title']}")
    print(f"{row['location']}")
    print(f"{row['url']}")
    print(f"{'=' * 72}")

    if not row["description"]:
        print("  (no description saved for this job - skipping)")
        continue

    print("  writing...", flush=True)

    try:
        letter = write_letter(row, profile)
    except Exception as error:
        print(f"  !! {error}")
        break                                  # same error will hit every job

    storage.save_letter(connection, row["source"], row["company"],
                        row["job_id"], letter)
    print(f"\n{letter}\n")

connection.close()
