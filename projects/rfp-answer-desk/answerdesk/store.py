"""All saved data. One SQLite file, no server."""

import json
import re
import sqlite3
from contextlib import contextmanager
from datetime import date
from pathlib import Path

from .extract import read_sentences
from .match import Matcher, level

SCHEMA = """
CREATE TABLE IF NOT EXISTS entries (
    id TEXT PRIMARY KEY, title TEXT NOT NULL, body TEXT NOT NULL,
    reviewed TEXT NOT NULL, is_sample INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS questions (
    entry_id TEXT NOT NULL REFERENCES entries(id) ON DELETE CASCADE,
    text TEXT NOT NULL, UNIQUE (entry_id, text));
CREATE TABLE IF NOT EXISTS bids (
    id INTEGER PRIMARY KEY, title TEXT NOT NULL, client TEXT NOT NULL,
    deadline TEXT NOT NULL, is_sample INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY, bid_id INTEGER NOT NULL REFERENCES bids(id) ON DELETE CASCADE,
    position INTEGER NOT NULL, section TEXT NOT NULL, text TEXT NOT NULL,
    kind TEXT,                       -- NULL: a sentence the reader left out
    entry_id TEXT REFERENCES entries(id) ON DELETE SET NULL,
    level TEXT NOT NULL DEFAULT 'gap', answer TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'open', owner TEXT NOT NULL DEFAULT '');
"""


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._open() as db:
            db.executescript(SCHEMA)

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

    # Library

    def entries(self):
        rows = self._all("SELECT * FROM entries ORDER BY title")
        asked = self._all("SELECT entry_id, text FROM questions ORDER BY rowid")
        for row in rows:
            row["questions"] = [q["text"] for q in asked if q["entry_id"] == row["id"]]
        return rows

    def entry(self, entry_id):
        return next((e for e in self.entries() if e["id"] == entry_id), None)

    def save_entry(self, title, body, questions=(), entry_id=None, reviewed=None, is_sample=False):
        """Add an entry, or replace the one with entry_id."""
        reviewed = reviewed or date.today().isoformat()
        with self._open() as db:
            if entry_id is None:
                base = re.sub(r"[^\w]+", "-", title.lower()).strip("-")[:50] or "entry"
                entry_id, number = base, 2
                while db.execute("SELECT 1 FROM entries WHERE id = ?", (entry_id,)).fetchone():
                    entry_id, number = f"{base}-{number}", number + 1
            db.execute("""INSERT INTO entries VALUES (?, ?, ?, ?, ?) ON CONFLICT (id) DO UPDATE SET
                          title = excluded.title, body = excluded.body, reviewed = excluded.reviewed""",
                       (entry_id, title, body, reviewed, int(is_sample)))
            db.execute("DELETE FROM questions WHERE entry_id = ?", (entry_id,))
            db.executemany("INSERT OR IGNORE INTO questions VALUES (?, ?)", [(entry_id, q) for q in questions])
        return entry_id

    def delete_entry(self, entry_id):
        with self._open() as db:
            db.execute("DELETE FROM entries WHERE id = ?", (entry_id,))

    # Bids

    def bids(self):
        bids = self._all("SELECT * FROM bids ORDER BY deadline = '', deadline, id")
        for bid in bids:
            bid["summary"] = summarise(self.items(bid["id"]))
        return bids

    def bid(self, bid_id):
        return self._one("SELECT * FROM bids WHERE id = ?", bid_id)

    def add_bid(self, title, client, deadline, text, is_sample=False):
        sentences = read_sentences(text)
        matcher = self._matcher()
        with self._open() as db:
            bid_id = db.execute("INSERT INTO bids (title, client, deadline, is_sample) VALUES (?, ?, ?, ?)",
                                (title, client, deadline, int(is_sample))).lastrowid
            for position, sentence in enumerate(sentences, 1):
                entry_id, label = self._best(matcher, sentence.text) if sentence.kind else (None, "gap")
                db.execute("""INSERT INTO items (bid_id, position, section, text, kind, entry_id, level)
                              VALUES (?, ?, ?, ?, ?, ?, ?)""",
                           (bid_id, position, sentence.section, sentence.text, sentence.kind, entry_id, label))
        return bid_id

    def delete_bid(self, bid_id):
        with self._open() as db:
            db.execute("DELETE FROM bids WHERE id = ?", (bid_id,))

    def items(self, bid_id):
        """The requirements, numbered 1, 2, 3 in the order of the document."""
        rows = self._all("SELECT * FROM items WHERE bid_id = ? AND kind IS NOT NULL ORDER BY position", bid_id)
        for number, row in enumerate(rows, 1):
            row["position"] = number
        return rows

    def left_out(self, bid_id):
        return self._all("SELECT * FROM items WHERE bid_id = ? AND kind IS NULL ORDER BY position", bid_id)

    def item(self, item_id):
        return self._one("SELECT * FROM items WHERE id = ?", item_id)

    def set_kind(self, item_id, kind):
        """Add a left-out sentence as a requirement (a kind), or leave one out (None)."""
        entry_id, label = self._best(self._matcher(), self.item(item_id)["text"]) if kind else (None, "gap")
        with self._open() as db:
            db.execute("UPDATE items SET kind = ?, entry_id = ?, level = ?, answer = '', status = 'open' WHERE id = ?",
                       (kind, entry_id, label, item_id))

    def save_answer(self, item_id, entry_id, answer, status, owner):
        with self._open() as db:
            db.execute("UPDATE items SET entry_id = ?, answer = ?, status = ?, owner = ? WHERE id = ?",
                       (entry_id or None, answer, status, owner, item_id))
            if status == "approved" and entry_id:
                # Learn the client's wording, so the next RFP finds this entry.
                db.execute("INSERT OR IGNORE INTO questions SELECT ?, text FROM items WHERE id = ?",
                           (entry_id, item_id))

    def match_again(self, bid_id):
        """Match untouched requirements again after the library has changed."""
        matcher = self._matcher()
        with self._open() as db:
            for row in db.execute("""SELECT id, text FROM items WHERE bid_id = ? AND kind IS NOT NULL
                                     AND status = 'open' AND answer = ''""", (bid_id,)).fetchall():
                db.execute("UPDATE items SET entry_id = ?, level = ? WHERE id = ?",
                           (*self._best(matcher, row["text"]), row["id"]))

    # Matching

    def _matcher(self):
        entries = self.entries()
        return Matcher(entries) if entries else None

    @staticmethod
    def _best(matcher, text):
        """The entry to link and the label. A gap gets no entry: a person must choose."""
        if matcher is None:
            return None, "gap"
        best = matcher.suggest(text, 1)[0]
        label = level(best.score)
        return (None if label == "gap" else best.entry_id), label

    def suggestions(self, text):
        matcher = self._matcher()
        return matcher.suggest(text) if matcher else []

    # Sample data

    def load_sample(self, folder):
        folder = Path(folder)
        for entry in json.loads((folder / "sample_library.json").read_text(encoding="utf-8")):
            if not self.entry(entry["id"]):
                self.save_entry(entry["title"], entry["body"], entry["questions"], entry["id"],
                                entry["reviewed"], is_sample=True)
        return self.add_bid("Clinic appointment and records system (sample)", "Lakeview Community Clinics (invented)",
                            "2027-02-15", (folder / "sample_rfp.txt").read_text(encoding="utf-8"), is_sample=True)


def summarise(items):
    """The numbers for the overview."""
    return {
        "total": len(items),
        "approved": sum(i["status"] == "approved" for i in items),
        "gaps": sum(i["level"] == "gap" and i["status"] != "approved" for i in items),
        "must_open": sum(i["kind"] == "must" and i["status"] != "approved" for i in items),
    }
