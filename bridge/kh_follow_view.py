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
