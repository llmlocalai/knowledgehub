#!/usr/bin/env python3
"""test_flows.py - drives the real bridge over HTTP against a stand-in AI_DATA tree. No model, no network, nothing on the Mac is touched.
  python3 test_flows.py"""
import json, os, signal, subprocess, sys, tempfile, textwrap, time, urllib.error, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
T = Path(tempfile.mkdtemp(prefix="khflow-"))
os.environ["KH_AI_DATA"] = str(T)                         # before any kh_ module is loaded: nothing here may touch the real disk
TOKEN, PORT = "t" * 32, 8799
import socket as _s
with _s.socket() as _c:
    if _c.connect_ex(("127.0.0.1", PORT)) == 0:
        raise SystemExit(f"another test bridge still runs on port {PORT}. Stop it first: these tests would talk to that one")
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
put("apps/agent-server/tools/recall_claims.py", "async def recall_claims(q, domain=None, k=8):\n    return {'claims': [{'id': 7, 'claim': 'Expired funds stay open for adjustments for five years.', 'source': 'fmr'}]}\n")
put("apps/evolve/owner.json", json.dumps({"modes": {"facts": "ask"}}))      # these missions ask a person. What code and a second AI judge alone is in test_review.py
put("apps/harness/contract.json", json.dumps({"roles": {"specialist": "stub/9b"}})); put("apps/harness/h/__init__.py", "")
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
            for p, t in [x for x in re.findall(r"\\[(P\\d+)\\] [^\\n]+\\n(.+)", u) if " million" in x[1]]:
                v = re.search(r"\\$[\\d,]+ million", t).group(0)
                f.append({"passage": p, "fact": f"End cost was {v}", "subject": "CVN 79 end cost", "period": "FY", "value": v, "quote": t})
            f.append({"passage": "P1", "fact": "Invented", "quote": "this sentence is not in the passage", "value": ""})
            return json.dumps({"facts": f})
        if "check an answer" in s:
            return json.dumps({"objections": [] if "FIXED" in u else ["The five year statement needs a source"]})
        if "turn a request into a brief" in s:
            return json.dumps({"id": "../../x", "name": "Columbia class cost", "goal": "Find what the Columbia class submarine has cost by fiscal year.", "measures": ["end cost"] + (["cost cap"] if "sent the last brief back" in u else []), "seeds": ["Columbia class end cost"]})
        if "write study questions" in s:
            r = []
            for p, t in [x for x in re.findall(r"\\[(P\\d+)\\] [^\\n]+\\n(.+)", u) if " million" in x[1]]:
                v = re.search(r"\\$[\\d,]+ million", t).group(0); y = re.search(r"year (\\d+)", t).group(1)
                r += [{"passage": p, "question": f"What was the CVN 79 end cost in fiscal year {y}?", "answer": f"It was {v}.", "quote": t, "key": v}, {"passage": p, "question": "What does the passage say about cost in general?", "answer": v, "quote": t, "key": v}]
            return json.dumps({"rows": r})
        if "review exam questions" in s:
            return json.dumps({"disputed": []})
        if "one short rule" in s:
            return json.dumps({"for": "expert", "rule": "Always GOODRULE state the amount with its unit." if "did not help:\\n- expert" in u else "Write politely and with great care always.", "why": "missing amounts"})
        if "Answer from the passages" in s:
            v = " or ".join(re.findall(r"\\$[\\d,]+ million", u.split("Passages:")[1]))
            return f"It was {v} [P1]." if "GOODRULE" in s else "It cost a lot [P1]."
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
now = lambda ago=0: time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(time.time() - ago))
put(BANK / "_collector/manifest.jsonl", "".join(json.dumps({"ts": now(600 - i * 60), "source_id": "cars-guides", "url": f"https://api.example.gov/doc{i}.pdf?api_key=SECRET{i}", "path": f"_raw/01-Regulations/Treasury-CARS/CARS-Guide-{i}_2026-12-21.pdf", "bytes": 400000 + i}) + "\n" for i in range(5)))
put("logs/gap-fill-crs.log", "    + _raw/08/CRS-1.pdf (456 KB)\n"); put("Resume-CRS.command", "tee -a $AI/logs/gap-fill-crs.log\n"); put("Pause-All.command", "gap-fill-crs.log\n")
put("LaunchAgents/com.llmpowerhouse.collect-daily.plist", '''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict><key>Label</key><string>com.llmpowerhouse.collect-daily</string><key>ProgramArguments</key><array><string>/bin/zsh</string><string>/x/collect-run.sh</string><string>daily</string></array><key>EnvironmentVariables</key><dict><key>A_TOKEN</key><string>SECRETENV</string></dict><key>StartCalendarInterval</key><dict><key>Hour</key><integer>3</integer><key>Minute</key><integer>15</integer></dict></dict></plist>'''.replace("\n<", "\n<"))
put("apps/harness/skills/money-decimal/SKILL.md", "---\nname: money-decimal\ndescription: Exact arithmetic for amounts.\nstages: spec, build\ntriggers: amount, dollar\n---\n- Amounts are Decimal.\n")
put("apps/agent-server/mcp_servers.json", json.dumps([{"name": "fetch", "enabled": True, "env": {"K": "SECRETMCP"}}, {"name": "secedgar", "enabled": False}]))
put("apps/agent-server/pgstore.py", '''
    from contextlib import contextmanager
    from datetime import datetime, timezone
    class Cur:
        def execute(self, q, p=()): self.q, self.p = q, p
        def fetchall(self):
            if "kb.files" in self.q: return [] if any("nothing" in str(x) for x in self.p) else [("01-Regulations/Treasury-CARS/CARS-Guide-3_2026-12-21.pdf", 400003, 40, "pymupdf4llm", "sections", datetime.now(timezone.utc)), ("01-Regulations/other.pdf", 9, 12, "x", "y", None)]
            if "chunk_index >=" in self.q: return [(f"g::{i}", i, "Expired funds stay open for five years so that old bills can be paid and records can be corrected. " * 4, "CARS > Part 2 > Expired funds", "[" + ",".join(str(round((-1) ** k * (k + i) / 97, 4)) for k in range(1024)) + "]") for i in range(10, 14)]
            return [("01-Regulations/FMR-Vol03.pdf", 7, "An expired account is kept for five years after it expires.", 0.914), ("12-Oversight/GAO-Red-Book.pdf", 9, "During the five years the account keeps its identity.", 0.887)]
    class C: raw = type("R", (), {"cursor": lambda s: Cur()})()
    @contextmanager
    def connect(): yield C()
''')
put("apps/harness/ask2project.py", '''
    import argparse, json, os, sys, time
    from pathlib import Path
    a = argparse.ArgumentParser(); a.add_argument("--name"); a.add_argument("--ask"); a.add_argument("--data"); a.add_argument("--approve", action="store_true"); a = a.parse_args()
    d = Path(os.environ["HARNESS_WORKSPACE"]) / "projects" / a.name; (d / "out").mkdir(parents=True, exist_ok=True)
    if a.ask:
        (d / "project.json").write_text(json.dumps({"ask": a.ask, "data": a.data, "created": "2026-12-21 12:00:00"}))
        (d / "plan.json").write_text(json.dumps({"stages": [{"id": "S1", "script_name": "list_pdfs.py", "purpose": "List every PDF.", "ask": "x"}, {"id": "S2", "script_name": "count_years.py", "purpose": "Count them by year.", "ask": "y"}]}))
        print(json.dumps({"project": a.name, "status": "awaiting_approval"})); sys.exit(0)
    (d / "approved").write_text("x"); time.sleep(1)
    with open(d / "ledger.jsonl", "a") as f: f.write(json.dumps({"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "stage": "S1", "status": "ran", "output": str(d / "out/s1.csv"), "bytes": 1200, "seconds": 3}) + "\\n")
    (d / "state.json").write_text(json.dumps({"done": ["S1", "S2"]})); print("done")
''')
(T / "workspace").mkdir()
os.environ["AGENT_SENTINEL_DIR"] = str(T / "sign")
ENV = {"KH_CONDUCTOR": "off", "KH_AGENTS": str(T / "LaunchAgents"), **os.environ, "PYTHONPATH": str(T / "site"), "KH_AI_DATA": str(T), "KH_BRIDGE_TOKEN": TOKEN, "KH_BRIDGE_PORT": str(PORT), "HARNESS_WORKSPACE": str(T / "workspace")}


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
import atexit; atexit.register(lambda: P.poll() is None and P.kill())
if "--serve" in sys.argv:            # keep the stand-in up, to look at the front end in live mode
    print("stand-in bridge on", PORT, flush=True); P.wait(); sys.exit()
