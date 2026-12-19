#!/usr/bin/env python3
"""Fetch live GitHub PR statuses and render per-row light/dark SVG cards.

Zero third-party dependencies (Python 3.9+ stdlib only).
Usage:
  python scripts/update_oss_cards.py          # fetch live status via GitHub API
  python scripts/update_oss_cards.py --offline  # render using fallback defaults
"""

from __future__ import annotations

import argparse
import html
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

ASSETS_DIR = Path("assets")

# Status palette aligned with the pink-blue profile theme
COLORS = {
    "dark": {
        "bg": "#0D1117",
        "border": "#30363D",
        "title": "#F0F6FC",
        "subtitle": "#8B949E",
        "pill_bg": "#161B22",
        "pill_border": "#30363D",
        "pill_text": "#C9D1D9",
        "status": {
            "Open": ("#60A5FA", "#60A5FA", "#93C5FD", 0.16),
            "Merged": ("#F472B6", "#F472B6", "#F9A8D4", 0.16),
            "Answered": ("#F472B6", "#F472B6", "#F9A8D4", 0.16),
            "Closed": ("#94A3B8", "#94A3B8", "#CBD5E1", 0.14),
        },
    },
    "light": {
        "bg": "#FFFFFF",
        "border": "#E2E8F0",
        "title": "#0F172A",
        "subtitle": "#64748B",
        "pill_bg": "#F8FAFC",
        "pill_border": "#E2E8F0",
        "pill_text": "#475569",
        "status": {
            "Open": ("#3B82F6", "#60A5FA", "#2563EB", 0.14),
            "Merged": ("#EC4899", "#F472B6", "#DB2777", 0.14),
            "Answered": ("#EC4899", "#F472B6", "#DB2777", 0.14),
            "Closed": ("#64748B", "#94A3B8", "#475569", 0.12),
        },
    },
}

ITEMS = [
    {
        "slug": "oss-tau2-bench",
        "repo": "sierra-research/tau2-bench",
        "badge": "PR #899, #901",
        "summary": "Fix empty-result and infrastructure-failure handling in agent metrics",
        "kind": "prs",
        "numbers": [899, 901],
        "default_status": "Open",
    },
    {
        "slug": "oss-ragas",
        "repo": "vibrantlabsai/ragas",
        "badge": "PR #3265",
        "summary": "Reject non-binary judgments in ContextRecall and ContextPrecision",
        "kind": "prs",
        "numbers": [3265],
        "default_status": "Open",
    },
    {
        "slug": "oss-ragflow",
        "repo": "infiniflow/ragflow",
        "badge": "Discussion",
        "summary": "Citation handling on regenerated answers",
        "kind": "discussion",
        "numbers": [],
        "default_status": "Answered",
    },
]


def fetch_pr_state(repo: str, number: int, token: str | None) -> str:
    url = f"https://api.github.com/repos/{repo}/pulls/{number}"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "IMaLLinn-profile-card-updater",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    if data.get("merged"):
        return "Merged"
    if data.get("state") == "open":
        return "Open"
    return "Closed"


def resolve_status(item: dict, token: str | None, offline: bool) -> str:
    if offline or item["kind"] != "prs" or not item["numbers"]:
        return item["default_status"]

    states: list[str] = []
    for num in item["numbers"]:
        try:
            states.append(fetch_pr_state(item["repo"], num, token))
        except (urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError) as exc:
            print(f"[warn] Failed to fetch {item['repo']}#{num}: {exc}")
            return item["default_status"]

    # Priority: Open > Merged > Closed
    if "Open" in states:
        return "Open"
    if "Merged" in states:
        return "Merged"
    return "Closed"


def approx_text_width(text: str, char_px: float = 6.9) -> int:
    return int(round(len(text) * char_px))


def render_row_svg(item: dict, status: str, theme: str) -> str:
    c = COLORS[theme]
    dot_color, border_color, text_color, bg_opacity = c["status"].get(
        status, c["status"]["Open"]
    )

    repo_esc = html.escape(item["repo"])
    badge_esc = html.escape(item["badge"])
    summary_esc = html.escape(item["summary"])
    status_esc = html.escape(status)

    # Calculate pill positions cleanly without overlapping text
    badge_x = 22 + approx_text_width(item["repo"], 8.0) + 14
    badge_w = max(72, approx_text_width(item["badge"], 7.0) + 20)

    status_w = max(70, approx_text_width(status, 7.2) + 34)
    status_x = 840 - 22 - status_w
    dot_cx = status_x + 16
    status_text_x = status_x + 26

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="840" height="64" viewBox="0 0 840 64" fill="none">
  <rect x="0.5" y="0.5" width="839" height="63" rx="12" fill="{c['bg']}" stroke="{c['border']}" stroke-width="1"/>
  <text x="22" y="28" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Inter, Helvetica, Arial, sans-serif" font-size="14" font-weight="600" fill="{c['title']}">{repo_esc}</text>
  <rect x="{badge_x}" y="14" width="{badge_w}" height="20" rx="6" fill="{c['pill_bg']}" stroke="{c['pill_border']}" stroke-width="1"/>
  <text x="{badge_x + badge_w / 2:.1f}" y="28" text-anchor="middle" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="11" fill="{c['pill_text']}">{badge_esc}</text>
  <text x="22" y="49" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Inter, Helvetica, Arial, sans-serif" font-size="12.5" fill="{c['subtitle']}">{summary_esc}</text>
  <rect x="{status_x}" y="20" width="{status_w}" height="24" rx="12" fill="{border_color}" fill-opacity="{bg_opacity}" stroke="{border_color}" stroke-opacity="0.55" stroke-width="1"/>
  <circle cx="{dot_cx}" cy="32" r="3" fill="{dot_color}"/>
  <text x="{status_text_x}" y="36" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="11.5" font-weight="600" fill="{text_color}">{status_esc}</text>
</svg>
'''


def main() -> None:
    parser = argparse.ArgumentParser(description="Update profile OSS SVG cards.")
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Skip GitHub API calls and render default statuses.",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=ASSETS_DIR,
        help="Directory to write SVG files into (default: assets).",
    )
    args = parser.parse_args()

    token = os.environ.get("GITHUB_TOKEN")
    args.out_dir.mkdir(parents=True, exist_ok=True)

    for item in ITEMS:
        status = resolve_status(item, token=token, offline=args.offline)
        for theme in ("dark", "light"):
            svg = render_row_svg(item, status, theme)
            out_path = args.out_dir / f"{item['slug']}-{theme}.svg"
            out_path.write_text(svg, encoding="utf-8")
            print(f"[ok] {out_path} ({status})")


if __name__ == "__main__":
    main()
