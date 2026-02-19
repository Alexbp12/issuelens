from __future__ import annotations

import datetime as dt
import re
from typing import Any

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from pathlib import Path

from .db import init_db
from .github import get_repo, list_issues
from .triage import compute_issue_stats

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
def repo_page(request: Request, owner: str, name: str):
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

    # fetch first 2 pages (up to 200 issues) for a useful MVP snapshot
    pages: list[dict[str, Any]] = []
    from_cache = True
    fetched_at = dt.datetime.now(dt.timezone.utc)

    for p in (1, 2):
        ir = list_issues(owner, name, state="open", per_page=100, page=p)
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
        pages.extend(ir.json)

    stats = compute_issue_stats(pages)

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
        },
    )


@app.get("/api/repo/{owner}/{name}")
def repo_api(owner: str, name: str):
    rr = get_repo(owner, name)
    if rr.status_code != 200:
        return JSONResponse({"error": "repo_fetch_failed", "status": rr.status_code, "body": rr.json}, status_code=400)

    pages: list[dict[str, Any]] = []
    for p in (1, 2):
        ir = list_issues(owner, name, state="open", per_page=100, page=p)
        if ir.status_code != 200:
            return JSONResponse(
                {"error": "issues_fetch_failed", "status": ir.status_code, "body": ir.json},
                status_code=400,
            )
        pages.extend(ir.json)

    stats = compute_issue_stats(pages)
    return {"repo": rr.json, "stats": stats, "sample_size": len(pages)}