ok("wrong token is refused", call("flows", token="x" * 32).get("code") == 401)
ok("unknown mission is refused", call("flows", {"mission": "rm -rf"}).get("code") == 400)
ok("a solution must exist", "pick a solution" in call("flows", {"mission": "solve", "params": {"solution": "nope"}})["error"])
ok("manual source is refused", "by hand" in call("flows", {"mission": "source", "params": {"source": "hand"}})["error"])
ok("an unbuilt plug-in is refused", "not built" in call("flows", {"mission": "solve", "params": {"solution": "weapon-cost-cvn79"}, "extra": [{"id": "s6", "after": "worker", "kind": "sam"}]})["error"])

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

f = call("flows", {"mission": "solve", "rounds": 6, "params": {"solution": "weapon-cost-cvn79"}, "extra": [{"id": "s7", "after": "checker", "kind": "second"}]})["id"]
v = until(f, "waiting", "failed"); ok("the evidence loop ends when a round adds nothing", v["status"] == "waiting" and v["round"] in (4, 5) and v["score"]["new"] == 0, f"{v['round']} {v.get('score')} {v['why']}")
ok("a mission looks at the notes of the learner once, and reads the page they come from", sum("through notes of the learner" in e["text"] for e in v["events"]) == 1, [e["text"] for e in v["events"]][:9])
ok("an invented quote is dropped", all("Invented" not in x["fact"] for x in v["ledger"]) and any("1 dropped" in e["text"] for e in v["events"]))
ok("values that disagree are listed", v["score"]["breaks"] == 1)
ok("a plugged-in second checker ran", "s7" in v["done"])
calls = [json.loads(x) for x in (T / f"logs/hub-flows/{f}.calls.jsonl").read_text().splitlines()]
ok("every model call can be read back", len(calls) == v["calls"] and all(c["reply"] and c["user"] and c["role"] for c in calls), f"{len(calls)} of {v['calls']}")
ok("the checker reads the passage, not the quote alone", all("Passage " in c["user"] and "in the shipbuilding request." in c["user"].split("F1:")[0] for c in calls if "check facts" in c["system"]) and any("check facts" in c["system"] for c in calls))
time.sleep(1.5); ok("the learner is asked to wait, and only as long as a mission has the models", (T / "sign/LAST_DONE").exists() and not (T / "sign/BUSY").exists())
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
v = until(f, "waiting"); ok("a mission that waited asks again after a bridge restart", v["at"] == "approve" and v["gate"] and any("asked again" in e["text"] for e in v["events"]))
call(f"flows/{f}/signal", {"signal": "approve"})
while call(f"flows/{f}")["at"] != "build": time.sleep(.05)
P.send_signal(signal.SIGTERM); P.wait(5); P = boot(); v = call(f"flows/{f}"); ok("one that worked says it was interrupted", v["status"] == "interrupted" and v["at"] == "build", (v["status"], v["at"], v["why"], [(e["kind"], e["text"][:90]) for e in v["events"][-6:]]))
call(f"flows/{f}/signal", {"signal": "resume"}); v = until(f, "done", "failed"); ok("and finishes after resume", v["status"] == "done", v["why"])
j = call("jobs", {"action": "eval.quiz"})["id"]; time.sleep(.3); ok("a single job can be cancelled", call(f"jobs/{j}/cancel", {})["cancelled"]); time.sleep(.5); ok("and says so", call(f"jobs/{j}")["status"] == "cancelled")
d = T / "workspace/20261221-120099-left-alone"; d.mkdir(parents=True); (d / "ask.md").write_text("Write a script that was never approved"); (d / "spec.md").write_text("# S"); (d / "spec.json").write_text("{}"); (d / "state.json").write_text(json.dumps({"status": "awaiting_approval", "created": "x"}))
D = lambda *a: call("sync", {"actions": [{"key": f"own-{time.time_ns()}-{i}", "kind": "owner", "body": b} for i, b in enumerate(a)], "want": ["desk"]})
v = D(); ok("a specification outside a mission waits on the desk", d.name in [r["run"] for r in v["desk"]["runs"]] and v["desk"]["now"] >= 1, v["errors"])
v = D({"op": "run.again", "run": d.name, "note": "It must also count the pages"}); f = v["results"][0]["value"]["id"]; ok("a no starts it again with the change", v["results"][0]["ok"] and "count the pages" in call(f"flows/{f}")["ask"] and d.name not in [r["run"] for r in v["desk"]["runs"]]); until(f, "waiting"); call(f"flows/{f}/signal", {"signal": "stop"})
import shutil; [shutil.rmtree(p) for p in (d, sorted((T / "workspace").glob("2*-write-a-thing"))[-1])]      # the stand-in numbers its runs by counting folders
v = D({"op": "run.again", "run": "../x", "note": "nothing at all"}, {"op": "rule.add", "text": "Every amount has its year."}, {"op": "nonsense"}); ok("odd requests are refused, good ones stay", [r["ok"] for r in v["results"]] == [False, True, False] and v["desk"]["rules"][0]["text"] == "Every amount has its year." and v["desk"]["log"][0]["what"] == "rule", v["results"])
# ---- many solutions
v = call("lab"); ok("the shelf holds more than one program", len(v["solutions"]) >= 6 and len({x["family"] for x in v["solutions"]}) >= 5)
ok("accepted facts stay with the solution", next(x for x in v["solutions"] if x["id"] == "weapon-cost-cvn79")["facts"] >= 2)
n0 = next(x for x in v["solutions"] if x["id"] == "weapon-cost-cvn79")["facts"]
f = call("flows", {"mission": "solve", "rounds": 1, "params": {"solution": "weapon-cost-cvn79"}})["id"]; v = until(f, "waiting", "failed"); ok("the next run starts from them", any(f"Starting from {n0} accepted" in e["text"] for e in v["events"]), v["why"]); call(f"flows/{f}/signal", {"signal": "stop"})
f = call("flows", {"mission": "design", "params": {"ask": "Track what the Columbia class submarine costs"}})["id"]; v = until(f, "waiting", "failed"); ok("plain words become a brief", "Columbia class cost" in v["gate"]["body"], v["why"])
call(f"flows/{f}/signal", {"signal": "send_back", "note": "Add the cost cap"}); time.sleep(.5); v = until(f, "waiting"); ok("and can be corrected", "cost cap" in v["gate"]["body"])
call(f"flows/{f}/signal", {"signal": "approve"}); until(f, "done"); v = call("solutions/columbia-class-cost"); ok("the new solution is on the shelf under a safe name", v.get("name") == "Columbia class cost" and not (T / "logs/hub-lab/x.json").exists())
# ---- rows, exam, tuning
ok("improving needs a test first", "sealed exam" in until(call("flows", {"mission": "improve"})["id"], "failed")["why"])
f = call("flows", {"mission": "teach", "rounds": 3, "params": {"ask": "CVN 79 cost"}})["id"]; v = until(f, "waiting", "failed"); ok("rows come from the library", v["score"]["facts"] >= 2 and "What does the passage" not in v["gate"]["body"], v["why"])
call(f"flows/{f}/signal", {"signal": "approve"}); until(f, "done"); ok("rows are kept", sum(call("lab")["tuning"]["counts"].values()) >= 2)
v = until(call("flows", {"mission": "tune"})["id"], "failed", "waiting"); ok("training refuses a thin set", "not enough rows" in v["why"])
LAB = T / "logs/hub-lab"
with open(LAB / "rows.jsonl", "a") as h:
    for i in range(260):
        k = "exam" if i < 20 else "valid" if i < 30 else "train"
        h.write(json.dumps({"question": f"What was the program {i} end cost for the hull?", "answer": f"It was $1,{i + 100} million.", "quote": f"The program {i} end cost was $1,{i + 100} million that year.", "key": f"$1,{i + 100} million", "ref": f"{k}-{i}.pdf::1", "set": k, "topic": "seeded"}) + "\n")
