#!/usr/bin/env python3
"""Builds the SVGs for the GitHub profile README.

    python3 scripts/build.py

Needs the GitHub CLI (`gh`) logged in as ZERO-glitch-ai, so the numbers include private repos.
Writes assets/header.svg, assets/languages.svg and assets/shipped.svg. Commit and push afterwards.
"""
import json
import subprocess
import urllib.request
from collections import Counter
from pathlib import Path

USER = "ZERO-glitch-ai"
APP_STORE_DEVELOPER_ID = "6821864311"
COUNTRIES = 174  # Lightkeeper is available in 174 countries (everything except China)
SKIP_REPOS = {"content-ops-starter"}  # template, not my own code
ASSETS = Path(__file__).resolve().parent.parent / "assets"

BG = "#0A0A0F"
LINE = "#1E1E2A"
TEXT = "#ECECF4"
MUTED = "#8A8AA0"
CYAN = "#00E5FF"
PINK = "#FF2E88"
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"

# Distinct hues so neighbouring segments in the bar stay readable
LANG_COLOURS = {
    "TypeScript": "#3178C6", "Python": "#9D5CFF", "SQL": "#14B8A6", "JavaScript": "#F1E05A",
    "Swift": "#F05138", "Shell": "#89E051", "HTML": "#FF2E88", "CSS": "#663399", "Astro": "#FF5A03",
}
MERGE = {"PLpgSQL": "SQL", "PLSQL": "SQL"}


def gh(*args):
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout


def own_repos():
    data = json.loads(gh("repo", "list", USER, "--limit", "200", "--json", "name,isFork"))
    return [r["name"] for r in data if not r["isFork"] and r["name"] not in SKIP_REPOS]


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
    url = f"https://itunes.apple.com/lookup?id={APP_STORE_DEVELOPER_ID}&entity=software&country=ch"
    with urllib.request.urlopen(url, timeout=20) as res:
        results = json.load(res)["results"]
    return sum(1 for r in results if r.get("wrapperType") == "software")


def card(width, height, body, title, subtitle):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{title}">
<style>
  .title {{ font: 700 18px {FONT}; fill: {CYAN}; }}
  .sub {{ font: 500 11px {MONO}; fill: {MUTED}; letter-spacing: 1.5px; }}
  .label {{ font: 500 13px {FONT}; fill: {TEXT}; }}
  .pct {{ font: 500 12px {MONO}; fill: {MUTED}; }}
  .big {{ font: 800 34px {FONT}; fill: {TEXT}; }}
  .small {{ font: 500 12px {FONT}; fill: {MUTED}; }}
  .grow {{ transform-box: fill-box; transform-origin: 0 50%; animation: grow 1.1s cubic-bezier(.2,.8,.2,1) both; }}
  .fade {{ animation: fade .8s ease-out both; }}
  @keyframes grow {{ from {{ transform: scaleX(0); }} }}
  @keyframes fade {{ from {{ opacity: 0; }} }}
