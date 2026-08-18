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
NEW = "new"
CLOSED = "closed"
APPLIED = "applied"
SKIPPED = "skipped"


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


def set_status(connection, source, company, job_id, status, note=""):
    """Mark a job as applied / skipped."""
    connection.execute("""
        UPDATE jobs SET status = ?, note = ?
        WHERE source = ? AND company = ? AND job_id = ?
    """, (status, note, source, company, job_id))
    connection.commit()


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
