# Book Scraper: books.toscrape.com → database → library app

> **Quick try (no account, no keys, about 3 minutes):** see [Run it](#4-setup-and-run-it).
> Core commands: `pip install -r requirements.txt`, then `python scrape.py --sink sqlite`, then `python app/server.py --db books.db`, then open <http://localhost:8000>.

![The Reading Room: the library app showing 1,000 scraped books](docs/screenshots/library-home.png)

| | |
|---|---|
| **Course project** | 2 of 3: *Books to Scrape: collect book data, store it in a database, present it through an interface* |
| **Stack** | Python 3.11+, `requests`, `beautifulsoup4`, SQLite or Supabase (Postgres), a small standard-library web server, vanilla HTML/JS |
| **Tests** | 26 offline unit tests (`python -m unittest discover tests`) |
| **Audit** | [AUDIT.md](AUDIT.md) |
| **Design notes** | [docs/DESIGN.md](docs/DESIGN.md) |

## 1. Purpose

A three-stage pipeline built around the practice site <https://books.toscrape.com>:

1. **Collect**: a scraper crawls all 50 listing pages and every book's detail page (1,000 books, 50 categories).
2. **Store**: each book is validated and saved into a **linked relational database** (4 tables, foreign keys).
3. **Present**: *The Reading Room*, a library web app to search, filter, sort and open books.

It also keeps **price and stock history**: every scrape adds a snapshot per book, so a second run lets you see what changed.

## 2. Data collection

* **Source:** <https://books.toscrape.com> only. It is a sandbox site built for scraping practice. The scraper refuses any other host (`ALLOWED_HOST` in `scraper/fetch.py`).
* **Method:** plain HTTP `GET` + HTML parsing (`beautifulsoup4` with `lxml`). No login, no API, no JavaScript rendering needed.
* **Politeness:** one shared session, small delay between requests (`--delay`, default 0.1 s), 8 worker threads, automatic retries with backoff on 429/5xx.
* **Fields kept:** title, price (GBP), stock count, star rating (1-5), category, UPC, description, cover-image URL, page URL. Fields that are constant on every book (tax, product type, review count) are deliberately **not** stored; the reasoning is in [docs/DESIGN.md](docs/DESIGN.md).
* **Validation:** every parsed book goes through `validate()` in `scraper/models.py` before it is written. Bad rows are counted as errors, not stored.
* The parsers are tested on saved HTML pages in `tests/fixtures/`, so the tests need no internet.

## 3. Data persistence

```
categories 1 ──< books 1 ──< book_snapshots >── 1 scrape_runs
   slug          upc            (run_id, upc)          id
```

| Table | Key | What it holds |
|---|---|---|
| `categories` | `slug` | category name |
| `books` | `upc` | title, price, stock, rating, description, image URL, URL, link to category |
| `scrape_runs` | `id` | when a run started/finished, status, pages scraped, error count |
| `book_snapshots` | `(run_id, upc)` | price and stock of a book in a given run (the history) |

Two interchangeable storage targets, same schema (`db/schema.sql` for Postgres, mirrored in `scraper/store.py` for SQLite):

| Target | Use it for | Needs |
|---|---|---|
| **SQLite file `books.db`** (default) | Trying the project, grading, offline use | nothing |
| **Supabase (Postgres)** | Shared, online database | a free Supabase project and its keys in `.env` |

**Why it is built this way.** Upserts on the primary keys (`categories.slug`, `books.upc`) make re-runs safe: no duplicates, and each run only adds one `scrape_runs` row plus one snapshot per book. Prices are `numeric(10,2)`/`Decimal`, never floats. Row Level Security is enabled on all Supabase tables, so the browser can never read the database directly.

Result of a full local run (verified for this handover):

```
categories 50 | books 1000 | scrape_runs 1 (success, 0 errors) | book_snapshots 1000
```

## 4. Setup and run it

Requires Python 3.11 or newer.

```bash
git clone https://github.com/tacox2404-sudo/Book-Scraper
cd Book-Scraper
python3 -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

**A. Keyless mode (recommended for trying it out)**

```bash
python -m unittest discover tests            # 26 offline tests
python scrape.py --sink sqlite               # whole site, about 2 minutes -> books.db
python scrape.py --sink sqlite --limit 100   # or a quick sample
python app/server.py --db books.db           # open http://localhost:8000
```

Use `--port 8080` if 8000 is taken. Run commands from the repository root.

**B. Supabase mode (optional, shared online database)**

1. Create a free project at <https://supabase.com>, open **SQL editor**, and run `db/schema.sql`.
2. `cp .env.example .env` and fill in `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` (Project Settings → API). `.env` is git-ignored; **never commit it**.
3. `python scripts/supabase_smoke_test.py` (writes one row, reads it back).
4. `python scrape.py --sink supabase --limit 40`, then `python app/server.py`.

Optional deployment files (not needed to grade the project): `render.yaml` (hosting the app on Render) and `.github/workflows/scrape.yml` (a manual scrape into Supabase from GitHub Actions, using repository secrets).

## 5. User interaction

In the library app at <http://localhost:8000>:

* **Search** by title in the search box.
* **Filter** by subject (category), price range and minimum rating.
* **Sort** by title, price (low/high), rating or copies on hand.
* **Click a book** for its catalogue card: description, stock, and its price/stock in every scrape run.

| Filtered and sorted (search "love", price high to low) | Book card with description and ledger |
|---|---|
| ![Search results for love](docs/screenshots/library-filtered.png) | ![Book detail](docs/screenshots/book-detail.png) |

The app exposes a small **read-only JSON API** (the page uses it, and you can too):

```
GET /api/categories
GET /api/books?q=&category=&min_price=&max_price=&min_rating=&sort=&page=
GET /api/books/<upc>
```

Every query parameter is validated or whitelisted before use, so user input never shapes the SQL/REST query beyond a literal value. In SQLite mode the database is opened **read-only**.

## 6. Learning

* **Design before code.** The schema was slimmed down in a deliberate step (one key per table, a single price, no columns that are identical on every book). Storing less made the database easier to explain and query. See [docs/DESIGN.md](docs/DESIGN.md).
* **Challenge: a database that is not always reachable.** The hosted Supabase free tier pauses after 7 days idle, which makes the live demo return "database unreachable". For this handover I added a **keyless SQLite mode** to the app (`app/sqlite_library.py`) behind the same interface, so anyone can run the whole project locally. It has its own tests (`tests/test_sqlite_library.py`).
* **Secrets and trust boundaries.** The Supabase `service_role` key bypasses Row Level Security, so it must live only on the server (`.env`, Render env vars, GitHub secrets) and never in the browser or in git. The browser only talks to the read-only API.
* **Testing without the internet.** Parsers are pure functions tested on saved pages, so the suite runs offline in about a second.

## 7. Limitations and assistance

**Limitations**

* Only books.toscrape.com is supported, and the data is fake practice data (not real prices).
* No author field (the site has none). Only the current price/stock per run is tracked, and a single local run shows one snapshot per book until you scrape again.
* The previously hosted demo (Render + Supabase, deployed from `render.yaml` under the teammate's accounts) depends on a free tier that sleeps/pauses and may return 503. It is **not** needed to run or grade the project.
* The app is a simple read-only viewer: no login, no editing, no automated scheduled scraping (the GitHub workflow is manual).
* Supabase mode was not re-run end to end during the handover audit (no project keys available); SQLite mode was run end to end.

**AI tools, external code and collaboration**

* Built as a **pair project** (this repository is a fork of the teammate's original, `jacopolorenzetti05-cmd/Book-Scraper`).
* **Claude (Anthropic's AI coding assistant) wrote and refactored most of the code** under our direction. Its commits are visible in the Git history. The SQLite app mode, tests, security fixes and documentation in the handover commit were also done with Claude.
* Libraries: `requests`, `beautifulsoup4`, `lxml`. The Supabase REST client is a small hand-written wrapper (no Supabase SDK). The page loads three fonts (Playfair Display, EB Garamond, Special Elite) from Google Fonts, and book covers from books.toscrape.com; the app still works offline apart from those.
* No tutorials or copied third-party code beyond the libraries above.

## Layout

| Path | Role |
|---|---|
| `scrape.py` | Command-line entry point for the scraper |
| `scraper/fetch.py` · `parse.py` · `models.py` | HTTP layer · HTML → objects · dataclasses and validation |
| `scraper/store.py` · `supabase_client.py` | SQLite and Supabase sinks · tiny REST client |
| `scraper/pipeline.py` | crawl → parse → validate → store, records a `scrape_runs` row |
| `db/schema.sql` | Postgres/Supabase tables, keys, constraints, RLS |
| `app/server.py` · `sqlite_library.py` · `static/index.html` | Library app: API server, SQLite backend, page |
| `tests/` | Offline unit tests and saved HTML fixtures |
| `scripts/` | Supabase setup and smoke test |
| `docs/` | Design notes and screenshots |
