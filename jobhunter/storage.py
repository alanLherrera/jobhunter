"""
Remembering things between runs.

Everything lives in one file: data/jobs.db
"""

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from jobhunter.job import Job

DB_PATH = Path("data/jobs.db")

# A job moves through these states as you work it.
NEW = "new"                # found, not looked at yet
SAVED = "saved"            # interested, intend to apply
APPLIED = "applied"        # submitted
INTERVIEWING = "interviewing"
OFFER = "offer"
REJECTED = "rejected"
SKIPPED = "skipped"        # not interested
CLOSED = "closed"          # posting disappeared from the board

# The order they appear in the pipeline view.
PIPELINE = [NEW, SAVED, APPLIED, INTERVIEWING, OFFER, REJECTED, SKIPPED, CLOSED]

# Statuses that mean "this is live work", for the dashboard counts.
ACTIVE = [SAVED, APPLIED, INTERVIEWING, OFFER]


def now():
    """Current time as text, e.g. '2026-08-18T21:04:11+00:00'."""
    return datetime.now(timezone.utc).isoformat()


def connect():
    """Open the database, creating the file and table if they don't exist."""
    DB_PATH.parent.mkdir(exist_ok=True)
    connection = sqlite3.connect(DB_PATH)

    # Rows come back addressable by column name (row["title"]) instead of
    # by number (row[3]). Much harder to get wrong.
    connection.row_factory = sqlite3.Row

    connection.execute("""
        CREATE TABLE IF NOT EXISTS jobs (
            source      TEXT    NOT NULL,
            company     TEXT    NOT NULL,
            job_id      TEXT    NOT NULL,
            title       TEXT    NOT NULL,
            location    TEXT    NOT NULL,
            url         TEXT    NOT NULL,
            remote      INTEGER NOT NULL,
            first_seen  TEXT    NOT NULL,
            last_seen   TEXT    NOT NULL,
            status      TEXT    NOT NULL DEFAULT 'new',
            note        TEXT    NOT NULL DEFAULT '',

            PRIMARY KEY (source, company, job_id)
        )
    """)
    # --- migration ---------------------------------------------------
    # The table above is what a NEW database gets. But your database already
    # exists, so we add missing columns instead of destroying your data.
    add_column_if_missing(connection, "score",   "INTEGER NOT NULL DEFAULT 0")
    add_column_if_missing(connection, "reasons", "TEXT    NOT NULL DEFAULT ''")
    add_column_if_missing(connection, "description", "TEXT NOT NULL DEFAULT ''")
    add_column_if_missing(connection, "letter", "TEXT NOT NULL DEFAULT ''")
    add_column_if_missing(connection, "applied_at", "TEXT NOT NULL DEFAULT ''")
    add_column_if_missing(connection, "updated_at", "TEXT NOT NULL DEFAULT ''")

    connection.commit()
    return connection


def add_column_if_missing(connection, column, declaration):
    """
    Safe to run every time. PRAGMA table_info lists the columns a table has.

    Note the f-string in the SQL: normally forbidden, but `column` and
    `declaration` are OUR OWN literals, never user input -- and SQLite won't
    accept ? placeholders for column names anyway.
    """
    existing = {row["name"] for row
                in connection.execute("PRAGMA table_info(jobs)")}
    if column not in existing:
        connection.execute(f"ALTER TABLE jobs ADD COLUMN {column} {declaration}")


def known_keys(connection):
    """Every job we've ever recorded, as a set of (source, company, job_id)."""
    rows = connection.execute("SELECT source, company, job_id FROM jobs")
    return {(r["source"], r["company"], r["job_id"]) for r in rows}


def save(connection, jobs, timestamp=None):
    """
    Write these jobs to the database and return only the ones we'd never
    seen before.
    """
    already = known_keys(connection)
    brand_new = [job for job in jobs if job.key() not in already]

    timestamp = timestamp or now()
    for job in jobs:
        connection.execute("""
            INSERT INTO jobs
                (source, company, job_id, title, location, url, remote,
                 first_seen, last_seen, status, score, reasons, description)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

            ON CONFLICT (source, company, job_id) DO UPDATE SET
                title     = excluded.title,
                location  = excluded.location,
                url       = excluded.url,
                remote    = excluded.remote,
                last_seen = excluded.last_seen,
                score     = excluded.score,
                reasons   = excluded.reasons,
                description = excluded.description
        """, (job.source, job.company, job.job_id, job.title, job.location,
              job.url, int(job.remote), timestamp, timestamp, NEW,
              job.score, job.reasons, job.description))

    connection.commit()
    return brand_new


