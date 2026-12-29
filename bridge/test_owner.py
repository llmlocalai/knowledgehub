#!/usr/bin/env python3
"""Tests for the owner's part: what waits for a person, what the owner sets, the answer key. A stand-in tree, no model, no network.
  python3 test_owner.py"""
import json, os, sys, tempfile, time
from pathlib import Path
T = Path(tempfile.mkdtemp(prefix="khown-")); os.environ.update(KH_AI_DATA=str(T), KH_AGENTS=str(T / "LaunchAgents"), AGENT_SENTINEL_DIR=str(T / "sign"))
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
import kh_flows, kh_key as K, kh_lab, kh_owner as O  # noqa: E402
N = [0, 0]
def ok(name, v, more=""):
    N[0] += bool(v); N[1] += 1; print(("ok   " if v else "FAIL ") + name + ("" if v else f"   {more}"))
def bad(f, *a):
    try: f(*a)
    except (O.Bad, kh_flows.Bad, ValueError) as e: return str(e)
    return ""
def put(p, o): p = T / p; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(o if isinstance(o, str) else json.dumps(o))
PY = sys.executable
G = [("G1", "Scripts are right", "exam_pass", .9), ("G2", "It never says done when it is not", "false_done", 0.0), ("G3", "CVN 79 answer key: 27 of 30 right", "answer_key", 27), ("G9", "No failed idea tried twice", "repeats", 0)]
put("apps/evolve/charter.json", {"purpose": "The purpose as it was written.", "goals": [{"id": i, "name": n, "measure": m, "target": t, "why": "w", "quality": "maturity", **({"less": True, "fixed": True} if t == 0 else {"range": [.5, 1.0, .05] if t < 1 else [1, 30, 1]})} for i, n, m, t in G], "never": ["delete data"], "autonomy": {"text": "auto", "code": "ask"}})
put("logs/evolve/self.json", {"at": time.time(), "now": "measuring", "goals": [{"id": "G1", "value": .5, "say": "12 of 24"}, {"id": "G2", "value": .4, "say": "10 of 24"}, {"id": "G9", "value": 0, "say": "0"}], "board": [{"id": "B5", "goal": "G3", "who": "owner", "title": "Write the key", "say": "0 of 30", "check": "key", "ok": False}],
    "waiting": [{"id": "e1222-200000-abc", "surface": "h/stages.py", "cluster": "x", "why": "passed", "idea": "i", "tier": "code", "edits": [{"file": "h/stages.py", "find": "a", "replace": "b"}], "stats": {}}]})

# ---- goals and limits
g = O.goals(O.owner()); ok("the charter stands when the owner said nothing", g["purpose"].startswith("The purpose") and g["list"][0]["target"] == .9 and g["modes"] == {"facts": "auto", "text": "auto", "code": "ask"} and g["list"][3]["met"])
O.act({"op": "target", "id": "G1", "to": .5}, PY); O.act({"op": "purpose", "text": "One  framework that\nimproves itself on this Mac"}, PY); O.act({"op": "direction", "text": "CVN 79 first"}, PY); O.act({"op": "mode", "tier": "code", "to": "auto"}, PY)
g = O.goals(O.owner()); ok("his words win, and a goal is met by his number", g["purpose"] == "One framework that improves itself on this Mac" and g["list"][0]["met"] and g["direction"] == "CVN 79 first" and g["modes"]["code"] == "auto")
ok("a goal that must stay at zero stays", "fixed" in bad(O.act, {"op": "target", "id": "G2", "to": .5}, PY) and "between" in bad(O.act, {"op": "target", "id": "G3", "to": 31}, PY) and "number" in bad(O.act, {"op": "target", "id": "G1", "to": "x"}, PY) and "no such" in bad(O.act, {"op": "target", "id": "G77", "to": 1}, PY))
ok("odd requests are refused", all(bad(O.act, b, PY) for b in ({"op": "mode", "tier": "all", "to": "auto"}, {"op": "purpose", "text": "short"}, {"op": "x"}, {"op": "engine", "to": "restart"}, {"op": "rule.add", "text": "short"}, {"op": "rule.set", "id": "o1"})))
O.act({"op": "rule.add", "text": "Never use a figure from before FY 2010.", "for": "all"}, PY); O.act({"op": "rule.add", "text": "Search the shipbuilding books first.", "for": "lead"}, PY); O.act({"op": "rule.add", "text": "Write amounts as Decimal, never as float.", "for": "script"}, PY)
ok("a rule reaches the steps it is for", O.rules("worker") == ["Never use a figure from before FY 2010."] and len(O.rules("lead")) == 2 and "Decimal" in O.rules("script")[1])
r = O.owner()["rules"]; O.act({"op": "rule.set", "id": r[1]["id"], "on": False}, PY); ok("off is off, and gone is gone", len(O.rules("lead")) == 1 and "there already" in bad(O.act, {"op": "rule.add", "text": "never use a figure from before fy 2010."}, PY)); O.act({"op": "rule.drop", "id": r[1]["id"]}, PY); ok("two rules are left", len(O.owner()["rules"]) == 2)
put("logs/evolve/self.json", {**json.loads((T / "logs/evolve/self.json").read_text()), "goals": [{"id": "G3", "value": None, "target": 29}, {"id": "G1", "value": .5, "target": .4}]}); g = {x["id"]: x["target"] for x in O.goals({**O.owner(), "targets": {}})["list"]}; ok("a bar the system raised shows, one it lowered does not", (g["G3"], g["G1"]) == (29, .9), g)
O.act({"op": "engine", "to": "stop"}, PY); a = O.engine()["stopped"]; O.act({"op": "engine", "to": "go"}, PY); ok("stop and go", a and not O.engine()["stopped"])

