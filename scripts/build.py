#!/usr/bin/env python3
"""Build README.md and the animated SVG cards from config.json and GitHub data.

  python scripts/build.py            fetch live data, then build
  python scripts/build.py --offline  build from data/snapshot.json
"""
import base64, datetime as dt, json, math, os, random, sys, urllib.request
from collections import Counter
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS, SNAP = ROOT / "assets", ROOT / "data" / "snapshot.json"
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
USER = CFG["username"]
TOKEN = os.environ.get("GITHUB_TOKEN")
COLORS = {"Python": "#4b8bd4", "JavaScript": "#f1e05a", "TypeScript": "#3178c6", "C++": "#f34b7d",
          "C": "#8b949e", "Java": "#c8842a", "Jupyter Notebook": "#f37726", "HTML": "#e34c26", "CSS": "#8a63d2"}
GREY = "#8b949e"
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"


def get(url, body=None):
    headers = {"User-Agent": USER, "Accept": "application/vnd.github+json"}
    if TOKEN and url.startswith("https://api.github.com"):
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, data=body, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as res:
        return res.read()


def slim(r):
    return {"full_name": r["full_name"], "name": r["name"], "language": r["language"],
            "stars": r["stargazers_count"], "topics": r.get("topics", []),
            "description": r.get("description") or ""}


def fetch():
    profile = json.loads(get(f"https://api.github.com/users/{USER}"))
    repos, page = [], 1
    while True:
        batch = json.loads(get(f"https://api.github.com/users/{USER}/repos?type=owner&per_page=100&page={page}"))
        repos += [slim(r) for r in batch if not r["private"] and not r["fork"]]
        if len(batch) < 100:
            break
        page += 1
    known = {r["full_name"].lower() for r in repos}
    for full in CFG["featured"]:
        if full.lower() not in known:
            repos.append(slim(json.loads(get(f"https://api.github.com/repos/{full}"))))
    data = {"followers": profile["followers"], "public_repos": profile["public_repos"],
            "avatar_url": profile["avatar_url"], "repos": repos}
    old = json.loads(SNAP.read_text()) if SNAP.exists() else {}
    data["days"], data["avatar"] = old.get("days", []), old.get("avatar", "")
    if TOKEN:
        query = ('query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{'
                 'weeks{contributionDays{date contributionCount}}}}}}')
        out = json.loads(get("https://api.github.com/graphql",
                             json.dumps({"query": query, "variables": {"u": USER}}).encode()))
        if "errors" in out:
            raise SystemExit(f"GitHub GraphQL error: {out['errors']}")
        weeks = out["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
        data["days"] = [[d["date"], d["contributionCount"]] for w in weeks for d in w["contributionDays"]]
    try:
        raw = get(data["avatar_url"] + "&s=200")
        kind = "png" if raw[:4] == b"\x89PNG" else "gif" if raw[:3] == b"GIF" else "jpeg"
        data["avatar"] = f"data:image/{kind};base64," + base64.b64encode(raw).decode()
    except OSError as err:
        print("avatar not refreshed:", err)
    SNAP.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    return data


def text(x, y, s, size=13, fill="#e6edf3", weight=400, anchor="start", extra=""):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
            f'text-anchor="{anchor}" {extra}>{escape(str(s))}</text>')


