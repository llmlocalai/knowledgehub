#!/usr/bin/env python3
"""test_risk.py - risks against faults made on purpose. No model, no network, a clock that can be moved.  python3 test_risk.py"""
import json, os, subprocess, sys, tarfile, tempfile, time
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); T = Path(tempfile.mkdtemp(prefix="khrisk-")); os.environ["KH_AI_DATA"] = str(T); os.environ["AGENT_SENTINEL_DIR"] = str(T / "s")
import kh_lab, kh_risk as K
N = F = 0
def ok(what, v, more=""):
    global N, F; N += 1; F += not v; print(f"{'ok  ' if v else 'FAIL'} {what} {'' if v else more}")
GOOD = {"tables": {"awards": {"x": 1}, "file C": {"x": 1}}, "proof": {"state": "proven", "text": "10 of 10 known totals come out right."}, "quarters": [{"fy": 2025, "how": "copies", "use": ["FY2025P09"]}], "learned": [], "unsure": [], "notes": [], "sf133": 3.0}
class World:
    def __init__(self, name, look=None, model=None):
        self.t, self.x, self.tick, self.said = time.time(), look if look is not None else dict(GOOD), [], []
        self.ai = T / name; (self.ai / "logs/hub-flows").mkdir(parents=True); (self.ai / "live").mkdir(); (self.ai / "git").mkdir(); self.m = model or (lambda r, m: {"text": ""})
        self.L = kh_lab.Lab(self.ai / "logs/hub-flows", self.ai / "ws", self.ai / "r", None, None, None, lambda b: {"results": [{"source": "a.pdf", "chunk": 1, "text": "The F-35 cost was $900 million in 2025. " * 3}]} if b["mode"] == "kb" else {"claims": []}, self.fm, lambda: [], lambda: {"raw": [], "live": []}, home=self.ai / "lab", builtin=HERE / "solutions.json")
        self.R = self.new()
    def new(self): return K.Risks(self.ai, self.L, lambda: self.x, self.model, lambda *a: self.tick.append(a) or "t1", lambda: {}, repo=self.ai / "git", live=self.ai / "live", now=lambda: self.t, quick=True)
    def fm(self, role, m, effort=None): s = m[0]["content"]; return {"model": role, "seconds": 1, "text": '{"objections": []}' if "JSON" in s else "The F-35 cost was $900 million in 2025 [P1]."}
    def model(self, r, m): self.said.append(m); return self.m(r, m)
    def go(self, n=1, sec=61):
        n = max(n, len(K.KNOWN) + 3) if n >= 12 else n        # every known risk gets its turn
        for _ in range(n):
            self.t += sec; self.R.step()
        return self
    def r(self, w): return next((r for r in self.R.s["risks"].values() if w in r["check"] or w in r["what"]), None)
    def ask(self, q="What did the F-35 cost?"):
        s = self.L.mem[self.L.start({"mission": "answer", "params": {"ask": q}})["id"]]
        for _ in range(200):
            if s["status"] not in ("running", "queued"): break
            time.sleep(.02)
        return s

W = World("a"); ok("the gaps the build left open are known from the first minute", len(W.R.s["risks"]) == len(K.KNOWN)); W.go(14)
ok("tables that prove themselves clear the risk", all(W.r(c)["state"] == "cleared" for c in ("tables.shape", "tables.proof", "tables.quarters")), W.r("tables.shape"))
ok("what can not be judged yet stays open and has a day", W.r("models.room")["state"] == "open" and W.r("models.room")["due"] > W.t); ok("nothing is without a plan, a check or a day", W.R.view()["bare"] == 0)

# the risk of 12-26: the columns have other names
W = World("b", {**GOOD, "tables": {"awards": None, "file C": {"x": 1}}, "unsure": ["contracts: federal_action_obligation could be a or b."], "proof": {"state": "none", "why": "no award table"}}); W.go(12); r = W.r("tables.shape")
ok("unreadable tables: true, first it repairs itself, then the coach gets it with what was seen", r["state"] == "ticket" and [t["move"] for t in r["tries"]][:2] == ["heal", "ticket"] and "could be a or b" in W.tick[0][1], (r, W.tick))
W.x = dict(GOOD); W.R.looked = None; W.t += 86400; W.go(14); ok("the check goes on after the ticket, and clears it when the cause is gone", W.r("tables.shape")["state"] == "cleared")