put("site/mlx_lm/__init__.py", """
    from pathlib import Path
    class Tok:
        def apply_chat_template(self, m, **k): return m[-1]["content"]
    def load(model, adapter_path=None): return (adapter_path, Tok())
    def generate(m, tok, prompt, max_tokens=0, verbose=False):
        import re
        i = re.search(r"program (\\d+)", prompt); return f"It was $1,{int(i.group(1)) + 100} million." if m and i else "I do not know."
""")
put("site/mlx_lm/__main__.py", """
    import sys; from pathlib import Path
    a = sys.argv; Path(a[a.index("--adapter-path") + 1], "adapters.safetensors").write_text("x"); print("Iter 50: loss 1.0")
""")
f = call("flows", {"mission": "tune", "params": {"iters": 60}})["id"]; v = until(f, "waiting", "failed"); ok("training waits for the owner", "Sealed exam" in v["gate"]["body"], v["why"]); call(f"flows/{f}/signal", {"signal": "approve"}); v = until(f, "done", "failed")
ok("an adapter is judged by the sealed exam", v["status"] == "done" and call("lab")["tuning"]["adapters"][-1]["verdict"] == "won", v["why"])
tr = (LAB / "data" / f / "train.jsonl").read_text(); ok("no exam question reaches training", "program 5 end" not in tr and "program 100 end" in tr)
ok("training cannot start outside a mission", call("jobs", {"action": "train.adapter", "params": {"flow": "../../etc"}}).get("code") == 400)
# ---- learning from failure
f = call("flows", {"mission": "improve", "rounds": 3})["id"]; v = until(f, "waiting", "failed"); ok("a useless rule fails its trial and a better one passes", v["round"] == 2 and "GOODRULE" in v["gate"]["body"], f"{v['round']} {v['why']}")
call(f"flows/{f}/signal", {"signal": "approve"}); until(f, "done"); v = call("lab")["playbook"]; ok("the playbook grows by one version", v["version"] == 1 and v["rules"][0]["after"] > v["rules"][0]["before"] and len(v["tried"]) == 1)
ok("a rule can be switched off", call("playbook", {"id": "r1", "on": False})["rules"][0]["on"] is False)
f = call("flows", {"mission": "improve", "rounds": 1})["id"]; v = until(f, "waiting", "done", "failed")
if v["status"] == "waiting": call(f"flows/{f}/signal", {"signal": "stop"})
tk = call("coach", {"flow": f, "note": "Stuck on amounts"})["id"]; ok("the coach gets a ticket", call("lab")["tickets"][0]["status"] == "open")
ok("an unanswered ticket cannot be tried", "no answer yet" in call("flows", {"mission": "improve", "params": {"ticket": tk}})["error"])
subprocess.run([sys.executable, str(HERE / "kh_coach.py"), "reply", tk, "--for", "expert", "--rule", "GOODRULE: copy the amount with its unit into the answer.", "--why", "x"], env=ENV, check=True, stdout=subprocess.DEVNULL)
f = call("flows", {"mission": "improve", "params": {"ticket": tk}})["id"]; v = until(f, "waiting", "failed"); ok("the coach's rule must pass the same trial", "the coach" in v["gate"]["body"], v["why"]); call(f"flows/{f}/signal", {"signal": "approve"}); until(f, "done"); ok("then the ticket closes", call("lab")["tickets"][0]["status"] == "used")
ok("autopilot is off until switched on", call("lab")["autopilot"]["on"] is False and call("autopilot", {"on": True, "hour": 20})["hour"] == 20)
s = call("scores"); ok("the scoreboard counts runs and missions", s["harness"][0]["runs"] >= 5 and len(s["flows"]) >= 8)
import sqlite3
E = T / "logs/evolve/evolve.db"; E.parent.mkdir(parents=True, exist_ok=True); c = sqlite3.connect(E); c.execute("CREATE TABLE runs(ok INTEGER, false_done INTEGER, status TEXT, seconds REAL, at REAL)")
c.executemany("INSERT INTO runs VALUES(?,?,?,?,?)", [(1, 0, "delivered", 9, time.time() + 86400 * 3), (0, 1, "delivered_flagged", 9, time.time() + 86400 * 3), (0, 0, "needs_answer", 9, time.time() + 86400 * 3)]); c.commit(); c.close()
n = call("scores"); d = n["harness"][-1]; ok("the exam runs of the engine are on the scoreboard, with what the hidden tests say", (d["runs"], d["delivered"], d["stopped"], d["exam"], d["right"], d["false"]) == (3, 2, 1, 3, 1, 1) and n["newest"][:10] == d["day"] > n["asked"][:10] and len(n["harness"]) == len(s["harness"]) + 1, n)
E.write_text("no database, only words. " * 50); n = call("scores"); ok("a record that can not be read is said, and the other days stay", n["unread"] and len(n["harness"]) == len(s["harness"]), n); E.unlink()
# ---- one grouped push and pull
v = call("sync", {"want": ["flows", "runs", "scores", "lab", "models", "sources", "inventory", "downloads"]})
ok("one call returns every part", all(k in v for k in ("health", "flows", "runs", "scores", "lab", "models", "sources", "inventory", "downloads")) and not v["errors"], v.get("errors"))
W3 = ["loops", "catalog", "raw-inventory", "sources", "schedule"]; v = call("sync", {"want": W3}); ok("Loops, Source book, Raw store and Mac schedule come with the sync", all(k in v for k in W3) and set(v["tags"]) == set(W3) and not v["errors"], v.get("errors"))
v2 = call("sync", {"want": W3, "have": {**v["tags"], "loops": "old"}}); ok("what did not change is not sent again", "loops" in v2 and "sources" not in v2 and v2["tags"]["sources"] == v["tags"]["sources"], str(v2)[:200])
A = [{"key": "aaaa-0001", "kind": "job", "body": {"action": "eval.quiz"}}, {"key": "aaaa-0002", "kind": "flow", "body": {"mission": "script", "params": {"ask": "Write a script that is sent in a group"}}}, {"key": "aaaa-0003", "kind": "job", "body": {"action": "rm"}}]
v = call("sync", {"actions": A}); r = v["results"]; ok("waiting actions go out together, each with its own answer", [x["ok"] for x in r] == [True, True, False] and "not allowed" in r[2]["error"], str(r))
n = len(call("flows")["flows"]); v2 = call("sync", {"actions": A}); ok("the same action sent twice runs once", v2["results"] == r and len(call("flows")["flows"]) == n and v2["health"]["running"].count("eval.quiz") == 1)
until(r[1]["value"]["id"], "waiting"); v = call("sync", {"jobs": [r[0]["value"]["id"], "nope-0000"], "flow": {"id": r[1]["value"]["id"], "since": 0}, "actions": [{"key": "aaaa-0004", "kind": "cancel", "body": {"id": r[0]["value"]["id"]}}, {"key": "aaaa-0005", "kind": "signal", "body": {"flow": r[1]["value"]["id"], "signal": "stop"}}]})
ok("a sync follows a job and a mission", v["flow"]["id"] == r[1]["value"]["id"] and v["jobs"]["nope-0000"]["status"] == "lost" and v["results"][0]["value"]["cancelled"], str(v)[:300])
ok("a stopped job is shown as stopped in the same answer", v["jobs"][r[0]["value"]["id"]]["status"] == "cancelled", str(v["jobs"])[:200])
P.send_signal(signal.SIGTERM); P.wait(5); P = boot(); ok("and still once after a restart", call("sync", {"actions": A})["results"] == r and len(call("flows")["flows"]) == n)
# ---- faults found on December 21
put("logs/gap-fill-20261221.log", "Requesting FY2020 ...\n"); v = call("downloads"); ok("a running download shows", v["logs"]["gap-fill-20261221"]["active"] and "Requesting" in call("logs/gap-fill-20261221")["tail"][0])
v = call("sync", {"log": "gap-fill-20261221"})["log"]; ok("the log you picked comes with the sync", v["name"] == "gap-fill-20261221" and "Requesting" in v["tail"][0], v); ok("and one that is gone says so", "not there" in call("sync", {"log": "no-such-log"})["log"]["tail"][0])
ok("a second checker with nothing to check is refused", "after the checker" in call("flows", {"mission": "answer", "params": {"ask": "How long do expired funds stay open?"}, "extra": [{"id": "s3", "after": "rerank", "kind": "second"}]})["error"])
f = call("flows", {"mission": "script", "params": {"ask": "Write a script that checks the PERCENT limit"}})["id"]; until(f, "waiting"); call(f"flows/{f}/signal", {"signal": "approve"}); time.sleep(.5); until(f, "waiting")
g = call("flows", {"mission": "answer", "rounds": 3, "params": {"ask": "How long do expired funds stay open?"}})["id"]; ok("a mission that waits for an answer frees the models", until(g, "done", "failed", t=15)["status"] == "done"); call(f"flows/{f}/signal", {"signal": "stop"})
f = call("flows", {"mission": "script", "params": {"ask": "Write a script. " + "Keep it simple. " * 120}})["id"]; until(f, "waiting"); call(f"flows/{f}/signal", {"signal": "send_back", "note": "WRITE CSV"}); time.sleep(.4); ok("a note reaches the harness after a long ask", "WRITE CSV" in until(f, "waiting", "failed")["gate"]["body"]); call(f"flows/{f}/signal", {"signal": "stop"})
# ---- the owner's verdict, and the signs of life
f = next(x for x in call("flows")["flows"] if x["mission"] == "answer" and x["status"] == "done")["id"]; R1 = lambda k, b: call("sync", {"actions": [{"key": k, "kind": "rate", "body": {"flow": f, **b}}], "want": ["lab", "flows", "signs"]})
ok("wrong needs a reason", "what is wrong" in R1("rate-0001", {"good": False})["results"][0]["error"]); v = R1("rate-0002", {"good": False, "note": "It left out the closing rule"})
ok("a wrong mark joins what the lab learns from", any("closing rule" in x for x in v["lab"]["signals"]) and next(x for x in v["flows"] if x["id"] == f)["rating"]["good"] is False)
ok("signs with no record are left out", set(v["signs"]) == {"now"}, v["signs"])
put("evals/quiz-runs/agent-history.jsonl", '{"ts": "2026-12-14T13:19:23+00:00", "arm": "agent", "n_items": 75, "n_correct": 73, "score": 0.973}\n{"ts": "2026-12-20T11:13:42+00:00", "arm": "agent", "n_items": 75, "n_correct": 71, "score": 0.947}\n')
put("logs/daily-cycle.log", '2026-12-20T03:15:01-05:00 | =========== daily-cycle start (mode=full) ===========\n{"ts": "2026-12-20T12:30:02+00:00", "kind": "verify", "checked": 3000, "taken_out_of_service": 339, "unsupported_rate": 0.113}\n2026-12-20T07:30:21-05:00 | =========== daily-cycle end (rc=0) ===========\n')
put("logs/scheduler.log", "[scheduler 2026-12-21 18:24:23]   corpus: stage=claims, ok=True, atoms=6465604, edges=6033115, ms=286747\n"); put("logs/mem-governor.status.json", '{"epoch": 1, "free_pct": 85.0, "budget": {"min_free_pct": 15}}')
g = call("sync", {"want": ["signs"]})["signs"]; ok("signs come from the Mac's own records", g["quiz"]["value"] == 0.947 and g["quiz"]["prev"] == 0.973 and g["claims"]["n"] == 3000 and g["nightly"]["ok"] and not g["nightly"]["running"] and g["learner"]["value"] == 6465604 and g["memory"]["floor"] == 15, g)
raw = json.dumps(call("sync", {"want": ["trace"]})["trace"]); g = json.loads(raw)
ok("the trace names what landed and where it came from", g["files"][0]["path"].endswith("CARS-Guide-4_2026-12-21.pdf") and g["files"][0]["url"] == "https://api.example.gov/doc4.pdf", g["files"][:1])
ok("a missing record does not hide the rest", len(g["feed"]) > 3)
ok("no key, no environment value leaves the Mac", "SECRET" not in raw)
x = next(f for f in g["feed"] if f["id"] == "gap-fill-crs"); ok("a running download and the file that started it", x["state"] == "running" and x["script"] == "Resume-CRS.command" and x["by"] == "mac", x)
ok("the clock, the skills and the plugs", g["clock"][0]["when"] == "3:15 AM" and g["tools"]["skills"][0]["name"] == "money-decimal" and [m["on"] for m in g["tools"]["mcp"]] == [True, False])
act = lambda kind, **b: call("sync", {"actions": [{"key": f"test-{time.time_ns()}", "kind": kind, "body": b}], "want": []})["results"][0]
job = lambda a, **p: act("job", action=a, params=p)
def ended(r):
    for _ in range(80):
        v = call("jobs/" + r["value"]["id"])
        if v["status"] != "running": return v
        time.sleep(.1)