def svg(w, h, body, style=""):
    rng = random.Random(w * h)
    stars = "".join(
        f'<circle class="tw" cx="{rng.randint(10, w-10)}" cy="{rng.randint(10, h-10)}" r="{rng.choice([.7, 1, 1.4])}" '
        f'fill="#9fb4d0" style="animation-delay:-{rng.random()*4:.1f}s"/>' for _ in range(w * h // 9000))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="{FONT}">'
            f'<style>.tw{{animation:tw 4s ease-in-out infinite}}@keyframes tw{{0%,100%{{opacity:.1}}50%{{opacity:.7}}}}'
            f'.in{{animation:in .8s ease-out both}}@keyframes in{{from{{opacity:0}}to{{opacity:1}}}}{style}'
            f'@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>'
            f'<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#101826"/>'
            f'<stop offset="1" stop-color="#0b0f17"/></linearGradient></defs>'
            f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="16" fill="url(#bg)" stroke="#263244"/>'
            f'{stars}{body}</svg>\n')


def avatar(data, cx, cy, r):
    ring = (f'<circle class="pulse" cx="{cx}" cy="{cy}" r="{r+4}" fill="none" stroke="#3fb950" stroke-width="2"/>')
    if not data.get("avatar"):
        return ring + f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#1f2a3a"/>' + text(cx, cy + 8, USER[0].upper(), 24, weight=700, anchor="middle")
    return (ring + f'<clipPath id="av"><circle cx="{cx}" cy="{cy}" r="{r}"/></clipPath>'
            f'<image href="{data["avatar"]}" x="{cx-r}" y="{cy-r}" width="{2*r}" height="{2*r}" clip-path="url(#av)"/>')


PULSE = ('.pulse{animation:pl 2.8s ease-out infinite;transform-box:fill-box;transform-origin:center}'
         '@keyframes pl{0%{transform:scale(1);opacity:.9}100%{transform:scale(1.35);opacity:0}}')


def hero(data):
    stars = sum(r["stars"] for r in data["repos"] if r["full_name"].lower().startswith(USER.lower() + "/"))
    body = (text(36, 50, "HELLO, I BUILD THINGS", 12, "#3fb950", 700, extra='letter-spacing="3"')
            + text(36, 92, USER, 34, weight=800) + text(36, 120, CFG["headline"], 15, "#a9b7c9")
            + text(36, 156, f'{data["followers"]} followers  ·  {data["public_repos"]} repositories  ·  ★ {stars}', 12, "#7d8da3")
            + '<rect class="bar" x="36" y="168" width="90" height="3" rx="1.5" fill="#3fb950"/>'
            + avatar(data, 770, 95, 56))
    return svg(880, 190, body, PULSE + '.bar{animation:bar 4s ease-in-out infinite}@keyframes bar{50%{width:240px}}')


def project_map(data):
    hidden = {h.lower() for h in CFG["hide_from_map"]} | {USER.lower()}
    repos = [r for r in data["repos"] if r["name"].lower() not in hidden]
    repos.sort(key=lambda r: (r["language"] or "~", r["name"].lower()))
    W, H, cx, cy, n = 880, 600, 440, 330, max(len(repos), 1)
    pos = []
    for i, _ in enumerate(repos):
        a = -math.pi / 2 + 2 * math.pi * i / n
        k = 1 if i % 2 == 0 or n < 8 else .66  # stagger so labels do not collide
        pos.append((cx + 340 * k * math.cos(a), cy + 205 * k * math.sin(a)))
    body = (text(36, 42, "PROJECT MAP", 12, "#3fb950", 700, extra='letter-spacing="3"')
            + text(36, 70, "Everything I build, and how it connects", 22, weight=800)
            + text(36, 90, "Bigger dots have more stars. Lines join projects that share a language or topic.", 12, "#7d8da3"))
    for i, (x, y) in enumerate(pos):
        body += f'<path class="flow spoke" d="M{cx} {cy}L{x:.1f} {y:.1f}"/>'
    e = 0
    for i in range(len(repos)):
        for j in range(i + 1, len(repos)):
            a, b = repos[i], repos[j]
            same = a["language"] and a["language"] == b["language"]
            if not (same or set(a["topics"]) & set(b["topics"])):
                continue
            (x1, y1), (x2, y2) = pos[i], pos[j]
            mx, my = (x1 + x2) / 2 * .65 + cx * .35, (y1 + y2) / 2 * .65 + cy * .35
            c = COLORS.get(a["language"], GREY)
            d = f"M{x1:.1f} {y1:.1f}Q{mx:.1f} {my:.1f} {x2:.1f} {y2:.1f}"
            body += (f'<path class="flow" d="{d}" stroke="{c}" stroke-width="1.8" opacity=".8"/>'
                     f'<circle r="3.5" fill="{c}"><animateMotion dur="{3 + e % 3}s" repeatCount="indefinite" path="{d}"/></circle>')
            e += 1
    for i, (r, (x, y)) in enumerate(zip(repos, pos)):
        c, rad = COLORS.get(r["language"], GREY), 10 + min(r["stars"], 10)
        name = r["name"].rstrip("-")
        name = name if len(name) <= 22 else name[:21] + "…"
        body += (f'<g class="in" style="animation-delay:{i*.08:.2f}s"><g class="bob" style="animation-delay:-{i*.7:.1f}s">'
                 f'<circle class="pulse" style="animation-delay:-{i*.4:.1f}s" cx="{x:.1f}" cy="{y:.1f}" r="{rad+3}" fill="none" stroke="{c}"/>'
                 f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rad}" fill="{c}"/>'
                 + text(x, y + rad + 17, name, 12, weight=700, anchor="middle", extra='stroke="#0d131f" stroke-width="3" paint-order="stroke"')
                 + text(x, y + rad + 31, f'★ {r["stars"]}', 10, "#7d8da3", anchor="middle") + '</g></g>')
    body += avatar(data, cx, cy, 40)
    style = (PULSE + '.flow{fill:none;stroke-dasharray:6 6;animation:fl 1.2s linear infinite}.spoke{stroke:#2b3a52}'
             '@keyframes fl{to{stroke-dashoffset:-12}}.bob{animation:bob 5s ease-in-out infinite}@keyframes bob{50%{transform:translateY(-4px)}}')
    return svg(W, H, body, style)


