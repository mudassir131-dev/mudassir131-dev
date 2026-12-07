#!/usr/bin/env python3
"""Fetch live GitHub contributions for mudassir131-dev and update the local SVG graphs & boxes."""

from datetime import datetime
from pathlib import Path
import re
import urllib.request

USERNAME = "mudassir131-dev"
ASSETS_DIR = Path(__file__).resolve().parents[2] / "assets"


def fetch_contributions(username: str) -> tuple[dict[str, int], dict[str, int]]:
    url = f"https://github.com/users/{username}/contributions"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        html = resp.read().decode("utf-8", errors="replace")

    # Map id -> (date, level)
    cell_matches = re.findall(
        r'<td[^>]*id="(contribution-day-component-\d+-\d+)"[^>]*data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d)"',
        html,
    )
    if not cell_matches:
        # Fallback if attribute order differs
        td_tags = re.findall(r"<td[^>]*data-date=\"\d{4}-\d{2}-\d{2}\"[^>]*>", html)
        id_to_info = {}
        for tag in td_tags:
            m_id = re.search(r'id="(contribution-day-component-\d+-\d+)"', tag)
            m_dt = re.search(r'data-date="(\d{4}-\d{2}-\d{2})"', tag)
            m_lv = re.search(r'data-level="(\d)"', tag)
            if m_id and m_dt and m_lv:
                id_to_info[m_id.group(1)] = (m_dt.group(1), int(m_lv.group(1)))
    else:
        id_to_info = {cid: (dt, int(lv)) for cid, dt, lv in cell_matches}

    if not id_to_info:
        raise RuntimeError("No contribution cells found in GitHub response.")

    # Parse exact daily counts from <tool-tip for="...">...</tool-tip>
    tip_matches = re.findall(
        r'<tool-tip[^>]*for="(contribution-day-component-\d+-\d+)"[^>]*>(.*?)</tool-tip>',
        html,
        flags=re.DOTALL,
    )
    id_to_count: dict[str, int] = {}
    for cid, text in tip_matches:
        text_clean = text.strip()
        if text_clean.startswith("No contributions"):
            id_to_count[cid] = 0
        else:
            m_num = re.match(r"(\d[\d,]*)\s+contribution", text_clean)
            id_to_count[cid] = int(m_num.group(1).replace(",", "")) if m_num else 0

    levels_by_date: dict[str, int] = {}
    counts_by_date: dict[str, int] = {}
    for cid, (dt, lv) in id_to_info.items():
        levels_by_date[dt] = lv
        counts_by_date[dt] = id_to_count.get(cid, lv * 5)

    return levels_by_date, counts_by_date


def extract_spider_image(svg_path: Path) -> str:
    content = svg_path.read_text(encoding="utf-8")
    match = re.search(r'(<image href="data:image/png;base64,[^"]+"[^/]*/>)', content)
    if not match:
        raise RuntimeError(f"Spider image tag not found in {svg_path}")
    return match.group(1)


def build_boxes_svg(by_date: dict[str, int], spider_tag: str, mode: str) -> str:
    is_dark = mode == "dark"
    box_color = "#FFFFFF" if is_dark else "#09090B"
    dim_op = "0.10" if is_dark else "0.08"

    sorted_dates = sorted(by_date.keys())
    box_size = 12
    gap = 4
    step = box_size + gap

    first_date = datetime.strptime(sorted_dates[0], "%Y-%m-%d")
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