v = act("paper", words="guide")["value"]["paper"]; ok("one paper is followed through the library", v["chunks"] == 40 and v["cards"][0]["dims"] == 1024 and v["near"][0]["score"] == .914 and v["source"] == "cars-guides" and "api_key" not in v["url"], v)
ok("and is kept for the page", call("sync", {"want": ["trace"]})["trace"]["paper"]["path"] == v["path"]); ok("a paper that is not there", "no searchable paper" in act("paper", words="nothing")["error"])
for a, p in [("library.add", {"package": "x; rm -rf /"}), ("library.add", {"package": "--index-url=http://evil"}), ("library.add", {"package": "git+https://x/y"}), ("repo.add", {"repo": "../../etc"}), ("repo.add", {"repo": "--upload-pack=x/y"}), ("repo.add", {"repo": "https://evil.com/a/b"}), ("skill.add", {"name": "../x", "what": "nothing", "body": "y" * 30}), ("skill.add", {"name": "fine", "what": "nothing", "body": "short"}), ("project.plan", {"name": "p-one", "ask": "List every PDF in it", "data": "../../.."}), ("project.plan", {"name": "p-one", "ask": "List every PDF in it", "data": "_raw/01-Regulations/../../_collector"}), ("project.build", {"name": "no-such"})]:
    ok(f"refused: {a} {json.dumps(p)[:60]}", not job(a, **p)["ok"])
