#!/usr/bin/env python3
"""test_atlas.py - what the framework knows about its field. No model, no network.  python3 test_atlas.py"""
import json, os, re, sys, tempfile, time
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); T = Path(tempfile.mkdtemp(prefix="khatlas-")); os.environ["KH_AI_DATA"] = str(T); os.environ["AGENT_SENTINEL_DIR"] = str(T / "s")
import kh_atlas as A, kh_lab
N = F = 0
def ok(what, v, more=""):
    global N, F; N += 1; F += not v; print(f"{'ok  ' if v else 'FAIL'} {what} {'' if v else more}")
FILES = ["11-Budget-Justification/FY2027/04_Air-Force/30_Procurement/APAF_Vol1.pdf", "11-Budget-Justification/FY2027/03_Navy-MarineCorps/40_RDTandE/BA5.pdf", "10-Congressional-Direction/Mandated-Reports/Selected-Acquisition-Reports/F-35_MSAR.pdf", "08-CRS-Congressional-Research-Service/Weapon-Systems/F-35.pdf", "04-Reference-Data/USAspending/Award-Data-Archive/Contracts/FY2026_Contracts_Full.zip", "01-Regulations/FMR/v2b.pdf"]
X = A.Atlas(T / "a"); a = X.orient("F-35 cost capture by fiscal year", ["F-35", "F-35A"], FILES); st = {r["id"]: r["state"] for r in a["records"]}
ok("it knows which records should exist, and which are here", st["jproc"] == st["sar"] == st["crs"] == "here" and st["gao"] == "missing" and st["filec"] == st["award"] == "tables", st)
ok("it knows the versions and their services", a["parts"]["F-35C"] == ["Navy", "Marine Corps"] and a["none"] == ["Army"])
t = X.text(a); ok("it knows the ledgers of the services that have it, and of no other", "DEAMS" in t and "DAI since" in t and "GFEBS" not in t, t)
ok("a file gets its kind from its place", [X.kind(X.worlds["dod-fm"], f)["id"] for f in FILES] == ["jproc", "jrdte", "sar", "crs", "award", "rule"], [(X.kind(X.worlds["dod-fm"], f) or {}).get("id") for f in FILES])
q = X.open(a); ok("what was never opened becomes a search, also each version", any("Selected Acquisition" in x for x in q) and any(x.startswith("F-35B") for x in q) and not any("GAO" in x for x in q), q)
ps = [{"id": "P1", "ref": FILES[2] + "::3", "text": "F-35 Average Procurement Unit Cost (APUC) in base year 2012 dollars. Contract N00019-20-C-0009. The Joint Program Office (JPO) and program element 0604800F. The Big Bad Wolf (XYZ)."}]
g = X.absorb(a, ps); k = X.know("dod-fm"); s = k["subjects"]["f-35"]
ok("a short form is learned from the page that defines it", k["terms"]["APUC"]["means"].endswith("Average Procurement Unit Cost") and k["terms"]["JPO"]["ref"].endswith("::3") and "XYZ" not in k["terms"], k["terms"])
ok("keys are kept with their page", s["keys"]["piid"] == {"N0001920C0009": FILES[2] + "::3"} and "0604800F" in s["keys"]["pe"], s["keys"]); ok("a card is noticed once", X.absorb(a, ps)["cards"] == 0); ok("what was opened is not owed any more", not any("Selected Acquisition" in x for x in X.open(a)))
f = {"id": "F1", "fact": "The F-35A average procurement unit cost is $80 million in base year 2012 dollars.", "quote": "x", "ref": FILES[2] + "::3"}; X.place(a, f, None); ok("a number says what it is", (f["stage"], f["part"], f["who"], f["dollars"]) == ("estimate", "F-35A", "Air Force", "base-year"), f)
f = {"id": "F2", "fact": "The F-35C request is $900 million.", "quote": "x", "ref": FILES[0]}; X.place(a, f, None); ok("two services fit, so it does not pick one", f["who"] == "" and f["stage"] == "request", f)
f = {"id": "F3", "fact": "The Army requested $5 million for the F-35.", "quote": "x", "ref": FILES[0]}; X.place(a, f, None); ok("a surprise is shown and the fact is kept", a["surprises"] and a["surprises"][0]["fact"] == "F3" and f["fact"], a["surprises"])
a["guesses"] = [{"what": "Lot buys", "search": "low rate initial production lot", "why": "", "state": "guess"}]; X.absorb(a, [{"id": "P2", "ref": "x.pdf::1", "text": "Low rate initial production lot 5 of a truck"}]); ok("a guess is not confirmed by a page about something else", a["guesses"][0]["state"] == "guess")
X.absorb(a, [{"id": "P3", "ref": "x.pdf::2", "text": "F-35 low rate initial production lot 5"}]); ok("a page about the subject confirms it, with its place", a["guesses"][0]["state"] == "seen" and X.know("dod-fm")["subjects"]["f-35"]["learned"][0]["ref"] == "x.pdf::2")
X.close(a); b = A.Atlas(T / "a").orient("What did the F-35 cost?", (), FILES); ok("the next mission starts ahead", b["runs"] == 1 and b["keys"]["piid"] == ["N0001920C0009"] and "N0001920C0009" in X.text(b), b)
w = json.loads((HERE / "world-dod-fm.json").read_text()); ok("the given picture is never changed by what is learned", X.worlds["dod-fm"] == w)
c = X.orient("How do bakery ovens lose heat over a week?", (), []); ok("a field nobody described is met without a wrong picture", c["world"] == "open" and not c["records"] and X.text(c) == "" and X.report(c) == [])
X.ask(c, lambda s, u: {"more": [{"what": "Energy bills", "search": "monthly gas bill oven", "why": "shows use"}]}); ok("there curiosity is the first source", X.open(c) and "gas bill" in X.open(c)[0], X.open(c))
PG = "(U) F-35 Engine Subprogram\n(U) Current Estimate Compared with Current Baseline\nCategory (CY$M) Base Year: 2012\nAcquisition Cost\n 66,631.9\n 65,212.6\n"      # a real page, 2027
f = {"fact": "The F-35 all-variant total acquisition cost current estimate is $65,212.6M.", "subject": "total acquisition cost", "quote": "Acquisition Cost\n 66,631.9\n 65,212.6", "ok": True}
g = {**f, "fact": "The F-35 engine acquisition cost current estimate is $65,212.6M."}; h = {**f}; n = {**f}
ok("a number of a part given as one of the whole is disputed", A.bound(f, PG, ["F-35"]) and not f["ok"] and "Engine Subprogram" in f["why"] and f["scope"] == "F-35 Engine Subprogram", f)
EP = "UNCLASSIFIED\nF-35 December 2017 SAR\nF-35 Engine i\nCurrent UCR Baseline\nPAUC 21.611"; e = {"fact": "The program acquisition unit cost of all F-35 variants is $21.611 million.", "quote": "PAUC 21.611", "ok": True}
ok("a heading that names the part without the word subprogram counts too, also in a bad scan", A.bound(e, EP, ["F-35"]) and "F-35 Engine" in e["why"] and not A.bound({**e, "ok": True, "fact": "The unit cost of the F-35 engine is $21.611 million."}, EP, ["F-35"]) and not A.bound({**e, "ok": True}, "The F-35 is an aircraft\nPAUC 21.611", ["F-35"]))
ok("said as the part it stands", not A.bound(g, PG, ["F-35"]) and g["ok"] and g["scope"]); ok("a heading below the quote, or of something else, changes nothing", not A.bound(h, f["quote"] + "\n" + PG.splitlines()[0], ["F-35"]) and h["ok"] and not A.bound(n, "0358: Utility and Subsystem\n" + f["quote"], ["F-35"]) and n["ok"])
src = (HERE / "kh_atlas.py").read_text(); ok("no subject stands in the code", not re.search(r"F-35|CVN|Navy|Treasury", src.split('"""', 2)[2]))

