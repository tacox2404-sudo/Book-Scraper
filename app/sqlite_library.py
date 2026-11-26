"""Read-only SQLite backend for the library app (no Supabase account or keys needed).

Same methods as `server.Library`, so the page cannot tell the difference. Every value is
bound as a SQL parameter; only whitelisted ORDER BY fragments are interpolated.
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

PAGE_SIZE = 24
ORDER = {
    "title": "b.title COLLATE NOCASE ASC",
    "price_asc": "CAST(b.price AS REAL) ASC, b.title",
    "price_desc": "CAST(b.price AS REAL) DESC, b.title",
    "rating": "b.rating DESC, b.title",
    "stock": "b.stock DESC, b.title",
}
SLUG_RE = re.compile(r"^[a-z0-9-]+_\d+$")
UPC_RE = re.compile(r"^[A-Za-z0-9]+$")


class SqliteLibrary:
    def __init__(self, path: str):
        if not Path(path).is_file():
            raise FileNotFoundError(path)
        # mode=ro: the app can never modify the scraped data.
        self.path = f"file:{Path(path).resolve().as_posix()}?mode=ro"

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, uri=True)
        conn.row_factory = sqlite3.Row
        return conn

    def categories(self) -> list[dict]:
        with self._conn() as c:
            rows = c.execute(
                "SELECT c.slug, c.name, COUNT(b.upc) AS count FROM categories c "
                "LEFT JOIN books b ON b.category_slug = c.slug GROUP BY c.slug ORDER BY c.name"
            ).fetchall()
        return [dict(r) for r in rows]

    def books(self, params: dict[str, str], where: dict) -> dict:
        """`where` comes from server.sqlite_filters (already validated)."""
        clauses, args = ["1=1"], []
        if where.get("q"):
            clauses.append("b.title LIKE ? ESCAPE '\\'")
            args.append(f"%{where['q']}%")
        if where.get("category"):
            clauses.append("b.category_slug = ?")
            args.append(where["category"])
        if "min_price" in where:
            clauses.append("CAST(b.price AS REAL) >= ?")
            args.append(where["min_price"])
        if "max_price" in where:
            clauses.append("CAST(b.price AS REAL) <= ?")
            args.append(where["max_price"])
        if "min_rating" in where:
            clauses.append("b.rating >= ?")
            args.append(where["min_rating"])
        sql_where = " AND ".join(clauses)
        order = ORDER.get(where.get("sort", ""), ORDER["title"])
        offset = (where["page"] - 1) * PAGE_SIZE
        with self._conn() as c:
            total = c.execute(f"SELECT COUNT(*) FROM books b WHERE {sql_where}", args).fetchone()[0]
            rows = c.execute(
                "SELECT b.upc, b.title, b.price, b.stock, b.rating, b.image_url, "
                "b.category_slug, c.name AS category_name FROM books b "
                f"JOIN categories c ON c.slug = b.category_slug WHERE {sql_where} "
                f"ORDER BY {order} LIMIT ? OFFSET ?", [*args, PAGE_SIZE, offset],
            ).fetchall()
        return {"books": [_row(r) for r in rows], "total": total, "page_size": PAGE_SIZE}

    def book(self, upc: str) -> dict | None:
        if not UPC_RE.match(upc):
            return None
        with self._conn() as c:
            r = c.execute(
                "SELECT b.*, c.name AS category_name FROM books b "
                "JOIN categories c ON c.slug = b.category_slug WHERE b.upc = ?", (upc,),
            ).fetchone()
            if r is None:
                return None
            hist = c.execute(
                "SELECT s.run_id, s.price, s.stock, r.finished_at FROM book_snapshots s "
                "JOIN scrape_runs r ON r.id = s.run_id WHERE s.upc = ? ORDER BY s.run_id", (upc,),
            ).fetchall()
        book = _row(r)
        book["history"] = [{"run_id": h["run_id"], "price": float(h["price"]),
                            "stock": h["stock"], "date": h["finished_at"]} for h in hist]
        return book


def _row(r: sqlite3.Row) -> dict:
    d = dict(r)
    d["price"] = float(d["price"])
    return d