W = World("c", {**GOOD, "proof": {"state": "failed", "text": "8 of 10 known totals come out right."}}); W.go(16); r = W.r("tables.proof"); ok("wrong totals: the source is on hold", W.R.held("tables") and "hold" in [t["move"] for t in r["tries"]] and r["state"] == "ticket", r)
s = W.R.new() if False else W.new(); ok("a hold survives a restart", s.held("tables")); W.x = dict(GOOD); W.R.looked = None; W.t += 2 * 86400; W.go(14); ok("and ends by itself when the totals are right", not W.R.held("tables"))
# what helped is used first
W = World("d"); W.R.s["helps"]["tables.proof"] = {"hold": [3, 0], "heal": [0, 2]}; W.x = {**GOOD, "proof": {"state": "failed", "text": "x"}}; W.go(12); ok("what helped goes first, what failed twice is left out", [t["move"] for t in W.r("tables.proof")["tries"]][0] == "hold" and "heal" not in [t["move"] for t in W.r("tables.proof")["tries"]], W.r("tables.proof")["tries"])

# a mission admits a gap
W = World("e"); s = W.ask(); W.L._tell(s, "search", "note", "File D could not be opened, so its values are assumed."); W.go(1); r = W.r("File D"); ok("a gap that a mission admits becomes a risk with a plan and a day", r and r["plan"] and r["due"] > W.t and "mission" in r["by"][0], r)
W.go(20); ok("with no check it does not lie around: the coach is asked for one", r["state"] == "ticket" and any("Write a check" in t[2] for t in W.tick), (r, W.tick)); n = len(W.R.s["risks"]); s2 = W.ask("What did the F-35 cost in all?"); W.L._tell(s2, "search", "note", "File D could not be opened, so its values are assumed."); W.go(2); ok("the same gap again is counted, not listed twice", len(W.R.s["risks"]) == n and r["seen"] == 2, (n, len(W.R.s["risks"]), r["seen"]))

# the second look: suppose it is wrong
A = json.dumps({"risks": [{"what": "The 900 million may be a sum over two years.", "quote": "The F-35 cost was $900 million in 2025"}, {"what": "Something that nobody wrote at all.", "quote": "the moon is made of cheese"}]})
W = World("f", model=lambda r, m: {"text": A}); s = W.ask(); W.go(1); r = W.r("two years"); ok("a doubt counts only when it points at words of the result", r and not W.r("nobody wrote"), list(W.R.s["risks"])); W.go(len(K.KNOWN) + 1)
ok("one source is not enough: a second look is started", any(t["move"] == "second" for t in r["tries"]) and r.get("run") in W.L.mem and "another source" in W.L.mem[r["run"]]["ask"], r)
for _ in range(100):
    if W.L.mem[r["run"]]["status"] in ("done", "waiting", "failed"): break
    time.sleep(.02)
W.go(14, 3700); ok("the same page again is no second source", "no other source" in r["proof"] and r["state"] == "ticket", r)
ok("three second looks a day at most", sum("another source" in s["ask"] for s in W.L.mem.values()) <= 3)

# any agent of the fleet
W = World("g"); e = {**os.environ, "KH_AI_DATA": str(W.ai)}; o = subprocess.run([sys.executable, str(HERE / "kh_risk.py"), "add", "The harness assumed that the exam files never change.", "--by", "harness"], env=e, capture_output=True, text=True); W.go(2); r = W.r("exam files"); ok("any part of the fleet can file one", "filed" in o.stdout and r and r["by"] == ["harness"], (o, r))
(W.ai / "logs/risks/inbox/x.json").write_text("not json"); W.go(1); ok("a broken note does no harm", not list((W.ai / "logs/risks/inbox").glob("*.json")))

