import json
import os
import urllib.request

USER = "Dlyaan45"
OUT_DIR = "connect-badges"
FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif"

os.makedirs(OUT_DIR, exist_ok=True)

def get(url):
    headers = {"User-Agent": "Mozilla/5.0"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode())

user = get(f"https://api.github.com/users/{USER}")
repos = get(f"https://api.github.com/users/{USER}/repos?per_page=100")
stars = sum(r["stargazers_count"] for r in repos)

stats = [
    ("FOLLOWERS", user["followers"]),
    ("REPOS", user["public_repos"]),
    ("STARS", stars),
]

W, H = 480, 90
cell = W / len(stats)
items = ""
for i, (label, val) in enumerate(stats):
    cx = cell * i + cell / 2
    items += f'''
  <text x="{cx}" y="46" text-anchor="middle" fill="#f59e0b" class="num" style="animation-delay:{i*0.3}s"
        font-family="{FONT}" font-size="26" font-weight="800">{val}</text>
  <text x="{cx}" y="68" text-anchor="middle" fill="#8b949e"
        font-family="{FONT}" font-size="10.5" font-weight="600" letter-spacing="2">{label}</text>'''
    if i > 0:
        items += f'<line x1="{cell*i}" y1="22" x2="{cell*i}" y2="68" stroke="#30363d" stroke-width="1"/>'

svg = f'''<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none" xmlns="http://www.w3.org/2000/svg">
  <style>
    .pulse {{ animation: pulse 2.8s ease-in-out infinite; }}
    .runner {{ animation: run 4s linear infinite; }}
    .num {{ animation: glow 2.8s ease-in-out infinite; }}
    @keyframes pulse {{ 0%,100% {{ stroke-opacity:.45; }} 50% {{ stroke-opacity:.9; }} }}
    @keyframes run {{ from {{ stroke-dashoffset:0; }} to {{ stroke-dashoffset:-100; }} }}
    @keyframes glow {{ 0%,100% {{ opacity:.8; }} 50% {{ opacity:1; }} }}
  </style>
  <rect x="2" y="2" width="{W-4}" height="{H-4}" rx="16" fill="#0d1117" stroke="#f59e0b" stroke-width="1.2" class="pulse"/>
  <rect x="2" y="2" width="{W-4}" height="{H-4}" rx="16" pathLength="100"
        stroke="#fbbf24" stroke-width="2" stroke-linecap="round" stroke-dasharray="10 90" class="runner"/>
  {items}
</svg>
'''

out_path = os.path.join(OUT_DIR, "github-stats.svg")
with open(out_path, "w", encoding="utf-8") as f:
    f.write(svg)
print(f"Selesai: {out_path}")
