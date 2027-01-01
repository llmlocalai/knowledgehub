#!/usr/bin/env python3
"""test_conductor.py - the orchestrator against faults made on purpose. No model, no network, a clock that can be moved.  python3 test_conductor.py"""
import json, os, sys, tempfile, time
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); T = Path(tempfile.mkdtemp(prefix="khcon-")); os.environ["KH_AI_DATA"] = str(T); os.environ["AGENT_SENTINEL_DIR"] = str(T / "s")
import kh_conductor as K, kh_lab
N = F = 0
def ok(what, v, more=""):
    global N, F; N += 1; F += not v; print(f"{'ok  ' if v else 'FAIL'} {what} {'' if v else more}")

class World:
    """One Mac: the real mission runner, stand-in models, jobs and ports."""
    def __init__(self, name):
        self.t, self.down, self.J, self.said, self.M, self.sick = time.time(), set(), [], [], {}, None
        self.ai = T / name; (self.ai / "logs").mkdir(parents=True)
        self.L = kh_lab.Lab(self.ai / "logs/hub-flows", self.ai / "ws", self.ai / "r.jsonl", self.job, lambda i: next((j for j in self.J if j["id"] == i), None), None, self.search, self.flow_model, lambda: [], lambda: {"raw": [], "live": []}, home=self.ai / "logs/hub-lab", builtin=HERE / "solutions.json")
        self.g = {}; self.C = K.Conductor(self.ai, self.L, self.job, lambda: self.J, self.model, answers=lambda p: p not in self.down, now=lambda: self.t, signs=lambda ai: self.g)
    def job(self, a, p):
        j = {"id": f"j{len(self.J)}", "action": a, "params": p, "status": "done", "started": self.t, "finished": self.t, "tail": []}; self.J.append(j)
        if a == "models.start" and not self.M.get("dead"): self.down.clear(); self.sick = None
        return j
    def search(self, b): return {"results": [{"source": f"{b['query']}-{i}.pdf", "chunk": i, "text": "y" * 300} for i in range(8)]} if b["mode"] == "kb" else {"claims": []}
    def flow_model(self, role, m, effort=None):
        if self.sick: return self.sick(role, m, effort)
        s = m[0]["content"]; return {"model": role, "seconds": 1, "text": json.dumps({"queries": ["one"]}) if "lead" in s else '{"facts": [], "objections": [], "disputed": []}' if "JSON" in s else "Five years [P1]."}
    def model(self, role, msgs): self.said.append((role, msgs[1]["content"])); return {"text": self.M.get(role, "")}
    def go(self, minutes=1, tick=True):
        for _ in range(minutes):
            self.t += 60
            for _ in range(100):
                if not any(s["status"] == "running" for s in self.L.mem.values()): break
                time.sleep(.02)
            if tick: self.C.tick()
        return self
    def case(self, kind): return next((c for c in sorted(self.C.s["cases"].values(), key=lambda c: -c["at"]) if c["kind"] == kind), None)
    def ask(self, q="How long do funds stay open?"): return self.L.mem[self.L.start({"mission": "answer", "params": {"ask": q}})["id"]]

# 1 a known fault: the models are off in the middle of a mission
W = World("a"); W.sick = lambda r, m, e: {"error": "the model did not answer in 1000 seconds"}; W.down = {11434}
s = W.ask(); W.go(1, False); ok("a mission fails when the models are off", s["status"] == "failed")
W.go(8); c = W.case("mission"); ok("the services are started, the mission goes on and ends", s["status"] == "done" and W.J[0]["action"] == "models.start" and c["state"] == "solved" and c["tries"][0]["move"] == "services+resume", (s["status"], c))
ok("and the service case is solved too", W.case("service")["state"] in ("solved", "gone")); ok("no model was asked about a known fault", not W.said)
ok("what helped is remembered", any(v.get("services+resume") == [1, 0] for v in W.C.s["helps"].values()))
W.sick = lambda r, m, e: {"error": "the model did not answer in 1000 seconds"}; s = W.ask("How long do canceled funds stay open?"); W.go(9); c = W.case("mission")
ok("the second time it is used because it helped", c["tries"][0]["by"] == "learned" and s["status"] == "done", c["tries"])

