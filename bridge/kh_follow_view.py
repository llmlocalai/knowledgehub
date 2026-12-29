"""kh_follow_view.py - what the tracing (kh_follow.py) has reached, for the page and the risk watch. Stdlib only: the bridge's own python reads it."""
from __future__ import annotations

import json, math
from pathlib import Path


def low(h, n) -> float:
    """The cautious side of a rate (Wilson, 90 percent on one side): 5 of 5 is not yet 100 percent."""
    if not n:
        return 0.0
    z, p = 1.2816, h / n
    return max(0.0, (p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n))


def load(p, d):
    try:
        return json.loads(Path(p).read_text())
    except (OSError, ValueError):
        return d


def lines(home) -> list[dict]:
    """The line of accounting of each program (kh_line.py): the filters it gives, and how well they worked."""
    ps = [load(f, {}) for f in Path(home).glob("*.json") if f.name not in ("filters.json", "budget.json")] if Path(home).exists() else []
    return [{"name": s["names"][0], "text": s["text"].split(": ", 1)[-1], "py": s.get("py") or 0, "filters": [f"{f['account']}, activity {f['activity']}" + (f", money of FY{f['years'][0]}" if s.get("py") and f["years"] == [s["py"]] else "") for f in s["filters"] if not f.get("wide")][:8],
             "finds": [f["what"] for f in s["finds"]][:3]} for s in sorted((p for p in ps if p.get("text")), key=lambda s: -s["at"])][:20]


def view(home, now=None) -> dict | None:
    home = Path(home); ps = [p for p in (load(f, {}) for f in home.glob("*.json") if f.name != "ways.json") if p.get("passes")] if home.exists() else []; now = now or {}
    if not ps:
        return {"at": now.get("at"), "said": now.get("said"), "n": 0, "programs": [], "ways": []} if now.get("at") else None
    ps.sort(key=lambda p: -p["passes"][-1]["usd"]); w = load(home / "ways.json", {})
    return {"at": max(p["at"] for p in ps), "said": now.get("said", ""), "n": len(ps),
            "programs": [{"name": p["names"][0], "passes": len(p["passes"]), **{k: p["passes"][-1][k] for k in ("contracts", "open", "usd", "one")}, "first": p["passes"][0]["contracts"], "finds": [f["what"] for f in p["finds"] if f["kind"] not in ("no paper", "unproven")][:4]} for p in ps[:20]],
            "less": [f"{p['names'][0]}: {f['what']}" for p in ps for f in p["finds"] if f["kind"] in ("less", "too much")][:10],
            "ways": sorted(({"way": k, "right": x["right"], "wrong": x["wrong"], "programs": len(x["by"])} for k, x in w.items() if x["right"] + x["wrong"]), key=lambda x: -low(x["right"], x["right"] + x["wrong"]))[:12]}


def truth(lab, ref) -> dict:
    """The gold facts, the onion, the announcements, the graph and the scout, short enough for a page. Files that are not there yet leave their part out."""
    import kh_graph, kh_news
    lab, out = Path(lab), {}; G = [load(f, {}) for f in sorted((lab / "gold").glob("*.json"))] if (lab / "gold").exists() else []; P = [load(f, {}) for f in sorted((lab / "peel").glob("*.json")) if f.name not in ("ways.json", "checks.json")] if (lab / "peel").exists() else []
    if G: out["gold"] = [{"name": s["names"][0], "text": s["text"].split(": ", 1)[-1], "finds": [f["what"] for f in s.get("finds") or []][:6]} for s in sorted(G, key=lambda s: -(s.get("at") or 0)) if s.get("names")][:20]
    if P:
        W = load(lab / "peel/ways.json", {}); name = {"account": "The whole account", "direct": "Only direct money", "activity": "Only the budget activity", "asked": "Share in the budget request", "share": "Share in the budget as it came out"}
        med = lambda v: sorted(v)[len(v) // 2]
        out["peel"] = {"programs": [{"name": s["names"][0], "text": s["text"].split(": ", 1)[-1], "open": [x["what"] + " Tested: " + x["tested"] + "." for x in s["sights"] if not x["explained"]][:5]} for s in sorted(P, key=lambda s: -(s.get("at") or 0)) if s.get("names")][:20],
                       "ways": sorted(({"way": name.get(w, w), "off": med([x[0] for x in v.values()]), "programs": len(v)} for w, v in W.items() if v), key=lambda x: x["off"])}
    for k, f, db in (("news", kh_news.view, kh_news.DB), ("graph", kh_graph.view, kh_graph.DB)):
        try:
            if Path(db).exists(): out[k] = cached(k, f, db)
        except Exception as e:  # noqa: BLE001  (a file that is being written does not take the page down)
            out[k] = {"text": f"Not readable right now: {type(e).__name__}."}
    import kh_ideas
    i = kh_ideas.view(lab)
    if i: out["ideas"] = i
    s = load(lab / "scout.json", {})
    if s.get("text"): out["scout"] = {"text": s["text"], "finds": [{"title": x["title"], "who": x["who"], "for": x.get("for", ""), "probe": x.get("probe", ""), "url": x.get("machine") or (x["files"][0]["url"] if x["files"] else "")} for x in list(s["finds"].values())[:10]]}
    return out


KEPT: dict = {}


def cached(k, f, db):
    """A view is made again only when its file changed. The page asks every few seconds."""
    m = Path(db).stat().st_mtime
    if (KEPT.get(k) or (0,))[0] != m: KEPT[k] = (m, f())
    return KEPT[k][1]
