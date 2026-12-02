# Scanner performance measurement

On December 2, 2026, link checking and rendered accessibility auditing were changed to run concurrently after the initial HTML response is validated. Pages still run sequentially, so this does not add simultaneous Chromium instances. HTTP, browser, resource, and crawl limits remain in place. If either stage raises an exception, or the scan is cancelled, both tasks are cancelled and awaited before the page exits.

## Controlled benchmark

The benchmark crawls three controlled HTML pages with real sandboxed Chromium, axe-core, and screenshots. Each uncached link request has a simulated 0.75-second response delay. This isolates the benefit of overlapping independent I/O. It does not measure public internet latency, Render performance, or the 20-page speed OKR.

| Measurement | Sequential baseline | Concurrent implementation |
| --- | --- | --- |
| Three run durations | 6.923, 6.164, 6.176 s | 4.259, 3.826, 3.817 s |
| Median wall time | 6.176 s | 3.826 s |
| Pages audited per run | 3 | 3 |
| Check results per run | 66 | 66 |
| Screenshots per run | 3 | 3 |
| Passed / failed / inconclusive / N/A | 27 / 18 / 0 / 21 | 27 / 18 / 0 / 21 |
| Category scores: performance / accessibility / security | 75 / 77 / 33 | 75 / 77 / 33 |

Median wall time decreased by 38.1%. Finding identity, status, severity, and order have the same SHA-256 signature in every run. This is not a general claim that every website will scan 38.1% faster. Actual gains depend on link and browser latency, and may be smaller when one phase dominates.

Raw measurements are saved in [the baseline](benchmarks/pipeline-before.json) and [the optimized run](benchmarks/pipeline-after.json). The baseline uses scanner code from commit `de9495a`; the benchmark and fixtures are otherwise identical. The benchmark uses Python 3.13.13 on the local development machine.

## Reproduce

Install the documented backend dependencies, axe-core, and sandbox-capable Chromium, then run from `backend`:

```sh
PLAYWRIGHT_BROWSERS_PATH=.browsers .venv/bin/python benchmarks/scan_pipeline.py --runs 3
```

Use the same browser installation and machine for comparisons. No account, database credentials, AI key, or external website is needed. Fixture HTTP responses are controlled in-process; the actual Chromium and axe analyses run normally. Run both versions without other browser tests competing for CPU.

## Regression checks

The backend suite now has 152 tests, including four new cases covering overlap, preserved findings, and cleanup when either phase fails or the parent is cancelled. All 152 passed locally with real Chromium. All nine frontend tests and the production frontend build also passed. Existing browser tests still verify affected-element coordinates, screenshots, loading screens, resource timeouts, and partial results.
