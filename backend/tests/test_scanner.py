import asyncio
import socket

import pytest

from scanner import (
    PublicResolver,
    ScanError,
    analyze,
    extract_links,
    public_ip,
    validate_url,
)


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost",
        "http://127.0.0.1",
        "http://10.0.0.1",
        "https://[::1]",
        "https://[::ffff:127.0.0.1]",
        "http://169.254.169.254/latest/meta-data",
        "http://224.0.0.1",
        "ftp://example.com",
        "https://user:pass@example.com",
        "https://example.com:8080",
        "https://test.local",
        "https://example.com\\@localhost",
        "https://example.com\n",
    ],
)
def test_rejects_unsafe_urls(url):
    if url.endswith("\n"):
        assert validate_url(url) == "https://example.com/"
    else:
        with pytest.raises(ScanError):
            validate_url(url)


def test_normalizes_public_url():
    assert validate_url("example.com/path#section") == "https://example.com/path"
    assert public_ip("8.8.8.8")
    assert not public_ip("100.64.0.1")


def test_resolver_blocks_mixed_public_private_answers(monkeypatch):
    async def run():
        loop = asyncio.get_running_loop()

        async def lookup(*args, **kwargs):
            return [
                (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", 443)),
                (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443)),
            ]

        monkeypatch.setattr(loop, "getaddrinfo", lookup)
        with pytest.raises(ScanError):
            await PublicResolver().resolve("example.com", 443)

    asyncio.run(run())


def test_known_issues_and_scores():
    report = analyze(
        "http://example.com",
        "http://example.com",
        500,
        {},
        '<html><img src="x"><input><title></title></html>',
        2000,
        400000,
        0,
    )
    assert report["score"] == 0
    assert len(report["checks"]) == 12
    assert all(check["status"] == "failed" for check in report["checks"])
    assert all(check["evidence"] and check["fix"] for check in report["checks"])


def test_clean_fixture_and_decorative_image():
    html = '<html lang="en"><title>Test page</title><img alt=""><label for="email">Email</label><input id="email"><label>Name<input></label><input aria-label="Search"><span id="a">Label</span><input aria-labelledby="a"></html>'
    headers = {
        "content-security-policy": "default-src 'self'",
        "strict-transport-security": "max-age=31536000; includeSubDomains",
        "x-content-type-options": "nosniff",
        "referrer-policy": "strict-origin-when-cross-origin",
    }
    report = analyze(
        "https://example.com", "https://example.com", 200, headers, html, 300, 1000, 1
    )
    assert report["score"] == 100
    assert all(value == 100 for value in report["scores"].values())
    assert all(check["status"] == "passed" for check in report["checks"])


def test_empty_labels_and_disabled_hsts_fail():
    html = '<html lang="en"><title>Test</title><label for="a"></label><input id="a"><input aria-labelledby="missing"></html>'
    report = analyze(
        "https://example.com",
        "https://example.com",
        200,
        {"strict-transport-security": "max-age=0", "x-content-type-options": "other"},
        html,
        10,
        100,
        0,
    )
    checks = {check["id"]: check for check in report["checks"]}
    assert checks["form-labels"]["status"] == "failed"
    assert checks["strict-transport-security"]["status"] == "failed"
    assert checks["x-content-type-options"]["status"] == "failed"


class FakeContent:
    def __init__(self, body):
        self.body = body

    async def iter_chunked(self, size):
        for offset in range(0, len(self.body), size):
            yield self.body[offset : offset + size]


class FakeResponse:
    def __init__(
        self,
        status=200,
        headers=None,
        body=b'<html lang="en"><title>Fixture</title></html>',
    ):
        self.status = status
        self.headers = headers if headers is not None else {"Content-Type": "text/html"}
        self.content = FakeContent(body)
        self.charset = "utf-8"
        self.url = "https://example.com/"

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        pass


def fake_session(monkeypatch, responses):
    import scanner

    requests = []

    class Client:
        def __init__(self, **kwargs):
            self.connector = kwargs["connector"]
            assert kwargs["trust_env"] is False

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            await self.connector.close()

        def get(self, url, **kwargs):
            assert kwargs["allow_redirects"] is False
            requests.append(url)
            if not responses:
                raise TimeoutError()
            return responses.pop(0)

    monkeypatch.setattr(scanner.aiohttp, "ClientSession", Client)
    return requests


def test_redirect_to_private_destination_never_requested(monkeypatch):
    from scanner import scan_page

    requests = fake_session(
        monkeypatch, [FakeResponse(302, {"Location": "http://127.0.0.1/admin"})]
    )
    with pytest.raises(ScanError, match="Private"):
        asyncio.run(scan_page("https://example.com"))
    assert requests == ["https://example.com/"]


