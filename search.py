"""
Lesson 10 — Search, score, and remember. (Now just a thin wrapper.)

Run with:   ./.venv/bin/python search.py
"""

from jobhunter import storage
from jobhunter.pipeline import run_search

connection = storage.connect()
stats = run_search(connection)

print(f"\n{'=' * 74}")
print(f"{stats['scanned']} scanned -> {stats['matched']} matched "
      f"({stats['reused']} descriptions reused) -> "
      f"{stats['new']} new, {stats['closed']} closed   ({stats['seconds']:.0f}s)")
print(f"{'=' * 74}\n")

print("YOUR TOP 10:\n")
for row in storage.load(connection, status=storage.NEW)[:10]:
    where = "REMOTE" if row["remote"] else row["location"][:28]
    print(f"{row['score']:4}  [{row['company']}] {row['title'][:50]}")
    print(f"      {where}")
    print(f"      {row['reasons']}\n")

connection.close()
