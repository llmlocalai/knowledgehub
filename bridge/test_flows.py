#!/usr/bin/env python3
"""test_flows.py - drives the real bridge over HTTP against a stand-in AI_DATA tree. No model, no network, nothing on the Mac is touched.
  python3 test_flows.py"""
import json, os, signal, subprocess, sys, tempfile, textwrap, time, urllib.error, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
T = Path(tempfile.mkdtemp(prefix="khflow-"))
TOKEN, PORT = "t" * 32, 8799
BANK = T / "knowledge-bank/DOD-FM-Knowledge-Bank"


def put(p, text):
    p = T / p if not Path(p).is_absolute() else Path(p)
    p.parent.mkdir(parents=True, exist_ok=True); p.write_text(textwrap.dedent(text))


put(BANK / "_collector/sources.json", json.dumps({"sources": [{"id": "cars-guides", "title": "CARS guides", "dest": "_raw/01-Regulations/Treasury-CARS", "method": "http"}, {"id": "hand", "title": "By hand", "dest": "_raw/09-X", "method": "http", "manual_only": True}]}))
put(BANK / "_collector/state.json", json.dumps({"sources": {"cars-guides": {"health": "ok"}}}))
put(BANK / "_collector/collect.py", "print('collected 2 files')\n")
put(BANK / "_raw/01-Regulations/Treasury-CARS/a.pdf", "x")
put("apps/agent-server/kb_sync.py", "print('Sync complete: 2 files')\n")
put("apps/agent-server/nightly/agent_quiz.py", "import time; time.sleep(60)\n")
put("apps/agent-server/tools/__init__.py", "")
put("apps/agent-server/tools/knowledge_base.py", '''
    N = {"n": 0}
    async def search_knowledge_base(coll, q, top_k=8):
        import hashlib
        h = int(hashlib.md5(q.encode()).hexdigest(), 16) % 90 + 10
        return {"results": [{"source": "01-Regulations/Treasury-CARS/a.pdf", "chunk": h, "text": f"The CVN 79 end cost for fiscal year 20{h} was $1,2{h} million in the shipbuilding request."}]}
''')
put("apps/agent-server/tools/recall_claims.py", "async def recall_claims(q, k=8):\n    return {'claims': [{'id': 7, 'claim': 'Expired funds stay open for adjustments for five years.', 'source': 'fmr'}]}\n")
put("apps/harness/contract.json", "{}"); put("apps/harness/h/__init__.py", "")
put("apps/harness/h/llm.py", '''
    import json, os, re
    CALLS = []
    def cut_off(): return False
    def chat(role, msgs, max_tokens=None):
        CALLS.append({"model": role + "-stub", "seconds": 0.1})
        s, u = msgs[0]["content"], msgs[1]["content"]
        if "You lead a search" in s:
            n = int(re.search(r"Round (\\d+)", u).group(1))
            return "```json\\n" + json.dumps({"queries": [f"CVN 79 end cost look {n}", "CVN 79 end cost look 1"], "why": "x"}) + "\\n```" if n < 3 else json.dumps({"queries": ["CVN 79 end cost look 1"]})
        if "pull out the facts" in s:
            f = []
            for p, t in re.findall(r"\\[(P\\d+)\\] \\S+\\n(.+)", u):
                v = re.search(r"\\$[\\d,]+ million", t).group(0)
                f.append({"passage": p, "fact": f"End cost was {v}", "subject": "CVN 79 end cost", "period": "FY", "value": v, "quote": t})
            f.append({"passage": "P1", "fact": "Invented", "quote": "this sentence is not in the passage", "value": ""})
            return json.dumps({"facts": f})
        if "check an answer" in s:
            return json.dumps({"objections": [] if "FIXED" in u else ["The five year statement needs a source"]})
        if "check facts" in s:
            return json.dumps({"disputed": [{"id": "F1", "why": "weak"}]})
        return "FIXED Funds stay open for five years [P2]." if "A checker objected" in u else "Funds stay open for five years [P1] [P99]."
''')
put("apps/harness/ask2script.py", '''
    import argparse, json, os, sys, time
    from pathlib import Path
    W = Path(os.environ["HARNESS_WORKSPACE"]); R = Path(__file__).parent / "runs"; R.mkdir(exist_ok=True)
    a = argparse.ArgumentParser(); a.add_argument("--ask"); a.add_argument("--run"); a.add_argument("--approve", action="store_true"); a = a.parse_args()
    if a.ask:
        n = len(list(W.glob("2*"))) if W.exists() else 0
        d = W / f"20261221-12000{n}-write-a-thing"; d.mkdir(parents=True); (d/"ask.md").write_text(a.ask); (d/"spec.md").write_text("# Spec\\n" + a.ask)
        (d/"spec.json").write_text(json.dumps({"acceptance": [{"id": "A1"}, {"id": "A2"}]})); (d/"state.json").write_text(json.dumps({"status": "awaiting_approval", "created": "2026-12-21 12:00:00"}))
        print(json.dumps({"run": d.name, "status": "awaiting_approval"}, indent=1)); sys.exit(0)
    d = W / a.run
    def step(**k):
        with open(d/"steps.jsonl", "a") as f: f.write(json.dumps(k) + "\\n")
    time.sleep(.4); step(stage="tests"); step(stage="build", attempt=1, tests=4, failed=["t1"], error=""); time.sleep(.5); step(stage="build", attempt=2, tests=4, failed=[], error="")
    ask = (d/"ask.md").read_text(); st = "needs_answer" if "PERCENT" in ask and "25" not in ask else "delivered"
    step(stage="verify", status=st, passed=2, checks=2)
    ok = "LIAR" not in ask
    (d/"evidence.json").write_text(json.dumps({"evidence": [{"id": "A1", "pass": True}, {"id": "A2", "pass": ok}], "findings": [], "open_questions": ["Which percent?"] if st == "needs_answer" else []}))
    (d/"delivery").mkdir(exist_ok=True); (d/"delivery/README.md").write_text("# Done\\n"); 
    with open(R/"runs.jsonl", "a") as f: f.write(json.dumps({"run": d.name, "ts": "2026-12-21 12:00:01", "status": st, "seconds": 5}) + "\\n")
    print(json.dumps({"run": d.name, "status": st, "reason": ""}, indent=1))
''')
(T / "workspace").mkdir()
ENV = {**os.environ, "KH_AI_DATA": str(T), "KH_BRIDGE_TOKEN": TOKEN, "KH_BRIDGE_PORT": str(PORT), "HARNESS_WORKSPACE": str(T / "workspace")}


