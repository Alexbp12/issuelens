from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Any, Optional

import httpx

from .db import cache_get, cache_put

GITHUB_API = "https://api.github.com"


@dataclass
class GitHubResponse:
    status_code: int
    json: Any
    headers: dict[str, str]
    from_cache: bool


def _headers() -> dict[str, str]:
    h = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "IssueLens (+https://github.com/mibragimov)",
    }
    token = os.getenv("GITHUB_TOKEN")
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def _cache_key(url: str, params: dict[str, Any]) -> str:
    # stable, deterministic ordering
    parts = [url] + [f"{k}={params[k]}" for k in sorted(params.keys())]
    return "|".join(parts)


def get_json(url: str, *, params: Optional[dict[str, Any]] = None, ttl_seconds: int = 300) -> GitHubResponse:
    params = params or {}
    key = _cache_key(url, params)

    hit = cache_get(key)
    now = int(time.time())
    if hit and now - hit.fetched_at <= ttl_seconds:
        return GitHubResponse(hit.status, hit.body, {"etag": hit.etag or ""}, True)

    headers = _headers()
    if hit and hit.etag:
        headers["If-None-Match"] = hit.etag

    with httpx.Client(timeout=20) as client:
        r = client.get(url, params=params, headers=headers)

    if r.status_code == 304 and hit:
        # refresh timestamp but keep body
        cache_put(key, status=hit.status, body=hit.body, etag=hit.etag)
        return GitHubResponse(hit.status, hit.body, dict(r.headers), True)

    body = r.json()
    cache_put(key, status=r.status_code, body=body, etag=r.headers.get("ETag"))
    return GitHubResponse(r.status_code, body, dict(r.headers), False)


def list_issues(owner: str, repo: str, *, state: str = "open", per_page: int = 100, page: int = 1) -> GitHubResponse:
    return get_json(
        f"{GITHUB_API}/repos/{owner}/{repo}/issues",
        params={
            "state": state,
            "per_page": per_page,
            "page": page,
            "sort": "updated",
            "direction": "desc",
        },
        ttl_seconds=120,
    )


def get_repo(owner: str, repo: str) -> GitHubResponse:
    return get_json(f"{GITHUB_API}/repos/{owner}/{repo}", ttl_seconds=600)