def test_redirect_limit(monkeypatch):
    from scanner import scan_page

    requests = fake_session(
        monkeypatch, [FakeResponse(302, {"Location": "/again"}) for _ in range(6)]
    )
    with pytest.raises(ScanError, match="five redirects"):
        asyncio.run(scan_page("https://example.com"))
    assert len(requests) == 6


def test_html_size_limit(monkeypatch):
    import scanner

    monkeypatch.setattr(scanner, "MAX_BYTES", 8)
    fake_session(monkeypatch, [FakeResponse(body=b"x" * 20)])
    with pytest.raises(ScanError, match="2 MB"):
        asyncio.run(scanner.scan_page("https://example.com"))


def test_non_html_rejected(monkeypatch):
    from scanner import scan_page

    fake_session(
        monkeypatch, [FakeResponse(headers={"Content-Type": "application/json"})]
    )
    with pytest.raises(ScanError, match="HTML"):
        asyncio.run(scan_page("https://example.com"))


def test_timeout_is_actionable(monkeypatch):
    from scanner import scan_page

    fake_session(monkeypatch, [])
    with pytest.raises(ScanError, match="too long"):
        asyncio.run(scan_page("https://example.com"))


def test_bounded_fetch_returns_real_analysis(monkeypatch):
    from scanner import scan_page

    fake_session(monkeypatch, [FakeResponse()])
    report = asyncio.run(scan_page("https://example.com"))
    assert report["title"] == "Fixture"
    assert report["http_status"] == 200
    assert len(report["checks"]) == 22


def test_link_and_browser_audits_overlap_and_preserve_results(monkeypatch):
    import scanner
    from accessibility import unavailable

    fake_session(monkeypatch, [FakeResponse()])

    async def run():
        links_started = asyncio.Event()
        browser_started = asyncio.Event()

        async def links(*args, **kwargs):
            links_started.set()
            await browser_started.wait()
            return {"found": 1, "checked": 1, "broken": [{"url": "https://example.com/missing", "status": 404}], "unverified": 0}

        async def browser(url):
            browser_started.set()
            await links_started.wait()
            return {**unavailable("Fixture browser result"), "visual_audit": {"status": "completed", "highlights": []}}

        monkeypatch.setattr(scanner, "check_links", links)
        monkeypatch.setattr("accessibility.audit_page", browser)
        async with asyncio.timeout(1):
            report = await scanner.scan_page("https://example.com/")
        assert len(report["checks"]) == 22
        assert next(c for c in report["checks"] if c["id"] == "broken-links")["status"] == "failed"
        assert all(c["status"] == "inconclusive" for c in report["checks"] if c["id"].startswith("axe-"))
        assert report["visual_audit"]["status"] == "completed"
        assert report["scores"] == scanner.score_checks(report["checks"])[0]

    asyncio.run(run())


@pytest.mark.parametrize("failed_phase", ["links", "browser", None])
def test_parallel_audits_are_cleaned_up_on_failure_or_cancellation(monkeypatch, failed_phase):
    import scanner

    fake_session(monkeypatch, [FakeResponse()])

    async def run():
        started = {phase: asyncio.Event() for phase in ("links", "browser")}
        finished = set()

        async def phase(name):
            started[name].set()
            try:
                await started["browser" if name == "links" else "links"].wait()
                if failed_phase == name:
                    raise ScanError("Fixture phase failed")
                await asyncio.Event().wait()
            finally:
                finished.add(name)

        async def links(*args, **kwargs):
            return await phase("links")

        async def browser(*args, **kwargs):
            return await phase("browser")

        monkeypatch.setattr(scanner, "check_links", links)
        monkeypatch.setattr("accessibility.audit_page", browser)
        task = asyncio.create_task(scanner.scan_page("https://example.com/"))
        async with asyncio.timeout(1):
            await started["links"].wait()
            await started["browser"].wait()
            if failed_phase is None:
                task.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await task
            else:
                with pytest.raises(ScanError, match="Fixture phase failed"):
                    await task
        assert finished == {"links", "browser"}

    asyncio.run(run())


def test_https_downgrade_is_reported(monkeypatch):
    from scanner import scan_page

    fake_session(
        monkeypatch,
        [
            FakeResponse(302, {"Location": "http://example.com"}),
            FakeResponse(302, {"Location": "https://example.com"}),
            FakeResponse(),
        ],
    )
    report = asyncio.run(scan_page("https://example.com"))
    check = next(item for item in report["checks"] if item["id"] == "https")
    assert check["status"] == "failed"
    assert "stayed on HTTPS: no" in check["evidence"]