# files
W = World("h"); (W.ai / "live/kh_a.py").write_text("import kh_tie\n"); (W.ai / "git/kh_a.py").write_text("import kh_tie, os\n"); W.go(14); ok("a missing part is found: the fault of the bridge installer", W.r("bridge.whole")["state"] != "cleared" and "kh_a.py needs kh_tie" in W.r("bridge.whole")["proof"], W.r("bridge.whole")); ok("a running file that is not the one in git is found", "kh_a.py" in W.r("bridge.same")["proof"] and W.r("bridge.same")["state"] == "ticket")
W = World("i"); k = W.ai / "apps/kernel"; k.mkdir(parents=True); (k / "loop.py").write_text("x = 1"); (k / "my_token.json").write_text("secret"); (k / "bridge.env").write_text("secret"); W.go(14); r = W.r("code.copied"); f = list((W.ai / "backups/fleet-code").glob("*.tgz"))
ok("code with no copy gets one by itself", r["state"] == "cleared" and r["tries"][0].get("result") == "helped" and f, r); ok("keys stay out of the copy", tarfile.open(f[0]).getnames() == ["apps/kernel/loop.py"], tarfile.open(f[0]).getnames()); ok("what helped is remembered", W.R.s["helps"]["code.copied"]["copy"] == [1, 0])
W = World("m", {**GOOD, "sf133": False}); W.R.fetch = lambda: W.x.update(sf133=0.0) or {"ok": True}; W.go(14); r = W.r("tables.sf133"); ok("a missing report is fetched by itself", r["state"] == "cleared" and r["tries"][0]["move"] == "fetch" and r["tries"][0]["result"] == "helped", r)
W = World("n"); W.R.learn = lambda: {"waiting": W.x.get("w", ["file_a FY2019"]), "lines": [{"text": "FY2022: 1.6% apart.", "ok": True}], "proof": {"state": "proven", "text": "3 of 3."}}; W.R.absorb = lambda: W.x.update(w=[]) or {"ok": True}; W.go(18); r = W.r("ledger.years"); ok("years that lie in downloads become tables by themselves", r["state"] == "cleared" and r["tries"][0]["move"] == "absorb" and W.r("ledger.agree")["state"] == "cleared", (r, W.r("ledger.agree")))
W = World("o"); V = {"n": 0, "at": 0, "less": []}; W.R.chains = lambda: V; W.R.patrol = lambda: V.update(n=3, at=W.t) or {"ok": True}; W.go(20); r = W.r("trace.runs"); ok("when nobody follows the programs, the round is started", r["state"] == "cleared" and r["tries"][0]["move"] == "trace", r)
V["less"] = ["F-35: FY2025 is smaller."]; W.go(40, 40000); r = W.r("trace.sane"); ok("a sum that can not be true is followed again, then goes to the coach", [t["move"] for t in r["tries"]][:2] == ["trace", "ticket"] and "FY2025" in r["proof"], r)
W = World("j"); b = K.CHECKS["tables.shape"]; K.CHECKS["tables.shape"] = lambda R, r=None: 1 / 0; W.go(12); ok("a check that breaks says nothing, and stops nothing", W.r("tables.shape")["state"] == "open" and "could not run" in W.r("tables.shape")["proof"] and W.r("tables.proof")["state"] == "cleared"); K.CHECKS["tables.shape"] = b
W = World("k"); W.t += (36 - time.localtime(W.t).tm_hour) % 24 * 3600; [W.R.add(f"Gap {'abcdefgh'[i] * 5} was assumed.") for i in range(8)]; W.go(40); ok("three tickets a day at most", len(W.tick) <= 3, len(W.tick))
W = World("n1"); k = W.ai / "apps/kernel"; k.mkdir(parents=True); p = k / "loop.py"; p.write_text("x = 1"); W.go(14); [os.utime(x, (time.time() - 5 * 86400,) * 2) for x in (W.ai / "backups/fleet-code").glob("*.tgz")]; p.write_text("x = 2"); W.go(60, 7200); r = W.r("code.copied"); ok("a move that helped is made again when it is due, and nobody is asked", [t["move"] for t in r["tries"]] == ["copy", "copy"], r)
W = World("o1"); f = W.ai / "logs/hub-lab/follow"; f.mkdir(parents=True); g = W.ai / "data/reference"; g.mkdir(parents=True); (g / "graph.sqlite").write_text("x"); os.utime(g / "graph.sqlite", (W.t, W.t)); row = lambda d, bad=None: json.dumps({"at": W.t + d, "failed": bad or {}}) + "\n"
(f / "rounds.jsonl").write_text(row(0) + row(60)); c = K.CHECKS["rounds.whole"]; ok("a round that ended well", c(W.R)[0] is True, c(W.R)); (f / "rounds.jsonl").write_text(row(0, {"kh_graph.py": "AttributeError"}) + row(60, {"kh_graph.py": "AttributeError"})); ok("a step that fails twice is found", c(W.R)[0] is False and "kh_graph.py" in c(W.R)[1], c(W.R)); (f / "rounds.jsonl").write_text(row(0) + row(9 * 3600)); ok("a graph that stands still is found, also when nothing was reported", c(W.R)[0] is False and "9 hours" in c(W.R)[1], c(W.R))
d = W.ai / "logs/evolve/coach"; d.mkdir(parents=True); [(d / f"t{i}.json").write_text(json.dumps({"id": f"t{i}", "status": "open", "kind": "stuck"})) for i in (1, 2)]; c = K.CHECKS["desk.clean"]; ok("two tickets that stop the engine are found", c(W.R)[0] is False and "stop the engine" in c(W.R)[1], c(W.R)); (d / "t1.json").write_text(json.dumps({"id": "t1", "status": "answered", "kind": "stuck"})); ok("one open ticket of today is no risk", c(W.R)[0] is True, c(W.R))
import kh_coach as Q  # noqa: E402
L = W.ai / "logs"; D = L / "hub-lab/coach"; D.mkdir(parents=True, exist_ok=True); tk = lambda i, **k: (D / f"{i}.json").write_text(json.dumps({"id": i, "status": "open", "mission": "x", "ask": "", "note": "", **k})); [tk(i) for i in ("r1", "r2", "c1", "c2", "c3")]
(L / "risks").mkdir(exist_ok=True); (L / "risks/risks.json").write_text(json.dumps({"risks": {"a": {"ticket": "r1", "state": "cleared", "check": "x.y", "proof": "fine"}, "b": {"ticket": "r2", "state": "ticket", "check": "x.z", "proof": "bad"}}})); (L / "conductor").mkdir(exist_ok=True)
(L / "conductor/state.json").write_text(json.dumps({"roots": {"log|k": {"ticket": "c1"}, "log|m": {"ticket": "c2"}}, "cases": {"1": {"kind": "log", "sig": "k", "state": "gone", "last": W.t - 3 * 86400}, "2": {"kind": "log", "sig": "m", "state": "gone", "last": W.t - 3600}}})); z = Q.sweep(D, L, W.t)
ok("only what code can prove is closed: a risk that is cleared, a fault not seen for two days", z == {"closed": ["c1", "r1"], "open": 3}, z); ok("the proof stands in the ticket", "fine" in json.loads((D / "r1.json").read_text())["closed"]["why"])
W = World("p1"); W.R.add("A mission assumed that File D is complete.", by="a mission"); W.go(1); r = W.r("File D"); r.update(ticket="r9", state="ticket", next=0); D = W.ai / "logs/hub-lab/coach"; D.mkdir(parents=True, exist_ok=True); day = lambda s: time.strftime("%Y-%m-%d %H:%M", time.localtime(s))
(D / "r9.json").write_text(json.dumps({"id": "r9", "status": "open"})); W.R.work(r); ok("an open ticket settles nothing", r["state"] == "ticket", r); (D / "r9.json").write_text(json.dumps({"id": "r9", "status": "closed", "closed": {"at": day(r["last"] + 600), "why": "File D was read and is complete."}})); W.R.work(r); ok("a ticket that was read and closed settles its risk", r["state"] == "cleared" and "complete" in r["proof"], r)
W.t += 86400; W.R.add("A mission assumed that File D is complete.", by="another mission"); W.R.work(r); ok("seen again after that, it is open again", r["state"] != "cleared", r)
# the nightly job: what it finds becomes work
W = World("q1"); f = W.ai / "logs/daily-report/latest.json"; f.parent.mkdir(parents=True); c = W.ai / "knowledge-bank/DOD-FM-Knowledge-Bank/_collector/state.json"; c.parent.mkdir(parents=True); c.write_text(json.dumps({"sources": {"navy": None}})); iso = lambda h: time.strftime("%Y-%m-%dT%H:%M-05:00", time.localtime(W.t - h * 3600))
def night(*ids, old=50, un=("navy",)): f.write_text(json.dumps({"at": W.t, "day": "2027-01-01", "findings": [{"id": i, "text": f"{i}: {n} of 70", "since": iso(old)} for n, i in enumerate(ids, 1)], "stages": [], "sources": {"unasked": list(un), "empty": [], "failing": []}}))
g = lambda i: W.R.s["risks"].get(f"night|{i}"); w = lambda i: (g(i).update(next=0), W.R.work(g(i)))
ok("no report at all is a risk", K.CHECKS["night.report"](W.R)[0] is False); asked = []; W.R.ask = lambda ids: asked.append(ids); night("sources.unasked", "notes.unsupported", "step kb_sync"); W.R.night(); ok("each finding becomes a risk of its own, with a check, a plan and a day", all(g(i) and g(i)["check"] and g(i)["plan"] and g(i)["due"] > W.t for i in ("sources.unasked", "notes.unsupported", "step kb_sync")) and K.CHECKS["night.report"](W.R)[0] is True, list(W.R.s["risks"]))
n = len(W.R.s["risks"]); W.R.night(); ok("the same report is read once", len(W.R.s["risks"]) == n and g("notes.unsupported")["seen"] == 1)
w("sources.unasked"); ok("a source that was never asked is asked at once", asked == [["navy"]] and g("sources.unasked")["tries"][0]["move"] == "ask", g("sources.unasked")); c.write_text(json.dumps({"sources": {"navy": {"last_run": "2027-01-01"}}})); w("sources.unasked"); ok("and is settled when it was", g("sources.unasked")["state"] == "cleared" and g("sources.unasked")["tries"][0]["result"] == "helped", g("sources.unasked"))
w("notes.unsupported"); w("notes.unsupported"); ok("without a job for it, what stands there for two nights becomes a ticket", g("notes.unsupported")["state"] == "ticket" and "since" in W.tick[-1][1], g("notes.unsupported"))
W.t += 86400; night("notes.unsupported", "rate-limit", old=2); W.R.night(); ok("the next report brings its own numbers", g("notes.unsupported")["what"].startswith("notes.unsupported: 1") and g("notes.unsupported")["seen"] == 2); w("rate-limit"); ok("one bad night is no ticket", g("rate-limit")["state"] == "open" and not g("rate-limit")["tries"], g("rate-limit")); w("step kb_sync"); ok("what the report does not name any more is cleared", g("step kb_sync")["state"] == "cleared")
W.R.ask = lambda ids: 1 / 0; c.write_text("{}"); W.t += 86400; night("sources.unasked", un=("x",)); W.R.night(); w("sources.unasked"); ok("when the collector is at work it is asked later", not any(t["at"] >= W.t for t in g("sources.unasked")["tries"]) and g("sources.unasked")["next"] > W.t, g("sources.unasked")); W.t += 40 * 3600; ok("an old report decides nothing", K.CHECKS["night.gone"](W.R, g("notes.unsupported"))[0] is None)
# its own moves: run a failed step again, try another way of using the notes. A ticket only when that did not help
W = World("q2"); f = W.ai / "logs/daily-report/latest.json"; f.parent.mkdir(parents=True); J = []; D = W.ai / "logs/hub-jobs"; D.mkdir(parents=True, exist_ok=True)
def job(a, p): J.append(a); (D / f"20270101-00000{len(J)}.json").write_text(json.dumps({"action": a, "status": "running", "started": W.t}))
def end(s): p = sorted(D.glob("2*.json"))[-1]; p.write_text(json.dumps({**json.loads(p.read_text()), "status": s}))
W.R.job = job; night("step kb_sync", "step tests", "papers.waiting", "notes.unsupported", old=2); W.R.night(); ok("the plan fits the finding", [g(i)["plan"] for i in ("step kb_sync", "step tests", "papers.waiting", "notes.unsupported")] == [["again", "ticket"], ["ticket"], ["again", "ticket"], ["trial", "ticket"]])
w("step kb_sync"); ok("a step that failed is run again at once, without a second night", J == ["kb.sync"] and g("step kb_sync")["tries"][0]["move"] == "again", (J, g("step kb_sync"))); w("step kb_sync"); ok("while it runs nothing else is done", len(g("step kb_sync")["tries"]) == 1 and g("step kb_sync")["next"] - W.t <= 1800, g("step kb_sync"))
end("done"); w("step kb_sync"); ok("it ended well: settled, without a person", g("step kb_sync")["state"] == "cleared" and g("step kb_sync")["tries"][0]["result"] == "helped" and not W.tick, g("step kb_sync")); W.t += 60; w("papers.waiting"); end("failed"); w("papers.waiting"); ok("it failed again: now it is a ticket", g("papers.waiting")["state"] == "ticket" and g("papers.waiting")["tries"][0]["result"] == "did not help", g("papers.waiting"))
w("notes.unsupported"); ok("one night is no reason to try another way", J == ["kb.sync", "kb.sync"]); W.t += 86400; night("notes.unsupported", old=26); W.R.night(); w("notes.unsupported"); ok("two nights are", J[-1] == "notes.trial", J); end("done"); w("notes.unsupported"); ok("whether it helped, the next report says", g("notes.unsupported")["state"] != "ticket" and "next report" in g("notes.unsupported")["proof"], g("notes.unsupported"))
W.t += 86400; night("notes.unsupported", old=50); W.R.night(); w("notes.unsupported"); ok("it still stands there after the trial: a ticket", g("notes.unsupported")["state"] == "ticket", g("notes.unsupported")); W.t += 86400; night(); W.R.night(); w("notes.unsupported"); ok("gone: cleared", g("notes.unsupported")["state"] == "cleared")
W = World("q3"); I = K.CHECKS["improve.runs"]; b = W.ai / "apps/knowledgehub-bridge/knowledgehub_bridge.py"; b.parent.mkdir(parents=True, exist_ok=True); b.write_text("x"); os.utime(b, (W.t, W.t)); i = W.ai / "logs/hub-lab/improver.json"; i.parent.mkdir(parents=True, exist_ok=True)
ok("a new bridge has time for its first trial", I(W.R)[0] is True); W.t += 4 * 86400; ok("four days without a trial are a risk", I(W.R)[0] is False, I(W.R)); i.write_text(json.dumps({"search.improve": W.t - 3600, "notes.trial": W.t - 5 * 86400})); ok("one of the two that stands still too", I(W.R)[0] is False and "notes.trial" in I(W.R)[1], I(W.R)); i.write_text(json.dumps({"search.improve": W.t, "notes.trial": W.t})); ok("both ran: no risk", I(W.R)[0] is True)
W = World("q4"); S = K.CHECKS["scores.fresh"]; h = W.ai / "r"; x = W.ai / "workspace/evolve/runs/v1/practice/_log/runs.jsonl"; line = lambda ago: json.dumps({"ts": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(W.t - ago * 86400)), "status": "delivered"}) + "\n"
ok("no harness has run: nothing to judge", S(W.R)[0] is None); h.write_text(line(11)); x.parent.mkdir(parents=True); x.write_text("{}"); os.utime(x, (W.t, W.t)); ok("the harness works on and the scoreboard stands at eleven days ago: a risk", S(W.R)[0] is False, S(W.R)); h.write_text(line(11) + line(0)); ok("the scoreboard knows the newest run: no risk", S(W.R)[0] is True, S(W.R))
B = (HERE / "knowledgehub_bridge.py").read_text(); ok("every job of its own moves exists in the bridge", all(f'"{a}": lambda p:' in B for a in [*K.RERUN.values(), "notes.trial", "search.improve"]))
src = (HERE / "kh_risk.py").read_text(); ok("it can not delete, approve or change code", not any(x in src for x in ("rmtree", "os.remove", "approve", "git commit")))
print(f"{N - F} of {N} pass"); sys.exit(bool(F))
