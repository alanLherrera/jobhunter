"""
Lesson 11 — The unattended morning run.

Searches, drafts cover letters for strong new matches, and writes a digest
I can read over coffee. Designed to run on a timer with nobody watching,
so it never asks a question and never opens a browser.

    ./.venv/bin/python digest.py
    ./.venv/bin/python digest.py --min 90
"""

import subprocess
import sys
from datetime import datetime
from pathlib import Path

from jobhunter import storage
from jobhunter.letters import write_letter
from jobhunter.pipeline import run_search
from jobhunter.scoring import load_profile

MIN_SCORE = int(sys.argv[sys.argv.index("--min") + 1]) if "--min" in sys.argv else 85
MAX_LETTERS = 5
DIGEST_PATH = Path("data/digest.md")

profile = load_profile()
connection = storage.connect()

stamp = storage.now()
stats = run_search(connection, quiet=True)

# Anything new since this run started, that clears the bar.
fresh = [row for row in storage.load(connection, status=storage.NEW,
                                     min_score=MIN_SCORE, since=stamp)]

# --- draft letters for the new ones, quietly ----------------------------
drafted = 0
letter_error = ""
for row in fresh[:MAX_LETTERS]:
    if row["letter"] or not row["description"]:
        continue
    try:
        letter = write_letter(row, profile)
    except Exception as error:
        letter_error = str(error).split("\n")[0]
        break
    storage.save_letter(connection, row["source"], row["company"],
                        row["job_id"], letter)
    drafted += 1

# --- write the digest ---------------------------------------------------
today = datetime.now().strftime("%A %B %-d, %Y at %-I:%M %p")
lines = [f"# Job digest — {today}", ""]
lines.append(f"Scanned {stats['scanned']:,} postings across "
             f"{stats['matched']} matches. "
             f"**{len(fresh)} new** scoring {MIN_SCORE}+. "
             f"{stats['closed']} closed since last run.")
lines.append("")

if letter_error:
    lines += [f"> Cover letters not written: {letter_error}", ""]
elif drafted:
    lines += [f"Drafted {drafted} cover letter(s). "
              f"Read them with `./.venv/bin/python draft.py --show`.", ""]

if fresh:
    lines.append("## New today")
    lines.append("")
    for row in fresh:
        where = "Remote" if row["remote"] else row["location"]
        lines.append(f"### {row['score']} — {row['company']}: {row['title']}")
        lines.append(f"*{where}*")
        lines.append("")
        lines.append(f"{row['reasons']}")
        lines.append("")
        lines.append(f"[Apply]({row['url']})")
        lines.append("")
else:
    lines += ["Nothing new above the bar today.", ""]

# Always show the standing shortlist, so the digest is useful either way.
standing = storage.load(connection, status=storage.NEW, min_score=MIN_SCORE)
lines.append(f"## Still open ({len(standing)} scoring {MIN_SCORE}+)")
lines.append("")
for row in standing[:15]:
    mark = "letter ready" if row["letter"] else "no letter"
    where = "Remote" if row["remote"] else row["location"][:24]
    lines.append(f"- **{row['score']}** [{row['company']}] {row['title']} "
                 f"— {where} — _{mark}_")

lines += ["", "---", "",
          "Work through them:  `./.venv/bin/python hunt.py --no-search`"]

DIGEST_PATH.write_text("\n".join(lines))

summary = (f"{len(fresh)} new job(s) scoring {MIN_SCORE}+, "
           f"{drafted} letter(s) drafted")
print(f"[{datetime.now():%Y-%m-%d %H:%M}] {summary} -> {DIGEST_PATH}")

# A quiet macOS notification so the run is visible without opening anything.
try:
    subprocess.run(["osascript", "-e",
                    f'display notification "{summary}" with title "jobhunter"'],
                   check=False, capture_output=True, timeout=10)
except Exception:
    pass

connection.close()