v = ended(job("skill.add", name="fiscal-year", what="Fiscal years", triggers="FY, October", body="- The fiscal year starts on October 1.")); s = T / "apps/harness/skills/fiscal-year/SKILL.md"; ok("a skill is saved", v["status"] == "done" and "triggers: fy, october" in s.read_text(), v)
ended(job("skill.switch", name="fiscal-year", on=False)); k = {s["name"]: s["on"] for s in call("sync", {"want": ["trace"]})["trace"]["tools"]["skills"]}; ok("and can be switched off", k == {"money-decimal": True, "fiscal-year": False}, k)
v = ended(job("project.plan", name="p-one", ask="List every PDF in it", data="_raw/01-Regulations")); pr = lambda: call("sync", {"want": ["trace"]})["trace"]["projects"][0]; ok("a project is planned and waits", v["status"] == "done" and pr()["status"] == "waiting", pr())
ok("a name is used once", "exists" in job("project.plan", name="p-one", ask="List every PDF in it", data="_raw/01-Regulations")["error"]); r = job("project.build", name="p-one"); ok("one project job at a time", "still running" in job("project.build", name="p-one")["error"]); ended(r); ok("and is built after the yes", pr()["status"] == "done" and pr()["stages"][0]["out"] == "s1.csv", pr())
q = [act("flow", mission="answer", line=True, params={"ask": f"Question number {i} about funds?"})["value"]["id"] for i in range(6)]; st = [call("flows/" + f)["status"] for f in q]; ok("a list of six is taken, one starts", st.count("queued") >= 4 and st.count("running") <= 1, st)
t1, t2 = (act("flow", mission="solve", line=True, params={"solution": "weapon-cost-cvn79"})["value"] for _ in range(2)); ok("the same problem does not stand in line twice", t1["id"] == t2["id"], (t1["id"], t2["id"])); call(f"flows/{t1['id']}/signal", {"signal": "stop"})
call(f"flows/{q[5]}/signal", {"signal": "stop"}); ok("one can leave the line", call("flows/" + q[5])["status"] == "stopped")
for f in q[:5]: until(f, "done", t=60)
ev = [(v["started"], v["finished"]) for v in (call("flows/" + f) for f in q[:5])]; ok("the rest run in order, one at a time", all(a[1] <= b[0] + .2 for a, b in zip(ev, ev[1:])), ev)
P.send_signal(signal.SIGTERM); P.wait(5)

