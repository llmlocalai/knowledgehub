#!/usr/bin/env python3
"""test_self.py - the framework chooses its own work. Real passages of four manuals and reports (self-sample.json), problems that are not weapon cost, and a clock moved by hand.
The models are stand-ins: one that writes a sound plan, one that promises nonsense. What is tested is the machine around them.  python3 test_self.py"""
import json, os, re, sys, tempfile, time
import os; os.environ["KH_FACTS"] = "ask"      # a person judges here. What code and a second AI judge alone is in test_review.py
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); T = Path(tempfile.mkdtemp(prefix="khself-")); os.environ.update(KH_AI_DATA=str(T), AGENT_SENTINEL_DIR=str(T / "s"))
import kh_atlas, kh_case as C, kh_lab, kh_self as K, kh_risk
N = F = 0
def ok(what, v, more=""):
    global N, F; N += 1; F += not v; print(f"{'ok  ' if v else 'FAIL'} {what} {'' if v else more}")
P = json.loads((HERE / "self-sample.json").read_text(encoding="utf-8"))["passages"]
Q = lambda ask, who, words, do="words": {"ask": ask, "for": who, "do": do, "words": words, "find": " ".join(words if isinstance(words[0], str) else words[0])}
PLAN = {"readers": [{"name": "Contracting officer", "decides": "whether to approve a payment"}, {"name": "Paying office", "decides": "whether to release money"}, {"name": "Auditor", "decides": "whether the control works"}],
        "questions": [Q("Who approves a progress payment?", ["Contracting officer", "Paying office"], ["progress payment", "approve"]), Q("When is a payment held back?", ["Paying office", "Auditor"], ["withhold", "suspend", "reduce"]), Q("What must be reviewed before payment?", ["Contracting officer", "Auditor"], ["review", "verify"]),
                      Q("What speaks against the control working?", ["Auditor"], ["risk", "deficien", "not consistently"]), Q("What does somebody outside say?", ["Auditor"], ["zzz outside view"]), Q("Which record proves it?", ["Auditor", "Paying office"], ["voucher", "invoice"])]}
ok("a sound plan is taken, and a question about doubt is added", (lambda p: p["own"] and len(p["roles"]) == 3 and len(p["questions"]) == 7 and p["questions"][-1]["do"] == "doubts")(C.check_plan(PLAN)))
def refused(p):
    try: C.check_plan(p); return False
    except ValueError: return True
ok("a plan that asks nobody, asks one thing twice, or is no plan is refused", refused({"readers": PLAN["readers"], "questions": [Q("x y z?", ["Nobody"], ["abc"])] * 9}) and refused({"readers": PLAN["readers"][:1], "questions": PLAN["questions"]}) and refused("yes") and refused({"readers": PLAN["readers"], "questions": [PLAN["questions"][0]] * 6}))
ok("words of a model can not become a pattern that does harm", (lambda p: re.compile(p["quantities"]["q1a"]).search("xyz(a+)+$") and not re.compile(p["quantities"]["q1a"]).search("xyzaaaa"))(C.check_plan({**PLAN, "questions": [Q("Odd words?", ["Auditor"], ["xyz(a+)+$"]), *PLAN["questions"]]})))
clock = [time.time()]; said = []
real = time.time; kh_time = type("t", (), {}); C.time = type("tt", (), {"time": staticmethod(lambda: clock[0])})
def model(role, m, effort=None):
    s, u = m[0]["content"], m[1]["content"]; said.append((s, u))
    if "how to know that a problem is solved" in s: r = json.dumps(PLAN if not bad else {"readers": []})
    elif "got no answer in two runs" in s: r = json.dumps({"questions": [{"id": "q5", "words": ["best practices", "GAO"], "find": "GAO independent assessment"}]})
    elif "every reader" in s: r = json.dumps({"wonder": ["Which payments were made without a review?"]})
    elif "lead a search" in s: r = '{"queries": []}'
    elif '"passage"' in s and "facts" in s:
        L = []
        for pid, text in re.findall(r"\[(P\d+)\] [^\n]*\n(.*?)(?=\n\[P\d+\]|\Z)", u, re.S):
            for x in [x.strip() for x in re.split(r"(?<=\.)\s+", text) if 60 < len(x.strip()) < 330][:3]: L.append({"fact": x, "subject": "payment", "period": "", "value": "", "quote": x, "passage": pid})
        r = json.dumps({"facts": L})
    else: r = '{"more": [], "facts": [], "disputed": [], "objections": []}' if "JSON" in s else "Done [P1]."
    return {"model": role, "seconds": 1, "text": r}
