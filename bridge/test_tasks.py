#!/usr/bin/env python3
"""Tests of kh_tasks.py on a small made-up Mac. Nothing real is read."""
import gzip, json, os, sqlite3, sys, tempfile, time
from pathlib import Path
os.environ["TZ"] = "America/New_York"; time.tzset()
sys.path.insert(0, str(Path(__file__).resolve().parent)); import kh_tasks as K, kh_trace
n = 0
def ok(what, c, got=""):
    global n
    n += 1
    if not c: print("WRONG:", what, str(got)[:400]); sys.exit(1)

AI = Path(tempfile.mkdtemp()); L = AI / "logs"; LAB = L / "hub-lab"; AG = AI / "agents"
for d in (LAB / "mind", LAB / "follow", L / "hub-jobs", L / "evolve", L / "conductor", L / "archive", AG, AI / kh_trace.BANK / "04-Reference-Data/USAspending"): d.mkdir(parents=True)
now = time.time(); D = lambda i: K.day(now - i * 86400); at = lambda i, h, m=0: K.stamp(f"{D(i)} {h:02d}:{m:02d}:00"); S = lambda i, h, m=0: f"{D(i)} {h:02d}:{m:02d}:00"
def add(f, t):
    with open(L / f, "a") as h: h.write(t)

