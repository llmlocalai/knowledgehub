#!/usr/bin/env python3
"""Tests for the master list rules and the gold fact checks. No PDF and no model needed."""
import json, os, sys, tempfile, time
from pathlib import Path
TMP = Path(tempfile.mkdtemp(prefix="khref-")); os.environ["KH_AI_DATA"] = str(TMP)
sys.path.insert(0, str(Path(__file__).resolve().parent))
import kh_fact, kh_ref, kh_setup  # noqa: E402
N = [0, 0]
def ok(name, v):
    N[0] += bool(v); N[1] += 1; print(("ok   " if v else "FAIL ") + name)

f = kh_ref.follows
ok("a text starts at 1.0", f(None, [1, 0])[0] and not f(None, [4, 7])[0])
ok("a child, the next one, the next section", f([1, 0], [1, 1])[0] and f([2, 1, 4], [2, 1, 5])[0] and f([2, 1, 4, 7], [2, 2])[0] and f([2, 9, 1], [3, 0])[0])
ok("a wrapped reference is not a paragraph", not f([4, 1], [4, 7])[0] and not f([4, 1], [17, 106])[0])
ok("a gap is named", f([3, 2], [3, 4]) == (True, "3.3") and f([3, 0], [3, 2]) == (True, "3.1"))
ok("a title and its words", kh_ref.split_title("Fund Adjustments.  DoW policy dictates that transfers are reimbursable.", 3)[0] == "Fund Adjustments")
ok("a sentence is not a title", kh_ref.split_title("Third, policy dictates the use of a form for approving increases to", 4)[0] == "")
ok("capitals with small letters", kh_ref.loud("DoD AIP CRITERIA") and not kh_ref.loud("This is a sentence"))
c = kh_ref.connect(); row = dict(edition="current", vol="3", ch="", part=0, num="8.6.3", depth=3, title="Scope", text="A component must return funds within 30 days, except when the Comptroller approves a longer period.", page=106, page_end=106, label="3-19", issued="September 2026", star=0, file="x.pdf", words=1.0, gap="", mark=1, ok=1, why="", sha="a1")
old = {**row, "edition": "older", "ch": "8", "num": "3.6.3", "sha": "b2"}
with c:
    for r in (row, old): c.execute(f"INSERT INTO paras({','.join(kh_ref.COLS)}) VALUES({','.join('?' * len(kh_ref.COLS))})", [r[k] for k in kh_ref.COLS])
    c.execute("INSERT INTO files VALUES('older','x.pdf','',1,0)"); c.execute("INSERT INTO fts(fts) VALUES('rebuild')")
kh_ref.twins(); s = kh_ref.summary(); p = kh_ref.one(1)
ok("an old number is carried to the new one", kh_ref.find("Volume 3, Chapter 8, paragraph 3.6.3")["rows"][0]["now"] == "DoW FMR Vol. 3, para. 8.6.3")
ok("found by words, current edition first", [r["edition"] for r in kh_ref.find("return funds comptroller")["rows"]] == ["current", "older"])
ok("a question that names a paragraph gets it", kh_ref.cards("What does Volume 3, paragraph 8.6.3 say?")[0]["chunk"] == 1 and kh_ref.cards("expired funds") == [])
ok("a question that says FMR gets the edition in force", [x["chunk"] for x in kh_ref.cards("What does the FMR say about returning funds to the Comptroller?")] == [1])
kh_ref.AUTH.parent.mkdir(parents=True); kh_ref.AUTH.write_text(json.dumps({"DOD-FM": [{"pattern": "01-", "tier": 1}]})); b4 = kh_ref.AUTH.read_text(); kh_ref.prefer(True)
ok("the ranking switch has its own file and an undo", kh_ref.search_env() and json.loads(kh_ref.RANK.read_text())["DOD-FM"][0]["tier"] == 3 and kh_ref.AUTH.read_text() == b4 and not kh_ref.prefer(False) and not kh_ref.search_env())
q = "must return funds within 30 days, except when the Comptroller approves"
g = lambda fact, quote=q, judge=True, para=p: kh_fact.decide({**kh_fact.rules({"fact": fact, "quote": quote}, para), "judge": judge})[0]
good = "A component must return funds within 30 days, except when the Comptroller approves more time."
ok("a good fact is ready", g(good) == "ready")
ok("a made-up quote is out", g(good, "must return all of the funds within one month") == "out")
ok("a made-up number is out", g("A component must return funds within 45 days, except when approved.") == "out")
ok("a lost exception is looked at again", g("A component must return funds within 30 days.") == "look")
ok("a second AI that says no, or nothing", g(good, judge=False) == "look" and g(good, judge=None) == "look")
ok("an old edition is looked at again", g(good, para=kh_ref.one(2)) == "look")
with kh_ref.connect() as c:
    for num, d, ti, tx in (("9.0", 1, "ACCOUNTING REQUIREMENTS FOR EXPIRED AND CLOSED ACCOUNTS", ""), ("9.14", 2, "Other Requirements", ""), ("9.14.2", 3, "Unliquidated Obligations", "All unliquidated balances in expired accounts must be reviewed prior to an account's closure, and any amount not supported by documentary evidence must be de-obligated.")):
        r = {**row, "num": num, "depth": d, "title": ti, "text": tx, "sha": "s" + num}; c.execute(f"INSERT INTO paras({','.join(kh_ref.COLS)}) VALUES({','.join('?' * len(kh_ref.COLS))})", [r[k] for k in kh_ref.COLS])