import kh_lab                                                        # the rest needs models that misbehave on purpose
SEEN, MODE, EFF = [], {}, []
def search(b):
    if MODE.get("slow"): raise subprocess.TimeoutExpired("kh_search", 90)
    if b["mode"] == "claims": return {"claims": [{"claim": "PARAPHRASE five", "source": "a.pdf::12", "source_passage": "THE SOURCE says seven"}]}
    return {"results": [{"source": f"{b['query']}-{i}.pdf", "chunk": i, "text": "x" * 800} for i in range(8)]}
def model(role, m, effort=None):
    EFF.append((role, effort)); s, u = m[0]["content"], m[1]["content"]; SEEN.append((s, u)); a = {"model": role, "seconds": 1, "cut_off": MODE.get("cut", 0) > 0}; MODE["cut"] = MODE.get("cut", 0) - 1
    n = len(SEEN); import re
    if "lead a search" in s: return {**a, "text": json.dumps({"queries": [f"q{n}-{i}" for i in range(4)]})}
    if "pull out" in s: p = re.findall(r"\[(P\d+)\]", u)[0]; return {**a, "text": json.dumps({"facts": [{"passage": p, "fact": f"fact {p}", "quote": "x" * (40 + int(p[1:])), "value": ""}]})}
    return {**a, "text": '{"objections": [], "disputed": []}' if "check" in s else "Seven years [P1]."}
