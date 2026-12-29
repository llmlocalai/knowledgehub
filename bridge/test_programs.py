"""Checks of the money picture (kh_programs.py). Reads the finished tables only."""
import json, os, sys
from pathlib import Path
D = Path(os.environ.get("WP_OUT") or Path(os.environ.get("KH_AI_DATA") or "/Volumes/AI_DATA") / "data/reference/programs")
T = {n: json.loads((D / f"{n}.json").read_text())["rows"] for n in ("programs", "years", "lines", "costs", "totals", "tests", "parts")}
bad = 0


def ok(what, a, b=True):
    global bad
    bad += a != b; print("ok  " if a == b else "FAIL", what, "" if a == b else f"{a!r} != {b!r}")


P = {p["pid"]: p for p in T["programs"]}; s = lambda r, f: sum(x.get(f) or 0 for x in r)
ok("each program once", len(P), len(T["programs"]))
ok("obligated never outside its certain range", [p["program"] for p in P.values() if not p["lo"] - .2 <= p["ob"] <= p["hi"] + .2], [])
ok("never more obligated than money", [p["program"] for p in P.values() if p["ob"] > p["fund"] + .2], [])
ok("never more spent than obligated", [p["program"] for p in P.values() if p["out"] > p["ob"] * 1.02 + 1], [])
for f, g in (("req27", "request"), ("mand27", "mandatory")):
    ok(f"{f}: programs and year totals agree", abs(s(P.values(), f) - s([t for t in T["totals"] if t["year"] == "FY2027" and not t["part"].startswith("Classified")], g)) < 5)
    ok(f"{f}: lines and year totals agree", abs(s(T["lines"], f) - s([t for t in T["totals"] if t["year"] == "FY2027"], g)) < 50)
ok("no FY2027 law is shown", [y["pid"] for y in T["years"] if y["year"] == "FY2027" and y.get("enacted")], [])
ok("each line has department, account, activity and line", [x["id"] for x in T["lines"] if not (x["a1"] and x["a3"] and x["b2"] and x["b4"])], [])
W = [p for p in P.values() if not p.get("auto")]; K = {}
for p in W:
    if p.get("dod"): K[p["dod"]] = p
ok("DoD's own list: at least 60 systems compared", len(K) >= 60); ok("the loop never makes a row of DoD's table worse", [k for k, p in K.items() if p["row_gap"] > p["row_gap0"] + 1], [])
t = T["tests"][0]; ok("what was learned helps on two books it never saw", t["exam2025_new"] > t["exam2025_old"] and t["exam2024_new"] > t["exam2024_old"]); ok("lines and Treasury File A: three of four account years within 2 percent", t["within2"] / t["account_years"] > .75)
ok("spent against program reports: middle error under 20 percent", t["spent_median"] < .2)
Q = [x for x in T["parts"] if x["kind"] == "construction"]; ok("no construction project is counted twice", len({(x["pid"], x["account"], x["line"], x.get("part"), x["name"], x.get("y25"), x.get("y26"), x.get("y27")) for x in Q}), len(Q))
print("all right" if not bad else f"{bad} wrong"); sys.exit(bool(bad))