def languages(data):
    counts = Counter(r["language"] for r in data["repos"]
                     if r["language"] and r["name"].lower() != USER.lower()
                     and r["full_name"].lower().startswith(USER.lower() + "/")).most_common(6)
    top = counts[0][1] if counts else 1
    body = text(36, 40, "LANGUAGES, BY REPOSITORY", 12, "#3fb950", 700, extra='letter-spacing="3"')
    for i, (lang, c) in enumerate(counts):
        y = 70 + i * 28
        body += (text(36, y + 9, lang, 13) + f'<rect x="200" y="{y}" width="560" height="10" rx="5" fill="#1d2737"/>'
                 f'<rect class="grow" style="animation-delay:{i*.15:.2f}s" x="200" y="{y}" width="{560*c/top:.0f}" height="10" rx="5" fill="{COLORS.get(lang, GREY)}"/>'
                 + text(780, y + 9, f'{c} repo{"s" if c != 1 else ""}', 12, "#7d8da3"))
    return svg(880, 80 + 28 * max(len(counts), 1), body,
               '.grow{transform-box:fill-box;transform-origin:left;animation:gr 1.4s ease-out both}@keyframes gr{from{transform:scaleX(0)}}')


def activity(data):
    days = [(dt.date.fromisoformat(d), c) for d, c in data["days"]]
    total = sum(c for _, c in days)
    if not days:
        return svg(880, 100, text(36, 40, "ACTIVITY", 12, "#3fb950", 700, extra='letter-spacing="3"')
                   + text(36, 72, "Fills in after the first run of the Update profile workflow.", 14, "#a9b7c9"))
    longest = run = 0
    for _, c in days:
        run = run + 1 if c else 0
        longest = max(longest, run)
    current, tail = 0, list(reversed(days))
    if tail and not tail[0][1]:
        tail = tail[1:]  # today is not over yet
    for _, c in tail:
        if not c:
            break
        current += 1
    body = text(36, 40, "ACTIVITY · LAST 26 WEEKS", 12, "#3fb950", 700, extra='letter-spacing="3"')
    if days:
        end = days[-1][0]
        start = end - dt.timedelta(days=(end.weekday() + 1) % 7 + 25 * 7)
        by_day, peak = dict(days), max(c for _, c in days) or 1
        for k in range((end - start).days + 1):
            c = by_day.get(start + dt.timedelta(days=k), 0)
            col, row = divmod(k, 7)
            fill = "#1a2333" if not c else ["#0e4429", "#006d32", "#26a641", "#39d353"][min(3, int(4 * c / peak - .001))]
            body += f'<rect class="in" style="animation-delay:{col*.04:.2f}s" x="{36+col*20}" y="{62+row*20}" width="15" height="15" rx="3" fill="{fill}"/>'
    for i, (label, value) in enumerate([("CURRENT STREAK", f"{current} days"), ("LONGEST STREAK", f"{longest} days"),
                                        ("CONTRIBUTIONS, PAST YEAR", total)]):
        body += text(600, 72 + i * 52, label, 11, "#7d8da3", extra='letter-spacing="1.5"') + text(600, 96 + i * 52, value, 22, weight=800)
    return svg(880, 224, body)