def test_extract_links_filters_and_dedupes():
    html = (
        '<a href="/about">A</a><a href="/about#team">B</a><a href="#top">C</a>'
        '<a href="mailto:x@example.com">D</a><a href="http://127.0.0.1/admin">E</a>'
        '<a href="https://other.example.org/page">F</a><a href="javascript:void(0)">G</a>'
    )
    assert extract_links(html, "https://example.com/") == [
        "https://example.com/about",
        "https://other.example.org/page",
    ]


def test_broken_links_check():
    args = (
        "https://example.com",
        "https://example.com",
        200,
        {},
        "<html></html>",
        100,
        100,
        0,
    )
    assert len(analyze(*args)["checks"]) == 12
    clean = analyze(
        *args, links={"found": 3, "checked": 3, "broken": [], "unverified": 0}
    )
    check = next(c for c in clean["checks"] if c["id"] == "broken-links")
    assert check["status"] == "passed" and check["category"] == "performance"
    report = analyze(
        *args,
        links={
            "found": 4,
            "checked": 3,
            "broken": [
                {"url": "https://example.com/gone", "status": 404},
                {"url": "https://example.com/error", "status": 500},
            ],
            "unverified": 1,
        },
    )
    check = next(c for c in report["checks"] if c["id"] == "broken-links")
    assert check["status"] == "failed"
    assert "2 broken" in check["evidence"] and "3 verified" in check["evidence"]
    assert "1 inconclusive" in check["evidence"]
    assert report["scores"]["performance"] < clean["scores"]["performance"]


@pytest.fixture(autouse=True)
def no_browser_in_scanner_unit_tests(monkeypatch):
    from accessibility import unavailable

    async def fake_audit(url):
        return unavailable("Browser phase mocked by unit test")

    monkeypatch.setattr("accessibility.audit_page", fake_audit)


def test_malformed_links_are_skipped_without_losing_valid_links():
    from scanner import extract_link_targets

    links, skipped = extract_link_targets(
        '<a href="http://[invalid">bad</a><a href="/working">good</a>',
        "https://example.com/",
    )
    assert links == ["https://example.com/working"]
    assert skipped == 1


def test_url_normalization():
    assert validate_url("HTTPS://EXAMPLE.COM:443#test") == "https://example.com/"
    assert validate_url("https://example.com/path/") != validate_url(
        "https://example.com/path"
    )
    assert (
        validate_url("https://example.com/?b=2&a=1") == "https://example.com/?b=2&a=1"
    )


def test_unverified_links_never_pass_or_earn_points():
    from scanner import score_checks

    args = (
        "https://example.com/",
        "https://example.com/",
        200,
        {},
        "<html></html>",
        100,
        100,
        0,
    )
    report = analyze(
        *args, links={"found": 20, "checked": 0, "broken": [], "unverified": 20}
    )
    link = next(c for c in report["checks"] if c["id"] == "broken-links")
    assert link["status"] == "inconclusive"
    _, score = score_checks([link])
    assert score is None
    assert score_checks([dict(link, status="not_applicable")])[1] is None
    assert score_checks([dict(link, status="failed"), link])[1] == 0


def test_no_links_not_applicable():
    r = analyze(
        "https://example.com/",
        "https://example.com/",
        200,
        {},
        "<html></html>",
        1,
        1,
        0,
        links={"found": 0, "checked": 0, "broken": [], "unverified": 0},
    )
    assert (
        next(c for c in r["checks"] if c["id"] == "broken-links")["status"]
        == "not_applicable"
    )


def test_link_cap_preserves_discovered_count(monkeypatch):
    import scanner

    fake_session(monkeypatch, [])

    async def success(client, url):
        return 200

    monkeypatch.setattr(scanner, "check_link", success)
    report = asyncio.run(
        scanner.check_links([f"https://example.com/{i}" for i in range(25)])
    )
    assert report["found"] == 25 and report["checked"] == 20 and report["skipped"] == 5


def test_link_timeouts_cancel_tasks(monkeypatch):
    import scanner

    fake_session(monkeypatch, [])
    cancelled = []

    async def slow(client, url):
        try:
            await asyncio.sleep(5)
        finally:
            cancelled.append(url)

    monkeypatch.setattr(scanner, "check_link", slow)
    report = asyncio.run(scanner.check_links(["https://example.com/a"], budget=0.01))
    assert report["unverified"] == 1 and report["broken"] == []
    assert cancelled == ["https://example.com/a"]


@pytest.mark.parametrize("status", [401, 403, 408, 429])
def test_access_and_rate_limits_are_inconclusive(status, monkeypatch):
    import scanner

    fake_session(monkeypatch, [FakeResponse(status)])

    async def run():
        async with scanner.aiohttp.ClientSession(
            connector=scanner.aiohttp.TCPConnector(), trust_env=False
        ) as client:
            return await scanner.check_link(client, "https://example.com/")

    assert asyncio.run(run()) is None


