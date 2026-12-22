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
with kh_ref.connect() as c: c.execute("UPDATE paras SET text='The rule is gone.', sha='zz' WHERE id=1")
kh_fact.recheck(); ok("a changed rule takes the gold away", kh_fact.table()["counts"].get("gold", 0) == 0)
(TMP / "k").mkdir(); (TMP / "k/collector.env").write_text("DATA_GOV_API_KEY=secret123\nSAM_API_KEY=\n"); (TMP / "Do-It.command").write_text("#!/bin/zsh\n# Do-It.command (2026): does it.\n")
v = kh_setup.setup(TMP, TMP, TMP / "k"); ok("a key is only set or not set", "secret123" not in json.dumps(v) and [k["have"] for k in v["keys"][:2]] == [True, False])
ok("a start file explains itself", v["starters"][0]["what"] == "does it.")
print(f"{N[0]} of {N[1]} pass"); sys.exit(N[0] != N[1])
