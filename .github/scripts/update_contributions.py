#!/usr/bin/env python3
"""Fetch live GitHub contributions for mudassir131-dev and update the animated SVG grids."""

from datetime import datetime
from pathlib import Path
import re
import urllib.request

USERNAME = "mudassir131-dev"
ASSETS_DIR = Path(__file__).resolve().parents[2] / "assets"


def fetch_contributions(username: str) -> dict[str, int]:
    url = f"https://github.com/users/{username}/contributions"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        html = resp.read().decode("utf-8", errors="replace")

    matches = re.findall(r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d)"', html)
    if not matches:
        raise RuntimeError("No contribution cells found in GitHub response.")
    return {date_str: int(level) for date_str, level in matches}


def extract_spider_image(svg_path: Path) -> str:
    content = svg_path.read_text(encoding="utf-8")
    match = re.search(r'(<image href="data:image/png;base64,[^"]+"[^/]*/>)', content)
    if not match:
        raise RuntimeError(f"Spider image tag not found in {svg_path}")
    return match.group(1)


def build_svg(by_date: dict[str, int], spider_tag: str, mode: str) -> str:
    is_dark = mode == "dark"
    box_color = "#FFFFFF" if is_dark else "#09090B"
    dim_op = "0.10" if is_dark else "0.08"

    sorted_dates = sorted(by_date.keys())
    box_size = 12
    gap = 4
    step = box_size + gap

    first_date = datetime.strptime(sorted_dates[0], "%Y-%m-%d")
    # Python weekday(): Mon=0..Sun=6 -> convert to Sun=0..Sat=6
    start_offset = (first_date.weekday() + 1) % 7

    last_idx = (len(sorted_dates) - 1) + start_offset
    total_cols = (last_idx // 7) + 1
    grid_w = (total_cols * step) - gap
    start_x = (960 - grid_w) // 2
    start_y = 14

    rects = []
    active_idx = 0
    for idx, date_str in enumerate(sorted_dates):
        lvl = by_date[date_str]
        pos = idx + start_offset
        col = pos // 7
        row = pos % 7
        x = start_x + (col * step)
        y = start_y + (row * step)

        if lvl == 0:
            rects.append(
                f'  <rect class="c0" x="{x}" y="{y}" width="{box_size}" height="{box_size}" rx="2.5" ry="2.5"/>'
            )
        else:
            delay = round(active_idx * 0.028, 3)
            rects.append(
                f'  <rect class="c{lvl}" x="{x}" y="{y}" width="{box_size}" height="{box_size}" rx="2.5" ry="2.5" style="animation-delay:{delay}s"/>'
            )
            active_idx += 1

    rects_block = "\n".join(rects)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 200" width="960" height="200" role="img" aria-label="GitHub Contribution Boxes">
  <defs>
    <style>
      @keyframes lightOn1 {{
        0%   {{ fill-opacity: {dim_op}; }}
        55%  {{ fill-opacity: 1; }}
        100% {{ fill-opacity: 0.45; }}
      }}
      @keyframes lightOn2 {{
        0%   {{ fill-opacity: {dim_op}; }}
        55%  {{ fill-opacity: 1; }}
        100% {{ fill-opacity: 0.65; }}
      }}
      @keyframes lightOn3 {{
        0%   {{ fill-opacity: {dim_op}; }}
        55%  {{ fill-opacity: 1; }}
        100% {{ fill-opacity: 0.85; }}
      }}
      @keyframes lightOn4 {{
        0%   {{ fill-opacity: {dim_op}; }}
        100% {{ fill-opacity: 1; }}
      }}
      rect {{ fill: {box_color}; }}
      .c0 {{ fill-opacity: {dim_op}; }}
      .c1 {{ animation: lightOn1 0.35s ease-out 1 both; }}
      .c2 {{ animation: lightOn2 0.35s ease-out 1 both; }}
      .c3 {{ animation: lightOn3 0.35s ease-out 1 both; }}
      .c4 {{ animation: lightOn4 0.35s ease-out 1 both; }}
    </style>
  </defs>
  <!-- 80% visible upside-down spider & web flush in bottom-right background -->
  {spider_tag}
{rects_block}
</svg>
"""


def main() -> None:
    by_date = fetch_contributions(USERNAME)
    for mode in ("dark", "light"):
        svg_path = ASSETS_DIR / f"contrib-boxes-{mode}-v2.svg"
        spider_tag = extract_spider_image(svg_path)
        svg_content = build_svg(by_date, spider_tag, mode)
        svg_path.write_text(svg_content, encoding="utf-8")
        print(f"Updated {svg_path.name} ({len(by_date)} days)")


if __name__ == "__main__":
    main()
