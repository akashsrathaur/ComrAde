"""Persistent, opt-in local reminders and scheduled assistant tasks."""
from __future__ import annotations
import sqlite3
import time
from datetime import datetime, timedelta
from pathlib import Path
from comrade.core.paths import get_data_dir


class Scheduler:
    def __init__(self, path=None):
        self.path = Path(path or get_data_dir() / "scheduler.db")
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with self.connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS jobs (
              id INTEGER PRIMARY KEY, task TEXT NOT NULL, due REAL NOT NULL,
              repeat_daily INTEGER NOT NULL DEFAULT 0, kind TEXT NOT NULL DEFAULT 'reminder',
              enabled INTEGER NOT NULL DEFAULT 1)""")

            db.execute("""CREATE TABLE IF NOT EXISTS runs (
              job INTEGER NOT NULL, due REAL NOT NULL, state TEXT NOT NULL,
              checkpoint TEXT NOT NULL DEFAULT '', PRIMARY KEY(job,due))""")

    def runs(self):
        with self.connect() as db:
            return db.execute("SELECT job,due,state,checkpoint FROM runs ORDER BY due DESC").fetchall()

    def checkpoint(self, job, due, detail, state="running"):
        if state not in {"running", "completed", "review", "failed"}:
            raise ValueError("Unknown run state")
        with self.connect() as db:
            return db.execute("UPDATE runs SET state=?,checkpoint=? WHERE job=? AND due=? AND state='running'",
                              (state,detail,job,due)).rowcount

    def resolve(self, job, due):
        with self.connect() as db:
            return db.execute("UPDATE runs SET state='reviewed' WHERE job=? AND due=? AND state IN ('running','review','failed')",
                              (job,due)).rowcount

    def connect(self):
        return sqlite3.connect(self.path, timeout=10)

    def add(self, task, when, daily=False, kind="reminder"):
        when = datetime.fromisoformat(when)
        if when.timestamp() <= time.time():
            raise ValueError("Schedule time must be in the future.")
        if kind not in {"reminder", "task"}:
            raise ValueError("Unknown schedule type.")
        with self.connect() as db:
            return db.execute("INSERT INTO jobs(task,due,repeat_daily,kind) VALUES (?,?,?,?)",
                              (task, when.timestamp(), int(daily), kind)).lastrowid

    def list(self):
        with self.connect() as db:
            return db.execute("SELECT id,task,due,repeat_daily,kind FROM jobs WHERE enabled=1 ORDER BY due").fetchall()

    def cancel(self, job_id):
        with self.connect() as db:
            return db.execute("UPDATE jobs SET enabled=0 WHERE id=? AND enabled=1", (job_id,)).rowcount

    def claim_due(self, now=None):
        now = now if now is not None else time.time()
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            due = db.execute("SELECT id,task,due,repeat_daily,kind FROM jobs WHERE enabled=1 AND due<=? AND NOT EXISTS "
                             "(SELECT 1 FROM runs WHERE job=jobs.id AND state IN ('running','review','failed'))", (now,)).fetchall()
            for jid, _, timestamp, repeat, _ in due:
                db.execute("INSERT INTO runs(job,due,state,checkpoint) VALUES(?,?,'running','claimed')",(jid,timestamp))
                if repeat:
                    next_due = datetime.fromtimestamp(timestamp)
                    while next_due.timestamp() <= now:
                        next_due += timedelta(days=1)
                    db.execute("UPDATE jobs SET due=? WHERE id=?", (next_due.timestamp(), jid))
                else:
                    db.execute("UPDATE jobs SET enabled=0 WHERE id=?", (jid,))
            return due
