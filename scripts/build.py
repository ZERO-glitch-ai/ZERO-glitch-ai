#!/usr/bin/env python3
"""Build the SVGs for the GitHub profile README.

    python3 scripts/build.py

Needs the GitHub CLI (`gh`) logged in as ZERO-glitch-ai so the numbers include
private repos. Writes assets/header.svg, assets/languages.svg and
assets/shipped.svg, plus a -light variant of each. Commit and push afterwards.

A token that cannot see private repos must not overwrite those numbers with
the public-only totals, so this script keeps the last published snapshot and
only redraws the cards.
"""
import json
import subprocess
from collections import Counter
from pathlib import Path

USER = "ZERO-glitch-ai"
APP_STORE_DEVELOPER_ID = "6821864311"
COUNTRIES = 174  # Lightkeeper is available in 174 countries (everything except China)
SKIP_REPOS = {"content-ops-starter"}  # template, not my own code
ASSETS = Path(__file__).resolve().parent.parent / "assets"

FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"

# Distinct hues so neighbouring segments in the bar stay readable.
LANG_COLOURS = {
    "TypeScript": "#3178C6", "Python": "#9D5CFF", "SQL": "#14B8A6", "JavaScript": "#F1E05A",
    "Swift": "#F05138", "Shell": "#89E051", "HTML": "#FF2E88", "CSS": "#663399", "Astro": "#FF5A03",
}
MERGE = {"PLpgSQL": "SQL", "PLSQL": "SQL"}

# Last numbers published on the profile. Used when `gh` cannot see private repos.
# Weights are the language byte sizes behind the printed percentages.
SNAPSHOT = {
    "apps": 2,
    "countries": COUNTRIES,
    "commits": 396,
    "repos": 10,
    "languages": Counter({
        "TypeScript": 21785,
        "Python": 15476,
        "SQL": 3216,
        "JavaScript": 1537,
        "Swift": 1285,
        "Shell": 485,
        "HTML": 435,
        # Remainder behind the published "Other" slice. Each piece stays
        # smaller than HTML so the top seven languages do not change.
        "CSS": 200,
        "Astro": 160,
        "Dockerfile": 120,
    }),
}

THEMES = {
    "dark": {
        "bg": "#0A0A0F",
        "line": "#2A2A3A",
        "text": "#F4F5F8",
        "muted": "#9797AD",
        "cyan": "#00E5FF",
        "pink": "#FF2E88",
        "title": "#00E5FF",
        "name": "#F7F7FB",
        "grid": "#FFFFFF",
        "grid_opacity": "0.045",
        "glow_cyan": "0.18",
        "glow_pink": "0.07",
        "eq_opacity": "0.8",
        "other": "#6A6A80",
    },
    "light": {
        "bg": "#F6F7FB",
        "line": "#E2E3EE",
        "text": "#14141C",
        "muted": "#5C5C72",
        "cyan": "#007C91",
        "pink": "#E21878",
        "title": "#046070",
        "name": "#12131A",
        "grid": "#12131A",
        "grid_opacity": "0.05",
        "glow_cyan": "0.16",
        "glow_pink": "0.06",
        "eq_opacity": "0.9",
        "other": "#7A7A90",
    },
}


def gh(*args):
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout


def fetch_stats():
    """Return live stats, or None when private repos are not visible."""
    try:
        data = json.loads(gh("repo", "list", USER, "--limit", "200", "--json", "name,isFork,isPrivate"))
    except (subprocess.CalledProcessError, FileNotFoundError, json.JSONDecodeError):
        return None
    if not any(repo.get("isPrivate") for repo in data):
        return None
    repos = [repo["name"] for repo in data if not repo["isFork"] and repo["name"] not in SKIP_REPOS]
    return {
        "apps": apps_live(),
        "countries": COUNTRIES,
        "commits": commit_count(repos),
        "repos": len(repos),
        "languages": languages(repos),
    }


def languages(repos):
    total = Counter()
    for name in repos:
        for lang, size in json.loads(gh("api", f"repos/{USER}/{name}/languages")).items():
            total[MERGE.get(lang, lang)] += size
    return total


def commit_count(repos):
    count = 0
    for name in repos:
        try:
            out = gh("api", "--paginate", f"repos/{USER}/{name}/commits?per_page=100",
                     "--jq", '.[] | select((.commit.author.email | test("\\\\[bot\\\\]")) | not) | .sha')
        except subprocess.CalledProcessError:  # empty repo
            continue
        count += len(out.split())
    return count


def apps_live():
    import urllib.request
    url = f"https://itunes.apple.com/lookup?id={APP_STORE_DEVELOPER_ID}&entity=software&country=ch"
    with urllib.request.urlopen(url, timeout=20) as res:
        results = json.load(res)["results"]
    return sum(1 for result in results if result.get("wrapperType") == "software")