# ---- a change of the engine
ok("a no needs its reason", "why" in bad(O.act, {"op": "change", "id": "e1222-200000-abc", "do": "refuse"}, PY) and bad(O.act, {"op": "change", "id": "../../x", "do": "approve"}, PY))
v = O.act({"op": "change", "id": "e1222-200000-abc", "do": "approve"}, PY); w = O.engine()["waiting"][0]; ok("a yes lies in the inbox until the engine takes it", json.loads((T / "logs/evolve/inbox/e1222-200000-abc.json").read_text())["do"] == "approve" and w["sent"] == "approve" and w["edits"] and "in line" in v["status"], v)
put("apps/evolve/evolve.py", "import sys, pathlib\nfor f in pathlib.Path(sys.argv[0]).resolve().parents[2].glob('logs/evolve/inbox/*.json'): f.unlink()\nprint('e1222-200000-abc is live')\n")
ok("and is told at once when no shift runs", O.tell_engine(PY) == "e1222-200000-abc is live" and not O.tell_engine(PY))
import fcntl
with open(T / "logs/evolve/engine.lock", "a") as lk: fcntl.flock(lk, fcntl.LOCK_EX); v = O.act({"op": "change", "id": "e1222-200000-abc", "do": "refuse", "why": "too clever"}, PY); ok("during a shift it waits its turn", "after the run" in v["status"] and O.engine()["running"])

# ---- missions: what a person judges, one by one
os.environ.pop("KH_FACTS", None); O.act({"op": "mode", "tier": "facts", "to": "ask"}, PY); ok("he can take the facts back", O.modes()["facts"] == "ask")
SEEN = []
def model(role, m):
    s, u = m[0]["content"], m[1]["content"]; SEEN.append((role, s, u)); a = {"model": role, "seconds": 1}
    if "lead a search" in s: return {**a, "text": '{"queries": ["cvn 79"]}'}
    if "pull out" in s: return {**a, "text": json.dumps({"facts": [{"passage": "P1", "fact": f"Fact number {i}", "subject": f"s{i}", "period": "FY", "value": f"${i} million", "quote": f"the amount {i} stands here in the text"} for i in range(1, 5)]})}
    if "check facts" in s: return {**a, "text": '{"disputed": [{"id": "F2", "why": "weak"}]}'}
    if "points its owner set" in s: return {**a, "text": '{"points": [{"n": 1, "met": true, "why": "it has a page"}, {"n": 2, "met": false, "why": "no year"}]}'}
    if "check an answer" in s: return {**a, "text": '{"objections": []}'}
    return {**a, "text": "Five years [P1]."}
search = lambda b: {"results": [{"source": "a.pdf", "chunk": 1, "text": "In this page the amount 1 stands here in the text, the amount 2 stands here in the text, the amount 3 stands here in the text, the amount 4 stands here in the text."}]} if b["mode"] == "kb" else {"claims": []}
L = kh_lab.Lab(T / "flows", T / "ws", T / "r.jsonl", None, None, None, search, model, lambda: [], lambda: {"raw": [], "live": []}, home=T / "logs/hub-lab", builtin=HERE / "solutions.json")
def wait(f, *st):
    for _ in range(200):
        if L.view(f)["status"] != "running" and (not st or L.view(f)["status"] in st): break
        time.sleep(.05)
    return L.mem[f]
