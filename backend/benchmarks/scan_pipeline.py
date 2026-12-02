import argparse
import asyncio
import hashlib
import json
import platform
import statistics
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import accessibility
import crawler
import scanner


def document(url):
    name = url.rstrip('/').rsplit('/', 1)[-1]
    return (
        '<!doctype html><html lang="en"><head><title>Pipeline fixture</title>'
        '</head><body><main><h1>Scanner benchmark</h1><button id="unnamed"></button>'
        '<a href="/">Home</a><a href="/about">About</a><a href="/contact">Contact</a>'
        f'<a href="https://links.example/{name}">Missing resource</a>'
        '</main></body></html>'
    ).encode()


class Content:
    def __init__(self, data):
        self.data = data

    async def iter_chunked(self, size):
        yield self.data


class Response:
    def __init__(self, url, delay):
        self.url = url
        self.delay = delay
        self.status = 404 if url.startswith('https://links.example/') else 200
        self.headers = {'Content-Type': 'text/html'}
        self.charset = 'utf-8'
        self.content = Content(document(url))

    async def __aenter__(self):
        await asyncio.sleep(self.delay)
        return self

    async def __aexit__(self, *args):
        pass


async def measure(delay):
    class Client:
        def __init__(self, **kwargs):
            self.connector = kwargs['connector']
            self.delay = delay if 'link check' in kwargs['headers']['User-Agent'] else 0

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            await self.connector.close()

        def get(self, url, **kwargs):
            return Response(url, self.delay)

    async def fixture_resource(self, url):
        if not url.startswith('https://fixture.example/'):
            raise scanner.ScanError('Only fixture resources are allowed')
        return 200, {'Content-Type': 'text/html'}, document(url)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(scanner.aiohttp, 'ClientSession', Client)
        patch.setattr(accessibility.SafeResources, 'fetch', fixture_resource)
        start = time.perf_counter()
        result = await crawler.scan_website('https://fixture.example/')
        seconds = time.perf_counter() - start
    assert result['crawl']['completed'] == 3, result['crawl']
    assert result['rendered_accessibility']['status'] == 'completed', result['rendered_accessibility']
    assert all(p['visual_audit']['status'] == 'completed' for p in result['pages'])
    checks = [(c['page_url'], c['rule_id'], c['status'], c['severity']) for c in result['checks']]
    signature = hashlib.sha256(json.dumps(checks).encode()).hexdigest()
    return {'seconds': round(seconds, 3), 'pages': 3, 'checks': len(checks),
            'coverage': result['coverage'], 'scores': result['scores'],
            'screenshots': 3, 'finding_signature': signature}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--runs', type=int, default=3)
    parser.add_argument('--link-delay', type=float, default=0.75)
    args = parser.parse_args()
    if args.runs < 1 or args.link_delay < 0:
        parser.error('runs must be positive and link-delay must be nonnegative')
    samples = [asyncio.run(measure(args.link_delay)) for _ in range(args.runs)]
    print(json.dumps({'scope': 'Three controlled HTML pages, simulated link latency, real sandboxed Chromium and axe-core. Not a live-site or Render benchmark.',
                      'python': platform.python_version(), 'link_delay_seconds': args.link_delay,
                      'median_seconds': round(statistics.median(s['seconds'] for s in samples), 3),
                      'samples': samples}, indent=2))
