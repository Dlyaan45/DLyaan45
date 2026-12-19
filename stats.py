import json
import os
import urllib.request
from datetime import date, datetime, timedelta, timezone
from xml.sax.saxutils import escape

USER = "Dlyaan45"
OUT_DIR = "connect-badges"
TOKEN = os.environ.get("GH_STATS_TOKEN") or os.environ.get("GITHUB_TOKEN")
FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif"
AMBER, AMBER_LIGHT = "#f59e0b", "#fbbf24"
TEXT, MUTED, BG = "#e6edf3", "#8b949e", "#0d1117"

if not TOKEN:
    raise SystemExit("Token tidak ditemukan. Set GITHUB_TOKEN atau GH_STATS_TOKEN.")

os.makedirs(OUT_DIR, exist_ok=True)


def gql(query, variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "User-Agent": "stats-script",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.loads(r.read().decode())
    if "errors" in data:
        raise RuntimeError(data["errors"])
    return data["data"]


# ---------- Ambil data ----------
PROFILE_Q = """
query($login:String!){
  user(login:$login){
    createdAt
    followers{ totalCount }
    publicRepos: repositories(privacy:PUBLIC){ totalCount }
    pullRequests{ totalCount }
    issues{ totalCount }
    repositoriesContributedTo(first:1, contributionTypes:[COMMIT,ISSUE,PULL_REQUEST,REPOSITORY]){ totalCount }
    repositories(first:100, ownerAffiliations:OWNER, isFork:false){
      nodes{
        stargazerCount
        languages(first:10, orderBy:{field:SIZE, direction:DESC}){
          edges{ size node{ name color } }
        }
      }
    }
  }
}"""

YEAR_Q = """
query($login:String!,$from:DateTime!,$to:DateTime!){
  user(login:$login){
    contributionsCollection(from:$from, to:$to){
      totalCommitContributions
      restrictedContributionsCount
      contributionCalendar{ weeks{ contributionDays{ date contributionCount } } }
    }
  }
}"""

profile = gql(PROFILE_Q, {"login": USER})["user"]
repos = profile["repositories"]["nodes"]

stars = sum(r["stargazerCount"] for r in repos)
followers = profile["followers"]["totalCount"]
public_repos = profile["publicRepos"]["totalCount"]
prs = profile["pullRequests"]["totalCount"]
issues = profile["issues"]["totalCount"]
contributed_to = profile["repositoriesContributedTo"]["totalCount"]

# Bahasa
lang_bytes, lang_color = {}, {}
for r in repos:
    for e in r["languages"]["edges"]:
        n = e["node"]["name"]
        lang_bytes[n] = lang_bytes.get(n, 0) + e["size"]
        lang_color[n] = e["node"]["color"] or "#8b949e"

# Commit + kalender kontribusi per tahun
start_year = int(profile["createdAt"][:4])
total_commits = 0
days = {}
for y in range(start_year, datetime.now(timezone.utc).year + 1):
    c = gql(YEAR_Q, {
        "login": USER,
        "from": f"{y}-01-01T00:00:00Z",
        "to": f"{y}-12-31T23:59:59Z",
    })["user"]["contributionsCollection"]
    total_commits += c["totalCommitContributions"] + c["restrictedContributionsCount"]
    for w in c["contributionCalendar"]["weeks"]:
        for d in w["contributionDays"]:
            days[d["date"]] = d["contributionCount"]

# ---------- Hitung streak ----------
today = date.today()
dates = sorted(date.fromisoformat(d) for d in days if date.fromisoformat(d) <= today)
total_contrib = sum(days[d.isoformat()] for d in dates)

longest = run = 0
longest_end = None
prev = None
for d in dates:
    if days[d.isoformat()] > 0:
        run = run + 1 if prev and (d - prev).days == 1 else 1
        prev = d
        if run > longest:
            longest, longest_end = run, d
    else:
        run, prev = 0, None

current = 0
cursor = today
if days.get(cursor.isoformat(), 0) == 0:
    cursor -= timedelta(days=1)  # hari ini boleh kosong
while days.get(cursor.isoformat(), 0) > 0:
    current += 1
    cursor -= timedelta(days=1)


# ---------- SVG ----------
CSS = """
  <style>
    .pulse { animation: pulse 2.8s ease-in-out infinite; }
    .runner { animation: run 5s linear infinite; }
    .fade { opacity: 0; animation: fadeIn .7s ease-out forwards; }
    .glow { animation: glow 2.8s ease-in-out infinite; }
    .grow { transform-origin: left center; animation: grow 1.2s ease-out both; }
    @keyframes pulse { 0%,100% { stroke-opacity:.45; } 50% { stroke-opacity:.9; } }
    @keyframes run { from { stroke-dashoffset:0; } to { stroke-dashoffset:-100; } }
    @keyframes fadeIn { from { opacity:0; transform:translateY(6px); } to { opacity:1; transform:none; } }
    @keyframes glow { 0%,100% { opacity:.8; } 50% { opacity:1; } }
    @keyframes grow { from { transform:scaleX(0); } to { transform:scaleX(1); } }
  </style>"""


def shell(w, h, body):
    return f'''<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" xmlns="http://www.w3.org/2000/svg">
{CSS}
  <rect x="2" y="2" width="{w-4}" height="{h-4}" rx="16" fill="{BG}" stroke="{AMBER}" stroke-width="1.2" class="pulse"/>
  <rect x="2" y="2" width="{w-4}" height="{h-4}" rx="16" pathLength="100"
        stroke="{AMBER_LIGHT}" stroke-width="2" stroke-linecap="round" stroke-dasharray="8 92" class="runner"/>
{body}
</svg>
'''


def fmt(n):
    return f"{n:,}"


def summary_card():
    """Kartu ringkas lama: Followers, Repos, Stars."""
    items = [("FOLLOWERS", followers), ("REPOS", public_repos), ("STARS", stars)]
    w, h = 480, 90
    cell = w / len(items)
    body = ""
    for i, (label, val) in enumerate(items):
        cx = cell * i + cell / 2
        body += f'''
  <g class="glow" style="animation-delay:{i*0.3}s">
    <text x="{cx}" y="46" text-anchor="middle" fill="{AMBER}" font-family="{FONT}" font-size="26" font-weight="800">{fmt(val)}</text>
  </g>
  <text x="{cx}" y="68" text-anchor="middle" fill="{MUTED}" font-family="{FONT}" font-size="10.5" font-weight="600" letter-spacing="2">{label}</text>'''
        if i > 0:
            body += f'\n  <line x1="{cell*i}" y1="22" x2="{cell*i}" y2="68" stroke="#30363d" stroke-width="1"/>'
    return shell(w, h, body)


def stats_card():
    rows = [
        ("Total Stars", stars),
        ("Total Commits", total_commits),
        ("Total PRs", prs),
        ("Total Issues", issues),
        ("Contributed to", contributed_to),
    ]
    w, h = 495, 195
    body = (f'<text x="25" y="38" fill="{AMBER}" font-family="{FONT}" font-size="17" '
            f'font-weight="800">{escape(USER)}\'s GitHub Stats</text>')
    for i, (label, val) in enumerate(rows):
        y = 70 + i * 24
        body += f'''
  <g class="fade" style="animation-delay:{i*0.12}s">
    <rect x="25" y="{y-9}" width="8" height="8" rx="2" fill="{AMBER}"/>
    <text x="42" y="{y}" fill="{TEXT}" font-family="{FONT}" font-size="13.5">{label}:</text>
    <text x="230" y="{y}" fill="{AMBER}" font-family="{FONT}" font-size="14" font-weight="700">{fmt(val)}</text>
  </g>'''
    body += f'''
  <g class="glow">
    <text x="385" y="105" text-anchor="middle" fill="{AMBER}" font-family="{FONT}" font-size="34" font-weight="800">{fmt(total_contrib)}</text>
    <text x="385" y="128" text-anchor="middle" fill="{MUTED}" font-family="{FONT}" font-size="10.5" font-weight="600" letter-spacing="2">CONTRIBUTIONS</text>
  </g>'''
    return shell(w, h, body)


def langs_card():
    top = sorted(lang_bytes.items(), key=lambda x: -x[1])[:6]
    total = sum(v for _, v in top) or 1
    w, h = 300, 195
    bar_x, bar_w = 25, w - 50
    body = f'<text x="25" y="38" fill="{AMBER}" font-family="{FONT}" font-size="17" font-weight="800">Top Languages</text>'
    body += f'<clipPath id="bar"><rect x="{bar_x}" y="55" width="{bar_w}" height="10" rx="5"/></clipPath>'
    body += '<g clip-path="url(#bar)"><g class="grow">'
    x = bar_x
    for name, v in top:
        seg = bar_w * v / total
        body += f'<rect x="{x:.2f}" y="55" width="{seg:.2f}" height="10" fill="{lang_color[name]}"/>'
        x += seg
    body += '</g></g>'
    for i, (name, v) in enumerate(top):
        col, row = i % 2, i // 2
        lx, ly = 25 + col * 130, 95 + row * 26
        pct = v / total * 100
        body += f'''
  <g class="fade" style="animation-delay:{i*0.1}s">
    <circle cx="{lx+4}" cy="{ly-4}" r="4.5" fill="{lang_color[name]}"/>
    <text x="{lx+16}" y="{ly}" fill="{TEXT}" font-family="{FONT}" font-size="12">{escape(name)}</text>
    <text x="{lx+16}" y="{ly+12}" fill="{MUTED}" font-family="{FONT}" font-size="10">{pct:.1f}%</text>
  </g>'''
    return shell(w, h, body)


def streak_card():
    w, h = 495, 150
    col = w / 3

    def fmt_range(d):
        return d.strftime("%b %d, %Y") if d else "-"

    longest_start = longest_end - timedelta(days=longest - 1) if longest_end else None
    longest_txt = f"{fmt_range(longest_start)} - {fmt_range(longest_end)}" if longest_end else "-"
    first = dates[0].strftime("%b %d, %Y") if dates else "-"

    body = f'''
  <line x1="{col}" y1="30" x2="{col}" y2="120" stroke="#30363d"/>
  <line x1="{col*2}" y1="30" x2="{col*2}" y2="120" stroke="#30363d"/>

  <g class="glow">
    <text x="{col/2}" y="68" text-anchor="middle" fill="{AMBER}" font-family="{FONT}" font-size="30" font-weight="800">{fmt(total_contrib)}</text>
  </g>
  <text x="{col/2}" y="92" text-anchor="middle" fill="{TEXT}" font-family="{FONT}" font-size="12" font-weight="600">Total Contributions</text>
  <text x="{col/2}" y="110" text-anchor="middle" fill="{MUTED}" font-family="{FONT}" font-size="9.5">{first} - Present</text>

  <circle cx="{col*1.5}" cy="62" r="34" stroke="#30363d" stroke-width="4"/>
  <circle cx="{col*1.5}" cy="62" r="34" stroke="{AMBER}" stroke-width="4" stroke-linecap="round" class="pulse"/>
  <text x="{col*1.5}" y="70" text-anchor="middle" fill="{AMBER}" font-family="{FONT}" font-size="26" font-weight="800">{current}</text>
  <text x="{col*1.5}" y="118" text-anchor="middle" fill="{TEXT}" font-family="{FONT}" font-size="12" font-weight="700">Current Streak</text>
  <text x="{col*1.5}" y="134" text-anchor="middle" fill="{MUTED}" font-family="{FONT}" font-size="9.5">{today.strftime("%b %d, %Y")}</text>

  <g class="glow">
    <text x="{col*2.5}" y="68" text-anchor="middle" fill="{AMBER}" font-family="{FONT}" font-size="30" font-weight="800">{longest}</text>
  </g>
  <text x="{col*2.5}" y="92" text-anchor="middle" fill="{TEXT}" font-family="{FONT}" font-size="12" font-weight="600">Longest Streak</text>
  <text x="{col*2.5}" y="110" text-anchor="middle" fill="{MUTED}" font-family="{FONT}" font-size="9.5">{longest_txt}</text>'''
    return shell(w, h, body)


for fn, content in [
    ("github-summary.svg", summary_card()),
    ("github-stats.svg", stats_card()),
    ("top-langs.svg", langs_card()),
    ("streak.svg", streak_card()),
]:
    with open(os.path.join(OUT_DIR, fn), "w", encoding="utf-8") as f:
        f.write(content)
    print("Selesai:", os.path.join(OUT_DIR, fn))