</style>
<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="12" fill="{BG}" stroke="{LINE}"/>
<text x="24" y="38" class="title">{title}</text>
<text x="{width - 24}" y="37" class="sub" text-anchor="end">{subtitle}</text>
{body}
</svg>
"""


def languages_svg(langs):
    width, height = 495, 195
    total = sum(langs.values())
    top = langs.most_common(7)
    other = total - sum(v for _, v in top)
    rows = [(name, size) for name, size in top] + ([("Other", other)] if other else [])
    bar_x, bar_y, bar_w, bar_h = 24, 58, width - 48, 10
    parts, x = [], bar_x
    for i, (name, size) in enumerate(rows):
        w = bar_w * size / total
        colour = LANG_COLOURS.get(name, "#5A5A70")
        parts.append(f'<rect class="grow" style="animation-delay:{i * 0.08:.2f}s" x="{x:.2f}" y="{bar_y}" '
                     f'width="{max(w, 0.5):.2f}" height="{bar_h}" fill="{colour}"/>')
        x += w
    bar = (f'<clipPath id="bar"><rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="5"/></clipPath>'
           f'<rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="5" fill="{LINE}"/>'
           f'<g clip-path="url(#bar)">{"".join(parts)}</g>')
    legend = []
    for i, (name, size) in enumerate(rows):
        col, row = i % 2, i // 2
        lx, ly = 24 + col * 228, 100 + row * 24
        colour = LANG_COLOURS.get(name, "#5A5A70")
        legend.append(
            f'<g class="fade" style="animation-delay:{0.3 + i * 0.06:.2f}s">'
            f'<circle cx="{lx + 5}" cy="{ly - 4}" r="5" fill="{colour}"/>'
            f'<text x="{lx + 18}" y="{ly}" class="label">{name}</text>'
            f'<text x="{lx + 200}" y="{ly}" class="pct" text-anchor="end">{100 * size / total:.1f}%</text></g>')
    return card(width, height, bar + "".join(legend), "Languages", "ALL REPOS · INCL. PRIVATE")


def shipped_svg(apps, countries, commits, repos):
    width, height = 495, 195
    stats = [
        (str(apps), "apps live in the App Store"),
        (str(countries), "countries reached"),
        (f"{commits:,}".replace(",", "'"), "commits"),
        (str(repos), "repos"),
    ]
    body = [f'<line x1="247.5" y1="66" x2="247.5" y2="172" stroke="{LINE}"/>',
            f'<line x1="24" y1="119" x2="471" y2="119" stroke="{LINE}"/>']
    for i, (value, label) in enumerate(stats):
        col, row = i % 2, i // 2
        x, y = 24 + col * 236, 100 + row * 54
        accent = CYAN if i in (0, 3) else PINK
        body.append(
            f'<g class="fade" style="animation-delay:{i * 0.12:.2f}s">'
            f'<rect x="{x}" y="{y - 26}" width="3" height="26" rx="1.5" fill="{accent}"/>'
            f'<text x="{x + 14}" y="{y - 2}"><tspan class="big">{value}</tspan>'
            f'<tspan class="small" dx="10" dy="-2">{label}</tspan></text></g>')
    return card(width, height, "".join(body), "Shipped", "INDIE · SINCE 2020")


def header_svg():
    width, height = 1000, 260
    bars = []
    n, bar_w, gap = 62, 8, 8
    start = (width - (n * bar_w + (n - 1) * gap)) / 2
    for i in range(n):
        h = 10 + ((i * 37) % 23)  # varied resting heights
        dur = 0.7 + ((i * 13) % 9) / 10
        delay = ((i * 7) % 11) / 10
        bars.append(f'<rect x="{start + i * (bar_w + gap):.1f}" y="{height - 6 - h}" width="{bar_w}" height="{h}" rx="2" '
                    f'style="animation-duration:{dur:.1f}s;animation-delay:-{delay:.1f}s"/>')
    name = "ZERO"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="ZERO: apps and sound from Switzerland">
<defs>
  <pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse">
    <path d="M40 0H0V40" fill="none" stroke="#FFFFFF" stroke-opacity="0.045"/>
  </pattern>
  <pattern id="scan" width="4" height="4" patternUnits="userSpaceOnUse">
    <rect width="4" height="1.2" fill="#000000" fill-opacity="0.35"/>
  </pattern>
  <radialGradient id="glow" cx="50%" cy="46%" r="58%">
    <stop offset="0" stop-color="{CYAN}" stop-opacity="0.17"/>
    <stop offset="0.45" stop-color="{PINK}" stop-opacity="0.07"/>
    <stop offset="1" stop-color="#000000" stop-opacity="0"/>
  </radialGradient>
  <linearGradient id="eqg" x1="0" y1="0" x2="{width}" y2="0" gradientUnits="userSpaceOnUse">
    <stop offset="0" stop-color="{CYAN}"/>
    <stop offset="1" stop-color="{PINK}"/>
  </linearGradient>
  <clipPath id="card"><rect width="{width}" height="{height}" rx="14"/></clipPath>
  <clipPath id="slice">
    <rect x="-{width}" y="70" width="{2 * width}" height="16">
      <animate attributeName="y" dur="4s" repeatCount="indefinite" calcMode="discrete"
        values="70;112;84;138;98;70" keyTimes="0;0.86;0.88;0.9;0.92;1"/>
      <animate attributeName="height" dur="4s" repeatCount="indefinite" calcMode="discrete"
        values="16;10;22;8;14;16" keyTimes="0;0.86;0.88;0.9;0.92;1"/>
    </rect>
  </clipPath>
</defs>
<style>
  .name {{ font: 900 132px/1 {FONT}; letter-spacing: 16px; }}
  .c {{ fill: {CYAN}; animation: gc 4s steps(1) infinite; }}
  .m {{ fill: {PINK}; animation: gm 4s steps(1) infinite; }}
  .w {{ fill: #F6F6FB; }}
  .s {{ fill: #F6F6FB; opacity: 0; animation: gs 4s steps(1) infinite; }}
  @keyframes gc {{ 0% {{ transform: translate(-3px,0); }} 86% {{ transform: translate(-13px,2px); }} 88% {{ transform: translate(9px,-2px); }} 90% {{ transform: translate(-6px,1px); }} 92% {{ transform: translate(-3px,0); }} }}
  @keyframes gm {{ 0% {{ transform: translate(3px,0); }} 86% {{ transform: translate(13px,-2px); }} 88% {{ transform: translate(-9px,2px); }} 90% {{ transform: translate(6px,-1px); }} 92% {{ transform: translate(3px,0); }} }}
  @keyframes gs {{ 0% {{ opacity: 0; transform: translate(0,0); }} 86% {{ opacity: 1; transform: translate(22px,0); }} 88% {{ opacity: 1; transform: translate(-16px,0); }} 90% {{ opacity: 1; transform: translate(8px,0); }} 92% {{ opacity: 0; transform: translate(0,0); }} }}
  .mono {{ font: 600 13px {MONO}; fill: {MUTED}; letter-spacing: 3px; }}
  .tag {{ font: 600 15px {MONO}; fill: {TEXT}; letter-spacing: 6px; }}
  .cursor {{ fill: {CYAN}; animation: cur 1s steps(1) infinite; }}
  @keyframes cur {{ 50% {{ fill: transparent; }} }}
  @keyframes blink {{ 50% {{ opacity: 0; }} }}
  .eq rect {{ fill: url(#eqg); opacity: 0.55; transform-box: fill-box; transform-origin: 50% 100%; animation: eq 1s ease-in-out infinite alternate; }}
  @keyframes eq {{ from {{ transform: scaleY(0.2); }} to {{ transform: scaleY(1.25); }} }}
  .dot {{ fill: {PINK}; animation: blink 1.6s steps(1) infinite; }}
</style>
<g clip-path="url(#card)">
  <rect width="{width}" height="{height}" fill="{BG}"/>
  <rect width="{width}" height="{height}" fill="url(#grid)"/>
  <rect width="{width}" height="{height}" fill="url(#glow)"/>
  <g class="eq">{"".join(bars)}</g>

  <text x="28" y="36" class="mono">// ZERO-GLITCH</text>
  <circle cx="{width - 168}" cy="31" r="4" class="dot"/>
  <text x="{width - 28}" y="36" class="mono" text-anchor="end">SURREAL.WAV</text>

  <g transform="translate({width / 2 + 8},150)" text-anchor="middle">
    <text class="name m">{name}</text>
    <text class="name c">{name}</text>
    <text class="name w">{name}</text>
    <g clip-path="url(#slice)" transform="translate(0,-150)"><text y="150" class="name s">{name}</text></g>
  </g>

  <text x="{width / 2 + 10}" y="196" class="tag" text-anchor="middle">APPS · SOUND · SWITZERLAND<tspan class="cursor">_</tspan></text>
  <rect width="{width}" height="{height}" fill="url(#scan)"/>
</g>
<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="14" fill="none" stroke="{LINE}"/>
</svg>
"""


def main():
    ASSETS.mkdir(exist_ok=True)
    repos = own_repos()
    langs = languages(repos)
    (ASSETS / "header.svg").write_text(header_svg())
    (ASSETS / "languages.svg").write_text(languages_svg(langs))
    shipped = shipped_svg(apps_live(), COUNTRIES, commit_count(repos), len(repos))
    (ASSETS / "shipped.svg").write_text(shipped)
    print("repos:", len(repos), "| languages:", dict(langs.most_common(8)))


if __name__ == "__main__":
    main()