def search(b):
    if b["mode"] == "claims": return {"claims": []}
    w = set(re.findall(r"[a-z]{4,}", b["query"].lower())); L = sorted(P, key=lambda p: -sum(x in p["text"].lower() for x in w)); return {"results": L[:3]}
bad = False
SOL = [{"id": f"s-{i}", "name": n, "family": f, "goal": "Find who has to do what, and what proves that it was done, with the page.", "entities": [e], "measures": ["who", "what", "proof"], "sources": [], "rules": [], "seeds": [n]} for i, (n, f, e) in enumerate((("Progress payments and their review", "Payment control", "progress payment"), ("Property records of equipment", "Asset records", "equipment"), ("Cost estimates that did not hold", "Estimates", "estimate")))]
(T / "sol.json").write_text(json.dumps([kh_lab.clean_solution(x) for x in SOL]))
L = kh_lab.Lab(T / "f", T / "ws", T / "r", None, None, None, search, model, lambda: [], lambda: {"raw": [], "live": []}, home=T / "lab", builtin=T / "sol.json"); L.names_fn = lambda: ["a/x.pdf"]; L.atlas = kh_atlas.Atlas(T / "lab")
def one(sid):
    s = L.mem[L.start({"mission": "solve", "rounds": 2, "auto": True, "line": True, "params": {"solution": sid}})["id"]]
    for _ in range(2400):
        if s["status"] not in ("running", "queued"): break
        time.sleep(.02)
    return s
M = lambda: K.Self(T / "lab", now=lambda: clock[0]); S = M(); a = S.board(L.solutions()); ok("it knows its problems before it has done anything, and says so", len(a) == 3 and not any(b["not_now"] for b in a) and "no problem now" in S.say()[0], (a, S.say()))
trail = []
for day in range(36):
    S = M(); x = S.choose(L.solutions()); trail.append(x["id"])
    if x["do"] == "solve": s = one(x["id"]); assert s["status"] in ("done", "waiting"), (s["why"], [e["text"] for e in s["events"]][-6:])
    clock[0] += 30 * 3600