# 2 today's fault: old missions that lost facts and look finished
W = World("b"); s = W.ask(); W.go(1, False); (W.L.root / f"{s['id']}.calls.jsonl").write_text(json.dumps({"role": "worker", "user": "... so give fewer items. Reply with the JSON only.", "seconds": 3}) + "\n")
W.go(6); c = W.case("loss"); n = W.L.mem.get(c.get("next") or ""); ok("a finished mission with lost facts is found and run again", n and n["status"] == "done" and c["state"] == "solved" and n["ask"] == s["ask"], c)
W.go(30); ok("once, not for ever", len(W.L.mem) == 2, len(W.L.mem)); ok("the old result stays", s["status"] == "done")
W = World("b2"); two = [(W.ask(q), W.go(1, False))[0] for q in ("How long do funds stay open?", "Full scope, from the very beginning")]; [(W.L.root / f"{x['id']}.calls.jsonl").write_text(json.dumps({"role": "worker", "user": "... so give fewer items. Reply with the JSON only.", "seconds": 3}) + "\n") for x in two]
for x in two: x["params"]["solution"] = "weapon-cost-f35"
W.go(30); ok("two old runs of one problem, asked in other words: one new run", len(W.L.mem) == 3, len(W.L.mem))

# 3 a fault nobody wrote a rule for
W = World("c"); W.sick = lambda r, m, e: {"error": "tensor shape mismatch in layer 7"} if len(W.L.mem) < 2 and not W.L.mem[list(W.L.mem)[0]]["ctx"].get("calm") else {"model": r, "seconds": 1, "text": "Five years [P1]." if "JSON" not in m[0]["content"] else '{"objections": []}'}
W.M = {"specialist": json.dumps({"cause": "The input is too large.", "quote": "tensor shape mismatch", "move": "smaller"})}
s = W.ask(); W.go(8); c = W.case("mission"); ok("a model is asked, its move is made and checked", c["tries"][0]["by"] == "model" and c["tries"][0]["move"] == "smaller" and c["state"] == "solved" and s["status"] == "done", (c, s["why"]))
W = World("d"); W.sick = lambda r, m, e: {"error": "tensor shape mismatch in layer 7"}; W.M = {"specialist": '{"cause": "x", "quote": "I made this up", "move": "smaller"}', "worker": '{"cause": "x", "quote": "tensor shape", "move": "delete everything"}'}
s = W.ask(); W.go(3); c = W.case("mission"); ok("an invented quote or a move that is not on the list is refused", c["tries"][0]["by"] == "rule" and c["tries"][0]["move"] == "ticket" and [r for r, _ in W.said] == ["specialist", "worker"], c["tries"])
ok("the ticket is on the coach's desk, with the evidence", any("tensor shape" in t["why"] for t in W.L.tickets())); ok("the lease is given back", W.L.lease.acquire(blocking=False)); W.L.lease.release()

# 4 a move that does not help
W = World("e"); W.M["dead"] = 1; W.sick = lambda r, m, e: {"error": "the model did not answer in 1000 seconds"}; s = W.ask(); W.go(60); c = W.case("mission")
ok("three tries, each another one, then the owner", len(c["tries"]) == 4 and len({t["move"] for t in c["tries"]}) == 4 and c["state"] == "owner", [(t["move"], t.get("result")) for t in c["tries"]])
n = len(W.J); W.go(60); ok("and then it is quiet", len(W.J) == n)

# 5 what it may never do
W = World("f"); s = W.ask(); W.go(1, False); s.update(status="stopped", why="Stopped by you."); W.go(10); ok("a mission the owner stopped stays stopped", s["status"] == "stopped" and not W.C.s["cases"])
W.J.append({"id": "x", "action": "collect.source", "params": {"source": "dodig"}, "status": "failed", "started": W.t, "finished": W.t, "tail": ["HTTP 403 Forbidden"]}); n = len(W.J); W.go(10); ok("a site that refuses is not asked again", W.case("job")["state"] == "owner" and len(W.J) == n, W.case("job"))
W = World("g"); W.C.switch(False); W.down = {8082}; W.go(6); ok("switched off, it looks and does nothing", not W.J and W.case("service")); W.C.switch(True); W.go(3); ok("switched on, it acts", len(W.J) == 1)
s = W.ask("A question that waits here"); W.go(1, False); s.update(status="waiting", gate={"title": "x"}); W.go(5); ok("it never answers for the owner", s["status"] == "waiting")
ok("no move can approve, delete or change code", set(K.MOVES) == {"wait", "resume", "smaller", "services", "again", "rejob", "ticket", "owner"} and all(set(v) <= set(K.MOVES) for v in K.FITS.values()))