def card(repo, i):
    c = COLORS.get(repo["language"], GREY)
    words, lines = repo["name"].replace("-", " ").replace("_", " ").split(), [""]
    for w in words:
        if lines[-1] and len(lines[-1]) + len(w) > 18:
            lines.append("")
        lines[-1] = (lines[-1] + " " + w).strip()
    body = (f'<circle class="orb" cx="360" cy="70" r="90" fill="{c}" opacity=".16"/>'
            f'<circle class="orb" style="animation-delay:-3s" cx="420" cy="190" r="60" fill="{c}" opacity=".12"/>')
    body += "".join(text(28, 58 + k * 36, line, 29, weight=800) for k, line in enumerate(lines[:3]))
    desc = repo["description"]
    if desc and len(lines) < 3:
        body += text(28, 172, desc if len(desc) <= 58 else desc[:57].rstrip() + "…", 13, "#a9b7c9")
    body += (f'<path d="M1 196H479" stroke="#263244"/><circle cx="34" cy="222" r="7" fill="{c}"/>'
             + text(50, 227, repo["language"] or "Project", 13, weight=700)
             + text(452, 227, f'★ {repo["stars"]}   View repo →', 13, "#a9b7c9", anchor="end")
             + f'<rect class="border" x="2" y="2" width="476" height="244" rx="15" fill="none" stroke="{c}" stroke-width="2" style="animation-delay:-{i}s"/>')
    return svg(480, 248, body, '.orb{animation:ob 6s ease-in-out infinite}@keyframes ob{50%{transform:translate(-18px,12px)}}'
               '.border{stroke-dasharray:180 1260;animation:bd 7s linear infinite}@keyframes bd{to{stroke-dashoffset:-1440}}')


def still(path, alt):
    # <picture> is meant to stop GitHub from turning the image into a link.
    return f'<picture><source srcset="{path}"><img src="{path}" alt="{alt}" width="100%"></picture>'


def main():
    offline = "--offline" in sys.argv
    data = json.loads(SNAP.read_text(encoding="utf-8")) if offline else fetch()
    ASSETS.mkdir(exist_ok=True)
    for old in ASSETS.glob("*.svg"):
        old.unlink()
    out = {"hero": hero(data), "project-map": project_map(data), "languages": languages(data), "activity": activity(data)}
    by_name = {r["full_name"].lower(): r for r in data["repos"]}
    cards = []
    for i, full in enumerate(CFG["featured"]):
        repo = by_name.get(full.lower())
        if not repo:
            raise SystemExit(f"Featured repo not found: {full} (check config.json)")
        slug = "card-" + full.lower().replace("/", "-")
        out[slug] = card(repo, i)
        cards.append(f'<a href="https://github.com/{repo["full_name"]}"><img src="assets/{slug}.svg" alt="{repo["name"]}" width="49%"></a>')
    for name, content in out.items():
        (ASSETS / f"{name}.svg").write_text(content, encoding="utf-8")
    readme = [still("assets/hero.svg", "hardhik00007"), still("assets/project-map.svg", "Animated map of my projects"),
              "## Up close", '<p align="center">\n' + "\n".join(cards) + "\n</p>",
              still("assets/languages.svg", "Languages by repository"), still("assets/activity.svg", "Contribution activity")]
    (ROOT / "README.md").write_text("<!-- Generated by scripts/build.py. Edit config.json, not this file. -->\n\n"
                                    + "\n\n".join(readme) + "\n", encoding="utf-8")
    print(f"Built {len(out)} cards")


if __name__ == "__main__":
    main()
