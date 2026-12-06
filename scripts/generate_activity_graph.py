#!/usr/bin/env python3
"""
Generates an animated dark-mode GitHub Contribution Activity Line Graph SVG
matching the classic dark-blue glowing line chart style, using real GitHub
GraphQL contributionCalendar data (last 31 days).
"""
import json
import os
import subprocess
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "mradityasonicse")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT_PATH = Path(__file__).resolve().parent.parent / "activity-graph.svg"


def fetch_last_31_days() -> tuple[list[dict], int]:
    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                date
                contributionCount
              }
            }
          }
        }
      }
    }
    """
    if TOKEN:
        req = urllib.request.Request(
            "https://api.github.com/graphql",
            data=json.dumps({"query": query, "variables": {"login": USERNAME}}).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {TOKEN}",
                "Content-Type": "application/json",
                "User-Agent": "mradityasonicse-profile-updater",
            },
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    else:
        raw = subprocess.check_output(
            [
                "gh",
                "api",
                "graphql",
                "-F",
                f"login={USERNAME}",
                "-f",
                f"query={query}",
            ],
            text=True,
        )
        payload = json.loads(raw)

    cal = payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    return days[-31:], cal["totalContributions"]


def build_svg(days: list[dict], total_contribs: int) -> str:
    w, h = 920, 320
    pad_l, pad_r, pad_t, pad_b = 72, 36, 56, 52
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b

    counts = [int(d["contributionCount"]) for d in days]
    max_val = max(counts) if counts else 10
    y_max = max(10, ((max_val + 4) // 5) * 5)

    pts = []
    n = max(1, len(days) - 1)
    for i, d in enumerate(days):
        x = pad_l + (plot_w * i) / n
        y = pad_t + plot_h - (plot_h * (int(d["contributionCount"]) / y_max))
        pts.append((x, y, int(d["contributionCount"]), d["date"]))

    # Smooth Catmull-Rom-like cubic path
    path_d = f"M {pts[0][0]:.1f} {pts[0][1]:.1f}"
    for i in range(1, len(pts)):
        x0, y0 = pts[i - 1][0], pts[i - 1][1]
        x1, y1 = pts[i][0], pts[i][1]
        cx = (x0 + x1) / 2
        path_d += f" C {cx:.1f} {y0:.1f}, {cx:.1f} {y1:.1f}, {x1:.1f} {y1:.1f}"

    area_d = f"{path_d} L {pts[-1][0]:.1f} {pad_t + plot_h:.1f} L {pts[0][0]:.1f} {pad_t + plot_h:.1f} Z"

    grid_lines = []
    steps = 5
    for i in range(steps + 1):
        val = int(round((y_max / steps) * i))
        yy = pad_t + plot_h - (plot_h * (val / y_max))
        grid_lines.append(
            f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{w - pad_r}" y2="{yy:.1f}" stroke="#21262d" stroke-width="1" />'
        )
        grid_lines.append(
            f'<text x="{pad_l - 12}" y="{yy + 4:.1f}" text-anchor="end" fill="#8b949e" font-family="ui-monospace, SFMono-Regular, monospace" font-size="11">{val}</text>'
        )

    v_lines = []
    x_labels = []
    for i, (x, _, _, dt) in enumerate(pts):
        v_lines.append(
            f'<line x1="{x:.1f}" y1="{pad_t}" x2="{x:.1f}" y2="{pad_t + plot_h}" stroke="#161b22" stroke-width="1" />'
        )
        if i % 3 == 0 or i == len(pts) - 1:
            day_label = dt.split("-")[2]
            x_labels.append(
                f'<text x="{x:.1f}" y="{pad_t + plot_h + 22}" text-anchor="middle" fill="#8b949e" font-family="ui-monospace, SFMono-Regular, monospace" font-size="11">{day_label}</text>'
            )

    dots = []
    for i, (x, y, c, dt) in enumerate(pts):
        r = "4.2" if c > 0 else "2.5"
        fill = "#bfdbfe" if c > 0 else "#3b82f6"
        pulse = (
            f'<animate attributeName="r" values="3.5;5.5;3.5" dur="2.6s" begin="{(i % 7) * 0.25:.2f}s" repeatCount="indefinite"/>'
            if c >= max(3, y_max * 0.35)
            else ""
        )
        dots.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{fill}" stroke="#3b82f6" stroke-width="1.5"><title>{dt}: {c} contributions</title>{pulse}</circle>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="{USERNAME}'s Contribution Graph ({total_contribs} yearly contributions)">
  <defs>
    <linearGradient id="areaGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#3b82f6" stop-opacity="0.32"/>
      <stop offset="100%" stop-color="#3b82f6" stop-opacity="0.02"/>
    </linearGradient>
    <filter id="glow" x="-10%" y="-10%" width="120%" height="120%">
      <feGaussianBlur stdDeviation="2.5" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
  </defs>

  <rect width="{w}" height="{h}" rx="12" fill="#0d1117"/>
  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="11.25" fill="none" stroke="#30363d" stroke-width="1.2"/>

  <text x="{w / 2:.1f}" y="30" text-anchor="middle" fill="#e6edf3" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif" font-size="14" font-weight="600">{USERNAME}'s Contribution Graph ({total_contribs} contributions / yr)</text>
  <text x="22" y="{pad_t + plot_h / 2:.1f}" text-anchor="middle" fill="#8b949e" font-family="ui-monospace, SFMono-Regular, monospace" font-size="11" transform="rotate(-90 22 {pad_t + plot_h / 2:.1f})">Contributions</text>
  <text x="{pad_l + plot_w / 2:.1f}" y="{h - 12}" text-anchor="middle" fill="#8b949e" font-family="ui-monospace, SFMono-Regular, monospace" font-size="11">Last 31 Days (Day of Month)</text>

  {''.join(v_lines)}
  {''.join(grid_lines)}
  {''.join(x_labels)}

  <path d="{area_d}" fill="url(#areaGrad)"/>
  <path d="{path_d}" fill="none" stroke="#60a5fa" stroke-width="2.6" stroke-linecap="round" filter="url(#glow)" stroke-dasharray="2400" stroke-dashoffset="2400">
    <animate attributeName="stroke-dashoffset" from="2400" to="0" dur="1.8s" fill="freeze" calcMode="spline" keySplines="0.2 0.8 0.2 1"/>
  </path>

  {''.join(dots)}
</svg>
"""


def main() -> None:
    days, total_contribs = fetch_last_31_days()
    svg = build_svg(days, total_contribs)
    OUT_PATH.write_text(svg, encoding="utf-8")
    print(f"Wrote {OUT_PATH} ({len(days)} days, {total_contribs} yearly contributions)")


if __name__ == "__main__":
    main()