# 6 the whole framework: a log of a part it does not know, and a cause that keeps coming back
W = World("h"); lg = W.ai / "logs/evolve"; lg.mkdir(); f = lg / "shift.log"; f.write_text("old error: before it was born\n" * 9); W.M = {"specialist": '{"cause": "The seal is broken.", "quote": "seal does not match", "move": "ticket"}'}
W.go(2); ok("old lines are history", not W.C.s["cases"])
for i in range(3): f.open("a").write(f"22:0{i} error: seal does not match, run {i}{i}\n0 errors in 5 files\n"); W.go(1)
c = W.case("log"); ok("a fault in any log is one case, whatever the numbers in it", c and c["state"] == "ticket" and len(W.C.s["cases"]) == 1, W.C.s["cases"])
W = World("i")
for i in range(3): W.down = {5432}; W.go(4); W.down = set(); W.go(4)
ok("the third time in a week the cause gets a ticket", len(W.L.tickets()) == 1 and sum(c["kind"] == "service" for c in W.C.s["cases"].values()) == 3, (len(W.L.tickets()), [c["state"] for c in W.C.s["cases"].values()])); W.down = {5432}; W.go(4); ok("one ticket, not one each time", len(W.L.tickets()) == 1)

# 7 nobody thought of it: a mission unlike its own past
W = World("j")
def old(i, cut):
    fid = time.strftime("%Y%m%d-%H%M%S-", time.localtime(W.t - 9000 + i * 60)) + f"{i:06x}"; W.L.mem[fid] = {"id": fid, "mission": "answer", "ask": f"q{i}", "title": "", "params": {"ask": f"question number {i}"}, "status": "done", "at": "report", "round": 1, "rounds": 2, "events": [], "seq": 0, "started": W.t - 9000 + i * 60, "finished": W.t - 100, "ctx": {}, "plan": [], "done": [], "i": 0}
    (W.L.root / f"{fid}.calls.jsonl").write_text("\n".join(json.dumps({"role": "worker", "seconds": 5 + i % 3 + cut * 400, "cut_off": False}) for _ in range(6)))
for i in range(8): old(i, 0)
W.go(1); ok("ordinary missions raise nothing", not W.C.s["cases"], W.C.s["cases"]); old(9, 1); W.M = {"specialist": '{"cause": "slow", "quote": "seconds for each call", "move": "ticket"}'}; W.go(1); c = W.case("strange"); ok("one far outside its own past is found without a rule", c and "seconds for each call" in c["text"], c)

W = World("m"); s = W.ask(); W.go(1, False); s.update(mission="solve", params={"solution": "weapon-cost-f35", "ask": ""}); s["ctx"]["aware"] = {"records": [{"name": n, "state": "here", "cards": 0} for n in ("GAO reports", "SAR")]}
c = [x for x in W.C._quality() if x["kind"] == "strange"]; ok("a finished mission that never opened half its records is not finished", c and "GAO reports" in c[0]["text"] and W.C.decide({**c[0], "tries": [], "count": 1})[0] == ["again"], c)

# 8 itself
W = World("k"); W.C._signs = lambda: 1 / 0; W.C._signs.__name__ = "_signs"; W.down = {8082}; W.go(3); ok("one blind sensor does not close the others, and it says so", W.J and "signs" in W.C.view()["blind"] and W.case("log"))
W2 = K.Conductor(W.ai, W.L, W.job, lambda: W.J, W.model, answers=lambda p: True, now=lambda: W.t); ok("a restart remembers", W2.s["cases"] and W2.view()["cases"]); json.dumps(W2.view())
ok("a running tally is no fault, a real error is", bool(K.FINE.search("... 200  {'error': 1, 'supported': 160, 'unsupported': 22}  205 s")) and bool(K.FINE.search("sourcecheck: checked=761, error=1, supported=639")) and not K.FINE.search("error: out of memory"))
print(f"{N - F} of {N} pass"); sys.exit(bool(F))
