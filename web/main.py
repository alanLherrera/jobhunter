"""
The web interface. Run it with:   ./.venv/bin/python serve.py

Everything here is a thin layer over code we already wrote. The routes read
and write the same SQLite database the CLI uses, so you can use both.
"""

import threading
from datetime import datetime, timezone

from fastapi import FastAPI, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from jobhunter import storage
from jobhunter.apply import fill_application
from jobhunter.letters import write_letter
from jobhunter.pipeline import run_search
from jobhunter.scoring import load_profile

app = FastAPI(title="jobhunter")
app.mount("/static", StaticFiles(directory="web/static"), name="static")
templates = Jinja2Templates(directory="web/templates")


# ---------------------------------------------------------------------------
# Long jobs (search, writing a letter, driving a browser) take 15-40 seconds.
# We run them on a background thread and let the page poll for the result,
# instead of leaving the browser hanging on a request.
# ---------------------------------------------------------------------------

TASKS = {}


def start_task(name, work):
    """Run `work()` on a thread; remember its state under `name`."""
    if TASKS.get(name, {}).get("running"):
        return False                       # already going, don't start twice

    def runner():
        TASKS[name] = {"running": True, "message": "Working..."}
        try:
            TASKS[name] = {"running": False, "message": work() or "Done."}
        except Exception as error:
            TASKS[name] = {"running": False,
                           "message": f"Failed: {error}"[:300]}

    TASKS[name] = {"running": True, "message": "Starting..."}
    threading.Thread(target=runner, daemon=True).start()
    return True


def db():
    """A fresh connection per request. SQLite objects aren't thread-safe."""
    return storage.connect()


# ---------------------------------------------------------------------------
# Template helpers
# ---------------------------------------------------------------------------

def ago(value):
    """'2026-08-18T12:04:11+00:00' -> '3 hours ago'"""
    if not value:
        return ""
    try:
        then = datetime.fromisoformat(value)
    except ValueError:
        return value
    if then.tzinfo is None:
        then = then.replace(tzinfo=timezone.utc)
    seconds = (datetime.now(timezone.utc) - then).total_seconds()
    for limit, size, name in ((60, 1, "second"), (3600, 60, "minute"),
                              (86400, 3600, "hour"), (604800, 86400, "day")):
        if seconds < limit:
            count = int(seconds // size)
            return f"{count} {name}{'s' if count != 1 else ''} ago"
    return then.strftime("%b %-d")


templates.env.filters["ago"] = ago
templates.env.globals["PIPELINE"] = storage.PIPELINE
templates.env.globals["ACTIVE"] = storage.ACTIVE


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------

def applied_today(connection):
    """How many jobs got their applied_at stamp today, in LOCAL time.
    Timestamps are stored UTC; 'today' to Alan means the San Diego day."""
    today = datetime.now().astimezone().date()
    n = 0
    for row in connection.execute(
            "SELECT applied_at FROM jobs WHERE applied_at != ''"):
        try:
            when = datetime.fromisoformat(row["applied_at"])
        except ValueError:
            continue
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        if when.astimezone().date() == today:
            n += 1
    return n


@app.get("/")
def dashboard(request: Request):
    connection = db()
    counts = storage.pipeline_counts(connection)
    top = storage.search(connection, statuses=[storage.NEW], min_score=85,
                         order="score", limit=8)
    recent = storage.search(connection, statuses=storage.ACTIVE,
                            order="updated", limit=8)
    total = connection.execute("SELECT COUNT(*) AS n FROM jobs").fetchone()["n"]
    done_today = applied_today(connection)
    connection.close()

    goal = load_profile().get("goals", {}).get("daily_applications", 30)
    return templates.TemplateResponse(request, "dashboard.html", {
        "counts": counts, "top": top,
        "recent": recent, "total": total, "page": "dashboard",
        "done_today": done_today, "goal": goal,
    })


@app.get("/jobs")
def jobs(request: Request, status: str = "new", min_score: int = 0,
         remote: int = 0, q: str = "", order: str = "score"):
    connection = db()
    statuses = None if status == "all" else [status]
    rows = storage.search(connection, statuses=statuses, min_score=min_score,
                          remote_only=bool(remote), text=q, order=order)
    counts = storage.pipeline_counts(connection)
    connection.close()

    return templates.TemplateResponse(request, "jobs.html", {
        "rows": rows, "counts": counts, "page": "jobs",
        "status": status, "min_score": min_score, "remote": remote,
        "q": q, "order": order,
    })


@app.get("/job/{rowid}")
def job_detail(request: Request, rowid: int):
    connection = db()
    row = storage.get(connection, rowid)
    connection.close()
    if not row:
        return RedirectResponse("/jobs", status_code=303)

    return templates.TemplateResponse(request, "job.html", {
        "job": row, "page": "jobs",
        "letter_task": TASKS.get(f"letter:{rowid}"),
        "fill_task": TASKS.get(f"fill:{rowid}"),
    })


@app.get("/pipeline")
def pipeline(request: Request):
    connection = db()
    columns = {}
    for status in storage.PIPELINE:
        if status in (storage.NEW, storage.CLOSED):
            continue
        columns[status] = storage.search(connection, statuses=[status],
                                         order="updated", limit=60)
    connection.close()
    return templates.TemplateResponse(request, "pipeline.html", {
        "columns": columns, "page": "pipeline",
    })


# ---------------------------------------------------------------------------
# Actions
# ---------------------------------------------------------------------------

@app.post("/job/{rowid}/status")
def change_status(rowid: int, status: str = Form(...), back: str = Form("/")):
    connection = db()
    storage.set_status_by_id(connection, rowid, status)
    connection.close()
    return RedirectResponse(back, status_code=303)


@app.post("/job/{rowid}/note")
def change_note(rowid: int, note: str = Form("")):
    connection = db()
    storage.set_note(connection, rowid, note)
    connection.close()
    return RedirectResponse(f"/job/{rowid}", status_code=303)


@app.post("/job/{rowid}/letter")
def make_letter(rowid: int):
    def work():
        connection = db()
        row = storage.get(connection, rowid)
        if not row["description"]:
            connection.close()
            return "No job description saved, so there's nothing to write from."
        letter = write_letter(row, load_profile())
        storage.save_letter_by_id(connection, rowid, letter)
        connection.close()
        return f"Wrote {len(letter.split())} words."

    start_task(f"letter:{rowid}", work)
    return RedirectResponse(f"/job/{rowid}", status_code=303)


@app.post("/job/{rowid}/fill")
def fill_form(rowid: int):
    def work():
        connection = db()
        row = storage.get(connection, rowid)
        connection.close()
        if "greenhouse.io" not in row["url"]:
            return "Only Greenhouse forms are supported so far."
        notes = fill_application(row["url"], row["letter"], load_profile(),
                                 keep_open=False)
        return " | ".join(notes)

    start_task(f"fill:{rowid}", work)
    return RedirectResponse(f"/job/{rowid}", status_code=303)


@app.post("/search")
def do_search(back: str = Form("/")):
    def work():
        connection = db()
        stats = run_search(connection, quiet=True)
        connection.close()
        return (f"Scanned {stats['scanned']:,} postings. "
                f"{stats['new']} new, {stats['closed']} closed. "
                f"({stats['seconds']:.0f}s)")

    start_task("search", work)
    return RedirectResponse(back, status_code=303)


@app.get("/api/tasks")
def task_status():
    """The page polls this to know when a background job has finished."""
    return TASKS