def boot():
    p = subprocess.Popen([sys.executable, str(HERE / "knowledgehub_bridge.py")], env=ENV, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(50):
        try:
            if call("health")["ok"]: return p
        except Exception: time.sleep(.1)
    raise SystemExit("bridge did not start")


def call(path, body=None, token=TOKEN):
    q = urllib.request.Request(f"http://127.0.0.1:{PORT}/{path}", data=None if body is None else json.dumps(body).encode(), headers={"Authorization": f"Bearer {token}"})
    try:
        return json.loads(urllib.request.urlopen(q, timeout=20).read())
    except urllib.error.HTTPError as e:
        return {"code": e.code, **json.loads(e.read())}


def until(fid, *st, t=40):
    end = time.time() + t
    while time.time() < end:
        v = call(f"flows/{fid}")
        if v["status"] in st: return v
        time.sleep(.15)
    raise AssertionError(f"wanted {st}, have {v['status']} at {v['at']}: {[e['text'] for e in v['events'][-5:]]}")


N = 0
def ok(name, cond, extra=""):
    global N
    N += 1; print(("ok   " if cond else "FAIL ") + name, extra if not cond else "")
    if not cond: P.send_signal(signal.SIGTERM); sys.exit(1)


P = boot()
if "--serve" in sys.argv:            # keep the stand-in up, to look at the front end in live mode
    print("stand-in bridge on", PORT, flush=True); P.wait(); sys.exit()
ok("wrong token is refused", call("flows", token="x" * 32).get("code") == 401)
ok("unknown mission is refused", call("flows", {"mission": "rm -rf"}).get("code") == 400)
ok("tuning is refused until it is built", "cannot run" in call("flows", {"mission": "tune", "params": {"ask": "train the thing now"}})["error"])
ok("manual source is refused", "by hand" in call("flows", {"mission": "source", "params": {"source": "hand"}})["error"])
ok("an unbuilt plug-in is refused", "not built" in call("flows", {"mission": "cvn", "params": {"ask": "find the cost"}, "extra": [{"id": "s6", "after": "worker", "kind": "sam"}]})["error"])

f = call("flows", {"mission": "script", "params": {"ask": "Write a script that counts the pages in every PDF"}})["id"]
v = until(f, "waiting"); ok("script stops for approval with the spec", v["at"] == "approve" and "# Spec" in v["gate"]["body"])
ok("the inbox shows the waiting run", call("runs")["runs"][0]["status"] == "awaiting_approval" and call("runs")["runs"][0]["flow"] == f)
ok("send back needs a reason", call(f"flows/{f}/signal", {"signal": "send_back"}).get("code") == 400)
first = v["run"]; call(f"flows/{f}/signal", {"signal": "send_back", "note": "Also skip hidden folders"}); time.sleep(.3)
v = until(f, "waiting"); ok("a sent-back spec is written again with the note", v["run"] != first and "skip hidden folders" in v["gate"]["body"])
call(f"flows/{f}/signal", {"signal": "approve"}); v = until(f, "done", "failed")
ok("approved script is delivered", v["status"] == "done" and "# Done" in v["result"], v["why"])
ok("the repair loop is visible", any(e["kind"] == "loop" and e.get("loop") == "repair" for e in v["events"]))

f = call("flows", {"mission": "script", "params": {"ask": "Write a script that checks the PERCENT threshold"}})["id"]
until(f, "waiting"); call(f"flows/{f}/signal", {"signal": "approve"}); time.sleep(.5); v = until(f, "waiting")
ok("an open domain question comes to the owner", v["at"] == "verify" and "Which percent" in v["gate"]["body"])
ok("it cannot be waved through", call(f"flows/{f}/signal", {"signal": "approve"}).get("code") == 400)
call(f"flows/{f}/signal", {"signal": "approve", "note": "Use 25 percent"}); time.sleep(.5); until(f, "waiting"); call(f"flows/{f}/signal", {"signal": "approve"}); ok("the answer finishes the run", until(f, "done", "failed")["status"] == "done")

f = call("flows", {"mission": "script", "params": {"ask": "Write a script that is a LIAR about its tests"}})["id"]
until(f, "waiting"); call(f"flows/{f}/signal", {"signal": "approve"}); v = until(f, "done", "failed"); ok("a done without proof is blocked", v["status"] == "failed" and v["at"] == "reflex")

f = call("flows", {"mission": "answer", "rounds": 3, "params": {"ask": "How long do expired funds stay open?"}})["id"]
v = until(f, "done", "failed"); ok("a weak answer goes back once, then passes", v["status"] == "done" and v["round"] == 2 and "FIXED" in v["result"] and "Still unsupported" not in v["result"], str(v["why"]))
f = call("flows", {"mission": "answer", "rounds": 1, "params": {"ask": "How long do expired funds stay open?"}})["id"]
v = until(f, "done", "failed"); ok("at the round limit the report says what is unsupported", "Still unsupported" in v["result"] and "P99" in v["result"])

f = call("flows", {"mission": "cvn", "rounds": 6, "params": {"ask": "Find what CVN 79 has cost by fiscal year"}, "extra": [{"id": "s7", "after": "checker", "kind": "second"}]})["id"]
v = until(f, "waiting", "failed"); ok("the evidence loop ends when a round adds nothing", v["status"] == "waiting" and v["round"] == 3 and v["score"]["new"] == 0, f"{v['round']} {v.get('score')} {v['why']}")
ok("an invented quote is dropped", all("Invented" not in x["fact"] for x in v["ledger"]) and any("1 dropped" in e["text"] for e in v["events"]))
ok("values that disagree are listed", v["score"]["breaks"] == 1)
ok("a plugged-in second checker ran", "s7" in v["done"])
call(f"flows/{f}/signal", {"signal": "approve"}); v = until(f, "done", "failed"); ok("accepted evidence becomes a report", "Values that disagree" in v["result"] and "disputed: weak" in v["result"])

f = call("flows", {"mission": "source", "params": {"source": "cars-guides", "query": "CARS account statement"}})["id"]
v = until(f, "waiting", "failed"); ok("nothing is promoted before approval", v["at"] == "approve" and not (BANK / "01-Regulations").exists(), v["why"])
call(f"flows/{f}/signal", {"signal": "approve"}); v = until(f, "done", "failed"); ok("the source is promoted, indexed and found", v["status"] == "done" and (BANK / "01-Regulations/Treasury-CARS/a.pdf").exists() and "searchable" in v["result"], v["why"])

f = call("flows", {"mission": "source", "params": {"source": "cars-guides", "quiz": True}})["id"]
until(f, "waiting"); call(f"flows/{f}/signal", {"signal": "approve"})
while call(f"flows/{f}")["at"] != "evals" or not call("health")["running"]: time.sleep(.1)
call(f"flows/{f}/signal", {"signal": "stop"}); v = until(f, "stopped"); time.sleep(.5); ok("stop cancels the job on the Mac", call("health")["running"] == [])

f = call("flows", {"mission": "script", "params": {"ask": "Write a script that survives a restart of the Mac"}})["id"]
until(f, "waiting"); P.send_signal(signal.SIGTERM); P.wait(5); P = boot()
v = call(f"flows/{f}"); ok("a mission survives a bridge restart", v["status"] == "interrupted" and v["at"] == "approve")
call(f"flows/{f}/signal", {"signal": "resume"}); until(f, "waiting"); call(f"flows/{f}/signal", {"signal": "approve"}); ok("and finishes after resume", until(f, "done", "failed")["status"] == "done")
j = call("jobs", {"action": "eval.quiz"})["id"]; time.sleep(.3); ok("a single job can be cancelled", call(f"jobs/{j}/cancel", {})["cancelled"]); time.sleep(.5); ok("and says so", call(f"jobs/{j}")["status"] == "cancelled")
s = call("scores"); ok("the scoreboard counts runs and missions", s["harness"][0]["runs"] >= 5 and len(s["flows"]) >= 8)
P.send_signal(signal.SIGTERM); print(f"{N} of {N} pass")