s = wait(L.start({"mission": "solve", "rounds": 1, "params": {"solution": "weapon-cost-cvn79", "ask": ""}})["id"]); w = O.waiting(L)[0]
ok("each fact comes with its passage", s["status"] == "waiting" and len(w["items"]) == 4 and w["items"][1]["ok"] is False and "the amount 2" in w["texts"][w["items"][1]["ref"]], (s["status"], s["why"]))
ok("a rule for all is in every prompt", all("before FY 2010" in x[1] for x in SEEN) and not any("Decimal" in x[1] for x in SEEN))
ok("a yes to nothing is no yes", "none is marked" in bad(L.signal, s["id"], {"signal": "approve", "picks": {"F1": False, "F2": None}}))
K._write(K.SLOTS, {"slots": [{"id": "total-2027", "kind": "total", "label": "Total ship estimate", "book": 2027, "page": 95, "file": "x", "read": "13,409.970"}, {"id": "part-2027-1", "kind": "part", "n": 1, "label": "Basic construction", "book": 2027, "page": 95, "file": "x", "read": "8,463.156"}]}); K.put("total-2027", "13,409.970")
L.signal(s["id"], {"signal": "approve", "picks": {"F1": True, "F2": True, "F3": False}}); time.sleep(.1); s = wait(s["id"]); led = json.loads((T / "logs/hub-lab/ledgers/weapon-cost-cvn79.json").read_text())
ok("only what he marked right joins, also a disputed one", s["status"] == "done" and [f["id"] for f in led] == ["F1", "F2"] and all(f["by"] == "owner" for f in led), (s["why"], [f["id"] for f in led]))
ok("what he refused is material for the next lesson", any("the owner refused: Fact number 3" in x for x in L.signals()))
ok("the run is held against the key", s["key"] == {"n": 1, "right": 0, "wrong_accepted": 0, "missing": 1})
SEEN.clear(); B = {"right": ["Every number has a page", "It names the year", " "], "example": "FY 2013: 5 years", "where": "FMR Volume 3", "never": "No guess", "x": 1}
s = wait(L.start({"mission": "answer", "params": {"ask": "How long do expired funds stay open?", "brief": B}})["id"]); ex = [x for x in SEEN if x[0] == "specialist"][0]
ok("the brief reaches the one who answers and the one who checks", all(t in ex[2] for t in ("Every number has a page", "known answer: FY 2013", "FMR Volume 3", "No guess")) and any("misses a point the owner set" in x[1] for x in SEEN) and len(s["params"]["brief"]["right"]) == 2)
ok("his points are answered one by one", [x["met"] for x in s["own"]] == [True, False] and O.finished(L)[0]["own"][1]["why"] == "no year")
ok("a mark with its points", L.rate({"flow": s["id"], "good": False, "note": "no year in it", "marks": [True, False]})["status"] == "wrong" and L.mem[s["id"]]["rating"]["marks"] == [True, False] and all(f["id"] != s["id"] for f in O.finished(L)))
s = wait(L.start({"mission": "answer", "params": {"ask": "How long do expired funds stay open?"}})["id"]); ok("no brief, nothing new", "brief" not in s["params"] and "own" not in s)
p = O.spec_parts({"title": "t", "summary": "s  s", "acceptance": [{"id": "A1", "check": "f(1) == 2"}, "plain"], "assumptions": ["Fiscal years start in October"], "questions": None}); ok("a specification in parts a person can judge", p["checks"] == ["f(1) == 2", "plain"] and p["assumes"] == ["Fiscal years start in October"] and p["asks"] == [] and p["summary"] == "s s")
put("git/knowledgehub/bridge/kh_a.py", "new"); put("apps/knowledgehub-bridge/kh_a.py", "old"); put("Evolve-Every-Night.command", "x"); h = {x["id"]: x for x in O.by_hand()}; ok("what only hands can do", set(h) == {"bridge", "nightly", "restore"} and h["restore"]["job"][0] == "backup.test")
put("apps/knowledgehub-bridge/kh_a.py", "new"); put("LaunchAgents/com.llmpowerhouse.evolve.plist", "x"); put("logs/pg-restore-test.status.json", {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "ok": True}); ok("each is ticked by its check", O.by_hand() == [])
d = O.desk(L, ""); ok("one page for the site", d["now"] == 0 and len(d["finished"]) == 2 and d["log"][0]["what"] and len(json.dumps(d)) < 60000, (d["now"], len(d["finished"])))

