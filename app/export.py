from __future__ import annotations

import datetime as dt
from typing import Any


def to_markdown(owner: str, repo: str, *, state: str, pages: int, stats: dict[str, Any], fetched_at: dt.datetime) -> str:
    c = stats["counts"]

    def md_list(items: list[dict[str, Any]]) -> str:
        if not items:
            return "- (none)"
        lines = []
        for it in items:
            lines.append(f"- [#{it['number']}]({it['url']}) — {it['title']}")
        return "\n".join(lines)

    top_labels = stats.get("top_labels", [])
    top_labels_md = "\n".join([f"- {l['name']}: {l['count']}" for l in top_labels]) or "- (none)"

    return "\n".join(
        [
            f"# IssueLens triage report — {owner}/{repo}",
            "",
            f"- Fetched: {fetched_at.strftime('%Y-%m-%d %H:%M UTC')}",
            f"- State: {state}",
            f"- Pages scanned: {pages} (<= {pages*100} items incl PRs)",
            "",
            "## Snapshot",  # KPIs
            "",
            f"- Open issues (excluding PRs): **{c['open_issues']}**",
            f"- Unlabeled: **{c['unlabeled']}**",
            f"- Unassigned: **{c['unassigned']}**",
            f"- Stale 30d+: **{c['stale_30']}**",
            f"- Stale 90d+: **{c['stale_90']}**",
            f"- Median days since update: **{stats['median_days_since_update']}**",
            "",
            "## Top labels",  # common themes
            "",
            top_labels_md,
            "",
            "## Good first issues (heuristic)",
            "",
            md_list(stats["lists"]["good_first"]),
            "",
            "## Needs repro / needs info (heuristic)",
            "",
            md_list(stats["lists"]["needs_repro"]),
            "",
            "## Stale 90d+ (first 25)",
            "",
            md_list(stats["lists"]["stale_90"]),
            "",
            "## Triage checklist",  # suggested workflow
            "",
            "\n".join([f"- {x}" for x in stats["triage_checklist"]]),
            "",
        ]
    )
