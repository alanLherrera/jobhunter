"""
Lesson 10 — The whole thing, one command.

    ./.venv/bin/python hunt.py                search, draft, then apply one by one
    ./.venv/bin/python hunt.py --min 90       only jobs scoring 90 or better
    ./.venv/bin/python hunt.py --draft 5      write up to 5 cover letters
    ./.venv/bin/python hunt.py --no-search    skip the search, work the existing queue
    ./.venv/bin/python hunt.py --draft-only   write letters, don't open any browser
"""

import sys
import webbrowser

from jobhunter import storage
from jobhunter.apply import fill_application
from jobhunter.letters import write_letter
from jobhunter.pipeline import run_search
from jobhunter.scoring import load_profile

flags = sys.argv[1:]


def flag_value(name, default):
    return int(flags[flags.index(name) + 1]) if name in flags else default


MIN_SCORE = flag_value("--min", 85)
DRAFT_LIMIT = flag_value("--draft", 3)

profile = load_profile()
connection = storage.connect()

# ---------------------------------------------------------------- 1. search
if "--no-search" not in flags:
    stats = run_search(connection, quiet=True)
    print(f"{stats['scanned']} jobs scanned -> {stats['matched']} match -> "
          f"{stats['new']} new, {stats['closed']} closed  "
          f"({stats['seconds']:.0f}s)\n")

shortlist = storage.load(connection, status=storage.NEW, min_score=MIN_SCORE)

if not shortlist:
    print(f"Nothing scoring {MIN_SCORE}+ right now. Try --min 70.")
    sys.exit()

print(f"{len(shortlist)} jobs scoring {MIN_SCORE}+:\n")
for index, row in enumerate(shortlist, 1):
    where = "REMOTE" if row["remote"] else row["location"][:26]
    mark = "*" if row["letter"] else " "
    print(f" {mark}{index:3}. {row['score']:4}  [{row['company']}] "
          f"{row['title'][:44]:46} {where}")
print("\n  * = cover letter already written\n")

# ---------------------------------------------------------------- 2. draft
needs_letter = [r for r in shortlist if not r["letter"] and r["description"]]

if needs_letter:
    print(f"Writing {min(len(needs_letter), DRAFT_LIMIT)} cover letters...\n")

for row in needs_letter[:DRAFT_LIMIT]:
    print(f"  [{row['company']}] {row['title'][:48]}... ", end="", flush=True)
    try:
        letter = write_letter(row, profile)
    except Exception as error:
        print("failed")
        print(f"\n  !! {error}\n")
        break                              # same problem will hit every job
    storage.save_letter(connection, row["source"], row["company"],
                        row["job_id"], letter)
    print(f"done ({len(letter.split())} words)")

if "--draft-only" in flags:
    print("\nLetters saved. Read them with:  ./.venv/bin/python draft.py --show")
    sys.exit()

# ---------------------------------------------------------------- 3. apply
shortlist = storage.load(connection, status=storage.NEW, min_score=MIN_SCORE)

print(f"\n{'=' * 74}")
print("  Going through them one at a time.")
print("  f = fill the form in a browser   o = just open it   s = skip   q = quit")
print(f"{'=' * 74}")

for row in shortlist:
    where = "REMOTE" if row["remote"] else row["location"]
    print(f"\n{row['score']} pts  [{row['company']}] {row['title']}")
    print(f"   {where}")
    print(f"   {row['reasons'][:100]}")
    print(f"   {row['url']}")
    print(f"   cover letter: {'yes' if row['letter'] else 'NO'}")

    while True:
        choice = input("   > ").strip().lower()
        if choice in ("f", "o", "s", "q"):
            break
        print("   f, o, s, or q")

    if choice == "q":
        print("\nStopping. Everything is saved.")
        break

    if choice == "s":
        storage.set_status(connection, row["source"], row["company"],
                           row["job_id"], storage.SKIPPED)
        print("   skipped")
        continue

    if choice == "o":
        webbrowser.open(row["url"])
    else:
        if "greenhouse.io" not in row["url"]:
            print("   (not a Greenhouse form - opening it for you instead)")
            webbrowser.open(row["url"])
        else:
            for note in fill_application(row["url"], row["letter"], profile):
                print("     -", note)

    # The step that used to be an ugly one-liner you had to paste.
    answer = input("   Did you submit it? (y/n) ").strip().lower()
    if answer == "y":
        storage.set_status(connection, row["source"], row["company"],
                           row["job_id"], storage.APPLIED)
        print("   marked as applied")

print("\n" + "-" * 40)
for status, count in sorted(storage.counts(connection).items()):
    print(f"  {count:4}  {status}")

connection.close()
