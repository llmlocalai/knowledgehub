#!/usr/bin/env python3
"""kh_coach.py - the coach's side of the desk, for Claude Code on the Mac.
  kh_coach.py list
  kh_coach.py show <ticket>
  kh_coach.py reply <ticket> --for lead|worker|expert --rule "..." --why "..."
  kh_coach.py close <ticket> --why "what mended it, and where the proof stands"
  kh_coach.py sweep          closes what code can prove to be settled: the risk is cleared, or the fault was not seen again for two days
A reply is one rule. It changes nothing by itself: the Mac tests it on the sealed exam and the owner approves it."""
import argparse, json, os, sys, time
from pathlib import Path

DESK = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA")) / "logs/hub-lab/coach"


def shut(f, t, why, by):
    t.update(status="closed", closed={"why": why[:400], "by": by, "at": time.strftime("%Y-%m-%d %H:%M")})
    x = f.with_suffix(".tmp"); x.write_text(json.dumps(t, indent=1)); x.replace(f)


def sweep(desk=DESK, logs=None, now=None) -> dict:
    """Close what is settled, with the proof in the ticket. A ticket whose cause is gone hides the ones that are real: on 2026-12-31 there were 21 open and none had ever been closed."""
    logs, now, done = Path(logs or Path(desk).parents[1]), now or time.time(), []
    load = lambda p: json.loads(p.read_text()) if p.exists() else {}
    R = {r.get("ticket"): r for r in (load(logs / "risks/risks.json").get("risks") or {}).values()}; C: dict = {}
    for c in (load(logs / "conductor/state.json").get("cases") or {}).values():
        if c.get("ticket"): C.setdefault(c["ticket"], []).append(c)
    roots = {v.get("ticket"): k for k, v in (load(logs / "conductor/state.json").get("roots") or {}).items()}
    cls = {}
    for c in (load(logs / "conductor/state.json").get("cases") or {}).values(): cls.setdefault(f"{c.get('kind')}|{c.get('sig')}", []).append(c)
    for f in sorted(Path(desk).glob("[cr]*.json")):
        t = load(f)
        if t.get("status") != "open": continue
        r = R.get(t["id"]); cs = C.get(t["id"]) or cls.get(roots.get(t["id"]), [])
        if r and r["state"] == "cleared": shut(f, t, f"The check {r['check'] or 'of the risk'} passes: {r['proof']}", "code"); done.append(t["id"])
        elif t["id"].startswith("c") and cs and all(c.get("state") in ("solved", "gone") and now - (c.get("last") or now) > 2 * 86400 for c in cs): shut(f, t, "The fault was not seen again for two days and no case of it is open.", "code"); done.append(t["id"])
    return {"closed": done, "open": sum(load(f).get("status") == "open" for f in Path(desk).glob("[cr]*.json"))}


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("do", choices=["list", "show", "reply", "close", "sweep"]); a.add_argument("ticket", nargs="?", default="")
    a.add_argument("--for", dest="who", choices=["lead", "worker", "expert"]); a.add_argument("--rule", default=""); a.add_argument("--why", default="")
    a = a.parse_args()
    if a.do == "sweep":
        print(json.dumps(sweep())); return 0
    if a.do == "list":
        for f in sorted(DESK.glob("[cr]*.json")):
            t = json.loads(f.read_text()); print(f"{t['id']}  {t['status']:9s} {t['mission']:8s} {t['ask'][:70]}  {t['note'][:80]}")
        return 0
    f = DESK / f"{Path(a.ticket).name}.json"
    if not f.exists():
        print("no such ticket"); return 1
    t = json.loads(f.read_text())
    if a.do == "show":
        print(json.dumps(t, indent=1)); return 0
    if a.do == "close":
        if len(a.why) < 20:
            print("say what mended it: --why, 20 characters or more"); return 1
        shut(f, t, a.why, "coach"); print(f"{t['id']} closed."); return 0
    if not a.who or not 15 <= len(a.rule) <= 300:
        print("give --for and a --rule of 15 to 300 characters"); return 1
    t.update(status="answered", reply={"for": a.who, "rule": a.rule, "why": a.why[:300], "at": time.strftime("%Y-%m-%d %H:%M")})
    f.write_text(json.dumps(t, indent=1)); print(f"{t['id']} answered. The owner starts its trial from the Improve page.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
