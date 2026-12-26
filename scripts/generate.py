#!/usr/bin/env python3
"""Generate animated terminal-style GitHub profile SVGs and README.md."""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import random
import re
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "profile.config.json"
ASSETS_DIR = ROOT / "assets"
README_PATH = ROOT / "README.md"

LEVEL_COLORS = [
    "#161b22",  # 0: none
    "#0e4429",  # 1: low
    "#006d32",  # 2: medium
    "#26a641",  # 3: high
    "#39d353",  # 4: max
]

GRAPHQL_LEVEL_MAP = {
    "NONE": 0,
    "FIRST_QUARTILE": 1,
    "SECOND_QUARTILE": 2,
    "THIRD_QUARTILE": 3,
    "FOURTH_QUARTILE": 4,
}


def load_config() -> dict:
    with CONFIG_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def fetch_github_contributions(username: str, token: str) -> list[list[dict]] | None:
    """Fetch 52 weeks of real contribution data using GitHub GraphQL API."""
    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                contributionCount
                contributionLevel
                date
              }
            }
          }
        }
      }
    }
    """
    payload = json.dumps({"query": query, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "github-profile-readme-generator",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        print(f"Warning: could not fetch GraphQL contributions ({exc}).")
        return None

    user = (data.get("data") or {}).get("user")
    if not user:
        print(f"Warning: GitHub user '{username}' not found via GraphQL.")
        return None

    weeks_raw = (
        user.get("contributionsCollection", {})
        .get("contributionCalendar", {})
        .get("weeks", [])
    )
    if not weeks_raw:
        return None

    weeks: list[list[dict]] = []
    for week in weeks_raw[-52:]:
        days = []
        for day in week.get("contributionDays", []):
            level = GRAPHQL_LEVEL_MAP.get(day.get("contributionLevel", "NONE"), 0)
            days.append(
                {
                    "level": level,
                    "count": day.get("contributionCount", 0),
                    "date": day.get("date", ""),
                }
            )
        while len(days) < 7:
            days.append({"level": 0, "count": 0, "date": ""})
        weeks.append(days[:7])
    return weeks


def parse_public_contributions_html(markup: str) -> list[list[dict]] | None:
    """Parse GitHub public /users/<name>/contributions HTML into 52 Sunday-start weeks."""
    matches = re.findall(
        r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="([0-4])"', markup
    )
    if not matches:
        return None

    by_date = {date_str: int(level_str) for date_str, level_str in matches}
    sorted_dates = sorted(by_date.keys())
    end_date = dt.date.fromisoformat(sorted_dates[-1])
    end_sunday = end_date - dt.timedelta(days=(end_date.weekday() + 1) % 7)
    start_sunday = end_sunday - dt.timedelta(weeks=51)

    weeks: list[list[dict]] = []
    for w in range(52):
        days = []
        for d in range(7):
            cur = start_sunday + dt.timedelta(days=w * 7 + d)
            iso = cur.isoformat()
            level = by_date.get(iso, 0)
            days.append({"level": level, "count": None, "date": iso})
        weeks.append(days)
    return weeks


def fetch_public_contributions(username: str) -> list[list[dict]] | None:
    """Fetch public contributions HTML from GitHub or local override path."""
    local_html = os.environ.get("CONTRIBUTIONS_HTML_PATH", "").strip()
    if local_html and Path(local_html).is_file():
        return parse_public_contributions_html(Path(local_html).read_text(encoding="utf-8"))

    url = f"https://github.com/users/{username}/contributions"
    req = urllib.request.Request(url, headers={"User-Agent": "github-profile-readme-generator"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return parse_public_contributions_html(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError) as exc:
        print(f"Warning: could not fetch public contributions ({exc}).")
        return None


def build_decorative_grid(seed_text: str) -> list[list[dict]]:
    """Build a deterministic animated all-green showcase grid."""
    rng = random.Random(seed_text)
    weeks: list[list[dict]] = []
    for w in range(52):
        days = []
        for d in range(7):
            roll = rng.random()
            if roll < 0.24:
                level = 1
            elif roll < 0.52:
                level = 2
            elif roll < 0.80:
                level = 3
            else:
                level = 4
            days.append({"level": level, "count": level * 2, "date": f"Week {w + 1}, Day {d + 1}"})
        weeks.append(days)
    return weeks


def render_banner_svg(config: dict) -> str:
    """Render an animated dark-terminal hero banner matching the 928px grid width."""
    username = html.escape(config.get("username", "user"))
    name = html.escape(config.get("name", "Developer"))
    headline = html.escape(config.get("headline", "Full-Stack Developer • AI/ML"))
    status_line = html.escape(config.get("status_line", "building software that matters"))

    width = 928
    height = 164
    greeting = f"Hi, I'm {name}"
    cursor_x = 32 + len(greeting) * 14.6 + 8

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" fill="none">
  <defs>
    <linearGradient id="accentLine" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#39d353"/>
      <stop offset="50%" stop-color="#58a6ff"/>
      <stop offset="100%" stop-color="#39d353" stop-opacity="0.2"/>
    </linearGradient>
  </defs>
  <style>
    .card {{ fill: #0d1117; stroke: #30363d; stroke-width: 1.5; }}
    .titlebar {{ fill: #161b22; }}
    .divider {{ stroke: #21262d; stroke-width: 1; }}
    .win-title {{ font: 500 12px ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; fill: #8b949e; }}
    .badge {{ font: 600 11px ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; fill: #39d353; }}
    .hero {{ font: 700 24px ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; fill: #f0f6fc; }}
    .sub {{ font: 500 13.5px ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; fill: #58a6ff; }}
    .prompt-sym {{ font: 700 13px ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; fill: #39d353; }}
    .prompt-txt {{ font: 500 13px ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; fill: #8b949e; }}
    .cursor {{ fill: #39d353; animation: blink 1.1s steps(1) infinite; }}
    .dot-pulse {{ animation: pulseDot 2.2s ease-in-out infinite; }}
    @keyframes blink {{
      0%, 49% {{ opacity: 1; }}
      50%, 100% {{ opacity: 0; }}
    }}
    @keyframes pulseDot {{
      0%, 100% {{ opacity: 0.45; }}
      50% {{ opacity: 1; }}
    }}
  </style>
  <rect class="card" x="1" y="1" width="{width - 2}" height="{height - 2}" rx="12"/>
  <path class="titlebar" d="M 1 13 A 12 12 0 0 1 13 1 L {width - 13} 1 A 12 12 0 0 1 {width - 1} 13 L {width - 1} 38 L 1 38 Z"/>
  <line class="divider" x1="1" y1="38" x2="{width - 1}" y2="38"/>
  <circle cx="24" cy="20" r="6" fill="#ff5f56"/>
  <circle cx="44" cy="20" r="6" fill="#ffbd2e"/>
  <circle cx="64" cy="20" r="6" fill="#27c93f"/>
  <text class="win-title" x="86" y="24">{username}@github: ~</text>
  <circle class="dot-pulse" cx="{width - 122}" cy="20" r="4" fill="#39d353"/>
  <text class="badge" x="{width - 110}" y="24">OPEN TO BUILD</text>
  <text class="hero" x="32" y="78">{html.escape(greeting)}</text>
  <rect class="cursor" x="{cursor_x:.1f}" y="59" width="10" height="22" rx="1"/>
  <rect x="32" y="90" width="280" height="2" rx="1" fill="url(#accentLine)"/>
  <text class="sub" x="32" y="114">{headline}</text>
  <text class="prompt-sym" x="32" y="142">~$</text>
  <text class="prompt-txt" x="56" y="142">{status_line}</text>
</svg>
"""


