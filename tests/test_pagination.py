import base64
import json
from urllib.parse import parse_qs, urlparse

import requests

import github_actions_tracing.main as gat_main

RUN_URL = "https://api.github.com/repos/o/r/actions/runs/1"
JOBS_URL = f"{RUN_URL}/jobs"

WORKFLOW = """
jobs:
  build:
    name: Build
  test:
    name: Test
    needs: [build]
"""


def _response(payload, link=None):
    response = requests.Response()
    response.status_code = 200
    response._content = json.dumps(payload).encode()
    if link:
        response.headers["Link"] = f'<{link}>; rel="next"'
    return response


def _pages(counts):
    """Build `counts[i]` jobs for page i, linked to the next page."""
    pages = []
    for page, count in enumerate(counts, start=1):
        payload = {
            "jobs": [
                {"id": (page * 1000) + i, "name": f"job-{page}-{i}", "status": "completed"}
                for i in range(count)
            ]
        }
        next_url = f"{JOBS_URL}?per_page=100&page={page + 1}" if page < len(counts) else None
        pages.append((f"{JOBS_URL}?per_page=100&page={page}", _response(payload, next_url)))
    pages_by_url = dict(pages)
    return pages_by_url


def _page_key(url):
    """Normalise a jobs URL to page N, however the caller spelled it."""
    page = parse_qs(urlparse(url).query).get("page", ["1"])[0]
    return f"{JOBS_URL}?per_page=100&page={page}"


def test_get_data_collects_jobs_from_every_page(monkeypatch):
    pages = _pages([100, 50])
    seen = []

    def fake_get(url, headers=None, **kwargs):
        seen.append(url)
        if url.startswith(f"{RUN_URL}?"):
            return _response({"head_sha": "abc123", "path": ".github/workflows/ci.yml"})
        if url.startswith(JOBS_URL):
            return pages[_page_key(url)]
        if "/contents/" in url:
            return _response({"content": base64.b64encode(WORKFLOW.encode()).decode()})
        raise AssertionError(f"unexpected request: {url}")

    monkeypatch.setattr(gat_main.requests, "get", fake_get)

    data = gat_main.get_data("https://github.com/o/r/actions/runs/1")

    assert len(data["jobs"]) == 150
    assert [job["id"] for job in data["jobs"]] == sorted(
        job["id"] for job in data["jobs"]
    )
    job_requests = [url for url in seen if url.startswith(JOBS_URL)]
    assert len(job_requests) == 2, job_requests


def test_get_data_handles_a_single_page(monkeypatch):
    pages = _pages([3])

    def fake_get(url, headers=None, **kwargs):
        if url.startswith(f"{RUN_URL}?"):
            return _response({"head_sha": "abc123", "path": ".github/workflows/ci.yml"})
        if url.startswith(JOBS_URL):
            return pages[_page_key(url)]
        if "/contents/" in url:
            return _response({"content": base64.b64encode(WORKFLOW.encode()).decode()})
        raise AssertionError(f"unexpected request: {url}")

    monkeypatch.setattr(gat_main.requests, "get", fake_get)

    data = gat_main.get_data("https://github.com/o/r/actions/runs/1")

    assert len(data["jobs"]) == 3