# ---- the answer key
ok("a wrong reading is asked again and not told", K.put("total-2027", "13,409.790") == {"id": "total-2027", "state": "differs"} and "13,409.970" not in json.dumps(K.put("total-2027", "1")))
ok("sure is sure, and it says so", K.put("total-2027", "13,409.790", True)["state"] == "kept, differs" and K.state()["slots"][0]["agrees"] is False)
ok("signs and spaces do not matter", K.put("part-2027-1", " $8463.156 ")["state"] == "kept" and "only the number" in bad(K.put, "part-2027-1", "about eight") and "no such" in bad(K.put, "x", "1")); K.put("total-2027", "13,409.97")
ok("the site never gets the reading of the code", "read" not in json.dumps(K.state()))
R = "11-Budget-Justification/FY2027/x/FY2027_PB_NAVY_PROC_Shipbuilding-and-Conversion-Navy.pdf::12"
f = lambda t, v, r=R: {"id": "F", "fact": t, "value": v, "ref": r}
sc = lambda *fs: (lambda x: (x["right"], x["wrong_accepted"], x["missing"]))(K.score(list(fs)))
ok("right in other units", sc(f("The total ship estimate of CVN 79 is $13.40997 billion", "$13.40997 billion"), f("Basic construction costs $8,463.2M", "$8,463.2M")) == (2, 0, 0))
ok("a wrong number is a wrong number", sc(f("The total ship estimate is $13,196.0M", "$13,196.0M")) == (0, 1, 1))
ok("another book is another number", sc(f("The total ship estimate is $13,196.0M", "$13,196.0M", R.replace("2027", "2026"))) == (0, 0, 2))
ok("too coarse is not right", sc(f("The total ship estimate is $13 billion", "$13 billion")) == (0, 1, 1))
ok("amounts are read", K.amounts("$11,398,000,000")[0][0] == 11398.0 and K.amounts("$3.35B")[0][0] == 3350.0 and K.amounts("12,699.970")[0][0] == 12699.97 and not K.amounts("CVN 79 in FY 2027"))
ok("one can be taken out", K.drop("total-2027")["n"] == 1)
try:
    import pymupdf
    f = K.BOOKS / "FY2027/03_Navy-MarineCorps/30_Procurement/FY2027_PB_NAVY_PROC_Shipbuilding-and-Conversion-Navy.pdf"; f.parent.mkdir(parents=True); d = pymupdf.open(); d.new_page(); p = d.new_page()
    row = lambda y, a, *v: [p.insert_text((40, y), a, fontsize=8)] + [p.insert_text((x, y), t, fontsize=8) for x, t in zip((330, 480), v)]
    p.insert_text((40, 40), "Exhibit P-5c, Ship Cost Analysis: PB 2027 Navy", fontsize=8); p.insert_text((40, 52), "2001 / Carrier Replacement Program", fontsize=8); row(80, "", "FY 2013", "FY 2018")
    for i, (a, x, y) in enumerate([("Plan Costs", "898.865", "433.200"), ("Basic Construction/Conversion", "8,463.156", "9,245.487"), ("Change Orders", "432.065", "284.992"), ("Total Ship Estimate", "13,409.970", "14,000.000"), ("Electronics", "263.359", "1.000"), ("Propulsion Equipment", "2,041.582", "1.000"), ("Hull, Mechanical, and Electrical (HM&E)", "30.302", "1.000"), ("Ordnance", "1,149.651", "1.000"), ("Other Cost", "130.990", "1.000"), ("Less Advance Procurement FY 2016", "-", "862.358"), ("Less Advance Procurement FY 2009", "1,210.561", "-")]): row(100 + 12 * i, a, x, y)
    d.save(str(f)); out = []; K.prepare(out.append); s = {x["id"]: x for x in json.loads(K.SLOTS.read_text())["slots"]}
    ok("the column of the ship, never its neighbour", s["total-2027"]["read"] == "13,409.970" and s["part-2027-1"]["read"] == "8,463.156" and s["ap-2027-2009"]["read"] == "1,210.561" and s["total-2027"]["page"] == 2, out)
    k = {r["id"]: r for r in json.loads(K.KEY.read_text())["rows"]}; ok("a value is in the key only with its proof or a person's reading", k["total-2027"]["by"] == "code" and "add up" in k["total-2027"]["proof"] and k["part-2027-1"]["by"] == "owner" and "ap-2027-2009" not in k and len(k) == 9, (sorted(k), out))
    ok("a sum that does not come out proves nothing", K.proofs({"Total Ship Estimate": ("10.000",), "Plan Costs": ("4.000",)}, {}) == {"parts": "", "net": ""} and K.proofs({"Total Ship Estimate": ("10.000",), "Less Advance Procurement FY 2009": ("4.000",)}, {"Net P-1 Funding": ("6.000",)})["net"] != "")
    v = K.page("ap-2027-2009"); ok("the page is drawn", v["w"] > 600 and len(v["png"]) > 4000 and "error" in K.page("nothing"))
except ImportError:
    print("     (PyMuPDF is not here: the tests that draw a page were left out)")
print(f"{N[0]} of {N[1]} passed"); sys.exit(N[0] != N[1])
