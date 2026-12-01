# Site Scan: proposal compared with implementation

Reviewed against the repository on December 1, 2026. Implemented functionality and measured success criteria are separate claims.

## Objective

Help developers identify and evaluate a website's performance, accessibility, and security through automated, non-intrusive checks.

## Before / after

| Phase | Original proposal | Current implementation | Qualification |
| --- | --- | --- | --- |
| MVP | Accept a URL, crawl internal pages, deduplicate URLs, record responses, and show scored findings. | Same-origin breadth-first crawling, up to 20 page attempts; 13 static/link checks and 9 selected axe-core rules; page URLs, severity, evidence, remediation, category and overall scores. | Four-minute crawl budget; public HTML pages only. Skipped, failed, duplicate, and completed pages are distinguished. Incomplete checks do not count as passes. |
| Main build | Performance and accessibility findings, suggested fixes, saved reports, comparisons, and LLM summaries. | HTML fetch measurements; static and rendered accessibility; private PostgreSQL reports associated with Clerk accounts; version-aware new/resolved/unchanged checks; Gemini explanations with deterministic fallback. | HTML fetch duration is not Core Web Vitals. AI does not detect issues or assign scores. Gemini requires backend configuration; otherwise the explanation uses saved findings and rules. |
| Stretch | Health trends, proactive notifications, autonomous scans. | Overall/category trend charts; in-app issue/failure/recovery alerts; daily/weekly monitoring for up to five websites per account; Scan now, pause, and removal. | Scheduling runs in the API process. Render Free sleep delays due scans until wake-up. Resend email delivery is optional and requires configuration. |

Additional work includes deployment to Vercel and Render with Neon PostgreSQL, account authentication, private screenshots with bounded visual issue markers, JSON export, printable PDF reports, scan deletion, letter grades, theme/font preferences, and GitHub Actions.

## Original quantitative key results

| Target | Available evidence | Defensible conclusion |
| --- | --- | --- |
| Detect at least 80% of issues on controlled websites. | Controlled fixtures and automated regressions test known issues and corrected versions. | Not yet established as an aggregate recall measurement. Passing automated tests is not an 80% issue-detection measurement. |
| Audit 20 pages within 60 seconds. | The crawler allows 20 attempts and a 240-second overall budget; browser audits have a 60-second per-page budget. Earlier deployed VT runs reached the overall time limit. | The page limit is implemented; the 60-second performance target has not been demonstrated. A configured timeout is not measured elapsed time. |
| Crawl 90% of reachable internal pages on controlled websites. | Tests cover deduplication, origin restrictions, skips, page limits, nested discovery, and partial results. | Not yet established against a known complete inventory of eligible pages. Websites above the page cap cannot be assessed using the whole-site denominator. |
| 90% of users identify the highest-priority issue and affected page. | Findings show severity, source URL, evidence, and fixes; screenshots can show affected visible elements. | The supporting interface is implemented. No measured user-study success rate is established in this repository. |

Do not claim all four numeric targets were achieved without the corresponding benchmark or user-study results.

## Metrics already collected

- Overall and category scores; scanner/scoring versions; score changes and histories for comparable scans.
- Checks passed, failed, inconclusive, and not applicable; severity, category, affected page, affected-element counts, and suggested fixes.
- Starting-page HTTP status, final URL, redirect count, HTML fetch duration in milliseconds, and decoded HTML size in bytes.
- Broken, verified, skipped, and inconclusive link counts, plus link-level responses in saved findings.
- Crawl attempts, completed pages, discovered pages remaining in the queue, timeout state, and page-level completed/skipped/failed/duplicate results.
- Scan creation timestamps, queued/running/completed/failed status, failure reasons, monitoring frequency/next due time, consecutive monitoring failures, notification types, and unread status.

Some operational summaries, such as scan success rate or alerts per website, can be calculated from stored records but do not currently have a dedicated analytics dashboard.

## Metrics worth tracking in hindsight

1. **Detection quality:** label a controlled issue inventory and record true positives, false positives, and false negatives per check. Compute recall and precision with explicit denominators.
2. **Complete scan latency:** store queued, started, and finished timestamps. Separate queue wait from scanning, record audited-page counts, and report median and 95th-percentile duration in a documented hosting environment.
3. **Crawl coverage:** compare audited eligible pages with a known test-site inventory, distinguishing intentional origin/file restrictions from missed pages and timeouts.
4. **User task success:** measure whether participants identify the highest-severity finding and its page without assistance, plus time to identify and fix an issue.
5. **Hosted reliability:** browser-audit completion and screenshot availability rates, schedule delay after sleep, API availability, and notification delivery success.
6. **AI usefulness:** explanation fallback rate, latency, quota/cost, and user ratings of suggested fixes. Keep generated explanations separate from deterministic detection quality.

## Architecture differences from the proposal

The proposed technologies largely match the build: Next.js/React/TypeScript, REST, FastAPI/Python, and PostgreSQL. Clerk supplies identity; the backend verifies its signed tokens before using the owner ID. Detailed scan results are stored as JSON inside scan rows, while monitoring, notifications, and preferences have relational tables. Redis and separate durable workers were proposed but are not implemented: bounded jobs and scheduling run inside a single API process. A process restart interrupts active work; completed reports persist in PostgreSQL.

## Presentation-ready answers

**What can you track, and what would you have tracked in hindsight?**

“We track website scores, findings by severity and affected page, broken links, HTML response time and size, crawl coverage, and changes across saved scans. In hindsight, I would have collected formal detection-accuracy benchmarks, complete scan timings, and user-task success rates earlier. Those would let us measure our original OKRs rather than only demonstrate that the features work.”

**How did the three phases compare with the proposal?**

“Our MVP became a working URL-to-report workflow with multi-page crawling, basic checks, and a scored dashboard. The main build added private saved histories, comparisons, rendered accessibility, and AI explanations. We also implemented the three stretch features: trend graphs, notifications, and scheduled monitoring. The main remaining gap is quantitative validation, especially the 20-pages-in-60-seconds target and the user-study percentages.”

## Red commit status

The X on commit 0bd4edc indicates a failed GitHub Actions workflow, not a failed Git push. Its backend job had nine failing preference assertions because the expected response omitted the new font fields. Fixing this requires a new commit with updated expectations and meaningful font validation/persistence tests. The historical commit may keep its red result; the current branch should show the passing checks on the correction commit.
