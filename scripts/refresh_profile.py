"""Refresh the profile from public GitHub REST data."""

import json
import os
from collections import Counter
from datetime import datetime
from html import escape
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
OWNER = "kanakamedala-rajesh"
PROJECTS = ("SecureStorage", "verb-adventure")


def github(path: str) -> dict:
    request = Request(f"https://api.github.com/{path}", headers={
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2026-03-10",
        "User-Agent": f"{OWNER}-profile",
    })
    if token := os.getenv("GITHUB_TOKEN"):
        request.add_unredirected_header("Authorization", f"Bearer {token}")
    with urlopen(request, timeout=20) as response:
        data = json.load(response)
    if not isinstance(data, dict):
        raise ValueError(f"Unexpected GitHub response for {path}")
    return data


def load_data() -> tuple[int, dict[str, str], Counter[str]]:
    user = github(f"users/{OWNER}")
    count = user.get("public_repos")
    if user.get("login") != OWNER or type(count) is not int or count < len(PROJECTS):
        raise ValueError("Invalid public repository count or account")

    pushed = {}
    languages = Counter()
    for slug in PROJECTS:
        name = f"{OWNER}/{slug}"
        repo = github(f"repos/{name}")
        if (repo.get("full_name") != name or repo.get("visibility") != "public"
                or repo.get("private") is not False):
            raise ValueError(f"Expected public repository {name}")
        date = datetime.strptime(repo.get("pushed_at") or "", "%Y-%m-%dT%H:%M:%SZ")
        pushed[slug] = date.date().isoformat()
        sizes = github(f"repos/{name}/languages")
        if not sizes or any(not key.strip() or type(n) is not int or n <= 0
                            for key, n in sizes.items()):
            raise ValueError(f"Invalid language data for {name}")
        languages.update(sizes)
    return count, pushed, languages


def language_chart(sizes: Counter[str]) -> tuple[str, str]:
    """Draw one responsive legend and a segmented bar using GitHub byte counts."""
    ranked = sorted(sizes.items(), key=lambda entry: (-entry[1], entry[0]))
    groups = ranked[:3]
    if len(ranked) > 3:
        groups.append(("Other", sum(n for _, n in ranked[3:])))

    total = sum(sizes.values())
    colors = ("#70e0d0", "#ffd073", "#a1baff", "#d49df2")
    bars, labels, summary = [], [], []
    wide, narrow = [], []
    offset = 0
    for i, (name, size) in enumerate(groups):
        share = size / total
        percent = f"{share:.1%}" if share >= 0.001 else "<0.1%"
        summary.append(f"{name} {percent}")
        bars.append(f'      <rect x="{offset / total:.5%}" width="{share:.5%}" '
                    f'height="10" fill="{colors[i]}"/>')
        offset += size

        label = name if len(name) <= 11 else name[:10] + "…"
        labels.append(f'    <g id="lang{i}"><circle cx="5" cy="-4" r="4.5" fill="{colors[i]}"/>'
                      f'<text x="16">{escape(label)}<tspan dx="7" fill="#bdd3df" '
                      f'font-weight="400">{escape(percent)}</tspan></text></g>')
        wide.append(f'    <use xlink:href="#lang{i}" x="{4 + 92 * i / len(groups):g}%" y="87"/>')
        narrow.append(f'    <use xlink:href="#lang{i}" x="{4 + 47 * (i % 2)}%" y="{76 + 23 * (i // 2)}"/>')

    alt = "Language share by bytes in the featured projects. " + ", ".join(summary)
    # The outer viewport follows the README column so media queries use its actual width.
    bars, labels, wide, narrow = ("\n".join(items) for items in (bars, labels, wide, narrow))
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="100%" height="116" font-family="Helvetica,Arial,sans-serif" font-weight="600" fill="#f4f8fa">
  <title>{escape(alt)}</title>
  <style>
    .wide {{font-size: 16px}}
    .narrow {{display: none}}
    @media (max-width: 735px) {{ .wide {{font-size: 13px}} }}
    @media (max-width: 615px) {{ .wide {{display: none}} .narrow {{display: inline; font-size: 13px}} }}
    @media (max-width: 320px) {{ .narrow {{font-size: 11px}} }}
  </style>
  <defs>
{labels}
  </defs>
  <rect width="100%" height="116" rx="13" fill="#0c2232"/>
  <text x="4%" y="28" font-size="13" fill="#d2e6eb">Languages in these projects (by bytes)</text>
  <svg x="4%" y="41" width="92%" height="10">
    <clipPath id="bar"><rect width="100%" height="10" rx="5"/></clipPath>
    <g clip-path="url(#bar)">
{bars}
    </g>
  </svg>
  <g class="wide">
{wide}
  </g>
  <g class="narrow">
{narrow}
  </g>
</svg>
"""
    return svg, alt


def render(readme: str, count: int, pushed: dict[str, str], sizes: Counter[str]) -> tuple[str, str]:
    svg, alt = language_chart(sizes)
    fields = {
        "public_repos": str(count),
        "languages": f"""
<a href="https://github.com/{OWNER}/{OWNER}/actions/workflows/refresh-profile.yml" title="View the daily GitHub Actions refresh"><img src="./assets/languages.svg" width="100%" alt="{escape(alt)}"></a>
""",
    }
    for name in PROJECTS:
        date = datetime.fromisoformat(pushed[name])
        fields[name] = f"{date:%b} {date.day}, {date.year}"

    for key, value in fields.items():
        marker = f"<!-- {key} -->"
        if readme.count(marker) != 1:
            raise ValueError(f"Expected exactly one {marker}")
        before, _, rest = readme.partition(marker)
        old, end, after = rest.partition("<!-- end -->")
        if not end or "<!--" in old:
            raise ValueError(f"Missing end marker after {marker}")
        readme = before + marker + value + end + after
    return readme, svg


def main():
    readme_path = ROOT / "README.md"
    readme, svg = render(readme_path.read_text(encoding="utf-8"), *load_data())
    readme_path.write_text(readme, encoding="utf-8")
    (ROOT / "assets/languages.svg").write_text(svg, encoding="utf-8")


if __name__ == "__main__":
    main()
