from __future__ import annotations

import datetime as dt
import re
from typing import Any

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, PlainTextResponse
from fastapi.templating import Jinja2Templates

from pathlib import Path

from .db import init_db, repo_stats_get, repo_stats_put
from .github import get_repo, list_issues
from .triage import compute_issue_stats
from .export import to_markdown

app = FastAPI(title="IssueLens")
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent / "templates"))

REPO_RE = re.compile(r"^(?P<owner>[A-Za-z0-9_.-]+)/(?P<repo>[A-Za-z0-9_.-]+)$")
URL_RE = re.compile(r"github\.com/(?P<owner>[A-Za-z0-9_.-]+)/(?P<repo>[A-Za-z0-9_.-]+)")


@app.on_event("startup")
def _startup() -> None:
    init_db()


def _parse_repo(inp: str) -> tuple[str, str] | None:
    inp = inp.strip()
    m = REPO_RE.match(inp)
    if m:
        return m.group("owner"), m.group("repo")
    m = URL_RE.search(inp)
    if m:
        return m.group("owner"), m.group("repo")
    return None


@app.get("/", response_class=HTMLResponse)
def index(request: Request, error: str | None = None):
    return templates.TemplateResponse("index.html", {"request": request, "error": error})


@app.post("/open")
def open_repo(repo: str = Form(...)):
    parsed = _parse_repo(repo)
    if not parsed:
        return RedirectResponse(url="/?error=Invalid%20repo%20format", status_code=303)
    owner, name = parsed
    return RedirectResponse(url=f"/repo/{owner}/{name}", status_code=303)


@app.get("/repo/{owner}/{name}", response_class=HTMLResponse)
def repo_page(request: Request, owner: str, name: str, pages: int = 2, state: str = "open"):
    pages = max(1, min(int(pages), 5))
    state = state if state in {"open", "closed"} else "open"

    rr = get_repo(owner, name)
    if rr.status_code != 200:
        return templates.TemplateResponse(
            "index.html",
            {
                "request": request,
                "error": f"GitHub API error ({rr.status_code}). Try again later or set GITHUB_TOKEN.",
            },
            status_code=400,
        )

    cache_key = f"{owner}/{name}|state={state}|pages={pages}"
    cached = repo_stats_get(cache_key)

    fetched_at = dt.datetime.now(dt.timezone.utc)
    rate_remaining = None
    if cached and fetched_at.timestamp() - cached.get("computed_at", 0) <= 300:
        stats = cached
        from_cache = True
    else:
        # fetch up to N pages (each up to 100)
        items: list[dict[str, Any]] = []
        from_cache = True

        for p in range(1, pages + 1):
            ir = list_issues(owner, name, state=state, per_page=100, page=p)
            if ir.status_code != 200:
                return templates.TemplateResponse(
                    "index.html",
                    {
                        "request": request,
                        "error": f"GitHub Issues API error ({ir.status_code}). Try again later or set GITHUB_TOKEN.",
                    },
                    status_code=400,
                )
            if not ir.from_cache:
                from_cache = False
            # capture rate-limit header when available
            rate_remaining = ir.headers.get("X-RateLimit-Remaining") or ir.headers.get("x-ratelimit-remaining")
            items.extend(ir.json)

        stats = compute_issue_stats(items)
        repo_stats_put(cache_key, stats)

    return templates.TemplateResponse(
        "repo.html",
        {
            "request": request,
            "repo": rr.json,
            "owner": owner,
            "name": name,
            "stats": stats,
            "from_cache": from_cache,
            "fetched_human": fetched_at.strftime("%Y-%m-%d %H:%M UTC"),
            "pages": pages,
            "state": state,
            "rate_remaining": rate_remaining,
        },
    )


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/export/{owner}/{name}")
def export(owner: str, name: str, pages: int = 2, state: str = "open"):
    pages = max(1, min(int(pages), 5))
    state = state if state in {"open", "closed"} else "open"

    rr = get_repo(owner, name)
    if rr.status_code != 200:
        return PlainTextResponse(f"repo_fetch_failed ({rr.status_code})", status_code=400)

    cache_key = f"{owner}/{name}|state={state}|pages={pages}"
    cached = repo_stats_get(cache_key)

    if cached and dt.datetime.now(dt.timezone.utc).timestamp() - cached.get("computed_at", 0) <= 300:
        stats = cached
    else:
        items: list[dict[str, Any]] = []
        for p in range(1, pages + 1):
            ir = list_issues(owner, name, state=state, per_page=100, page=p)
            if ir.status_code != 200:
                return PlainTextResponse(f"issues_fetch_failed ({ir.status_code})", status_code=400)
            items.extend(ir.json)

        stats = compute_issue_stats(items)
        repo_stats_put(cache_key, stats)

    md = to_markdown(owner, name, state=state, pages=pages, stats=stats, fetched_at=dt.datetime.now(dt.timezone.utc))
    return PlainTextResponse(md, media_type="text/markdown")


@app.get("/api/repo/{owner}/{name}")
def repo_api(owner: str, name: str, pages: int = 2, state: str = "open"):
    pages = max(1, min(int(pages), 5))
    state = state if state in {"open", "closed"} else "open"

    rr = get_repo(owner, name)
    if rr.status_code != 200:
        return JSONResponse({"error": "repo_fetch_failed", "status": rr.status_code, "body": rr.json}, status_code=400)

    cache_key = f"{owner}/{name}|state={state}|pages={pages}"
    cached = repo_stats_get(cache_key)

    if cached and dt.datetime.now(dt.timezone.utc).timestamp() - cached.get("computed_at", 0) <= 300:
        stats = cached
        sample_size = None
        stats_cache = True
    else:
        items: list[dict[str, Any]] = []
        for p in range(1, pages + 1):
            ir = list_issues(owner, name, state=state, per_page=100, page=p)
            if ir.status_code != 200:
                return JSONResponse(
                    {"error": "issues_fetch_failed", "status": ir.status_code, "body": ir.json},
                    status_code=400,
                )
            items.extend(ir.json)

        stats = compute_issue_stats(items)
        repo_stats_put(cache_key, stats)
        sample_size = len(items)
        stats_cache = False

    return {"repo": rr.json, "stats": stats, "sample_size": sample_size, "pages": pages, "state": state, "stats_cache": stats_cache}
