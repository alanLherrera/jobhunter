"""
Lesson 9 — Open an application, fill it in, and hand it to you to submit.

    ./.venv/bin/python apply.py                 your top-scoring job
    ./.venv/bin/python apply.py --rank 2        the 2nd best
    ./.venv/bin/python apply.py --company gofundme
"""

import sys

from jobhunter import storage
from jobhunter.apply import fill_application
from jobhunter.scoring import load_profile

flags = sys.argv[1:]
connection = storage.connect()
queue = storage.load(connection, status=storage.NEW)

if not queue:
    print("Nothing in the queue. Run search.py first.")
    sys.exit()

# --- pick the job -------------------------------------------------------
if "--company" in flags:
    wanted = flags[flags.index("--company") + 1].lower()
    picked = [r for r in queue if r["company"].lower() == wanted]
    if not picked:
        print(f"No job from '{wanted}' in the queue.")
        sys.exit()
    row = picked[0]
else:
    rank = int(flags[flags.index("--rank") + 1]) if "--rank" in flags else 1
    row = queue[rank - 1]

print(f"\n{row['score']} pts  [{row['company']}] {row['title']}")
print(f"{row['location']}")
print(f"{row['url']}\n")

# --- sanity checks before we open a browser -----------------------------
if "greenhouse.io" not in row["url"]:
    print("!! This form filler only understands Greenhouse forms so far.")
    print("   Open it yourself; we'll add other platforms later.")
    sys.exit()

if not row["letter"]:
    print("!! No cover letter written for this job yet. Run:")
    print("      ./.venv/bin/python draft.py")
    print("   Continuing without one.\n")

profile = load_profile()

notes = fill_application(row["url"], row["letter"], profile)

print("\nWhat it did:")
for note in notes:
    print("  -", note)

print("\nIf you submitted it, mark it so it leaves your queue:")
print(f'  ./.venv/bin/python -c "from jobhunter import storage as s; '
      f"c=s.connect(); s.set_status(c,'{row['source']}','{row['company']}',"
      f"'{row['job_id']}','applied')\"")

connection.close()
