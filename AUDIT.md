# AUDIT: Book-Scraper

Audit of this repository before publishing it publicly, using the course audit prompt (read-only inspection of
files, Git status and tracked files; no secret values printed). It was run twice: once on the project as received,
and again after the fixes below. Method: manual review plus pattern scans of the working tree and of the **full Git
history** (all commits, all branches). Finding no issues does not prove the project is safe.

## Scope

All 27 tracked files and the 10-commit history. The scraped database `books.db` (local, git-ignored) was generated
during the audit and is not part of the repository.

## Findings

| # | Finding | Type | Severity | Status |
|---|---|---|---|---|
| 1 | No secrets, tokens or credentials in the working tree or any commit. Secret names (`SUPABASE_SERVICE_ROLE_KEY`) appear only as variable names/placeholders; `.env.example` has empty values. | Checked, clean | n/a | Confirmed |
| 2 | `.env` is git-ignored and was never tracked. | Checked, clean | n/a | Confirmed |
| 3 | `.gitignore` was minimal (`.env`, `*.db`, `__pycache__/`): no rule for `.env.*` variants, virtualenvs, `.DS_Store`, SQLite journals. | Possible concern | Low | **Fixed**: expanded rules, `.env.example` explicitly kept |
| 4 | The app only worked with Supabase keys, so a reviewer without the owner's `.env` could not run it. The hosted demo returned HTTP 503 (free database paused). | Reproducibility issue | High for grading | **Fixed**: added a keyless SQLite mode (`python app/server.py --db books.db`) with tests, as a fallback next to Supabase (which stays the primary design). README documents both and the Supabase history as evidence |
| 5 | README clone URL pointed at the teammate's repository, and had no sections for data collection, persistence, learning, limitations/AI disclosure. | Documentation gap | Medium | **Fixed**: README rewritten around the required sections |
| 6 | GitHub Actions workflow had no explicit `permissions`, so the default token scope applied. | Hardening | Low | **Fixed**: `permissions: contents: read` |
| 7 | Server responses had no `X-Content-Type-Options` / `Referrer-Policy` headers. | Hardening | Low | **Fixed** (a full CSP was not added: the page uses inline scripts) |
| 8 | Query input to the API: checked that every parameter is validated or whitelisted (slug and UPC regexes, numeric ranges, sort whitelist, wildcard stripping). SQLite mode binds all values as parameters and opens the DB read-only. | Checked, clean | n/a | Confirmed by unit tests |
| 9 | The Supabase `service_role` key bypasses Row Level Security. It is only read server-side from the environment; the browser only sees the read-only API. | Design note | Info | Documented in README |
| 10 | Commit history contains the AI assistant as author (`Claude`) and no personal e-mail addresses. | Disclosure | Info | AI use disclosed in README |
| 11 | Page loads fonts from Google Fonts (third-party request from the visitor's browser). | Privacy note | Low | Accepted, disclosed in README |
| 12 | No `LICENSE` file. | Possible concern | Low | Not added: the original author (teammate) should choose the licence |

## Checks repeated after the fixes

* `python -m unittest discover tests`: 26 tests pass (19 original + 7 new).
* Full scrape into SQLite: 50 pages, 1,000 books, 50 categories, 0 errors.
* Library app run against that database: home page, search, filters, sort and book detail all work; invalid input
  (`min_rating=9`) returns HTTP 400. Screenshots are in `docs/screenshots/`.
* Re-scan of tracked files and history for secret patterns: nothing found.

## Could not verify / remaining limitations

* **Supabase mode and the Render deployment** were not run end to end (no project keys were available to the auditor;
  the hosted demo currently answers 503). The code path is unchanged by this audit.
* Whether the teammate's Supabase project or Render service holds any real key was not inspected. If a key was ever
  pasted anywhere outside git (chat, screenshots), rotate it in the Supabase dashboard.
* GitHub repository settings (secret scanning, branch protection) were not inspected.
* The dependency versions are lower-bounded (`requests>=2.31`, etc.), not pinned; no vulnerability scan was run.
