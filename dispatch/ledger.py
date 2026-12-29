"""One local simulation per run. The transaction below is the only write boundary."""

import sqlite3
from contextlib import closing

from .market import VISITS, offers
from .optimizer import validate


class Conflict(Exception):
    pass


class Ledger:
    def __init__(self, path):
        self.path = path
        with closing(sqlite3.connect(path)) as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS runs(
                id TEXT PRIMARY KEY, cap INTEGER NOT NULL,
                revision INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'open', decision_rev INTEGER);
            CREATE TABLE IF NOT EXISTS visits(
                run TEXT NOT NULL, job TEXT NOT NULL, tech TEXT NOT NULL, minutes INTEGER NOT NULL,
                PRIMARY KEY(run, job), UNIQUE(run, tech));
            """)

    def start(self, run, cap):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT INTO runs(id,cap) VALUES(?,?)", (run, cap))

    def read(self, run):
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            row = db.execute("SELECT * FROM runs WHERE id=?", (run,)).fetchone()
            if not row:
                raise KeyError(run)
            bookings = db.execute(
                "SELECT job,tech,minutes FROM visits WHERE run=? ORDER BY job", (run,)
            )
            return {**dict(row), "bookings": [dict(r) for r in bookings]}

    def absence(self, run):
        with closing(sqlite3.connect(self.path)) as db, db:
            updated = db.execute("UPDATE runs SET revision=1 WHERE id=? AND status='open'", (run,))
            if not updated.rowcount:
                raise Conflict("The run has already ended")

    def decide(self, run, revision, action, picks):
        if action not in ("approve", "reject"):
            raise ValueError("Unknown decision")
        target = "approved" if action == "approve" else "rejected"
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            current, status, cap, decided = db.execute(
                "SELECT revision,status,cap,decision_rev FROM runs WHERE id=?", (run,)
            ).fetchone()
            if status != "open":
                if target == status and revision == decided:
                    return status  # replay after a lost response or checkpoint failure
                raise Conflict("Different decision already recorded")
            if action == "approve":
                if current != revision:
                    return "stale"
                allowed = [
                    q for q in offers() + offers(reserve=True) if not current or q["tech"] != "Maya"
                ]
                validate(picks, VISITS, allowed, cap)
                db.executemany(
                    "INSERT INTO visits VALUES(?,?,?,?)",
                    [(run, p["job"], p["tech"], p["minutes"]) for p in picks],
                )
            db.execute(
                "UPDATE runs SET status=?,decision_rev=? WHERE id=?", (target, revision, run)
            )
            return target
