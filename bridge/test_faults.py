"""Checks of kh_faults.py: each fault of the audit of 2026-12-31 is put back into a small world, and its number must fall."""
import json, os, sqlite3, sys, tempfile, time
from pathlib import Path
T = Path(tempfile.mkdtemp()); os.environ["KH_AI_DATA"] = str(T); os.environ["KH_LAB"] = str(T / "logs/hub-lab")
import kh_faults as F
N, bad, NOW = 0, 0, time.time()


def ok(what, good, seen=""):
    global N, bad
    N += 1; bad += not good; print("ok  " if good else "FAIL", what, "" if good else seen)


def put(p, x, age=0):
    f = T / p; f.parent.mkdir(parents=True, exist_ok=True); f.write_text(x if isinstance(x, str) else json.dumps(x)); os.utime(f, (NOW - age, NOW - age)); return f


day = lambda h: time.strftime("%Y-%m-%d %H:%M", time.localtime(NOW - h * 3600)); v = lambda k: F.ROWS[k]()[0]
put("data/reference/graph.sqlite", "x", 3600); ok("a graph of today is enough", v("graph") == 1); put("data/reference/graph.sqlite", "x", 60 * 3600); ok("a graph of 60 hours is half", abs(v("graph") - .5) < .01, F.graph())
put("logs/hub-lab/follow/rounds.jsonl", "\n".join(json.dumps(x) for x in [{"id": "old"}, {"id": "a", "failed": {}}, {"id": "b", "failed": {"kh_graph.py": "AttributeError"}}])); ok("a failed step is counted and named", v("steps") == .5 and "kh_graph.py" in F.steps()[1], F.steps())
ok("no ticket, no wait", v("engine.ticket") == 1); put("logs/evolve/coach/t1.json", {"status": "open", "at": day(96)}); put("logs/evolve/coach/t2.json", {"status": "answered", "at": day(900)}); ok("an open ticket of four days is half, an answered one is none", abs(v("engine.ticket") - .5) < .02, F.engine_ticket())
c = sqlite3.connect(T / "logs/evolve/evolve.db"); c.execute("CREATE TABLE runs(version, split, ok, at)"); c.executemany("INSERT INTO runs VALUES('v1', ?, ?, ?)", [(s, i < k, NOW - 3600) for s, k in (("practice", 29), ("heldout", 28)) for i in range(36)]); c.commit()
ok("an exam of today is enough", v("engine.exam") == 1); ok("28 against 29 of 36 is luck", v("heldout") == 1, F.heldout()); c.executemany("INSERT INTO runs VALUES('v2', ?, ?, ?)", [(s, i < k, NOW) for s, k in (("practice", 34), ("heldout", 15)) for i in range(36)]); c.commit(); ok("15 against 34 is not", v("heldout") < .1, F.heldout())
for i in range(20): put(f"apps/harness/h/m{i}.py", "x")
put("apps/harness/evals/a.py", "x"); ok("code makes a version", v("version") == 1 and "20 files" in F.version()[1], F.version())
for i in range(300): put(f"apps/harness/toolvenv/lib/p{i}.py", "x")
ok("libraries in the folder are seen", v("version") == .25, F.version())
put("knowledge-bank/DOD-FM-Knowledge-Bank/_collector/learning-feed.json", {"chain": {"collected_files": 100, "collected_not_yet_ingested": 75}}); ok("the report says what it counts", v("report") == .25 and "still counted" in F.report()[1], F.report())
F.pg = lambda s, a=(): [("quarantined", 990), ("authoritative", 10)]; ok("notes that nobody may use", v("notes") == .01, F.notes()); F.pg = lambda s, a=(): [("quarantined", 5)]; ok("five notes are no measure", v("notes") is None)
put("evals/retrieval/history.jsonl", json.dumps({"collection": "DOD-FM", "gold": "main", "variant": "nightly", "same@10": .81}) + "\n" + json.dumps({"collection": "K12", "gold": "main", "variant": "nightly", "same@10": .99})); ok("the search exam is the one of the right library", v("search") == .81)
put("logs/hub-lab/self.json", {"runs": [{"got": .0, "end": 1}] * 9 + [{"got": .65, "end": 1}, {"got": .9}]}); ok("missions that moved a goal", v("missions") == .1, F.missions())
put("logs/hub-lab/loops.jsonl", "\n".join(json.dumps({"result": r}) for r in ["kept"] + ["refused"] * 19)); ok("loops that were kept", v("loops") == .05)
put("logs/hub-lab/coach/c1.json", {"status": "open", "at": day(100)}); put("logs/hub-lab/coach/r1.json", {"status": "open", "at": day(5)}); put("logs/hub-lab/coach/r2.json", {"status": "closed", "at": day(500)}); ok("one old ticket", v("tickets") == .5, F.tickets())
put("logs/hub-jobs/1.json", {"action": "library.add", "params": {"package": "pytorch"}, "status": "failed", "started": NOW - 9}); ok("a library that did not come", v("names") == .5 and "pytorch" in F.names()[1], F.names()); put("apps/harness/added-libraries.json", {"packages": [{"name": "torch"}]}); ok("it came under its other name", v("names") == 1, F.names())
ok("not checked is no zero", v("copies") is None); put("logs/risks/risks.json", {"risks": {"check|code.copied": {"state": "real", "proof": "older"}}}); ok("no second copy", v("copies") == 0)
a = json.loads((Path(F.__file__).parent / "audits.json").read_text())[-1]; ok("the last audit is counted", abs(v("known") - a["known"] / a["faults"]) < 1e-6 and a["at"] in F.known()[1], F.known())
# the nightly job
ok("no report was ever kept: not measured", v("night.stages") is None); J = {"at": NOW, "stages": [{"id": "COLLECT", "ok": True}, {"id": "CLAIMS", "ok": False}], "findings": [{"id": "notes.unsupported"}, {"id": "sources.empty"}], "sources": {"active": 10, "unasked": ["navy"], "empty": [{"id": "opm"}], "failing": []}}
put("logs/daily-report/latest.json", J); ok("a stage that warns is counted and named", v("night.stages") == .5 and "claims" in F.night_stages()[1], F.night_stages()); ok("sources that bring nothing", v("night.sources") == .8 and "navy" in F.night_sources()[1], F.night_sources())
ok("a finding that nobody works on", v("night.owned") == 0); put("logs/risks/risks.json", {"risks": {"night|sources.empty": {"state": "ticket"}}}); ok("one of two has an owner", v("night.owned") == .5 and "notes.unsupported" in F.night_owned()[1], F.night_owned())
S = lambda d, out, un: f"[scheduler {time.strftime('%Y-%m-%d', time.localtime(NOW - d * 86400))} 04:33:07]   sourcecheck: checked=400, out_of_service={out}, unsupported={un}, ms=1\n"
put("logs/scheduler.log", S(1, 18, 47) + S(2, 53, 53) + S(20, 0, 99)); ok("a note that was rejected twice is counted, old ones are not", abs(v("night.once") - (1 - 29 / 100)) < 1e-9, F.night_once())
put("logs/daily-report/latest.json", {**J, "at": NOW - 40 * 3600}); ok("a night without a report is a zero", v("night.stages") == 0, F.night_stages())
R = F.write(0); ok("one row that fails does not stop the others", len(R) == len(F.ROWS) and next(r for r in R if r["id"] == "papers")["value"] is None and "could not" in next(r for r in R if r["id"] == "papers")["say"], R); F.ROWS = {}; ok("within the hour it is not counted again", F.write() == R)
import kh_ask; B = [a for a in json.loads((Path(F.__file__).parent / "asks.json").read_text()) if a["id"] == "nightly-job-in-the-framework"]; Q = kh_ask.check(B)[0]["parts"]; ok("the ask about the nightly job reads its four numbers", len(Q) == 4 and all(p["say"] for p in Q), Q); A = [a for a in json.loads((Path(F.__file__).parent / "asks.json").read_text()) if a["id"] == "every-fault-has-a-number"]; P = kh_ask.check(A)[0]["parts"]
ok("the ask reads each number and its words", len(P) == 17 and all(p["say"] for p in P) and next(p for p in P if p["what"].startswith("notes"))["state"] != "met", [(p["what"][:20], p["value"], p["state"]) for p in P])
print(f"{N - bad} of {N} right"); sys.exit(bool(bad))