S = M(); S.settle(); print("     its own choices, one each 30 hours:", " ".join(t or "-" for t in trail)) ; cs = {c["id"]: c for c in C.cases(T / "lab/case")}
ok("a problem that is no weapon gets its own plan and its own readers", (T / "lab/case/plans/s-0.json").exists() and {r["name"] for r in C.view(T / "lab/case")[0]["roles"]} == {"Contracting officer", "Paying office", "Auditor"}); ok("it works on all of them without being asked", set(cs) == {"s-0", "s-1", "s-2"} and set(trail[:3]) == set(cs), trail)
ok("answers come from real pages, each with its source", any("progress payment" in l.lower() for a in cs["s-0"]["answers"] for l in a["lines"]) and all(a["refs"] for c in cs.values() for a in c["answers"] if a["lines"] and a["id"] != "doubt"), [(a["ask"], a["lines"][:1]) for a in cs["s-0"]["answers"]]); ok("one document alone does not settle a question", any(a["why"] == "only one document says it" for c in cs.values() for a in c["answers"]) or all(a["state"] != "partly" for c in cs.values() for a in c["answers"]))
ok("a question that nobody could answer is asked in other words, and then answered", any(isinstance(w, list) and "best practices" in w for q in C.plan_of(T / "lab/case", {"id": "s-2"})["questions"] for w in q.get("words", [])) and any(a["id"] == "q5" and a["state"] != "open" for c in cs.values() for a in c["answers"]), {i: [(a["id"], a["state"]) for a in c["answers"]] for i, c in cs.items()})
R = S.s["runs"]; ok("before each run a forecast, after it the difference", len(R) >= 5 and all("expect" in r and "got" in r for r in R), len(R)); ok("its trust in itself follows what came, not what it hoped", S.trust() != 1 and abs(S.trust() - max(.2, min(1.5, (sum(max(0, r["got"] or 0) for r in S.s["runs"][-10:]) + .1) / (sum(r["expect"] for r in S.s["runs"][-10:]) + .1)))) < .01, S.trust())
ok("two runs without a step: it rests, longer each time", max(b["dry"] for b in S.board(L.solutions())) >= 2 and trail.count("") >= 3, trail); ok("it says it in plain words", any("I expected" in l for l in S.say()), S.say()); print("    ", "\n     ".join(S.say()))
Q = T / "restart"; Q.mkdir(); fc = lambda i, t, **k: {"id": f"F{i}", "fact": t, "subject": "", "quote": t, "value": "", "period": "", "ref": f"{i}.pdf::1", "round": 1, "ok": True, **k}
for n, (st, au, led) in enumerate((("waiting", False, [fc(1, "One thing."), fc(2, "Another thing.")]), ("waiting", None, [fc(1, "One thing."), fc(3, "A sum.", by="table")]), ("waiting", False, [fc(1, "One thing.")]), ("queued", True, []))):
    (Q / f"2026010{n + 1}-000000-aaaaa{n}.json").write_text(json.dumps({"id": f"2026010{n + 1}-000000-aaaaa{n}", "mission": "solve", "title": "x", "ask": "", "params": {"solution": "s-0" if n < 3 else "s-1"}, "plan": ["approve"], "i": 0, "at": "approve", "status": st, "auto": au, "line": True, "round": 1, "rounds": 1, "done": [], "gate": None, "events": [], "seq": 0, "started": time.time() - 100 + n, "finished": None, "why": "", "result": None, "ctx": {"ledger": led}}))
R2 = kh_lab.Lab(Q, T / "ws2", T / "r2", None, None, None, search, model, lambda: [], lambda: {"raw": [], "live": []}, home=T / "lab2", builtin=T / "sol.json"); V = sorted(R2.mem.values(), key=lambda s: s["id"])
ok("after a restart one card for each problem, and no fact is lost", [v["status"] for v in V[:3]] == ["stopped", "stopped", "running"] and {f["fact"] for f in V[2]["ctx"]["ledger"]} == {"One thing.", "Another thing."} and "moved to" in V[0]["why"], [(v["status"], v["why"]) for v in V])
[v.update(status="waiting", params={"solution": f"s-{i}"}, auto=False) for i, v in enumerate(V[:3])]; ok("results that wait for a person hold up no work, whoever started them", R2._open() == 0)
W = [s for s in L.mem.values() if s["status"] == "waiting"]; ok("work goes on while the owner is away: one card for each problem, and it holds all that was found", len(L.mem) >= 8 and len(W) == len({s["params"]["solution"] for s in W}) <= 3 and max(int(s["gate"]["title"].split()[0]) for s in W) > 9, [(s["params"]["solution"], s["gate"]["title"][:60]) for s in W])
w0 = W[0]; n0 = len(C.Case(T / "lab/case", w0["params"]["solution"], ["x"]).s["facts"]); ids = [f["id"] for f in w0["ctx"]["ledger"] if f.get("round") or f.get("pending")]; L.signal(w0["id"], {"signal": "approve", "picks": {ids[0]: True, ids[1]: False}})
for _ in range(400):
    if w0["status"] == "done": break
    time.sleep(.02)
