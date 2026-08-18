"""
Lesson 5 — Work through your new jobs one at a time.

    ./.venv/bin/python review.py             every new job, best first
    ./.venv/bin/python review.py --remote    remote ones only
    ./.venv/bin/python review.py --min 60    only jobs scoring 60+
    ./.venv/bin/python review.py --stats     what have I done so far?
"""

import sys
import webbrowser

from jobhunter import storage

flags = sys.argv[1:]          # everything typed after the filename
connection = storage.connect()

# --- just show me the numbers -------------------------------------------
if "--stats" in flags:
    for status, n in sorted(storage.counts(connection).items()):
        print(f"  {n:4}  {status}")

    print("\nApplied to:")
    for row in storage.load(connection, status=storage.APPLIED):
        print(f"  [{row['company']}] {row['title']}")
    sys.exit()

# --- otherwise, walk the queue ------------------------------------------
# --min 60  ->  read the number that follows the flag
minimum = None
if "--min" in flags:
    minimum = int(flags[flags.index("--min") + 1])

queue = storage.load(connection,
                     status=storage.NEW,
                     remote_only="--remote" in flags,
                     min_score=minimum)

if not queue:
    print("Queue is empty. Run search.py first.")
    sys.exit()

print(f"{len(queue)} jobs to review. "
      f"a = applied, s = skip, o = open in browser, q = quit\n")

for index, row in enumerate(queue, start=1):
    where = "REMOTE" if row["remote"] else row["location"]
    print(f"[{index}/{len(queue)}] {row['score']} pts  "
          f"[{row['company']}] {row['title']}")
    print(f"          {where}")
    print(f"          {row['reasons']}")
    print(f"          {row['url']}")

    while True:                       # keep asking until a real answer
        choice = input("  > ").strip().lower()

        if choice == "o":
            webbrowser.open(row["url"])
            continue                  # re-ask; opening isn't a decision

        if choice in ("a", "s", "q"):
            break
        print("  a, s, o, or q")

    if choice == "q":
        print("\nStopping. Your progress is saved.")
        break

    new_status = storage.APPLIED if choice == "a" else storage.SKIPPED
    storage.set_status(connection, row["source"], row["company"],
                       row["job_id"], new_status)
    print(f"  -> {new_status}\n")

connection.close()