def test_crawl_rejects_external_page_before_request():
    from scanner import scan_page

    with pytest.raises(ScanError, match="Redirect leaves"):
        asyncio.run(
            scan_page("https://other.example/", allowed_origin=("https", "example.com"))
        )


def checks_for(html, headers=None):
    report = analyze(
        "https://example.com/",
        "https://example.com/",
        200,
        headers or {},
        html,
        10,
        100,
        0,
    )
    return {check["id"]: check for check in report["checks"]}


def test_policies_set_by_meta_tags_are_recognized():
    html = (
        '<html><head><meta http-equiv="Content-Security-Policy" content="default-src \'self\'">'
        '<meta name="referrer" content="no-referrer"></head></html>'
    )
    checks = checks_for(html)
    assert checks["content-security-policy"]["status"] == "passed"
    assert "meta tag" in checks["content-security-policy"]["evidence"]
    assert checks["referrer-policy"]["status"] == "passed"


def test_meta_policy_outside_head_or_empty_does_not_count():
    html = '<html><head><meta name="referrer" content=""></head><body><meta http-equiv="content-security-policy" content="default-src *"></body></html>'
    checks = checks_for(html)
    assert checks["content-security-policy"]["status"] == "failed"
    assert checks["referrer-policy"]["status"] == "failed"


def test_images_hidden_or_named_without_alt_pass():
    html = '<span id="n">Chart</span><img role="presentation"><img aria-hidden="true"><img aria-label="Logo"><img aria-labelledby="n"><img hidden>'
    assert checks_for(html)["image-alt"]["status"] == "passed"
    assert checks_for('<img aria-labelledby="missing">')["image-alt"]["status"] == "failed"


def test_label_without_for_does_not_label_other_controls():
    html = '<label>Name <input></label><input>'
    check = checks_for(html)["form-labels"]
    assert check["status"] == "failed" and check["evidence"].startswith("1 of 2")


def test_title_attribute_names_control_and_hidden_controls_are_ignored():
    html = '<input title="Search"><input hidden>'
    assert checks_for(html)["form-labels"]["status"] == "passed"


def test_svg_title_is_not_the_page_title():
    assert checks_for("<svg><title>Icon</title></svg>")["page-title"]["status"] == "failed"


@pytest.mark.parametrize(
    "status,error,message",
    [(403, "PageSkipped", "refused"), (429, "ScanError", "rate limiting"), (503, "ScanError", "unavailable")],
)
def test_block_pages_are_not_scored(status, error, message, monkeypatch):
    import scanner

    fake_session(monkeypatch, [FakeResponse(status)])
    with pytest.raises(ScanError, match=message) as caught:
        asyncio.run(scanner.scan_page("https://example.com"))
    assert type(caught.value).__name__ == error


def run_check_link(url="https://example.com/"):
    import scanner

    async def run():
        async with scanner.aiohttp.ClientSession(
            connector=scanner.aiohttp.TCPConnector(), trust_env=False
        ) as client:
            return await scanner.check_link(client, url)

    return asyncio.run(run())


def test_transient_server_error_is_retried(monkeypatch):
    import scanner

    monkeypatch.setattr(scanner, "LINK_RETRY_SECONDS", 0)
    requests = fake_session(monkeypatch, [FakeResponse(500), FakeResponse(200)])
    assert run_check_link() == 200
    assert len(requests) == 2


def test_persistent_server_error_stays_broken(monkeypatch):
    import scanner

    monkeypatch.setattr(scanner, "LINK_RETRY_SECONDS", 0)
    fake_session(monkeypatch, [FakeResponse(500), FakeResponse(500)])
    assert run_check_link() == 500


@pytest.mark.parametrize("status", [503, 999])
def test_unavailable_and_nonstandard_links_are_inconclusive(status, monkeypatch):
    fake_session(monkeypatch, [FakeResponse(status)])
    assert run_check_link() is None


def test_link_cache_reuses_verdicts_and_extends_coverage(monkeypatch):
    import scanner

    fake_session(monkeypatch, [])
    calls = []

    async def success(client, url):
        calls.append(url)
        return 404 if url.endswith("/0") else 200

    monkeypatch.setattr(scanner, "check_link", success)
    links = [f"https://example.com/{i}" for i in range(25)]
    cache = {}
    first = asyncio.run(scanner.check_links(links, cache=cache))
    assert first["checked"] == 20 and first["skipped"] == 5
    second = asyncio.run(scanner.check_links(links, cache=cache))
    assert second["checked"] == 25 and second["skipped"] == 0
    assert len(calls) == 25 and len(second["broken"]) == 1
