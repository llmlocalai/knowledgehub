#!/usr/bin/env python3
"""Tests of kh_loop.py and kh_loop_view.py on small made-up data. Nothing of the real tables is touched."""
import json, os, sys, tempfile, time
from pathlib import Path
T = Path(tempfile.mkdtemp()); os.environ.update(KH_AI_DATA=str(T), KH_LAB=str(T / "lab"), WP_OUT=str(T / "data/reference/programs"), WP_WORK=str(T / "work"), KH_NET="off")
sys.path.insert(0, str(Path(__file__).resolve().parent)); import kh_loop as L, kh_loop_view as V
n = 0
def ok(c, what):
    global n
    n += 1
    if not c: print("WRONG:", what); sys.exit(1)

(T / "lab").mkdir(); L.OUT.mkdir(parents=True); L.WORK.mkdir()
# the clock: how many a day, when the next one comes, a pause, one now
ok(L.state()["limit"] == 10 and L.state()["every"] == 8640, "ten a day is the start")
ok(L.change({"limit": 30})["every"] == 2880, "30 a day is one every 48 minutes"); ok(L.change({"limit": 7})["limit"] == 30, "only 3, 10, 30 or 100"); ok(L.due(), "the first loop is due")
s = L.load(L.STATE, {}); L.save(L.STATE, {**s, "at": time.time()}); ok(not L.due(), "not twice at once"); L.change({"now": True}); ok(L.due(), "the owner may ask for one now")
L.change({"paused": True}); s = L.load(L.STATE, {}); s.pop("extra", None); s["at"] = 0; L.save(L.STATE, s); ok(not L.due(), "paused means paused"); L.change({"paused": False}); ok(L.due(), "and goes on")
# the log: a later line adds to a loop
L.write({"id": "L0001", "at": time.time(), "kind": "row", "key": "row A", "state": "x", "name": "A", "result": "kept", "ways": [{"way": "w", "text": "t", "ok": True}], "refs": [{"text": "page 1"}], "rebuild": "multi"}); L.write({"id": "L0001", "applied": 5, "result": "taken back"})
ok(len(L.log()) == 1 and L.log()[0]["result"] == "taken back" and L.log()[0]["name"] == "A", "one loop, two lines"); ok(L.state()["today"] == 1, "counted today")
for i in range(40): L.write({"id": f"X{i}", "at": time.time(), "kind": "cost", "key": f"cost {i}", "state": "x", "name": "c", "result": "nothing found"})
L.change({"limit": 30}); ok(not L.due({**L.state(), "at": 0}), "the day's limit holds"); ok(L.due({**L.state(), "at": 0, "limit": 100}), "a higher limit gives room")
# whose turn: by share, then by size
G = [{"kind": "row", "key": "r1", "size": 5}, {"kind": "row", "key": "r2", "size": 9}, {"kind": "cost", "key": "c", "size": 99}]; ok(L.pick(G)["key"] == "r2", "cost had 20 turns, now the largest row"); ok(L.pick([]) is None, "nothing left")
# words
ok(L.say([{"do": "+", "kind": "listed", "part": "9713 CH-53K", "name": "x"}, {"do": "-", "kind": "item", "part": "", "name": "Old item"}]) == "with the spares printed by aircraft in the exhibit P-18 (9713 CH-53K), without Old item", "a proposal in words")
ok(L.short([{"text": "No set of lines does it."}, {"text": "with X. The chance to fit by luck is 30%."}]).startswith("Nearest: with X"), "the nearest one is told"); ok(L.short([{"text": "a"}, {"text": "b"}]) == "2 ways tried, none fits.", "or how many were tried")
ok(L.same([{"do": "+", "account": "1", "line": "2", "part": ""}], [{"do": "+", "account": "1", "line": "2", "part": "", "name": "other"}]), "the same line under two names is the same")
# cost of a program: GAO's picture, a sentence with a second reader, the budget books as a floor, or the reason why there is none
import sqlite3
c = sqlite3.connect(L.REF / "outside.sqlite"); c.execute("create table file(name text primary key, year int, pages int, note text, day text)"); c.execute("create table page(file text, no int, text text)")
c.executemany("insert into file values(?,?,1,'',?)", [("12-Oversight/CBO/a.pdf", 2026, "2026-05-01"), ("b_CRS.pdf", 2025, "2025-01-01")])
c.executemany("insert into page values(?,?,?)", [("12-Oversight/CBO/a.pdf", 3, "The Zorgon total program cost is $12.5 billion over ten years. The Zorgon unit cost is $9 billion per aircraft."), ("b_CRS.pdf", 1, "The Zorgon would cost $11 billion.")]); c.commit()
p = lambda **k: {"program": {"pid": "z", "program": "Zorgon", "fund": 1, **k}}; L.patterns = lambda p: r"\bZorgon\b"
z = L.cost_ways(p(), lambda a, q: "12.5" in q); ok(z["best"]["amount"] == 12500 and z["best"]["by"] == "CBO" and z["best"]["as_of"] == "2026-05-01" and z["best"]["page"] == 3, "the newest sentence that the second reader accepts")
ok(not any("per aircraft" in w["text"] for w in z["ways"]), "a unit cost is no total"); z = L.cost_ways(p(), lambda a, q: False); ok(z["best"] is None, "without the second reader's yes nothing is kept")
z = L.cost_ways(p(book_floor=700.0, book_lines="2 of 2"), lambda a, q: False); ok(z["best"]["amount"] == 700 and not z["best"]["whole"] and z["best"]["sure"] == "Medium", "all years in the budget books are a floor, not a total")
z = L.cost_ways(p(book_floor=99999.0, book_lines="1 of 2"), lambda a, q: {"amount": 12500, "note": "n", "whole": True}); ok(z["best"]["amount"] == 12500, "a total for the whole program goes before a floor")
L.save(L.REF / "gao-assessment.json", {"reports": [{"file": "g.pdf", "published": "July 2026", "rows": [{"name": "Zorgon", "about": "", "type": "MDAP", "page": 9, "at": "1/2026", "none": "The program gave no cost.", "checks": []}]}]})
z = L.cost_ways(p(), lambda a, q: False); ok(z["best"]["amount"] is None and "gave no cost" in z["best"]["none"], "the reason why there is no figure is an answer")
# what was kept can be taken back
L.keep("found", {"id": "L0002"}); L.keep("found", {"id": "L0003"}); L.back([{"id": "L0002"}]); ok([x["id"] for x in L.load(L.OUT / "found.json", [])] == ["L0003"], "only the harmful one goes")
# GAO's pictures
sys.path.insert(0, str(L.HERE / "programs")); os.environ["WP_WORK"] = str(T / "work"); import gao
ring = [[(.1, .1, "Program"), (.1, .2, "Cost"), (.4, .2, "$2,918.64"), (.5, .2, "Procurement"), (.7, .2, "$654.79"), (.8, .2, "Development"), (.4, .7, "TBD")]] * 2 + [[]]
x, _ = gao.judge(ring, "Software cost and percentage: $66.11 | 1.85% Percentage"); ok(x["total"] == 3573.4 and len(x["checks"]) == 2, "a ring: two amounts, two proofs")
bar = [[(.5, .1, "Current"), (.5, .3, "$4,603"), (.5, .45, "$2,072"), (.27, .3, "$4,603"), (.1, .7, "Quantities"), (.9, .3, "Rapid"), (.9, .33, "Fielding"), (.9, .4, "Program")]] * 2
x, _ = gao.judge(bar, "$110.30 | 2.40%"); ok(x["total"] == 6675 and x["how"] == "sum of the efforts" and x["checks"], "two efforts are added up, the row of the year before is not")
x, _ = gao.judge([[(.5, .1, "Current"), (.5, .3, "$9,023"), (.1, .7, "Quantities")]] * 2, "$193.64 | 1.22%"); ok(x["total"] == 15872 and not x["checks"], "one number that the text contradicts proves nothing")
x, _ = gao.judge([[(.5, .3, "Not"), (.5, .35, "approved"), (.5, .4, "for"), (.5, .45, "public"), (.5, .5, "release")]], ""); ok("did not release" in x["none"], "not released is said so")
# the page
L.save(L.OUT / "loop-day.json", {"rows": [{"lim": 30, "ran": 1, "due": 1, "tried": 2, "waiting": 60, "paused": 0}]}); L.save(L.WORK / "clock.json", [{"source": "S", "as_of": "x", "state": "Not held", "note": "n"}])
v = V.view(L); ok(v["count"]["back"] == 1 and v["waiting"] == 60 and v["done_by"] > time.time() + 86400 and v["clock"][0]["source"] == "S", "the page has counts, the end date and the clock"); ok(any(t["id"] == "loops" and t["week"] == 41 for t in v["tasks"]), "every run counted"); ok(all(r["at"] >= q["at"] for r, q in zip(v["runs"], v["runs"][1:])), "newest first"); json.dumps(v)
print(f"loop: {n} checks right")