# the learner: units, hours, and the word that hides a number
add("scheduler.log", f"[scheduler 18:38:40] daemon start\n[scheduler {S(1, 9)}] window OPEN  mode=apply\n[scheduler {S(1, 9, 5)}]   corpus: stage=claims, ok=True, atoms=6966097, ms=60000\n[scheduler {S(1, 9, 6)}]   verify: pairs_judged=30, ms=2000\n[scheduler {S(1, 10)}] window CLOSE outcome=window_end wall=3600.0s effective=3000.0s preemptions=0\n")
for h in (11, 12, 13): add("scheduler.log", f"[scheduler {S(1, h, 30)}] PAUSED — external request in flight\n[scheduler {S(1, h, 59)}] window CLOSE outcome=preempted wall=3500.0s effective=1.1s preemptions=1\n")
# the night, the drafts, the copies, a refresh that fails
add("daily-cycle.log", f"{D(1)}T03:15:04-05:00 | ====== daily-cycle start (mode=daily) ======\n{D(1)}T03:15:19-05:00 | [1/10] collect rc=0\n{D(1)}T03:20:00-05:00 | [4/10] kb_sync rc=1\n{D(1)}T04:15:04-05:00 | ====== daily-cycle end (rc=0) ======\n")
add("wiki-ingest.log", f"{S(1, 2)} change detected — running: python3 x\n{S(1, 2, 10)} ingest run finished\n{S(1, 3)} change detected — waiting (ingest runs 23:00-07:00)\n")
add("pg-backup.log", f"=== pg_backup {D(1).replace('-', '')}-013004\n"); (L / "pg-backup.status.json").write_text(json.dumps({"ts": f"{D(1)}T06:59:00Z", "rc": 0, "bytes": 27.6e9, "seconds": 1735, "off_disk": False}))
add("datamatter-refresh.log", f"[{S(3, 9)}] datamatter refresh: warehouse abc\n[{S(3, 9, 7)}] done. stamp updated.\n[{S(1, 9)}] datamatter refresh: warehouse abc\n[{S(1, 9, 5)}] FAILED verify — error: out of memory — wrote /x\n[{S(1, 15)}] datamatter refresh: warehouse abc\n[{S(1, 15, 5)}] FAILED verify — Error: Connection terminated unexpectedly — wrote /x\n")
# calls to the models, one of them in a packed log
y = D(1).split("-"); MON = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()[int(y[1]) - 1]
add("ollama.log", f'[GIN] {"/".join(y)} - 14:00:01 | 200 | 5ms | 127.0.0.1 | POST     "/api/chat"\n[GIN] {"/".join(y)} - 14:00:02 | 200 | 5ms | 127.0.0.1 | GET      "/api/ps"\n')
add("mlx-fast.log", f'127.0.0.1 - - [{y[2]}/{MON}/{y[0]} 14:07:03] "POST /v1/chat/completions HTTP/1.1" 200 -\n127.0.0.1 - - [{y[2]}/{MON}/{y[0]} 14:07:03] "GET /v1/models HTTP/1.1" 200 -\n')
with gzip.open(L / f"archive/ollama.log.{D(2).replace('-', '')}-050004.gz", "wt") as h: h.write(f'[GIN] {D(3).replace("-", "/")} - 08:00:01 | 200 | 5ms | ::1 | POST     "/api/embed"\n[GIN] 2020/01/01 - 08:00:01 | 200 | 5ms | ::1 | POST     "/api/chat"\n')
# records
c = sqlite3.connect(L / "evolve/evolve.db"); c.execute("CREATE TABLE jobs(kind, started REAL, finished REAL)"); c.executemany("INSERT INTO jobs VALUES (?,?,?)", [("exam", at(1, 1), at(1, 1) + 300), ("exam", at(1, 1, 30), at(1, 1, 30) + 300), ("propose", None, None)]); c.commit(); c.close()
(L / "hub-jobs/2026a.json").write_text(json.dumps({"action": "models.start", "started": at(1, 8), "finished": at(1, 8) + 60})); (L / "hub-jobs/2026b.json").write_text(json.dumps({"action": "evolve.shift", "started": at(1, 8)})); (L / "hub-jobs/2026c.json").write_text(json.dumps({"action": "site.translate", "started": at(1, 8), "finished": at(1, 8) + 9}))
(LAB / "loops.jsonl").write_text("".join(json.dumps(x) + "\n" for x in [{"id": "L1", "at": at(1, 19), "kind": "row", "by": "the Mac, started by Claude", "seconds": 2}, {"id": "L1", "result": "taken back"}, {"id": "L2", "at": at(1, 20), "kind": "row", "by": "the Mac, by itself", "seconds": 3}]))
(LAB / "ideas.json").write_text(json.dumps({"runs": [{"at": at(1, 5), "seconds": 1200}]})); (LAB / "mind/mind.json").write_text(json.dumps({"log": [{"at": at(1, 6), "seconds": 25}]})); add("hub-lab/follow/rounds.jsonl", json.dumps({"at": at(1, 7), "seconds": 9}) + "\n")
add("conductor/events.jsonl", json.dumps({"t": S(1, 16), "what": "move", "move": "ticket"}) + "\n" + json.dumps({"t": S(1, 16), "what": "seen"}) + "\n")
flows = [{"mission": "solve", "started": at(1, 10), "finished": at(1, 11), "auto": True}, {"mission": "answer", "started": at(1, 12), "finished": at(1, 12) + 60, "auto": False}]
# the clock of macOS, with a comment that Python does not read
P = lambda label, body, note="": (AG / f"{label}.plist").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<!-- {note} -->\n<plist version="1.0"><dict><key>Label</key><string>{label}</string>{body}</dict></plist>')
CAL = lambda **k: "<key>StartCalendarInterval</key><dict>" + "".join(f"<key>{a}</key><integer>{b}</integer>" for a, b in k.items()) + "</dict>"
P("com.llmpowerhouse.scheduler", "<key>KeepAlive</key><true/>", "only pass --apply when the mode says so"); P("com.llmpowerhouse.pgbackup", CAL(Hour=1, Minute=30)); P("com.datamatter.refresh", CAL(Hour=9, Minute=40)); P("com.llmpowerhouse.collect-daily", CAL(Hour=3, Minute=15)); P("com.llmpowerhouse.logrotate", CAL(Weekday=0, Hour=5, Minute=0)); P("com.llmpowerhouse.watchdog", "<key>StartInterval</key><integer>120</integer>"); P("com.other.thing", CAL(Hour=1))
tasks = [{"id": "scout", "last": at(1, 14), "next": now + 5, "result": "found 2", "on": True}, {"id": "loops", "last": at(1, 20), "next": now + 9, "result": "1 kept", "on": True}]

ok("the first look does not hold up the page", K.view(AI, LAB, AG, flows, tasks, wait=False).get("making") is True)
for _ in range(100):
    if (LAB / "tasks.json").exists() and not K.LOCK.locked(): break
    time.sleep(.05)
