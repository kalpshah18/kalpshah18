"""Redraw the contribution spiral in the hero SVGs.

One tick per day along an involute, oldest at the centre. Longer means more
contributions; the busiest day is orange. Standard library only.

    GITHUB_TOKEN=... python scripts/update_spiral.py <login>
    python scripts/update_spiral.py --days days.json     # list of daily counts
"""
import json
import math
import os
import re
import sys
import urllib.request
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"
C = 250
T1 = math.pi / 2 + 16 * math.pi  # the outer end points straight down
T0 = T1 - 10 * math.pi
A = 226 / T1

QUERY = """query($login: String!) { user(login: $login) { contributionsCollection {
  contributionCalendar { weeks { contributionDays { contributionCount } } } } } }"""


def fetch(login):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        body = json.load(response)
    if body.get("errors"):
        sys.exit(f"GitHub API: {body['errors']}")
    calendar = body["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    return [d["contributionCount"] for w in calendar["weeks"] for d in w["contributionDays"]]


def point(t):
    return (C + A * (math.cos(t) + t * math.sin(t)), C + A * (math.sin(t) - t * math.cos(t)))


def curve():
    steps = 420
    points = (point(T0 + (T1 - T0) * i / steps) for i in range(steps + 1))
    return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in points)


def ticks(days):
    top = max(max(days), 1)
    best = days.index(max(days))
    quiet = busy = ""
    peak = ""
    for i, count in enumerate(days):
        # Even spacing by arc length, s = a t^2 / 2.
        t = math.sqrt(T0**2 + i / (len(days) - 1) * (T1**2 - T0**2))
        x, y = point(t)
        length = 2 if count == 0 else 5 + 14 * math.sqrt(count / top)
        d = f"M{x:.1f} {y:.1f}l{math.sin(t) * length:.1f} {-math.cos(t) * length:.1f}"
        if count and i == best:
            peak = d
        elif count:
            busy += d
        else:
            quiet += d
    return (
        f'<path class="quiet" d="{quiet}"/>'
        f'<path class="busy" d="{busy}"/>'
        f'<path class="peak" d="{peak}"/>'
    )


def main():
    if sys.argv[1] == "--days":
        days = json.loads(Path(sys.argv[2]).read_text())
    else:
        days = fetch(sys.argv[1])
    group = f'<g id="days">{ticks(days)}</g>'
    for path in sorted(ASSETS.glob("hero-*.svg")):
        svg, found = re.subn(r'<g id="days">.*?</g>', group, path.read_text(), flags=re.S)
        if found != 1:
            sys.exit(f"{path.name}: expected one days group, found {found}")
        path.write_text(svg)


if __name__ == "__main__":
    main()
