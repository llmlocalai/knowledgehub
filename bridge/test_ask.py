"""Checks of kh_ask.py: an ask is met only by a measured number."""
import json, sqlite3, sys, tempfile
from pathlib import Path
import kh_ask as K
bad = 0


def ok(what, a, b=True):
    global bad
    bad += a != b; print("ok  " if a == b else "FAIL", what, "" if a == b else f"{a!r} != {b!r}")


h = Path(tempfile.mkdtemp()); (h / "t.json").write_text(json.dumps({"rows": [{"n": "a", "v": 1, "how": "x"}, {"n": "b", "v": 0, "how": "x"}]}))
A = lambda **p: [{"id": "q", "asked": "d", "words": "w", "tables": ["t.json"], "parts": [{"what": "p", "want": .9, "measure": "select avg(v) from t", **p}]}]
r = lambda **p: K.check(A(**p), home=h)[0]
ok("short and an angle is untried: not done", r(angles=[{"name": "y", "used": "select count(*) from t where how='y'"}])["state"], "not done")
ok("short and every angle was tried: open, and it says so", r(angles=[{"name": "x", "used": "select count(*) from t where how='x'"}])["state"], "open")
ok("enough: met", r(want=.5)["state"], "met")
ok("a measure that cannot run is never met", r(measure="select nothing from nowhere")["state"] != "met")
ok("it names what is missing", r(missing="select n from t where v=0")["parts"][0]["missing"], ["b"])
c = sqlite3.connect(h / "catalog.sqlite"); c.execute("create table view(v)"); c.execute("insert into view values(?)", [json.dumps({"kinds": [{"name": "Justification books", "status": "idle", "files": 178, "value": 3, "data": "program line cost"}, {"name": "Other", "status": "use", "files": 5, "value": 3, "data": "program line"}]})]); c.commit(); c.close()
q = r(words=["program", "line"]); ok("an unopened source is an untried angle by itself", (q["state"], "Justification books" in q["parts"][0]["untried"][0], len(q["parts"][0]["untried"])), ("not done", True, 1))
w = K.work(K.check(A(words=["program", "line"]), home=h)); ok("the next piece of work is named", (w["part"], w["now"]), ("p", .5))
J = json.loads((Path(K.__file__).parent / "asks.json").read_text()); ok("every ask has the owner's words and at least one measured part", all(a["words"] and a["parts"] and all(p["measure"] and 0 < p["want"] <= 1 for p in a["parts"]) for a in J))
print("all right" if not bad else f"{bad} wrong"); sys.exit(bool(bad))