X = T / "unit"; L = kh_lab.Lab(X / "flows", X / "ws", X / "r.jsonl", None, None, None, search, model, lambda: [], lambda: {"raw": [], "live": []}, home=X / "lab", builtin=HERE / "solutions.json")
def wait(f):
    for _ in range(200):
        if L.view(f)["status"] not in ("running",): break
        time.sleep(.05)
    return L.mem[f]
Q = {"mission": "answer", "params": {"ask": "How long do funds stay open?"}}
s = wait(L.start({"mission": "solve", "rounds": 3, "params": {"solution": "weapon-cost-cvn79"}})["id"]); ps = s["ctx"]["passages"]; ok("the worker reads every passage found", len(ps) >= 80 and all(p.get("read") for p in ps), f"{sum(1 for p in ps if p.get('read'))} of {len(ps)}")
L.signal(s["id"], {"signal": "send_back", "note": "look again please"}); time.sleep(.3); s = wait(s["id"]); ok("also after a send-back", len(s["ctx"]["passages"]) > 80 and all(p.get("read") for p in s["ctx"]["passages"])); L.signal(s["id"], {"signal": "stop"})
SEEN.clear(); s = wait(L.start(Q)["id"]); ok("a claim is read as its source text", any("THE SOURCE" in u for _, u in SEEN) and not any("PARAPHRASE" in u for _, u in SEEN) and any(p["ref"] == "a.pdf::12" for p in s["ctx"]["passages"]))
MODE["cut"] = 1; s = wait(L.start(Q)["id"]); ok("a cut-off reply is asked again", s["status"] == "done" and any("ran out of room" in e["text"] for e in s["events"]))
def tight(role, m, effort=None):                                      # a model with a real limit: thinking and answer share it
    s, u = m[0]["content"], m[1]["content"]; a = {"model": role, "seconds": 1, "cut_off": False}; import re
    if "pull out" not in s: return {**a, "text": json.dumps({"queries": ["one"] if "none yet" in u else [], "disputed": [], "objections": []})}
    ps = re.findall(r"\[(P\d+)\]", u); need = {None: MODE["think"], "medium": MODE["think"] // 2, "none": 0}[effort] + 900 * len(ps); READ.append((len(ps), effort))
    if need > 16000: return {**a, "cut_off": True, "text": "" if MODE["think"] > 16000 else '{"facts": [{"pass'}
    GOT.extend(ps); return {**a, "text": json.dumps({"facts": []})}
READ, GOT = [], []; L.model_fn = tight
for name, think, eff, most in (("a group too big for one reply is halved, at full thinking", 12000, {None}, 3), ("endless thinking is shortened, and every passage is still read", 40000, {None, "medium", "none"}, 3.5)):
    MODE["think"] = think; READ.clear(); GOT.clear(); s = wait(L.start({"mission": "solve", "rounds": 1, "params": {"solution": "weapon-cost-cvn79"}})["id"]); ps = [p["id"] for p in s["ctx"]["passages"]]
    ok(name, sorted(GOT) == sorted(ps) and {e for _, e in READ} == eff and len(READ) <= most * len(ps) / (4 if think == 12000 else 8) + 8, (len(GOT), len(ps), len(READ), READ[:9], s.get("why")))
    ok("and the page says so", any("split in two" in e["text"] or "while it was thinking" in e["text"] for e in s["events"]) and s["cuts"] > 0); L.signal(s["id"], {"signal": "stop"})
MODE.clear(); L.model_fn = model
os.environ.update(KH_OLLAMA="http://127.0.0.1:9"); import kh_model
ok("the prompt and the reply fit the window", all(kh_model.room("worker", [{"content": "x" * n}], w) + n // 3 <= w for n in (100, 16000, 60000, 80000) for w in (32768, 49152)) and kh_model.room("worker", [{"content": "x" * 16000}], 49152) == 32000 and kh_model.window() == kh_model.WINDOW)
MODE["cut"] = 9; s = wait(L.start(Q)["id"]); ok("and never used", s["status"] == "failed" and "cut off" in s["why"]); MODE.clear()
MODE["slow"] = 1; s = wait(L.start(Q)["id"]); ok("a silent library is named", "did not answer" in s["why"], s["why"])
from kh_lab import lucky  # noqa: E402
ok("a gain that luck explains is not a gain", lucky(2, 0) > .05 and lucky(5, 0) <= .05 and lucky(9, 6) > .05 and lucky(0, 0) == 1)
import kh_tie  # noqa: E402
class Two:                                                   # two rounds of the reconcile step. The first one ends with a repeat taken out
    rounds = 2
    def _tell(self, *a, **k): self.said = getattr(self, "said", []) + [a[3]]
    def still_listed(self, s): return ["x"]
import kh_flows  # noqa: E402
cls = next(c for c in vars(kh_flows).values() if isinstance(c, type) and hasattr(c, "s_reconcile")); two = Two(); sx = {"ctx": {"passages": [{"id": "P1", "ref": "a.pdf::1", "text": "The first ship of the class was paid for in the year 2007. The second ship of the class was paid for in the year 2013. The third ship of the class was paid for in the year 2020. The fourth ship of the class was paid for in the year 2021."}], "found": []}, "round": 1, "rounds": 9}
def rnd(n, fs):
    sx["round"] = n; sx["ctx"]["found"] = [{"passage": "P1", "fact": t, "quote": q, "value": ""} for t, q in fs]
    try: cls.s_reconcile(two, sx, "b")
    except (AttributeError, KeyError): pass                  # what comes after the ledger needs a whole mission
rnd(1, [("first", "The first ship of the class was paid for in the year 2007"), ("second", "The second ship of the class was paid for in the year 2013")]); sx["ctx"]["ledger"].pop(0); rnd(2, [("third", "The third ship of the class was paid for in the year 2020"), ("fourth", "The fourth ship of the class was paid for in the year 2021")]); ids_ = [f["id"] for f in sx["ctx"]["ledger"]]
ok("a fact number is never given twice", len(ids_) == 3 and len(set(ids_)) == 3, str(ids_))
row = lambda pb, what, v: {"by": "table", "subject": f"CVN 79 {what}", "period": f"FY{pb} President's Budget", "value": f"${v} million", "ref": "x"}
full = [("Total Ship Estimate", "100.000"), ("Less Advance Procurement FY 2007", "30.000"), ("Less Subsequent Full Funding FY 2014", "50.000"), ("Net P-1 Funding", "20.000")]
hs = kh_tie.holes([row(2026, *x) for x in full] + [row(2025, *x) for x in full if "Advance" not in x[0]] + [row(2024, "Total Ship Estimate", "90.000")])
ok("a total that is not covered names the missing page", len(hs) == 2 and "advance procurement" in hs[1] and "2025" in hs[1] and "no source yet" in hs[0], str(hs))
Q = kh_flows.quote_ok
ok("how a PDF breaks a line is no difference for a quote", Q("the major defense acquisition program", "a major defense acquisi - tion program of the major defense acquisi - tion program") and Q("F-35 ........ 4,274,359 5,286,259", "1 F–35 ................................ 4,274,359 5,286,259"))
ok("a stitched quote and glued numbers do not count", not Q("at least 25 percent ... in the original estimate", "at least 25 percent over the original estimate") and not Q("a total of 12 aircraft here", "a total of 1 2 aircraft here") and not Q("obligated 4,274,359 in all", "obligated 4,274,351 in all"))
ok("a short order number does not stop the search", kh_flows.dashed("N0002415C2114") == "N00024-15-C-2114" and kh_flows.dashed("0001") == "0001" and kh_flows.dashed("") == "")
CUTOFF = '{"ask": [{"measure": "obligations", "by": ["account"], "years": [2025]}, {"measure": "outlays", "where": {"account": ["8641"]}}, {"measure": "obligations", "where": {"account": ["8641", "8642", "86'
ok("the whole forms of a reply that was cut off are kept", [f["measure"] for f in kh_flows.whole_forms(CUTOFF)] == ["obligations", "outlays"] and kh_flows.whole_forms("") == [], kh_flows.whole_forms(CUTOFF))
print(f"{N} of {N} pass")
