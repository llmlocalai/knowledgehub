#!/usr/bin/env python3
"""test_catalog.py - a small made-up library: does each paper get the status it earned? No model, no database.  python3 test_catalog.py"""
import json, os, sqlite3, sys, tempfile
from pathlib import Path
T = Path(tempfile.mkdtemp(prefix="khca-")); B = T / "bank"; HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
os.environ.update(KH_AI_DATA=str(T), KH_BANK=str(B), KH_LAB=str(T / "lab"), KH_GOLD=str(T / "data/reference/gold.sqlite"), KH_HELD=str(T / "data/reference/held.sqlite"))
import kh_catalog as C
N = [0, 0]
def ok(what, v, more=""): N[0] += bool(v); N[1] += 1; print(("ok   " if v else "FAIL ") + what, "" if v else str(more)[:500])
def put(p, b): p = B / p; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(b)
a, b = os.urandom(9000), os.urandom(9000)
put("12-Oversight/GAO-Reports/one_2026-12-19.pdf", a); put("_raw/12-Oversight/GAO-Reports/another-name.pdf", a); put("_raw/12-Oversight/GAO-Reports/same-length.pdf", b); put("_raw/12-Oversight/GAO-Reports/note.log", b"x")
for y in (2010, 2011, 2013, 2014, 2015, 2016, 2017, 2018, 2019, 2020): put(f"_raw/11-Budget-Execution/DD-1416-Quarterly-Reports/FY{y}/{y}-09-30/Procurement/x_{y}.xlsx", os.urandom(6000))
put("11-Budget-Justification/_Archive/FY2020/_Year-Level/p1_2026-08-24.xlsx", b"P" * 7000); put("_archive/old/gone.pdf", a)
(T / "data/reference").mkdir(parents=True); c = sqlite3.connect(T / "data/reference/gold.sqlite"); c.execute("CREATE TABLE papers(paper TEXT)"); c.execute("CREATE TABLE gold(x)"); c.execute("INSERT INTO papers VALUES ('11-Budget-Justification/_Archive/FY2020/_Year-Level/p1_2026-08-24.xlsx')"); c.commit(); c.close()
(B / "_collector").mkdir(); (B / "_collector/sources.json").write_text(json.dumps({"sources": [{"id": "gao", "title": "GAO", "dest": "12-Oversight/GAO-Reports", "why": "w"}, {"id": "none", "title": "Never came", "dest": "13-Executive-Guidance/New"}]}))
(B / "_collector/state.json").write_text(json.dumps({"sources": {"gao": {"health": "paused"}, "none": {"health": "needs_review"}}}))
V = C.build(); S = {r["name"]: r["status"] for r in C.docs(most=100)["rows"]}; K = {k["id"]: k for k in V["kinds"]}
ok("a paper in the library is searchable", S["one.pdf"] == "search", S); ok("its raw copy under another name too, because the bytes are the same", S["another-name.pdf"] == "search", S); ok("the same length alone proves nothing", S["same-length.pdf"] == "held", S)
ok("the paper that gold was made from feeds a table", S["p1.xlsx"] == "facts", S); ok("logs and the old archive are no papers", "note.log" not in S and "gone.pdf" not in S, S)
k = K["11-Budget-Execution/DD-1416-Quarterly-Reports/Procurement"]; ok("years and days make no kind of their own", k["files"] == 10 and k["years"] == [2010, 2020], k); ok("a missing year is named", any("2012" in s for s in k["say"]), k["say"]); ok("not used means not used", k["status"] == "idle" and k["value"] == 3 and k["use"], k)
ok("a site that refuses is said at its own source only", K["12-Oversight/GAO-Reports"]["blocked"] and not k["blocked"]); ok("a collector that never brought a file is a missing source", K["want/none"]["status"] == "want" and "hand" in K["want/none"]["next"], K["want/none"])
ok("find by words, kind and status", C.docs("same length")["n"] == 1 and C.docs(status="facts")["n"] == 1 and C.docs(kind_="12-Oversight/GAO-Reports")["n"] == 3 and C.docs("100%")["n"] == 0); ok("a question can not break the search", C.docs("' OR 1=1 --")["n"] == 0)
V2 = C.build({"_raw/12-Oversight/GAO-Reports/same-length.pdf"}); S = {r["name"]: r["status"] for r in C.docs(most=100)["rows"]}; ok("when the database says what is indexed, the database counts", S["same-length.pdf"] == "search" and S["one.pdf"] == "held" and V2["by"] == "database", S)
W = json.loads((HERE / "catalog-dod-fm.json").read_text(encoding="utf-8")); ok("each rule says why, for what and with which data", all(r["why"] and r["use"] and r["data"] and r["v"] in (1, 2, 3) for r in W["rules"]))
print(f"{N[0]} of {N[1]} pass"); sys.exit(N[0] != N[1])