ok("his yes joins the ledger, his no leaves the case, what he did not mark stays open", w0["status"] == "done" and len(L._get(f"ledgers/{w0['params']['solution']}.json", [])) == 1 and len(C.Case(T / "lab/case", w0["params"]["solution"], ["x"]).s["facts"]) == n0 - 1, (w0["status"], w0["why"], n0))
ok("the next lead hears what earlier runs taught", any("In problems of this kind the answers came from: the library" in u for s, u in said if "lead a search" in s) and any("Not settled:" in u for s, u in said)); ok("what the owner has not judged is known and not accepted", all(len(L._get(f"ledgers/{i}.json", [])) <= 1 for i in cs) and any(f.get("pending") for s in L.mem.values() for f in s["ctx"].get("ledger") or []))
# problems nobody asked about
B = {"s-0": [{"subject": "progress payment rate", "period": "budget 2026", "values": {"$80.0 million": ["F1"], "$95.0 million": ["F2"]}}]}; H = [{"name": "GAO reports", "paths": [r"gao"], "n": 40}, {"name": "Treasury manuals (TFM)", "paths": [r"tfm-"], "n": 12}, {"name": "Rare things", "paths": [r"rare"], "n": 1}]; made = []
S = M(); clock[0] += 30 * 86400; S.choose(L.solutions(), make=lambda x: made.append(kh_lab.clean_solution(x)) or L._put(f"solutions/{x['id']}.json", made[-1]), ledgers=B, holdings=H); ok("two sources that disagree become a problem of its own", len(made) == 1 and "$80.0 million against $95.0 million" in made[0]["goal"], made)
S = M(); S.choose(L.solutions(), make=made.append, ledgers=B, holdings=H); ok("not a second one the same day", len(made) == 1); clock[0] += 3 * 86400; S = M(); S.choose(L.solutions(), make=lambda x: made.append(x) or L._put(f"solutions/{x['id']}.json", kh_lab.clean_solution(x)), ledgers=B, holdings=H); ok("records that lie here unused become one, a kind that was used or is rare does not", len(made) == 2 and "Treasury manuals" in made[1]["name"], made[1:])
S = M(); S.s["now"] = None; S.s["runs"] = [{"from": "owner", "at": 0, "end": 0, "expect": .1, "got": .1, "family": "x", "name": "x"}] * 5; ok("after five runs for the owner one goes to a problem it found", S.choose(L.solutions())["id"] in S.s["found"]); S = M(); ok("it does not pile up work that waits for the owner", S.choose(L.solutions(), {}, total=12)["do"] == "follow" and "pile up" in S.s["now"]["why"])
S = M(); S.s["runs"] = [{"from": "owner", "at": 0, "end": 0, "expect": .4, "got": .01, "family": "x", "name": "x"}] * 10; ok("one that promises too much is counted on less", S.trust() < .25 and S.expect({"id": "zz", "family": "zz"}, None) < .09, S.trust())
bad = True; L._put("solutions/s-9.json", kh_lab.clean_solution({**SOL[0], "id": "s-9"})); s = one("s-9"); ok("a model that can not write a plan: the mission still ends, and no false goal is kept", s["status"] in ("done", "waiting") and not (T / "lab/case/plans/s-9.json").exists() and any("No usable plan" in e["text"] for e in s["events"]), s["why"])
X = C.Case(T / "lab/case", "s-0", ["x"]); f = X.s["facts"][0]; n = len(X.s["facts"]); X.drop([f]); ok("what is called wrong leaves the case", len(X.s["facts"]) == n - 1 and X.names == ["progress payment"], X.names)
R9 = type("R", (), {"me": staticmethod(lambda: K.view(T / "lab", L.solutions())), "now": staticmethod(lambda: clock[0] + 5 * 86400)}); ok("the risk watch sees a framework that stopped choosing", kh_risk.awake(R9)[0] is False, kh_risk.awake(R9)); v = K.view(T / "lab", L.solutions()); ok("the page has its data", v["say"] and v["board"] and v["runs"])
print(f"{N - F} of {N} pass"); sys.exit(bool(F))
