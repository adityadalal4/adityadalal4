"""Count all-time commits for a GitHub user and draw them as an SVG card.

Runs in GitHub Actions with GITHUB_TOKEN. Sums commit contributions over every year the
account has been active (private ones are included when "Include private contributions"
is turned on in the profile settings), then writes dist/commit-stats.svg.

Usage: python commit_card.py <username> <output.svg>
"""
import datetime as dt
import json
import os
import sys
import urllib.request

API = "https://api.github.com/graphql"


def graphql(query, variables):
    req = urllib.request.Request(
        API,
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if body.get("errors"):
        raise RuntimeError(body["errors"])
    return body["data"]


YEARS = """query($login: String!) {
  user(login: $login) {
    contributionsCollection { contributionYears }
    repositories(ownerAffiliations: OWNER, privacy: PUBLIC) { totalCount }
  }
}"""

YEAR = """query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      totalCommitContributions
      restrictedContributionsCount
    }
  }
}"""


def count(login):
    info = graphql(YEARS, {"login": login})["user"]
    years = sorted(info["contributionsCollection"]["contributionYears"])
    per_year = {}
    for y in years:
        c = graphql(YEAR, {"login": login, "from": f"{y}-01-01T00:00:00Z", "to": f"{y}-12-31T23:59:59Z"})
        c = c["user"]["contributionsCollection"]
        # restrictedContributionsCount covers private contributions of every kind; most are commits.
        per_year[y] = c["totalCommitContributions"] + c["restrictedContributionsCount"]
    return per_year, info["repositories"]["totalCount"]


def fmt(n):
    return f"{n:,}"


def card(total, this_year, year, repos, since):
    w, h = 495, 165
    stats = [(fmt(this_year), f"Commits in {year}"), (fmt(repos), "Public repos"), (str(since), "Coding since")]
    cols = "".join(
        f'<text x="300" y="{50 + i * 40}" class="v">{v}</text>'
        f'<text x="300" y="{65 + i * 40}" class="l">{label}</text>'
        for i, (v, label) in enumerate(stats)
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{fmt(total)} total commits">
<style>
  .t {{ font: 600 15px 'Segoe UI', Ubuntu, sans-serif; fill: #5cc5bf; }}
  .big {{ font: 800 46px 'Segoe UI', Ubuntu, sans-serif; fill: #ffffff; }}
  .sub {{ font: 500 13px 'Segoe UI', Ubuntu, sans-serif; fill: #8b949e; }}
  .v {{ font: 700 18px 'Segoe UI', Ubuntu, sans-serif; fill: #ffffff; }}
  .l {{ font: 400 11px 'Segoe UI', Ubuntu, sans-serif; fill: #8b949e; }}
  .grow {{ animation: grow 1.2s ease-out forwards; transform-origin: 25px 140px; transform: scaleX(0); }}
  @keyframes grow {{ to {{ transform: scaleX(1); }} }}
</style>
<rect width="{w}" height="{h}" rx="6" fill="#0d1117"/>
<text x="25" y="35" class="t">⚡ Total commits</text>
<text x="25" y="96" class="big">{fmt(total)}</text>
<text x="25" y="120" class="sub">across all of GitHub, all time</text>
<rect x="25" y="136" width="230" height="6" rx="3" fill="#0e3b38"/>
<rect x="25" y="136" width="230" height="6" rx="3" fill="#5cc5bf" class="grow"/>
<line x1="275" y1="30" x2="275" y2="140" stroke="#21262d"/>
{cols}
</svg>
"""


def main():
    login, out = sys.argv[1], sys.argv[2]
    per_year, repos = count(login)
    year = dt.date.today().year
    total = sum(per_year.values())
    since = min(per_year) if per_year else year
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w") as f:
        f.write(card(total, per_year.get(year, 0), year, repos, since))
    print(f"total={total} per_year={per_year} repos={repos}")


if __name__ == "__main__":
    main()
