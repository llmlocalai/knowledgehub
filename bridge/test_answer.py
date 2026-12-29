"""Checks of kh_answer.py against numbers that are printed in the reports. They were read by eye on 2026-12-29."""
import os, sys
import kh_answer as B
if not B.T("deals"): print("no tables here"); sys.exit(0)
bad = 0


def ok(what, a):
    global bad
    bad += not a; print("ok  " if a else "FAIL", what)


C, F = B.answers(["CVN 79", "John F. Kennedy"]), B.answers(["F-35", "Joint Strike Fighter"]); t = lambda O, q: " ".join(O.get(q, {}).get("lines", []))
ok("CVN 79 is found as a ship of the Ford class", B.find(["CVN 79"])[0]["program"].startswith("Ford") and B.find(["CVN 79"])[1])
ok("the ship is meant, also when the class is named too", B.find(["CVN 79", "Ford class", "CVN 78"])[1] is not None)
ok("CVN 79: ceiling and price at completion (MSAR, page 39)", "$4,717.7 million" in t(C, "exposure") and "$4,683.4 million" in t(C, "exposure"))
ok("CVN 79: cost variance now and in December 2023", "minus $895.1 million" in t(C, "performance") and "minus $850.1 million" in t(C, "performance") and "minus $42.1 million" in t(C, "performance"))
ok("CVN 79: another ship's contract stays out", "N0002416C2116" not in t(C, "exposure"))
ok("Ford class: 6 ships and $122.2 billion, not the 2022 total", "$122.2 billion" in t(C, "growth") and "6 units" in t(C, "growth"))
ok("CVN 79: what CBO says", "CBO" in t(C, "independent"))
ok("CVN 79: the booked value stays open", C["asset"]["full"] is False)
ok("F-35: unit cost against both baselines (MSAR, page 23)", "1.3 percent over" in t(F, "limit") and "13.9 percent over" in t(F, "limit"))
ok("F-35: $536.2 billion and $1,395.0 billion", "$536.2 billion" in t(F, "outside") and "$1,395.0 billion" in t(F, "outside"))
ok("F-35: 872 of 2,470 delivered", "872 of 2,470" in t(F, "delivery"))
ok("F-35: the auditors' word is about the F-35", "Joint Strike Fighter Program assets" in t(F, "asset"))
ok("a name nobody knows gets no answer", B.answers(["Zeppelin 9"]) == {})
ok("every line has its source", all(len(x["lines"]) == len(x["refs"]) and all(x["refs"]) for O in (C, F) for x in O.values()))
import kh_case, tempfile
K = kh_case.Case(tempfile.mkdtemp(), "weapon-cost-t", ["CVN 79"]); K._b, K.hull = {}, False
K.learn([dict(fact="In December 2025 the Secretary of the Navy increased the Cost Limitation Baseline for CVN 79 from $12.936 billion to $13.529 billion.", subject="CVN 79", period="2025", value="", ref="a::page 8"), dict(fact="CVN 79, FY2027 President's Budget: Total Ship Estimate $13,410.0 million.", subject="CVN 79", period="FY2027", value="", ref="b::page 1")])
L = " ".join(K.answer(next(q for q in K.V["questions"] if q["id"] == "limit"))["lines"]); ok("raised from A to B: B is the limit, and the estimate is under it", "$13,529.0 million" in L and "$119.0 million under" in L)
print("all right" if not bad else f"{bad} wrong"); sys.exit(bool(bad))