def build_activity_graph_svg(counts_by_date: dict[str, int], mode: str) -> str:
    is_dark = mode == "dark"
    line_col = "#F4F4F5" if is_dark else "#09090B"
    point_col = "#FFFFFF" if is_dark else "#09090B"
    area_col = "#3F3F46" if is_dark else "#A1A1AA"
    area_op = "0.38" if is_dark else "0.22"
    grid_col = "#27272A" if is_dark else "#E4E4E7"
    label_col = "#A1A1AA" if is_dark else "#52525B"

    sorted_dates = sorted(counts_by_date.keys())[-31:]
    values = [counts_by_date[d] for d in sorted_dates]
    days = [str(int(d.split("-")[2])) for d in sorted_dates]

    raw_max = max(values) if values else 10
    # Nice rounded Y-axis ceiling (multiple of 10 or 25)
    step_y = 25 if raw_max > 80 else (10 if raw_max > 25 else 5)
    y_max = max(step_y * 4, ((raw_max + step_y - 1) // step_y) * step_y)
    if y_max == raw_max and raw_max > 0:
        y_max += step_y

    w, h = 960, 290
    pad_l, pad_r, pad_t, pad_b = 70, 26, 20, 48
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b
    base_y = pad_t + plot_h

    n = len(values)
    pts = []
    for i, val in enumerate(values):
        x = pad_l + (i * plot_w / max(1, n - 1))
        y = base_y - (val / y_max) * plot_h
        pts.append((round(x, 2), round(y, 2)))

    # Smooth Catmull-Rom / cubic Bezier path clamped to baseline
    if len(pts) >= 2:
        d_parts = [f"M {pts[0][0]},{pts[0][1]}"]
        for i in range(len(pts) - 1):
            p0 = pts[i - 1] if i > 0 else pts[i]
            p1 = pts[i]
            p2 = pts[i + 1]
            p3 = pts[i + 2] if i + 2 < len(pts) else pts[i + 1]
            c1x = round(p1[0] + (p2[0] - p0[0]) / 6.0, 2)
            c1y = round(min(base_y, max(pad_t, p1[1] + (p2[1] - p0[1]) / 6.0)), 2)
            c2x = round(p2[0] - (p3[0] - p1[0]) / 6.0, 2)
            c2y = round(min(base_y, max(pad_t, p2[1] - (p3[1] - p1[1]) / 6.0)), 2)
            d_parts.append(f"C {c1x},{c1y} {c2x},{c2y} {p2[0]},{p2[1]}")
        line_path = " ".join(d_parts)
        area_path = f"{line_path} L {pts[-1][0]},{base_y} L {pts[0][0]},{base_y} Z"
    else:
        line_path = ""
        area_path = ""

    # Grid lines & Y-axis ticks (5 ticks: 0..y_max)
    grid_lines = []
    y_labels = []
    ticks = 5
    for t in range(ticks + 1):
        val = int(round((y_max / ticks) * t))
        gy = round(base_y - (t / ticks) * plot_h, 2)
        grid_lines.append(
            f'  <line x1="{pad_l}" y1="{gy}" x2="{w - pad_r}" y2="{gy}" stroke="{grid_col}" stroke-width="1" stroke-dasharray="3 3"/>'
        )
        y_labels.append(
            f'  <text x="{pad_l - 10}" y="{gy + 4}" text-anchor="end" font-family="Segoe UI, Arial, sans-serif" font-size="11" fill="{label_col}">{val}</text>'
        )

    # Vertical grid lines & X-axis day labels
    x_labels = []
    dots = []
    for i, ((px, py), day_lbl) in enumerate(zip(pts, days)):
        grid_lines.append(
            f'  <line x1="{px}" y1="{pad_t}" x2="{px}" y2="{base_y}" stroke="{grid_col}" stroke-width="1" stroke-dasharray="3 3"/>'
        )
        x_labels.append(
            f'  <text x="{px}" y="{base_y + 18}" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="11" fill="{label_col}">{day_lbl}</text>'
        )
        dots.append(
            f'  <circle cx="{px}" cy="{py}" r="3.5" fill="{point_col}"/>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="Mudassir GitHub Contribution Graph">
  <defs>
    <linearGradient id="areaFade" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{area_col}" stop-opacity="{area_op}"/>
      <stop offset="100%" stop-color="{area_col}" stop-opacity="0.04"/>
    </linearGradient>
  </defs>

  <!-- Grid -->
{chr(10).join(grid_lines)}

  <!-- Axis Labels -->
{chr(10).join(y_labels)}
{chr(10).join(x_labels)}
  <text x="20" y="{pad_t + plot_h / 2}" text-anchor="middle" transform="rotate(-90 20 {pad_t + plot_h / 2})" font-family="Segoe UI, Arial, sans-serif" font-size="12" fill="{label_col}">Contributions</text>
  <text x="{pad_l + plot_w / 2}" y="{h - 8}" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="12" fill="{label_col}">Days</text>

  <!-- Area & Smooth Curve -->
  <path d="{area_path}" fill="url(#areaFade)"/>
  <path d="{line_path}" fill="none" stroke="{line_col}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>

  <!-- Data Points -->
{chr(10).join(dots)}
</svg>
"""


def main() -> None:
    levels_by_date, counts_by_date = fetch_contributions(USERNAME)
    for mode in ("dark", "light"):
        boxes_path = ASSETS_DIR / f"contrib-boxes-{mode}-v2.svg"
        spider_tag = extract_spider_image(boxes_path)
        boxes_path.write_text(build_boxes_svg(levels_by_date, spider_tag, mode), encoding="utf-8")

        graph_path = ASSETS_DIR / f"activity-graph-{mode}.svg"
        graph_path.write_text(build_activity_graph_svg(counts_by_date, mode), encoding="utf-8")
        print(f"Updated {boxes_path.name} and {graph_path.name} ({len(levels_by_date)} days)")


if __name__ == "__main__":
    main()