# a whole mission: the same models and the same library, with and without the picture
LIB = {"budget": (FILES[0], "The F-35A request is $4,100 million."), "procurement unit cost": (FILES[2], "F-35 program acquisition unit cost is $158.4 million in then-year dollars."), "R-2": (FILES[1], "The F-35B request for RDT&E is $310 million."), "CRS": (FILES[3], "Congress enacted $4,300 million for the F-35A.")}
def search(b): return {"claims": []} if b["mode"] == "claims" else {"results": [{"source": f, "chunk": 1, "text": t} for w, (f, t) in LIB.items() if w.lower() in b["query"].lower()]}
def model(role, m, effort=None):
    s, u = m[0]["content"], m[1]["content"]; r = {"model": role, "seconds": 1}
    if "lead a search" in s: return {**r, "text": json.dumps({"queries": ["F-35 budget"]})}      # a lead with one idea
    if "You are curious" in s: return {**r, "text": '{"more": []}'}
    if "pull out" in s: return {**r, "text": json.dumps({"facts": [{"passage": p, "fact": t, "subject": "F-35", "value": re.search(r"\$[\d,.]+ million", t)[0], "quote": t} for p, t in re.findall(r"\[(P\d+)\] [^\n]+\n(.+)", u)]})}
    return {**r, "text": '{"disputed": []}'}
def run(atlas):
    H = T / ("m1" if atlas else "m0"); L = kh_lab.Lab(H / "f", H / "w", H / "r", None, None, None, search, model, lambda: [], lambda: {"raw": [], "live": []}, home=H / "lab", builtin=HERE / "solutions.json"); L.names_fn = lambda: FILES
    if atlas: L.atlas = A.Atlas(H / "lab")
    s = L.mem[L.start({"mission": "solve", "rounds": 3, "params": {"solution": "weapon-cost-f35"}})["id"]]
    for _ in range(200):
        if s["status"] != "running": break
        time.sleep(.05)
    L.signal(s["id"], {"signal": "approve"}) if s["status"] == "waiting" else None
    for _ in range(100):
        if s["status"] == "done": break
        time.sleep(.05)
    return s
o, n = run(False), run(True); fo, fn = [[f for f in s["ctx"]["ledger"] if f.get("round")] for s in (o, n)]
ok("without the picture the mission finds what its lead thinks of", o["status"] == "done" and len(fo) < 4, (o["status"], o["why"], len(fo))); ok("with it, it opens every kind of record it has", n["status"] == "done" and len(fn) == 4, (n["status"], n["why"], len(fn), n["ctx"].get("asked")))
ok("the report says what it rests on and what is missing", "What this work should rest on" in n["result"] and "GAO reports" in n["result"] and "not in the library" in n["result"]); ok("each number says what it is", {f["stage"] for f in fn} >= {"request", "enacted", "estimate"}, [(f["fact"], f["stage"]) for f in fn]); json.dumps(A.Atlas(T / "m1/lab").view())
print(f"{N - F} of {N} pass   facts without the picture {len(fo)}, with it {len(fn)}"); sys.exit(bool(F))
