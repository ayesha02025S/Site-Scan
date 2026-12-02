# Site-Scan

CS 4094

A user enters a URL, Site Scan crawls up to 20 pages on the same origin, saves the results, and displays them.

Site Scan is a full-stack website auditing application with a minimal dark interface. Site Scan includes 13 static/link checks plus 9 rendered accessibility rules using Playwright Chromium and axe-core, persistent scan history, comparison with the previous scan of the same URL, category scores, expandable findings, and JSON report export.

Deployed Site Scan: https://site-scan-liard.vercel.app/

## Stack

- Next.js 16, React, and TypeScript frontend
- Python 3.13 and FastAPI backend
- SQLAlchemy with SQLite by default; PostgreSQL is supported through `DATABASE_URL`
- aiohttp for bounded HTTP requests and Beautiful Soup for static HTML checks

## Run locally

Install Git, Node.js 24 LTS with npm, and Python 3.13. Use the latest patch releases in those versions. Open the repository folder in VS Code.

```sh
git clone https://github.com/ayesha02025S/Site-Scan.git
cd Site-Scan
cp .env.example .env
cp frontend/.env.example frontend/.env.local
```

No database server or API key is needed for the default local setup. Run the backend and frontend in two terminals.

### Backend

```sh
cd backend
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock.txt
npm ci
python install_browser.py
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

The browser installer stores Chromium in the ignored `backend/.browsers/` directory. To install Chromium system dependencies on Linux, use `python install_browser.py --with-deps`. Run the service as a non-root user with Chromium sandbox support. If the browser cannot start, static results remain available and browser rules are labeled inconclusive.

The API runs at http://localhost:8000. Interactive API documentation is at http://localhost:8000/docs.

### Frontend

```sh
cd frontend
npm ci
npm run dev
```

Configure Clerk as described below, then open http://localhost:3000, sign in, enter a public URL, and select **Run assessment**. Results appear automatically. Select **Scan history** to reopen a saved assessment. Use the category filters and **Issues only** checkbox to narrow findings, expand a check for evidence and remediation, or select **Export JSON** to download the report.

On subsequent runs, activate the existing Python environment and start both servers. Repeat dependency installation when a lockfile changes.

### Windows PowerShell

Use `Copy-Item .env.example .env` and `Copy-Item frontend/.env.example frontend/.env.local` for the configuration files. In `backend`, create the environment with `py -3.13 -m venv .venv`, then activate it with `.\.venv\Scripts\Activate.ps1`. The pip, browser installation, Uvicorn, and npm commands are the same.

## Configuration

The backend loads `.env` from the repository root. Existing shell variables take precedence. The frontend loads `frontend/.env.local`.

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | Defaults to SQLite; relative SQLite paths are resolved inside `backend/`. |
| `FRONTEND_ORIGIN` | Frontend origin allowed by API CORS; defaults to `http://localhost:3000`. |
| `NEXT_PUBLIC_API_BASE_URL` | API address for the frontend; defaults to `http://localhost:8000`. |
| `GEMINI_API_KEY` | Optional. Enables AI explanations. Create a free key at [Google AI Studio](https://aistudio.google.com/apikey). |
| `GEMINI_MODEL` | Gemini model for explanations; defaults to `gemini-flash-lite-latest`. |
| `RESEND_API_KEY` | Optional. Enables alert emails through [Resend](https://resend.com). |
| `NOTIFICATION_FROM_EMAIL` | Sender address for alert emails; it must use a domain verified in Resend. |

To use PostgreSQL, create a database and database user, then set `DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/sitescan` in your local `.env`. The backend creates the initial scans table on startup. Startup also applies the backward-compatible scan owner column migration. Restart the backend after changing its configuration; restart or rebuild the frontend after changing its public API URL.

Local environment files, database files, dependencies, and generated builds are excluded from Git. Keep real credentials out of `.env.example` and never put a secret in a `NEXT_PUBLIC_` variable.

## Checks and scoring

- Performance: successful HTTP response, HTML fetch time ≤ 1,500 ms, decoded HTML size ≤ 300 KB, and up to 20 new HTTP/HTTPS links per page checked for 404, 410, or server errors. Verdicts are reused for links already checked on other pages. Server errors are retried once before a link counts as broken. Malformed/private links are skipped. Timeouts, connection failures, authentication restrictions, rate limits, HTTP 503, and non-standard status codes are inconclusive. Counts distinguish discovered, checked, skipped, and inconclusive links.
- Accessibility: non-empty page title and language, image alt attributes, and detectable form labels in static HTML. Chromium also renders the page and runs nine axe-core rules for color contrast, accessible button names, and ARIA attributes, values, roles, and relationships. Expand a finding to see affected CSS selectors, HTML snippets, and specific fixes. At most 20 affected elements per rule are saved; the total count remains visible.
- Security: HTTPS from the submitted URL through the final page, CSP presence, positive HSTS max-age on HTTPS, `nosniff`, and Referrer-Policy presence.

Checks have weights of 3 (high), 2 (medium), or 1 (low). A category score is the percentage of evaluated weight earned by passed checks. Inconclusive and not-applicable checks receive no credit and are excluded from the denominator. A partial report can therefore have a high score; review the coverage notice as well as the score. Overall health is the rounded mean of the three category scores. Missing images or supported form controls pass their static checks because no matching issues were found. Rendered rules without applicable elements and pages without links are marked not applicable. Browser/resource failures never turn into passing results.

These are basic project heuristics, not a Lighthouse score, WCAG certification, or a complete security audit. Fetch time measures server-side HTML retrieval including redirects, not browser rendering or Core Web Vitals. The browser audit checks a desktop snapshot at 1280 × 900 after load and a short settling interval. It does not certify every interaction, responsive breakpoint, embedded frame, keyboard behavior, or the quality of labels and alt text. Restricted or failed resources, page script errors, and embedded frames mark coverage partial; confirmed violations are retained and other rendered rules become inconclusive. Header presence checks do not validate complete policies; CSP and Referrer-Policy also count when set by a meta tag in the document head.

A page answering HTTP 401, 403, 407, 429, or 503 is not scored, because the response is a block or error page rather than the site's content. On the starting page this fails the scan with an explanation. On other pages, 429 and 503 mark the page failed, and access restrictions mark it skipped.

## API

| Method | Endpoint | Result |
| --- | --- | --- |
| `GET` | `/health` | API availability |
| `POST` | `/scans` | Accepts `{"url":"https://example.com"}`, saves a queued scan, and returns HTTP 202 with its ID |
| `GET` | `/scans/{id}` | Scan status, results, or failure reason |
| `GET` | `/scans` | Latest 100 scans, newest first |
| `GET` | `/scans/{id}/export` | Download a saved scan as JSON |
| `DELETE` | `/scans/{id}` | Delete an owned report that is no longer running |
| `GET` | `/scans/{id}/pages/{page_index}/screenshot` | Private JPEG of a captured page viewport |
| `POST` | `/scans/{id}/explain` | Plain-language summary and top three fixes for a completed scan |
| `GET`, `POST` | `/monitors` | List monitored websites, or add one with `{"url":"...","frequency":"daily"}` |
| `PATCH`, `DELETE` | `/monitors/{id}` | Pause or resume with `{"active":false}`, or remove a monitor |
| `POST` | `/monitors/{id}/scan` | Queue a monitored scan immediately |
| `GET`, `PUT` | `/preferences` | Load or save private theme, text, font size, and font style preferences |
| `GET` | `/notifications` | Latest 50 alerts |
| `POST` | `/notifications/read` | Mark all alerts read |

Scans move through `queued`, `running`, and `completed` or `failed`. Each scan is saved in the database. Up to three scans run concurrently, with at most 12 pending tasks in one API process. Tasks run in-process for M1; run one Uvicorn worker. On restart, unfinished scans are marked failed with an explanation. Completed history survives restarts.

## AI explanations

On a completed scan with failed checks, **Explain with AI** sends the failed checks (titles, evidence, suggested fixes, and up to three affected selectors per check) to Gemini. Gemini returns a short summary and picks the three fixes that matter most. The backend discards any fix that does not refer to a check that actually failed, so the AI cannot invent detections or change scores. Successful explanations are saved with the scan so repeat views do not use API quota.

Without `GEMINI_API_KEY`, or if Gemini fails or returns an invalid answer, the panel still shows the top three failed checks ranked by severity and affected-element count, with a note explaining why. Page HTML is never sent to Gemini. The free Gemini tier may use submitted content to improve Google products; scan results describe public pages only.

## Validation

From `backend/` with the virtual environment activated:

```sh
python -m pytest -q
```

From `frontend/`:

```sh
npm test
npm run typecheck
npm run build
```

Tests cover malformed links, partial scoring, URL normalization, version-aware comparisons, unsafe destinations and redirects, response limits, API persistence, and restart recovery. A real Chromium integration test detects contrast, a JavaScript-created unnamed button, and invalid ARIA in a controlled fixture, then verifies the corrected fixture passes. Tests use temporary databases and controlled responses. Install Chromium and axe-core before running the complete suite; `python -m pytest -q -m "not browser"` runs the backend unit tests alone.

If your Mac reports `EMFILE` watcher errors, start the frontend with `WATCHPACK_POLLING=true npm run dev`. For a production-mode local preview, run `npm run build` followed by `npm start`.

## Scan boundaries

The scanner crawls up to 20 page attempts using breadth-first discovery of HTML links on the starting page’s final origin (scheme and host). Fragments, duplicate URLs, trailing slashes, and tracking parameters such as `utm_*` and `gclid` are deduplicated; other query strings remain distinct. Links to files such as PDFs and images are not crawled. Child pages that redirect off the origin, require access, or do not return HTML are recorded as skipped and do not use the page budget or make the crawl partial. Failed child pages are recorded without discarding successful results. A four-minute total budget bounds the scan. Scores combine evaluated checks from completed pages; failed pages are reported separately. Findings identify their source page, and exports include page summaries. JavaScript-only navigation is not discovered. The scanner follows at most five redirects, accepts HTTP/HTTPS on ports 80 and 443, and limits decoded HTML to 2 MB. Page fetching has a 25-second deadline, link checks an 8-second budget, and the browser phase a separate 60-second deadline. Static/link results remain available if the browser fails.

Browser HTTP requests are intercepted and fetched through the same public-only DNS resolver, pinning validated addresses to the connection. Every redirect is validated. Browser traffic that bypasses interception is sent to a local deny proxy; WebSockets and service workers are blocked. Resource requests are limited to GET, 80 requests, 3 MB per resource, and 15 MB total. No user cookies or credentials are forwarded; TLS checks remain enabled. Fetched page scripts execute in an isolated, sandboxed Chromium instance that is closed after each audit. Embedded frames and interaction-dependent states are outside this audit's coverage. Use container-level egress restrictions and resource limits before production deployment.

Reports store scanner/scoring versions. Comparison matches normalized URLs and compares only compatible versions. Score deltas require the same evaluated check set. New rules and previously inconclusive rules are not counted as newly introduced issues. Older reports remain readable but cannot be treated as a comparable baseline; run two new scans for a valid comparison. Comparison currently uses the latest 100 saved records and operates at the check/rule level.

The deployed application uses Clerk authentication and per-user ownership for reports, monitoring, notifications, and preferences. Gemini explanations and multi-page crawling are implemented. Background work and the scheduler still run in one API process; a durable shared queue and worker pool remain future infrastructure work. Render Free can sleep, so scheduled scans catch up when the service wakes. The account integration currently uses a Clerk development instance for capstone testing.

## Repository structure

```text
Site-Scan/
├── frontend/
│   ├── app/
│   ├── package.json
│   └── package-lock.json
├── backend/
│   ├── main.py
│   ├── accessibility.py
│   ├── network.py
│   ├── install_browser.py
│   ├── package-lock.json
│   ├── scanner.py
│   ├── database.py
│   ├── crawler.py
│   ├── monitors.py
│   ├── tests/
│   ├── requirements.txt
│   └── requirements.lock.txt
├── docs/
│   └── architecture.md
├── .env.example
└── README.md
```

### Health trends

Open a completed assessment to view **Health over time**. The chart shows overall, performance, accessibility, and security scores across completed scans of the same normalized starting URL, in chronological order. Toggle individual series or expand the score table to open a historical report. One scan shows a baseline; scan the same URL again to build a trend. Trends use the latest 100 saved assessments. Lines break when scanner/scoring versions or evaluated check sets differ, and the table shows crawl coverage so partial scans are distinguishable.

## Accounts and private scan history

Sign in with Clerk to run scans and access your saved reports from another session or device. Scan reports, explanations, exports, comparisons, and trends are limited to the signed-in account. The API verifies Clerk session signatures, expiry, issuer, and authorized frontend origin before using the session's user ID.

For local development, set `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` in `frontend/.env.local` to your Clerk application's public key. Set `CLERK_ISSUER_URL` in the backend environment to that application's HTTPS Frontend API URL, and set `CLERK_AUTHORIZED_PARTIES` to `http://localhost:3000,http://127.0.0.1:3000`. Use matching Clerk instances in frontend and backend. No Clerk secret key is needed for this integration. Keep database passwords and other secrets out of Git.

For deployment, set the public key in Vercel and the issuer plus `CLERK_AUTHORIZED_PARTIES=https://site-scan-liard.vercel.app` in Render, then deploy both applications. The current Clerk instance is a development instance for capstone testing; use Clerk's production setup before a production launch.

On startup the database adds an indexed, nullable owner ID without deleting existing reports. Older shared reports have no verified owner and are excluded from account histories. Run a new scan after signing in; never assign legacy reports based only on a browser-supplied ID.

## Monitoring and alerts

Open **Monitoring** to scan up to five websites automatically, daily or weekly. The first scan starts immediately as a baseline, and scheduled scans appear in your history like any other.

A scheduled scan creates an alert when:

- a check that passed in the previous scan of that URL now fails. A slow page fetch alone does not alert because a single sample can vary. Inconclusive results, new checks, and scans from a different scanner version do not count as regressions.
- two scans in a row fail. The first failure is retried after 15 minutes and is not reported, so a brief outage stays quiet.
- a site that triggered a failure alert can be scanned again.

Alerts appear in the app with an unread count. To also send them by email, set `RESEND_API_KEY` and `NOTIFICATION_FROM_EMAIL`, then add this claim to your Clerk session token under **Sessions > Customize session token**:

```json
{ "email": "{{user.primary_email_address}}" }
```

The address is saved when a monitor is created, so it comes from the signed-in account rather than a form field. Without the key or claim, alerts stay in the app. A failed email is logged and the in-app alert remains.

The scheduler checks for due scans every minute inside the API process, so it needs the single-worker deployment described in `docs/deployment.md`. Due times are stored in the database: scans missed while the server was stopped or asleep start when it next runs. A scheduled scan interrupted by a restart is marked failed in your history and runs again 15 minutes after startup, without counting toward a failure alert.

Run backend tests with `cd backend && .venv/bin/python -m pytest -q`. Authentication tests cover invalid tokens, expiry, issuer and origin mismatches, account isolation, protected exports and explanations, and legacy migration. Frontend checks are `npm run build`, `npm test`, and `npm run format:check` from `frontend`.

### Run a monitored scan immediately

Select **Scan now** beside a monitored website to queue an assessment immediately, including for paused monitors. This keeps the existing schedule and pause state. Queued and running monitor scans disable the button; the API also rejects duplicate runs and enforces its queue limit. Results appear in Scan history, and monitor runs use the same regression, failure, and recovery alerts as scheduled assessments.

Monitor scans now retain their monitor ID. Comparisons use the previous successful run of that monitor, so ordinary manual assessments cannot suppress alerts. Existing reports remain saved; each existing monitor establishes a fresh baseline with its first run after this update. Scanner version 3.2 also keeps finding IDs stable across tracking parameters and trailing slashes, and redirect aliases no longer consume the page limit.

### Visual accessibility findings

New scans capture a bounded JPEG of each audited page’s 1280 × 900 browser viewport. In **See accessibility issues**, choose a page and select a numbered marker or element in the list to see its accessibility rule and suggested fix. The screenshot shows up to 60 visible violation markers. Findings below the viewport, hidden elements, and incomplete checks remain available in Assessment findings. Older reports need a new assessment to capture images. Screenshots are restricted to the report owner and loaded separately from report metadata.

### Partial browser audits

Browser navigation waits for the HTML to be ready, then allows up to four seconds for remaining resources. Slow images and third-party requests no longer discard usable rendered findings. Incomplete loads remain partial, and the dashboard labels evaluated-check scores as partial instead of assigning a reassuring letter grade. A 100 on evaluated checks does not establish that unaudited checks pass. Screenshot markers are measured before and after capture; moving layouts are omitted rather than returning misplaced markers. Scanner version 3.3 starts a new comparison baseline.

Rendered audits have a 60-second per-page budget within the website crawl limit. An initial screenshot is retained if later accessibility analysis times out; in that case the report explicitly leaves browser checks unverified and shows no confirmed markers.

Link checking and rendered accessibility audits run concurrently after the page HTML is validated. Pages still run sequentially, and both tasks are cleaned up if a scan fails or is cancelled. See [performance measurements](docs/performance.md) for the controlled benchmark, its limits, and reproduction instructions.

### Font adjustments

The Adjustments tab saves font size and typeface per account. Small, Default, Large, and Extra Large use 0.875×, 1×, 1.125×, and 1.25× text scaling. Workspace typography uses relative units, including headings, inputs, labels, and font shorthands. Code and URL text retain their monospace treatment. Redeploy the backend after adding preference fields so its schema migration and API match the frontend.
