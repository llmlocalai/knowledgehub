#!/usr/bin/env python3
"""Tests of the linked view and of the decisions on it. A stand-in tree, no model."""
import json, os, sys, tempfile
from pathlib import Path
T = Path(tempfile.mkdtemp()); os.environ["KH_AI_DATA"] = str(T); sys.path.insert(0, str(Path(__file__).parent))
import kh_brain as B  # noqa: E402
N = [0, 0]
def ok(name, cond, extra=""):
    N[0] += bool(cond); N[1] += 1; print(("ok   " if cond else "FAIL ") + name, "" if cond else extra)
B.CARDS.mkdir(parents=True); B.LEDGERS.mkdir(parents=True); B.REF.parent.mkdir(parents=True); B.SITE.parent.mkdir(parents=True)
def book(y, cut=False, short=False):
    h = f"CVN 79 (Carrier Replacement Program, funded in FY2013). Source: FY{y} Navy shipbuilding book (Exhibit P-5c, line 2001, page 47).\n"
    r = lambda w, v: f"- CVN 79, FY{y} President's Budget: {w} ${v} million.\n"
    (B.CARDS / f"FY{y}_PB_NAVY.cards.md").write_text(h + r("Plan Costs", "40.000") + r("(HM&E)", "60.000") + r("Total Ship Estimate", "100.000") + r("2010" if cut else "Less Advance Procurement FY 2010", "30.000") + r("Net P-1 Funding", "60.000" if short else "70.000"))
book(2018); book(2019, cut=True); book(2020, short=True)
tab = lambda pb, w, v: {"id": "F1", "by": "table", "subject": f"CVN 79 {w}", "period": f"FY{pb} President's Budget", "value": f"${v} million", "fact": w, "quote": "q", "ref": "x"}
say = lambda i, fact, value, period="": {"id": i, "subject": "CVN-79 cost cap", "period": period, "fact": fact, "quote": fact, "value": value, "ref": "a/b.pdf::1", "ok": True}
(B.LEDGERS / "weapon-cost-cvn79.json").write_text(json.dumps([tab(2018, "Total Ship Estimate", "100.000"), tab(2018, "Net P-1 Funding", "70.000"), say("F2", "The FY2018 NDAA set a cost cap of $11,398,000,000.", "$11,398,000,000"),
    say("F3", "In December 2025 the Secretary raised the cost limitation from $12.936 billion to $13.529 billion.", "$13.529 billion (from $12.936 billion)"), {**say("F4", "A report says the ship was procured in FY2013.", ""), "subject": "procurement year", "period": "FY2013"}]))
d = B.build(); s = d["ships"][0]; F = {f["id"]: f for f in s["said"]}
ok("one ship, three sheets", d["n"]["ships"] == 1 and d["n"]["sheets"] == 3)
ok("both sides close, and a short one does not", s["sheets"]["2018"]["ok"] == [True, True] and s["sheets"]["2020"]["ok"] == [True, False], str(s["sheets"]))
ok("a cut label goes to the money side and is counted", s["sheets"]["2019"]["ok"] == [True, True] and d["n"]["cut"] == 1)
ok("a law is known from the next budget on", (F["F2"]["y"], F["F2"]["kb"]) == (2018, 2019), str(F["F2"]))
ok("a notice of December is known one budget later, with the new amount", F["F3"]["kb"] == 2027 and F["F3"]["v"] == 13529.0, str(F["F3"]))
ok("a report that speaks of 2013 was not known in 2013", F["F4"]["y"] is None and F["F4"]["kb"] is None)
ok("a page the mission left out is named", len(s["holes"]) == 1 and "2018" in s["holes"][0], str(s["holes"]))
sys.argv = ["x", "build"]; B.main(); ok("the page file is written", json.loads(B.SITE.read_text())["n"] == d["n"])
import kh_owner as O  # noqa: E402
act = lambda **b: O.act({"op": "brain", **b}, sys.executable)
def bad(**b):
    try: act(**b); return ""
    except O.Bad as e: return str(e)
ok("a decision needs its reason", "why" in bad(ship="CVN 79", pb="2024", expect="higher", why=""))
ok("and a real choice", "higher" in bad(ship="CVN 79", pb="2024", expect="maybe", why="because of it"))
act(ship="CVN 79", pb="2024", expect="higher", why="Construction is late", seen={"total": 100}); l = [x for x in O.decisions(400) if x["what"] == "brain"]
ok("it is kept with what was on screen", len(l) == 1 and l[0]["seen"] == {"total": 100} and l[0]["why"] == "Construction is late" and l[0]["pb"] == "2024")
print(f"{N[0]} of {N[1]} pass"); sys.exit(N[0] != N[1])