def render_contributions_svg(config: dict, weeks: list[list[dict]]) -> str:
    username = html.escape(config.get("username", "user"))
    tagline = html.escape(config.get("tagline", "BUILD • LEARN • SHIP • REPEAT"))

    num_weeks = len(weeks)
    cell = 13
    gap = 4
    step = cell + gap
    pad_x = 24
    grid_top = 48
    grid_w = num_weeks * step - gap
    grid_h = 7 * step - gap
    width = pad_x * 2 + grid_w
    height = grid_top + grid_h + 44

    rects = []
    for w_idx, week in enumerate(weeks):
        x = pad_x + w_idx * step
        for d_idx, day in enumerate(week):
            y = grid_top + d_idx * step
            level = int(day["level"])
            color = LEVEL_COLORS[max(0, min(4, level))]
            delay = ((w_idx * 0.06) + (d_idx * 0.11)) % 3.2
            cls = f"tile tile-l{level}"
            count = day.get("count")
            if count is None:
                tooltip_text = f"{day['date']}: level {level}" if day.get("date") else f"level {level}"
            elif day.get("date"):
                tooltip_text = f"{day['date']}: {count} contributions"
            else:
                tooltip_text = f"{count} contributions"
            tooltip = html.escape(tooltip_text)
            rects.append(
                f'<rect class="{cls}" x="{x}" y="{y}" width="{cell}" height="{cell}" rx="3" '
                f'fill="{color}" style="animation-delay: {delay:.2f}s">'
                f"<title>{tooltip}</title></rect>"
            )

    legend_x = width - pad_x - 108
    legend_y = height - 24
    legend_squares = []
    for i, color in enumerate(LEVEL_COLORS):
        lx = legend_x + 30 + i * 13
        legend_squares.append(
            f'<rect x="{lx}" y="{legend_y - 9}" width="10" height="10" rx="2" fill="{color}"/>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" fill="none">
  <style>
    .bg {{ fill: #0d1117; stroke: #21262d; stroke-width: 1.5; }}
    .title {{ font: 600 11px ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; fill: #8b949e; letter-spacing: 1px; }}
    .handle {{ font: 500 11px ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; fill: #58a6ff; }}
    .footer {{ font: 500 10px ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; fill: #6e7681; letter-spacing: 0.8px; }}
    .tile {{ transform-box: fill-box; transform-origin: center; }}
    .tile-l1, .tile-l2 {{ animation: pulseSoft 4.2s ease-in-out infinite; }}
    .tile-l3, .tile-l4 {{ animation: pulseGlow 3.0s ease-in-out infinite; }}
    @keyframes pulseSoft {{
      0%, 100% {{ opacity: 0.88; }}
      50% {{ opacity: 1; }}
    }}
    @keyframes pulseGlow {{
      0%, 100% {{ opacity: 0.82; filter: brightness(0.95); }}
      50% {{ opacity: 1; filter: brightness(1.25); }}
    }}
  </style>
  <rect class="bg" x="1" y="1" width="{width - 2}" height="{height - 2}" rx="12"/>
  <text class="title" x="{pad_x}" y="29">GITHUB CONTRIBUTION ACTIVITY</text>
  <text class="handle" x="{width - pad_x}" y="29" text-anchor="end">{username}@github</text>
  {"".join(rects)}
  <text class="footer" x="{pad_x}" y="{legend_y}">{tagline}</text>
  <text class="footer" x="{legend_x}" y="{legend_y}">LESS</text>
  {"".join(legend_squares)}
  <text class="footer" x="{legend_x + 98}" y="{legend_y}">MORE</text>
</svg>
"""


def render_whoami_svg(config: dict) -> str:
    username = html.escape(config.get("username", "user"))
    name = html.escape(config.get("name", "Your Name"))
    whoami: dict[str, str] = config.get("whoami", {})

    rows = list(whoami.items())
    row_height = 28
    top_pad = 92
    bottom_pad = 24
    height = top_pad + len(rows) * row_height + bottom_pad

    max_key_len = max((len(str(k)) for k, _ in rows), default=8)
    max_val_len = max((len(str(v)) for _, v in rows), default=24)
    est_text_width = 36 + (max_key_len + 4 + max_val_len) * 8.6 + 44
    width = max(620, int(est_text_width))

    key_x = 32
    colon_x = 32 + max_key_len * 8.6 + 14
    val_x = colon_x + 18

    row_svg = []
    for idx, (key, val) in enumerate(rows):
        y = top_pad + idx * row_height + 16
        ek = html.escape(str(key))
        ev = html.escape(str(val))
        row_svg.append(
            f'<text class="key" x="{key_x}" y="{y}">{ek}</text>'
            f'<text class="colon" x="{colon_x}" y="{y}">:</text>'
            f'<text class="val" x="{val_x}" y="{y}">{ev}</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" fill="none">
  <style>
    .card {{ fill: #0d1117; stroke: #30363d; stroke-width: 1.5; }}
    .titlebar {{ fill: #161b22; }}
    .divider {{ stroke: #21262d; stroke-width: 1; }}
    .win-title {{ font: 500 13px ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; fill: #8b949e; }}
    .name {{ font: 700 20px ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; fill: #58a6ff; }}
    .key {{ font: 500 14px ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; fill: #8b949e; }}
    .colon {{ font: 500 14px ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; fill: #6e7681; }}
    .val {{ font: 500 14px ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; fill: #e6edf3; }}
    .cursor {{ fill: #39d353; animation: blink 1.1s steps(1) infinite; }}
    @keyframes blink {{
      0%, 49% {{ opacity: 1; }}
      50%, 100% {{ opacity: 0; }}
    }}
  </style>
  <rect class="card" x="1" y="1" width="{width - 2}" height="{height - 2}" rx="12"/>
  <path class="titlebar" d="M 1 13 A 12 12 0 0 1 13 1 L {width - 13} 1 A 12 12 0 0 1 {width - 1} 13 L {width - 1} 40 L 1 40 Z"/>
  <line class="divider" x1="1" y1="40" x2="{width - 1}" y2="40"/>
  <circle cx="24" cy="21" r="6" fill="#ff5f56"/>
  <circle cx="44" cy="21" r="6" fill="#ffbd2e"/>
  <circle cx="64" cy="21" r="6" fill="#27c93f"/>
  <text class="win-title" x="86" y="25">{username}@github ~</text>
  <text class="name" x="32" y="74">{name}</text>
  <rect class="cursor" x="{32 + len(name) * 12 + 8}" y="58" width="9" height="18" rx="1"/>
  {"".join(row_svg)}
</svg>
"""


def render_stack_svg(config: dict) -> str:
    """Render a categorized dark-terminal tech stack card matching the 928px grid width."""
    username = html.escape(config.get("username", "user"))
    stack: dict[str, list[str]] = config.get("stack", {})
    if not stack:
        stack = {
            "Languages": ["Java", "Python", "TypeScript", "JavaScript"],
            "Frameworks": ["React", "Spring Boot", "Flask", "Tailwind CSS"],
        }

    width = 928
    pad_x = 28
    label_x = pad_x
    pills_start_x = 196
    row_h = 44
    start_y = 60
    height = start_y + len(stack) * row_h + 18

    accent_palettes = [
        ("#0e4429", "#39d353", "#238636"),  # green
        ("#12263f", "#79c0ff", "#1f6feb"),  # blue
        ("#2a1e3d", "#d2a8ff", "#8957e5"),  # purple
        ("#2e2014", "#ffa657", "#d29922"),  # amber
    ]

    rows_svg = []
    for idx, (category, items) in enumerate(stack.items()):
        cy = start_y + idx * row_h
        bg_c, fg_c, stroke_c = accent_palettes[idx % len(accent_palettes)]
        rows_svg.append(
            f'<text class="cat" x="{label_x}" y="{cy + 18}">{html.escape(category)}</text>'
        )
        px = pills_start_x
        for item in items:
            label = str(item)
            pill_w = int(len(label) * 7.6 + 24)
            rows_svg.append(
                f'<rect x="{px}" y="{cy}" width="{pill_w}" height="26" rx="6" '
                f'fill="{bg_c}" stroke="{stroke_c}" stroke-width="1"/>'
                f'<text class="pill" x="{px + pill_w / 2:.1f}" y="{cy + 17}" '
                f'text-anchor="middle" fill="{fg_c}">{html.escape(label)}</text>'
            )
            px += pill_w + 10

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" fill="none">
  <style>
    .bg {{ fill: #0d1117; stroke: #21262d; stroke-width: 1.5; }}
    .title {{ font: 600 11px ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; fill: #8b949e; letter-spacing: 1px; }}
    .handle {{ font: 500 11px ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; fill: #39d353; }}
    .cat {{ font: 600 12.5px ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; fill: #8b949e; }}
    .pill {{ font: 600 12px ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }}
  </style>
  <rect class="bg" x="1" y="1" width="{width - 2}" height="{height - 2}" rx="12"/>
  <text class="title" x="{pad_x}" y="29">TECH STACK &amp; TOOLING</text>
  <text class="handle" x="{width - pad_x}" y="29" text-anchor="end">{username}@stack</text>
  <line x1="{pad_x}" y1="42" x2="{width - pad_x}" y2="42" stroke="#21262d" stroke-width="1"/>
  {"".join(rows_svg)}
</svg>
"""


def render_projects_table(config: dict) -> str:
    username = config.get("username", "your-username")
    projects = config.get("projects", [])
    if not projects:
        return ""

    status_badge = {
        "Building": "`Building`",
        "Shipped": "`Shipped`",
        "Live": "`Live`",
    }

    lines = [
        "| Project | Status | Stack | Highlights | Links |",
        "| :--- | :--- | :--- | :--- | :--- |",
    ]
    for proj in projects:
        name = proj.get("name", "")
        repo = proj.get("repo", "")
        status = status_badge.get(proj.get("status", ""), f'`{proj.get("status", "")}`')
        stack = proj.get("stack", "")
        summary = proj.get("summary", "")
        live = proj.get("live", "").strip()

        repo_url = f"https://github.com/{username}/{repo}"
        links = [f"[Repo]({repo_url})"]
        if live:
            links.insert(0, f"[Live]({live})")
        links_str = " · ".join(links)

        lines.append(f"| **{name}** | {status} | `{stack}` | {summary} | {links_str} |")
    return "\n".join(lines)


def render_readme(config: dict) -> str:
    username = config.get("username", "your-username")
    email = config.get("email", "").strip()
    portfolio_url = config.get("portfolio_url", "").strip()

    projects_table = render_projects_table(config)
    projects_block = ""
    if projects_table:
        projects_block = f"""
</div>

<h3 align="center"><code>{username}@github ~ $ ls -la ./projects</code></h3>

{projects_table}

<div align="center">
"""

    connect_links = [f"[**`GitHub`**](https://github.com/{username})"]
    if portfolio_url:
        connect_links.insert(0, f"[**`Portfolio & White Papers`**]({portfolio_url})")
    if email:
        connect_links.append(f"[**`{email}`**](mailto:{email})")
    connect_str = " &nbsp;·&nbsp; ".join(connect_links)

    return f"""<div align="center">

<img src="./assets/banner.svg" alt="{username} Terminal Banner" />

<br/><br/>

### `{username}@github ~ $ ./contributions.sh`

<img src="./assets/contributions.svg" alt="GitHub Contribution Activity" />

<br/><br/>

### `{username}@github ~ $ whoami`

<img src="./assets/whoami.svg" alt="Whoami Terminal Card" />

<br/><br/>

### `{username}@github ~ $ ./stack.sh`

<img src="./assets/stack.svg" alt="Tech Stack and Tooling" />
{projects_block}
<br/>

### `{username}@github ~ $ ./connect.sh`

{connect_str}

</div>
"""


def main() -> None:
    config = load_config()
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    username = config.get("username", "your-username")
    mode = config.get("mode", "real").lower()
    token = os.environ.get("GITHUB_TOKEN", "").strip()

    weeks = None
    if mode == "real" and username != "your-username":
        if token:
            weeks = fetch_github_contributions(username, token)
        if weeks is None:
            weeks = fetch_public_contributions(username)

    if weeks is None:
        weeks = build_decorative_grid(username)

    (ASSETS_DIR / "banner.svg").write_text(render_banner_svg(config), encoding="utf-8")
    (ASSETS_DIR / "contributions.svg").write_text(
        render_contributions_svg(config, weeks), encoding="utf-8"
    )
    (ASSETS_DIR / "whoami.svg").write_text(render_whoami_svg(config), encoding="utf-8")
    (ASSETS_DIR / "stack.svg").write_text(render_stack_svg(config), encoding="utf-8")
    README_PATH.write_text(render_readme(config), encoding="utf-8")
    print("Generated banner.svg, contributions.svg, whoami.svg, stack.svg, and README.md")


if __name__ == "__main__":
    main()