v = K.view(AI, LAB, AG, flows, tasks, wait=False); G = {g["id"]: g for g in v["groups"]}; Y = lambda g: G[g]["yesterday"]
ok("every kind of task is counted", {g: Y(g) for g in K.GROUPS} == {"learner": 2, "engine": 2, "night": 2, "wiki": 1, "missions": 2, "mind": 1, "ideas": 1, "follow": 1, "loops": 2, "watch": 1, "site": 2, "timed": 3, "asks": 0, "news": 0, "scout": 1}, {g: Y(g) for g in K.GROUPS})
ok("the day's total is the sum", v["days"][-2]["n"] == 21 and v["days"][-2]["d"] == D(1), v["days"][-2])
ok("what a person started is counted apart", [G[g]["hand"][0] for g in ("loops", "missions", "site")] == [1, 1, 1], [G[g]["hand"] for g in ("loops", "missions", "site")])
ok("the hour is the hour of the Mac", v["hours"][D(1)]["loops"][19] == 1 and v["hours"][D(1)]["loops"][20] == 1 and v["hours"][D(1)]["learner"][9] == 2, v["hours"][D(1)])
ok("time of work", G["learner"]["work"][0] == 3003 and G["night"]["work"][0] == 3600 and G["wiki"]["work"][0] == 600 and G["engine"]["work"][0] == 600, [G[g]["work"] for g in ("learner", "night", "wiki", "engine")])
ok("calls to the models, without questions about their state", v["hours"][D(1)]["calls"][14] == 2 and v["days"][-4]["calls"] == 1, v["hours"][D(1)]["calls"])
ok("the learner has no time: seen after three hours in a row", v["problems"][0]["id"] == "learner" and "3 hours in a row" in v["problems"][0]["say"][0] and "连续 3 个小时" in v["problems"][0]["say"][1], v["problems"])
p = next(p for p in v["problems"] if p["id"] == "com.datamatter.refresh"); ok("a refresh that fails, how often and since when", "2 runs in a row" in p["say"][0] and p["good"] == at(3, 9, 7), p)
ok("an error of the night is named", any(p["id"] == "night" and "kb_sync" in p["say"][0] for p in v["problems"]), v["problems"])
t = {x["id"]: x for x in v["timed"]}; ok("a program of someone else is left out", "com.other.thing" not in t and len(t) == 5, list(t))
b = t["com.llmpowerhouse.pgbackup"]; ok("the backup: result and next start", b["ok"] and "27.6 GB" in b["say"][0] and "same disk" in b["say"][0] and time.localtime(b["next"])[3:5] == (1, 30) and 0 < b["next"] - now <= 90000, b)
w = t["com.llmpowerhouse.logrotate"]; ok("a weekly program", time.localtime(w["next"]).tm_wday == 6 and time.localtime(w["next"]).tm_hour == 5, w); ok("a program that runs every two minutes", t["com.llmpowerhouse.watchdog"]["every"] == 120)
ok("two dashes in a comment do not hide a program", [x["id"] for x in v["always"]] == ["com.llmpowerhouse.scheduler"] and any(c["label"].endswith("scheduler") for c in kh_trace.clock(AG)), v["always"])
ok("last run and next run are those of the page Loops", G["loops"]["last"] == at(1, 20) and G["loops"]["next"] == tasks[1]["next"] and G["scout"]["result"] == "found 2")
# what the night found
ok("no report, no panel", v["report"] is None); R = L / "daily-report"; R.mkdir(); (R / "latest.json").write_text(json.dumps({"at": now, "findings": [{"id": "sources.empty", "text": "3 of 70", "zh": "3 个", "since": "2026-12-30T04:29-05:00"}, {"id": "notes.unused", "text": "x", "zh": "y", "since": "2026-12-30T04:29-05:00"}], "gone": [], "stages": [{"id": "COLLECT", "ok": True, "text": "a", "zh": "b"}]}))
(R / "history.jsonl").write_text("".join(json.dumps(x) + "\n" for x in [{"day": D(1), "findings": ["a", "b", "c"], "stages": {"COLLECT": True, "CLAIMS": False}, "files": 4}, {"day": D(0), "findings": ["a"], "stages": {}, "files": 1}, {"day": D(0), "findings": ["a", "b"], "stages": {"COLLECT": True}, "files": 2}])); (L / "risks").mkdir(exist_ok=True); (L / "risks/risks.json").write_text(json.dumps({"risks": {"night|sources.empty": {"state": "ticket", "tries": [{"move": "ticket", "at": 5}]}}}))
r = K.view(AI, LAB, AG, flows, tasks)["report"]; ok("each finding says what is done about it", r["findings"][0]["work"] == {"state": "ticket", "move": "ticket", "at": 5} and r["findings"][1]["work"] is None, r["findings"]); ok("the last report of a day counts", [(x["n"], x["bad"], x["files"]) for x in r["days"]] == [(3, 1, 4), (2, 0, 2)], r["days"])
# what runs, what fell over, and what somebody switched off
P("com.llmpowerhouse.ollama", "<key>KeepAlive</key><true/>"); P("com.llmpowerhouse.stt", "<key>KeepAlive</key><true/>"); was = K.running, K.often
K.running = lambda: {"com.llmpowerhouse.scheduler": (77, 0), "com.llmpowerhouse.ollama": (None, 1), "com.llmpowerhouse.watchdog": (None, 0)}; K.often = lambda l: (1234, 0)
v2 = K.view(AI, LAB, AG, flows, tasks); a = {x["id"].split(".")[-1]: (x["up"], x["off"]) for x in v2["always"]}; bad = [p["id"] for p in v2["problems"]]
ok("a service that fell over is a fault, one that was switched off is not", a == {"scheduler": (True, False), "ollama": (False, False), "stt": (False, True)} and "com.llmpowerhouse.ollama" in bad and "com.llmpowerhouse.stt" not in bad, (a, bad))
w = next(x for x in v2["timed"] if x["id"].endswith("watchdog")); ok("a program that writes nothing tells how often it ran", w["ok"] and "1,234 times" in w["say"][0] and w["last"] is None, w)
K.running, K.often = was
# a second look counts only what is new
v2 = K.view(AI, LAB, AG, flows, tasks); ok("a second look changes nothing", [d["n"] for d in v2["days"]] == [d["n"] for d in v["days"]] and v2["hours"] == v["hours"], v2["days"][-3:])
add("scheduler.log", f"[scheduler {S(0, 0, 1)}]   corpus: ok=True, atoms=7, ms=1000\n[scheduler {S(0, 0, 2)}]   corp"); v = K.view(AI, LAB, AG, flows, tasks); ok("a new line is counted, a half line waits", {g["id"]: g for g in v["groups"]}["learner"]["today"] == 1)
add("scheduler.log", "us: ok=True, atoms=8, ms=1000\n"); v = K.view(AI, LAB, AG, flows, tasks); ok("and is counted when it is whole", {g["id"]: g for g in v["groups"]}["learner"]["today"] == 2)
# the Sunday clean-up packs a log: what was not read yet is in the packed file
line = lambda h: f'[GIN] {"/".join(y)} - {h}:00:01 | 200 | 5ms | 127.0.0.1 | POST     "/v1/chat/completions"\n'
old = (L / "ollama.log").read_text() + line(15)
with gzip.open(L / f"archive/ollama.log.{D(0).replace('-', '')}-050004.gz", "wt") as h: h.write(old)
(L / "ollama.log").write_text(line(16)); h = K.view(AI, LAB, AG, flows, tasks)["hours"][D(1)]["calls"]; ok("no call is lost and none counted twice", (h[14], h[15], h[16]) == (2, 1, 1), h)
# a record that keeps only its newest lines, and a new time of a task that keeps only its last
(LAB / "ideas.json").write_text(json.dumps({"runs": []})); tasks[0]["last"] = at(0, 0, 3); v = K.view(AI, LAB, AG, [], tasks); G = {g["id"]: g for g in v["groups"]}
ok("a day is never counted lower", G["ideas"]["yesterday"] == 1 and G["missions"]["yesterday"] == 2); ok("each new time is one more run", (G["scout"]["yesterday"], G["scout"]["today"]) == (1, 1), G["scout"])
(LAB / "tasks.json").write_text("broken"); ok("a broken count is made again from the records that are left", K.view(AI, LAB, AG, flows, tasks)["days"][-2]["n"] == 19)
ok("an empty Mac is no error", K.view(Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp()), AG / "none", [], [])["days"][-1]["n"] == 0)
print(f"{n} of {n} pass")
