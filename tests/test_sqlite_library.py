"""Offline tests for the keyless SQLite mode of the library app."""

import sqlite3
import tempfile
import unittest
from pathlib import Path

from app.server import BadRequest, sqlite_filters
from app.sqlite_library import SqliteLibrary
from scraper.store import SQLITE_SCHEMA


def make_db(path: str) -> None:
    c = sqlite3.connect(path)
    c.executescript(SQLITE_SCHEMA)
    c.execute("INSERT INTO categories VALUES ('poetry_23', 'Poetry'), ('travel_2', 'Travel')")
    rows = [("u1", "Attic Songs", "poetry_23", "12.50", 5, 4),
            ("u2", "Road Atlas", "travel_2", "40.00", 2, 2),
            ("u3", "Poems of 100%", "poetry_23", "25.00", 9, 5)]
    for upc, title, cat, price, stock, rating in rows:
        c.execute("INSERT INTO books (upc,title,category_slug,price,stock,rating,url) VALUES (?,?,?,?,?,?,?)",
                  (upc, title, cat, price, stock, rating, f"http://x/{upc}"))
    c.execute("INSERT INTO scrape_runs (started_at, finished_at, status) VALUES ('2026-01-01','2026-01-01','success')")
    c.execute("INSERT INTO book_snapshots VALUES (1, 'u1', '12.50', 5)")
    c.commit()
    c.close()


class SqliteLibraryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = str(Path(self.tmp.name) / "t.db")
        make_db(self.path)
        self.lib = SqliteLibrary(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def run_query(self, **params):
        return self.lib.books(params, sqlite_filters(params))

    def test_categories_counts(self):
        self.assertEqual({c["slug"]: c["count"] for c in self.lib.categories()}, {"poetry_23": 2, "travel_2": 1})

    def test_search_and_filters(self):
        self.assertEqual(self.run_query(q="attic")["total"], 1)
        self.assertEqual(self.run_query(category="travel_2")["total"], 1)
        self.assertEqual(self.run_query(min_price="20")["total"], 2)
        self.assertEqual(self.run_query(max_price="20")["total"], 1)
        self.assertEqual(self.run_query(min_rating="4")["total"], 2)

    def test_sort_is_numeric_and_price_is_a_number(self):
        res = self.run_query(sort="price_desc")
        self.assertEqual([b["upc"] for b in res["books"]], ["u2", "u3", "u1"])
        self.assertIsInstance(res["books"][0]["price"], float)

    def test_wildcards_are_literal(self):
        self.assertEqual(self.run_query(q="%")["total"], 3)  # stripped -> no filter, not a wildcard hit
        self.assertEqual(self.run_query(q="x' OR 1=1 --")["total"], 0)

    def test_book_detail_and_history(self):
        book = self.lib.book("u1")
        self.assertEqual(book["category_name"], "Poetry")
        self.assertEqual(book["history"][0]["price"], 12.5)
        self.assertIsNone(self.lib.book("nope"))
        self.assertIsNone(self.lib.book("u1;drop"))

    def test_read_only(self):
        with self.assertRaises(sqlite3.OperationalError):
            self.lib._conn().execute("DELETE FROM books")

    def test_bad_input(self):
        with self.assertRaises(BadRequest):
            sqlite_filters({"min_rating": "9"})
        with self.assertRaises(BadRequest):
            sqlite_filters({"category": "x;drop"})
        with self.assertRaises(FileNotFoundError):
            SqliteLibrary(str(Path(self.tmp.name) / "missing.db"))


if __name__ == "__main__":
    unittest.main()
