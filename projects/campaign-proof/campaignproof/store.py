"""All saved data. One SQLite file, no server."""

import secrets
import sqlite3
from collections import defaultdict
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS clients (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, prepared_by TEXT NOT NULL DEFAULT '',
    margin REAL NOT NULL, is_sample INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS lines (
    client_id INTEGER NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    order_no TEXT NOT NULL, day TEXT NOT NULL, hour INTEGER, item TEXT NOT NULL,
    quantity REAL NOT NULL, amount REAL NOT NULL, customer TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS lines_by_client ON lines (client_id, day);
CREATE TABLE IF NOT EXISTS campaigns (
    id INTEGER PRIMARY KEY, client_id INTEGER NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    name TEXT NOT NULL, start TEXT NOT NULL, end TEXT NOT NULL,
    item TEXT NOT NULL DEFAULT '',   -- empty: the whole shop
    cost REAL NOT NULL, margin REAL NOT NULL);
"""


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._open() as db:
            db.executescript(SCHEMA)
            db.execute("INSERT OR IGNORE INTO settings VALUES ('salt', ?)", (secrets.token_hex(32),))
        self.salt = bytes.fromhex(self._one("SELECT value FROM settings WHERE name = 'salt'")["value"])

    @contextmanager
    def _open(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            with db:  # saves on success, undoes everything on an error
                yield db
        finally:
            db.close()

    def _all(self, sql, *values):
        with self._open() as db:
            return [dict(row) for row in db.execute(sql, values)]

    def _one(self, sql, *values):
        rows = self._all(sql, *values)
        return rows[0] if rows else None

    def _run(self, sql, *values):
        with self._open() as db:
            return db.execute(sql, values).lastrowid

    # Clients

    def clients(self):
        return self._all("""SELECT c.*, (SELECT COUNT(DISTINCT day || order_no) FROM lines WHERE client_id = c.id) AS orders,
                            (SELECT MAX(day) FROM lines WHERE client_id = c.id) AS last_day,
                            (SELECT COUNT(*) FROM campaigns WHERE client_id = c.id) AS campaigns
                            FROM clients c ORDER BY name""")

    def client(self, client_id):
        return self._one("SELECT * FROM clients WHERE id = ?", client_id)

    def save_client(self, name, prepared_by, margin, client_id=None, is_sample=False):
        if client_id:
            self._run("UPDATE clients SET name = ?, prepared_by = ?, margin = ? WHERE id = ?",
                      name, prepared_by, margin, client_id)
            return client_id
        return self._run("INSERT INTO clients (name, prepared_by, margin, is_sample) VALUES (?, ?, ?, ?)",
                         name, prepared_by, margin, int(is_sample))

    def delete_client(self, client_id):
        self._run("DELETE FROM clients WHERE id = ?", client_id)

    # Orders

    def add_lines(self, client_id, lines):
        """Save new orders. An order that was imported before is skipped as a whole."""
        with self._open() as db:
            known = {(r["day"], r["order_no"]) for r in
                     db.execute("SELECT DISTINCT day, order_no FROM lines WHERE client_id = ?", (client_id,))}
            new = [line for line in lines if (line["day"], line["order_no"]) not in known]
            db.executemany("""INSERT INTO lines VALUES (:client_id, :order_no, :day, :hour, :item,
                              :quantity, :amount, :customer)""", [{**line, "client_id": client_id} for line in new])
        return len(new), len(lines) - len(new)

    def lines(self, client_id):
        return self._all("SELECT * FROM lines WHERE client_id = ? ORDER BY day, order_no", client_id)

    def items(self, client_id):
        return [r["item"] for r in self._all(
            "SELECT item FROM lines WHERE client_id = ? GROUP BY item ORDER BY SUM(amount) DESC", client_id)]

    # Campaigns

    def campaigns(self, client_id):
        return self._all("SELECT * FROM campaigns WHERE client_id = ? ORDER BY start DESC, id DESC", client_id)

    def campaign(self, campaign_id):
        return self._one("SELECT * FROM campaigns WHERE id = ?", campaign_id)

    def add_campaign(self, client_id, name, start, end, item, cost, margin):
        return self._run("INSERT INTO campaigns (client_id, name, start, end, item, cost, margin) VALUES (?, ?, ?, ?, ?, ?, ?)",
                         client_id, name, start, end, item, cost, margin)

    def delete_campaign(self, campaign_id):
        self._run("DELETE FROM campaigns WHERE id = ?", campaign_id)


def daily_sales(lines, item=None, without=None):
    """{date: amount} for every day from the first to the last day of the whole file."""
    if not lines:
        return {}
    totals = defaultdict(float)
    for line in lines:
        if (not item or line["item"] == item) and (not without or line["item"] != without):
            totals[line["day"]] += line["amount"]
    day, last = date.fromisoformat(lines[0]["day"]), date.fromisoformat(lines[-1]["day"])
    result = {}
    while day <= last:
        result[day] = totals.get(day.isoformat(), 0.0)
        day += timedelta(days=1)
    return result
