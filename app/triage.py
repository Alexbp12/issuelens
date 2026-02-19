from __future__ import annotations

import datetime as dt
from collections import Counter
from typing import Any

ISO = "%Y-%m-%dT%H:%M:%SZ"


def _parse(ts: str) -> dt.datetime:
    return dt.datetime.strptime(ts, ISO).replace(tzinfo=dt.timezone.utc)


def compute_issue_stats(issues: list[dict[str, Any]], *, now: dt.datetime | None = None) -> dict[str, Any]:
    now = now or dt.datetime.now(dt.timezone.utc)

    # GitHub "issues" endpoint includes PRs; filter those out
    pure = [i for i in issues if "pull_request" not in i]

    ages_days = []
    stale_30 = []
    stale_90 = []
    unlabeled = []
    no_assignees = []

    label_counter: Counter[str] = Counter()

    for it in pure:
        updated = _parse(it["updated_at"])
        days = int((now - updated).total_seconds() // 86400)
        ages_days.append(days)

        labels = [l["name"] for l in it.get("labels", [])]
        if not labels:
            unlabeled.append(it)
        else:
            label_counter.update(labels)

        if not it.get("assignees"):
            no_assignees.append(it)

        if days >= 30:
            stale_30.append(it)
        if days >= 90:
            stale_90.append(it)

    def pick_candidates(label_names: set[str], *, max_n: int = 20) -> list[dict[str, Any]]:
        out = []
        for it in pure:
            labels = {l["name"].lower() for l in it.get("labels", [])}
            if labels & {n.lower() for n in label_names}:
                out.append(it)
        # prioritize least recently updated (larger days)
        out.sort(key=lambda x: x["updated_at"])
        return out[:max_n]

    good_first = pick_candidates({"good first issue", "good-first-issue", "beginner"}, max_n=25)
    needs_repro = pick_candidates({"needs repro", "needs reproduction", "needs info", "needs more info"}, max_n=25)

    ages_days_sorted = sorted(ages_days)
    median_age = ages_days_sorted[len(ages_days_sorted) // 2] if ages_days_sorted else 0

    return {
        "counts": {
            "open_issues": len(pure),
            "stale_30": len(stale_30),
            "stale_90": len(stale_90),
            "unlabeled": len(unlabeled),
            "unassigned": len(no_assignees),
        },
        "median_days_since_update": median_age,
        "top_labels": [{"name": k, "count": v} for k, v in label_counter.most_common(12)],
        "lists": {
            "good_first": _compact(good_first),
            "needs_repro": _compact(needs_repro),
            "stale_90": _compact(stale_90[:25]),
            "unlabeled": _compact(unlabeled[:25]),
        },
        "triage_checklist": [
            "Confirm issue is not a question/support request → redirect to Discussions if needed",
            "Check for duplicates (same error message / stacktrace / screenshot)",
            "If missing repro, request: version, OS, minimal repro repo, expected vs actual",
            "If confirmed bug: add labels (bug/area), assign milestone, and add owner if known",
            "If stale >30d with no response: add `stale` label and a final ping",
            "If stale >90d: close with a short reason and invite reopen with repro",
        ],
    }


def _compact(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for it in items:
        out.append(
            {
                "number": it.get("number"),
                "title": it.get("title"),
                "url": it.get("html_url"),
                "updated_at": it.get("updated_at"),
                "labels": [l["name"] for l in it.get("labels", [])],
                "comments": it.get("comments"),
            }
        )
    return out