u = [r for r in kh_ref.connect(ro=True).execute("SELECT * FROM paras WHERE num='9.14.2'")][0]; uq = "any amount not supported by documentary evidence must be de-obligated"
ok("the headings above a paragraph say what it is about", kh_fact.topic(u) == "Accounting requirements for expired and closed accounts. Other Requirements. Unliquidated Obligations")
ok("a fact that lost its subject is looked at again", g("Any amount not supported by documentary evidence must be de-obligated.", uq, para=u) == "look" and g("In an expired account, any unliquidated amount not supported by documentary evidence must be de-obligated.", uq, para=u) == "ready")
ok("an exam key must stand in the exact words", kh_fact.decide({**kh_fact.rules({"fact": good, "quote": q, "key": "a month"}, p), "judge": True})[0] == "look")
def put(st, fact): 
    c = kh_fact.connect()
    with c: i = c.execute("INSERT INTO facts(at,fact,quote,question,key,ref,edition,vol,ch,part,num,page,para_sha,checks,state,why,writer,judge) VALUES(?,?,?,?,?,?,'current','3','',0,'8.6.3',106,'a1','{}',?,'','w','j')", (time.time(), fact, q, "When must a component return funds?", "30 days", "DoW FMR Vol. 3, para. 8.6.3", st)).lastrowid
    c.close(); return i
def no(fn):
    try: fn(); return False
    except ValueError: return True