def card(theme, width, height, body, title, subtitle):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{title}">
<style>
  .title {{ font: 700 16px {FONT}; fill: {theme["title"]}; }}
  .sub {{ font: 500 11px {MONO}; fill: {theme["muted"]}; letter-spacing: 0.6px; }}
  .label {{ font: 500 14px {FONT}; fill: {theme["text"]}; }}
  .pct {{ font: 500 12px {MONO}; fill: {theme["muted"]}; }}
  .big {{ font: 750 28px {FONT}; fill: {theme["text"]}; }}
  .small {{ font: 500 14px {FONT}; fill: {theme["muted"]}; }}
</style>
<rect width="{width}" height="{height}" rx="16" fill="{theme["bg"]}"/>
<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="16" fill="none" stroke="{theme["line"]}"/>
<text x="22" y="34" class="title">{title}</text>
<text x="{width - 22}" y="33" class="sub" text-anchor="end">{subtitle}</text>
{body}
</svg>
"""


def languages_svg(theme, langs):
    width, height = 400, 236
    total = sum(langs.values()) or 1
    top = langs.most_common(7)
    other = total - sum(size for _, size in top)
    rows = [(name, size) for name, size in top] + ([("Other", other)] if other else [])
    bar_x, bar_y, bar_w, bar_h = 22, 58, width - 44, 10
    parts, x = [], bar_x
    for i, (name, size) in enumerate(rows):
        w = bar_w * size / total
        colour = LANG_COLOURS.get(name, theme["other"])
        parts.append(
            f'<rect x="{x:.2f}" y="{bar_y}" width="{max(w, 0.5):.2f}" height="{bar_h}" fill="{colour}"/>'
        )
        x += w
    bar = (
        f'<clipPath id="bar"><rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="5"/></clipPath>'
        f'<rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="5" fill="{theme["line"]}"/>'
        f'<g clip-path="url(#bar)">{"".join(parts)}</g>'
    )
    legend = []
    for i, (name, size) in enumerate(rows):
        col, row = i % 2, i // 2
        lx, ly = 22 + col * 188, 102 + row * 30
        colour = LANG_COLOURS.get(name, theme["other"])
        legend.append(
            f'<circle cx="{lx + 5}" cy="{ly - 4}" r="4.5" fill="{colour}"/>'
            f'<text x="{lx + 16}" y="{ly}" class="label">{name}</text>'
            f'<text x="{lx + 172}" y="{ly}" class="pct" text-anchor="end">{100 * size / total:.1f}%</text>'
        )
    return card(theme, width, height, bar + "".join(legend), "Languages", "ALL REPOS · INCL. PRIVATE")


def shipped_svg(theme, apps, countries, commits, repos):
    width, height = 400, 236
    stats = [
        (str(apps), "apps live in the App Store", theme["cyan"]),
        (str(countries), "countries reached", theme["pink"]),
        (f"{commits:,}".replace(",", "'"), "commits", theme["pink"]),
        (str(repos), "repos", theme["cyan"]),
    ]
    body = []
    for i, (value, label, accent) in enumerate(stats):
        y = 80 + i * 40
        body.append(
            f'<rect x="22" y="{y - 20}" width="3" height="24" rx="1.5" fill="{accent}"/>'
            f'<text x="96" y="{y}" class="big" text-anchor="end">{value}</text>'
            f'<text x="112" y="{y}" class="small">{label}</text>'
        )
    return card(theme, width, height, "".join(body), "Shipped", "INDIE · SINCE 2020")


def header_svg(theme):
    width, height = 720, 292
    bars = []
    n, bar_w, gap = 46, 6, 6
    start = (width - (n * bar_w + (n - 1) * gap)) / 2
    for i in range(n):
        h = 18 + ((i * 37) % 26)
        dur = 0.9 + ((i * 13) % 8) / 10
        delay = ((i * 7) % 11) / 10
        bars.append(
            f'<rect x="{start + i * (bar_w + gap):.1f}" y="{height - 18 - h}" width="{bar_w}" height="{h}" rx="2" '
            f'style="animation-duration:{dur:.1f}s;animation-delay:-{delay:.1f}s"/>'
        )
    name = "ZERO"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="ZERO: apps and sound from Switzerland">
<defs>
  <pattern id="grid" width="32" height="32" patternUnits="userSpaceOnUse">
    <path d="M32 0H0V32" fill="none" stroke="{theme["grid"]}" stroke-opacity="{theme["grid_opacity"]}"/>
  </pattern>
  <radialGradient id="glow" cx="50%" cy="42%" r="55%">
    <stop offset="0" stop-color="{theme["cyan"]}" stop-opacity="{theme["glow_cyan"]}"/>
    <stop offset="0.55" stop-color="{theme["pink"]}" stop-opacity="{theme["glow_pink"]}"/>
    <stop offset="1" stop-color="{theme["bg"]}" stop-opacity="0"/>
  </radialGradient>
  <linearGradient id="eqg" x1="0" y1="0" x2="{width}" y2="0" gradientUnits="userSpaceOnUse">
    <stop offset="0" stop-color="{theme["cyan"]}"/>
    <stop offset="1" stop-color="{theme["pink"]}"/>
  </linearGradient>
  <linearGradient id="rule" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="{theme["cyan"]}" stop-opacity="0"/>
    <stop offset="0.5" stop-color="{theme["cyan"]}"/>
    <stop offset="1" stop-color="{theme["pink"]}" stop-opacity="0"/>
  </linearGradient>
  <clipPath id="card"><rect width="{width}" height="{height}" rx="18"/></clipPath>
</defs>
<style>
  .name {{ font: 800 96px/1 {FONT}; letter-spacing: 8px; }}
  .c {{ fill: #00E5FF; opacity: 0; animation: gc 6s steps(1) infinite; }}
  .m {{ fill: #FF2E88; opacity: 0; animation: gm 6s steps(1) infinite; }}
  .w {{ fill: {theme["name"]}; }}
  @keyframes gc {{
    0%, 78% {{ opacity: 0; transform: none; }}
    82% {{ opacity: .95; transform: translate(-8px, 1px); }}
    86% {{ opacity: .85; transform: translate(6px, -1px); }}
    90% {{ opacity: 0; transform: none; }}
  }}
  @keyframes gm {{
    0%, 78% {{ opacity: 0; transform: none; }}
    82% {{ opacity: .9; transform: translate(8px, -1px); }}
    86% {{ opacity: .8; transform: translate(-6px, 1px); }}
    90% {{ opacity: 0; transform: none; }}
  }}
  .tag {{ font: 600 26px {MONO}; fill: {theme["text"]}; letter-spacing: 3.5px; }}
  .cursor {{ fill: {theme["cyan"]}; animation: cur 1.1s steps(1) infinite; }}
  @keyframes cur {{ 50% {{ opacity: 0; }} }}
  .eq rect {{ fill: url(#eqg); opacity: {theme["eq_opacity"]}; transform-box: fill-box; transform-origin: 50% 100%; animation: eq 1.15s ease-in-out infinite alternate; }}
  @keyframes eq {{ from {{ transform: scaleY(0.55); }} to {{ transform: scaleY(1); }} }}
  @media (prefers-reduced-motion: reduce) {{
    .c, .m, .cursor, .eq rect {{ animation: none; }}
  }}
</style>
<g clip-path="url(#card)">
  <rect width="{width}" height="{height}" fill="{theme["bg"]}"/>
  <rect width="{width}" height="{height}" fill="url(#grid)"/>
  <rect width="{width}" height="{height}" fill="url(#glow)"/>
  <g transform="translate({width / 2},118)" text-anchor="middle">
    <text class="name m">{name}</text>
    <text class="name c">{name}</text>
    <text class="name w">{name}</text>
  </g>
  <text x="{width / 2}" y="168" class="tag" text-anchor="middle">APPS · SOUND · SWITZERLAND<tspan class="cursor">_</tspan></text>
  <rect x="{width / 2 - 92}" y="186" width="184" height="2" rx="1" fill="url(#rule)"/>
  <g class="eq">{"".join(bars)}</g>
</g>
<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="18" fill="none" stroke="{theme["line"]}"/>
</svg>
"""


def main():
    ASSETS.mkdir(exist_ok=True)
    stats = fetch_stats()
    if stats is None:
        stats = SNAPSHOT
        print("private repos not visible; redrawing the published snapshot")
    else:
        print("repos:", stats["repos"], "| languages:", dict(stats["languages"].most_common(8)))
    for name, theme in THEMES.items():
        suffix = "" if name == "dark" else "-light"
        (ASSETS / f"header{suffix}.svg").write_text(header_svg(theme))
        (ASSETS / f"languages{suffix}.svg").write_text(languages_svg(theme, stats["languages"]))
        shipped = shipped_svg(theme, stats["apps"], stats["countries"], stats["commits"], stats["repos"])
        (ASSETS / f"shipped{suffix}.svg").write_text(shipped)
        if stats is SNAPSHOT and name == "dark":
            for needle in ("48.7%", "34.6%", "7.2%", "3.4%", "2.9%", "1.0%", ">396<", ">174<", ">2<", ">10<"):
                blob = (ASSETS / "languages.svg").read_text() + (ASSETS / "shipped.svg").read_text()
                if needle not in blob:
                    raise SystemExit(f"snapshot drifted, missing {needle}")


if __name__ == "__main__":
    main()
