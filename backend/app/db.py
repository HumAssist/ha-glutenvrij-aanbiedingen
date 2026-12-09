from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime
from pathlib import Path


class DB:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.con = sqlite3.connect(path, check_same_thread=False)
        self.con.execute(
            """CREATE TABLE IF NOT EXISTS offers(
                key TEXT PRIMARY KEY, store TEXT, data TEXT,
                first_seen TEXT, last_seen TEXT, valid_to TEXT)"""
        )
        self.con.execute("CREATE TABLE IF NOT EXISTS runs(store TEXT PRIMARY KEY, ts TEXT, ok INT, count INT, error TEXT)")
        self.con.commit()

    def upsert(self, offers: list[dict]) -> list[str]:
        """Sla op; geeft keys terug die nieuw zijn."""
        now = datetime.now().isoformat(timespec="seconds")
        new = []
        for o in offers:
            cur = self.con.execute("SELECT 1 FROM offers WHERE key=?", (o["key"],)).fetchone()
            if not cur:
                new.append(o["key"])
                self.con.execute(
                    "INSERT INTO offers VALUES(?,?,?,?,?,?)",
                    (o["key"], o["store"], json.dumps(o), now, now, o.get("valid_to")),
                )
            else:
                self.con.execute(
                    "UPDATE offers SET data=?, last_seen=?, valid_to=? WHERE key=?",
                    (json.dumps(o), now, o.get("valid_to"), o["key"]),
                )
        self.con.commit()
        return new

    def current(self, stale_hours: int = 36) -> list[dict]:
        """Actieve aanbiedingen: nog geldig, of recent nog gezien als geldigheid onbekend."""
        today = date.today().isoformat()
        rows = self.con.execute(
            """SELECT data, first_seen FROM offers
               WHERE (valid_to IS NOT NULL AND valid_to >= ?)
                  OR (valid_to IS NULL AND last_seen >= datetime('now','localtime',?))""",
            (today, f"-{stale_hours} hours"),
        ).fetchall()
        out = []
        for data, first_seen in rows:
            d = json.loads(data)
            d["first_seen"] = first_seen
            out.append(d)
        return out

    def log_run(self, store: str, ok: bool, count: int, error: str | None) -> None:
        self.con.execute(
            "INSERT OR REPLACE INTO runs VALUES(?,?,?,?,?)",
            (store, datetime.now().isoformat(timespec="seconds"), int(ok), count, error),
        )
        self.con.commit()

    def runs(self) -> dict:
        return {
            r[0]: {"last_run": r[1], "ok": bool(r[2]), "count": r[3], "error": r[4]}
            for r in self.con.execute("SELECT * FROM runs")
        }

    def cleanup(self, days: int = 30) -> None:
        self.con.execute("DELETE FROM offers WHERE last_seen < datetime('now','localtime',?)", (f"-{days} days",))
        self.con.commit()