a, b, d = put("ready", good), put("look", "Second"), put("out", "Third")
ok("only a yes makes gold, and it becomes a card", kh_fact.mark(a, True, "")["state"] == "gold" and json.loads(kh_fact.ROWS.read_text().splitlines()[0])["key"] == "30 days")
ok("a failed check needs a reason, out stays out", no(lambda: kh_fact.mark(b, True, "")) and kh_fact.mark(b, True, "read it myself")["state"] == "gold" and no(lambda: kh_fact.mark(d, True, "please")))
ok("a gold fact comes up in search", kh_fact.cards("When must a component return funds?")[0]["source_authority"].startswith("gold"))
e = put("ready", "Any amount not supported by documentary evidence must be de-obligated."); c = kh_fact.connect()
with c: c.execute("UPDATE facts SET num='9.14.2', quote=?, key='de-obligated', ref='DoW FMR Vol. 3, para. 9.14.2' WHERE id=?", (uq, e))
c.close(); real = kh_fact.model; import re as _re
fair = lambda u: {"verdicts": [{"n": int(n), "ok": "must" in t, "why": "x"} for n, t in _re.findall(r"^(\d+)\. (.*)$", u.split("Facts:")[1], _re.M)]}      # it refuses the false copy, where must became may
kh_fact.model = lambda role, s, u: ({"fact": "Any unliquidated amount in an expired account that is not supported by documentary evidence must be de-obligated.", "quote": uq, "question": "What happens to an unsupported amount in an expired account?", "key": "de-obligated"}, "27b") if role == "worker" else (fair(u), "judge")
kh_fact.redo(); kh_fact.model = real; r = next(x for x in kh_fact.table()["rows"] if x["id"] == e)
ok("a weak draft is written again, and code and the second AI settle it", r["state"] == "proved" and "expired" in r["fact"] and r["note"].startswith("It was: Any amount") and r["writer"] == "27b" and [x for x in kh_fact.table()["rows"] if x["id"] == a][0]["state"] == "gold")
h = put("ready", "A component must return funds within 30 days, except when the Comptroller approves."); c = kh_fact.connect()
with c: c.execute("UPDATE facts SET key='a month', checks=? WHERE id=?", (json.dumps({"judge": True}), h))
c.close(); kh_fact.model = lambda role, s, u: ({"fact": "Rewritten for no reason, per DoW FMR.", "quote": q, "question": "When?", "key": "30 days"}, "27b") if role == "worker" else (fair(u), "judge")
kh_fact.redo(); kh_fact.model = real; r = next(x for x in kh_fact.table()["rows"] if x["id"] == h)
ok("when only the key is wrong, only the key changes", r["key"] == "30 days" and r["fact"].startswith("A component must return") and r["state"] == "proved")
w = put("ready", "A component must return funds within 30 days, so says a sleepy AI."); kh_fact.model = lambda role, s, u: ({"verdicts": [{"n": n, "ok": True} for n in (1, 2)]}, "judge"); kh_fact.settle(); kh_fact.model = real
ok("a second AI that accepts the false copy settles nothing", next(x for x in kh_fact.table()["rows"] if x["id"] == w)["state"] == "look")
ok("a fact that names its own regulation is looked at again", g(good + " This is DoW FMR policy.") == "look")
with kh_ref.connect() as c: c.execute("UPDATE paras SET text='The rule is gone.', sha='zz' WHERE id=1")
kh_fact.recheck(); ok("a changed rule takes the gold away", kh_fact.table()["counts"].get("gold", 0) == 0)
(TMP / "k").mkdir(); (TMP / "k/collector.env").write_text("DATA_GOV_API_KEY=secret123\nSAM_API_KEY=\n"); (TMP / "Do-It.command").write_text("#!/bin/zsh\n# Do-It.command (2026): does it.\n")
v = kh_setup.setup(TMP, TMP, TMP / "k"); ok("a key is only set or not set", "secret123" not in json.dumps(v) and [k["have"] for k in v["keys"][:2]] == [True, False])
ok("a start file explains itself", v["starters"][0]["what"] == "does it.")
import kh_exam  # noqa: E402
S = {"n": 100, "hit@1": .37, "hit@10": .69, "same@10": .81, "p50_seconds": 1.8}
ok("the search exam speaks in plain words", "in the first ten for 69%" in kh_exam.words(S, {"hit@10": .7}) and "It passes" in kh_exam.words(S, {}) and "does not pass" in kh_exam.words({**S, "hit@10": .5}, {}))
import re, subprocess, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
(TMP / "apps/harness").mkdir(parents=True); (TMP / "apps/harness/ask2script.py").write_text('"""A note.\n\nMore."""\nAPI_KEY = "abc123secret"\ndef go():\n    """Goes."""\n')
import kh_trace  # noqa: E402
v = kh_setup.code(TMP, "harness/ask2script.py", kh_trace.clean)
ok("a script opens with its parts and without its keys", v["parts"][0]["what"] == "Goes." and v["note"].startswith("A note") and "abc123secret" not in json.dumps(v))
ok("only scripts of the list open", all(no(lambda n=n: kh_setup.code(TMP, n, str)) for n in ("bridge.env", "../bridge.env", "_collector/collector.env", "")) and not any("env" in k and k != "AI_DATA/ollama-env.sh" and "ollama" not in k for k in kh_setup.CODE))
class O(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        b = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); self.send_response(200); self.end_headers()
        if self.path.endswith("generate"): self.wfile.write(json.dumps({"response": "<think>hm</think>An order placed.", "eval_count": 50, "eval_duration": 1e9, "load_duration": 2e9}).encode()); return
        size = 9e14 if b["model"] == "huge:1b" else 2e9
        for p in (0, .5, 1): self.wfile.write((json.dumps({"status": "pulling", "total": size, "completed": size * p}) + "\n").encode())
srv = HTTPServer(("127.0.0.1", 0), O); threading.Thread(target=srv.serve_forever, daemon=True).start()
def tool(*a): return subprocess.run([sys.executable, str(Path(__file__).with_name("kh_tools.py")), "model", *a], capture_output=True, text=True, env={**os.environ, "KH_KEEP_GB": "1", "OLLAMA_URL": f"http://127.0.0.1:{srv.server_port}"})
r = tool("pull", "small:1b"); ok("a model download shows how far it is", "50% of 2.0 GB" in r.stdout and "DONE small:1b" in r.stdout)
r = tool("pull", "huge:1b"); ok("a model that would fill the disk is refused", r.returncode and "must stay free" in r.stderr)
r = tool("try", "small:1b", "What is an obligation?"); ok("a model answers and says how fast", "An order placed." in r.stdout and "50 words" in r.stdout and "hm<" not in r.stdout)
ok("a strange name is refused", tool("pull", "../../x").returncode and tool("pull", "--help").returncode)
print(f"{N[0]} of {N[1]} pass"); sys.exit(N[0] != N[1])