def load(connection, status=None, remote_only=False, since=None,
         min_score=None):
    """Read jobs back out, optionally filtered."""
    sql = "SELECT * FROM jobs WHERE 1 = 1"
    values = []

    if status:
        sql += " AND status = ?"
        values.append(status)
    if remote_only:
        sql += " AND remote = 1"
    if since:
        sql += " AND first_seen >= ?"
        values.append(since)

    if min_score:
        sql += " AND score >= ?"
        values.append(min_score)

    sql += " ORDER BY score DESC, remote DESC, first_seen DESC"
    return connection.execute(sql, values).fetchall()


def set_status(connection, source, company, job_id, status, note=None):
    """Move a job to a new status, recording when it happened."""
    timestamp = now()
    fields = ["status = ?", "updated_at = ?"]
    values = [status, timestamp]

    if note is not None:
        fields.append("note = ?")
        values.append(note)

    # Stamp the application date the first time it's marked applied, and
    # never overwrite it afterwards -- that date is a fact about your search.
    if status == APPLIED:
        fields.append("applied_at = CASE WHEN applied_at = '' THEN ? "
                      "ELSE applied_at END")
        values.append(timestamp)

    values += [source, company, job_id]
    connection.execute(
        f"UPDATE jobs SET {', '.join(fields)} "
        "WHERE source = ? AND company = ? AND job_id = ?", values)
    connection.commit()


def set_status_by_id(connection, rowid, status, note=None):
    """Same, but addressed by the row number the web app uses in URLs."""
    row = get(connection, rowid)
    if row:
        set_status(connection, row["source"], row["company"], row["job_id"],
                   status, note)
    return row


def get(connection, rowid):
    """One job, by its row number."""
    return connection.execute(
        "SELECT rowid, * FROM jobs WHERE rowid = ?", (rowid,)).fetchone()


def set_note(connection, rowid, note):
    connection.execute(
        "UPDATE jobs SET note = ?, updated_at = ? WHERE rowid = ?",
        (note, now(), rowid))
    connection.commit()


def save_letter_by_id(connection, rowid, letter):
    connection.execute(
        "UPDATE jobs SET letter = ?, updated_at = ? WHERE rowid = ?",
        (letter, now(), rowid))
    connection.commit()


def search(connection, statuses=None, min_score=None, remote_only=False,
           text="", order="score", limit=500):
    """
    The flexible query the web app's job list runs.

    Built by appending conditions and collecting values in step, so the
    values still go through ? placeholders and never into the SQL text.
    """
    sql = "SELECT rowid, * FROM jobs WHERE 1 = 1"
    values = []

    if statuses:
        sql += f" AND status IN ({','.join('?' * len(statuses))})"
        values += list(statuses)
    if min_score is not None:
        sql += " AND score >= ?"
        values.append(min_score)
    if remote_only:
        sql += " AND remote = 1"
    if text:
        sql += " AND (LOWER(title) LIKE ? OR LOWER(company) LIKE ?)"
        needle = f"%{text.lower()}%"
        values += [needle, needle]

    orders = {
        "score": "score DESC, first_seen DESC",
        "newest": "first_seen DESC, score DESC",
        "company": "company ASC, score DESC",
        "updated": "updated_at DESC, score DESC",
    }
    sql += f" ORDER BY {orders.get(order, orders['score'])} LIMIT ?"
    values.append(limit)

    return connection.execute(sql, values).fetchall()


def pipeline_counts(connection):
    """How many jobs sit in each status, in pipeline order."""
    rows = connection.execute(
        "SELECT status, COUNT(*) AS n FROM jobs GROUP BY status")
    found = {r["status"]: r["n"] for r in rows}
    return {status: found.get(status, 0) for status in PIPELINE}


def counts(connection):
    """How many jobs in each status."""
    rows = connection.execute(
        "SELECT status, COUNT(*) AS n FROM jobs GROUP BY status")
    return {r["status"]: r["n"] for r in rows}


def close_missing(connection, timestamp):
    """
    Any job we did NOT see in this run has vanished from the board -- it was
    filled or pulled. Mark it closed so it leaves your queue.

    We only touch 'new' jobs. Something you already applied to keeps its
    status forever; that's your history, not the board's.
    """
    cursor = connection.execute("""
        UPDATE jobs SET status = ?
        WHERE last_seen < ? AND status = ?
    """, (CLOSED, timestamp, NEW))
    connection.commit()
    return cursor.rowcount


def save_letter(connection, source, company, job_id, letter):
    """Store a generated cover letter alongside its job."""
    connection.execute("""
        UPDATE jobs SET letter = ?
        WHERE source = ? AND company = ? AND job_id = ?
    """, (letter, source, company, job_id))
    connection.commit()


def known_descriptions(connection):
    """
    Every description we've already downloaded, keyed the same way a Job is.

    Used to skip re-fetching text we already have -- the difference between
    a 40-second run and a 12-second one.
    """
    rows = connection.execute("""
        SELECT source, company, job_id, description
        FROM jobs WHERE description != ''
    """)
    return {(r["source"], r["company"], r["job_id"]): r["description"]
            for r in rows}
