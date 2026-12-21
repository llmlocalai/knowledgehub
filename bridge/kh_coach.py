#!/usr/bin/env python3
"""kh_coach.py - the coach's side of the desk, for Claude Code on the Mac.
  kh_coach.py list
  kh_coach.py show <ticket>
  kh_coach.py reply <ticket> --for lead|worker|expert --rule "..." --why "..."
A reply is one rule. It changes nothing by itself: the Mac tests it on the sealed exam and the owner approves it."""
import argparse, json, os, sys, time
from pathlib import Path

DESK = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA")) / "logs/hub-lab/coach"


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("do", choices=["list", "show", "reply"]); a.add_argument("ticket", nargs="?", default="")
    a.add_argument("--for", dest="who", choices=["lead", "worker", "expert"]); a.add_argument("--rule", default=""); a.add_argument("--why", default="")
    a = a.parse_args()
    if a.do == "list":
        for f in sorted(DESK.glob("c*.json")):
            t = json.loads(f.read_text()); print(f"{t['id']}  {t['status']:9s} {t['mission']:8s} {t['ask'][:70]}  {t['note'][:80]}")
        return 0
    f = DESK / f"{Path(a.ticket).name}.json"
    if not f.exists():
        print("no such ticket"); return 1
    t = json.loads(f.read_text())
    if a.do == "show":
        print(json.dumps(t, indent=1)); return 0
    if not a.who or not 15 <= len(a.rule) <= 300:
        print("give --for and a --rule of 15 to 300 characters"); return 1
    t.update(status="answered", reply={"for": a.who, "rule": a.rule, "why": a.why[:300], "at": time.strftime("%Y-%m-%d %H:%M")})
    f.write_text(json.dumps(t, indent=1)); print(f"{t['id']} answered. The owner starts its trial from the Improve page.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
