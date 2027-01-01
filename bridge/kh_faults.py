#!/usr/bin/env python3
"""kh_faults.py - every fault that an audit found gets a number of its own, so that it is seen the day it comes back.

The audit of 2026-12-31 found twelve faults. Eight of them no check had seen: a graph that was not built for two days, notes that nobody may use, a false line in the daily report.
A fault that is mended without a measure comes back unseen. So each has a row here: a value from 0 to 1, what is enough, and the figures it was counted from. Nothing here is judged by a model.

    kh_faults.py            count all rows and print them
Out: logs/hub-lab/faults.json, read by kh_ask.py (ask "every-fault-has-a-number") and shown on the page Loops. History of each value: asks-state.json.
audits.json beside this file: each audit, how many faults it found, and how many of them the framework had already known. That share is the real score of self-improvement."""
from __future__ import annotations
import json, math, os, re, sqlite3, sys, time
from pathlib import Path
AI = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA")); HERE = Path(__file__).resolve().parent; LAB = Path(os.environ.get("KH_LAB", AI / "logs/hub-lab")); OUT = LAB / "faults.json"
HOUR, DAY = 3600, 86400; now = time.time
COUNTED, SKIP = (".py", ".md", ".json"), {"evals", "tests", "runs", "__pycache__", ".tmp"}      # what makes a version of the code agent (apps/evolve/e/trial.py)


def load(p, d=None):
    try: return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError): return d


def lines(p, n=None):
    try: L = [json.loads(x) for x in Path(p).read_text(encoding="utf-8").splitlines() if x.strip()]
    except (OSError, ValueError): return []
    return L[-n:] if n else L


def luck(a, n, b, m) -> float:
    """One-sided: how often a of n or fewer would come out if both halves were equally hard (Fisher)."""
    k, c = a + b, math.comb
    return sum(c(n, i) * c(m, k - i) for i in range(max(0, k - m), a + 1)) / c(n + m, k) if n and m else 1.0


def db(p, sql):
    c = sqlite3.connect(f"file:{p}?mode=ro", uri=True, timeout=20)
    try: return c.execute(sql).fetchall()
    finally: c.close()


def pg(sql, a=()):
    sys.path.insert(0, str(AI / "apps/agent-server")); import pgstore
    with pgstore.connect() as c: return [tuple(r) for r in c.execute(sql, a).fetchall()]


# ---- one function for each fault: (value 0 to 1 or None, the figures in words)
def graph():
    f = AI / "data/reference/graph.sqlite"; h = (now() - f.stat().st_mtime) / HOUR
    return min(1, 30 / h), f"The graph was built {h:.0f} hours ago. 30 or less is enough."


def steps():
    L = [x for x in lines(LAB / "follow/rounds.jsonl") if "failed" in x][-10:]; bad = [k for x in L for k in x["failed"]]
    return (None, "No round has written its steps yet.") if not L else (sum(not x["failed"] for x in L) / len(L), f"{sum(not x['failed'] for x in L)} of the last {len(L)} rounds had no failed step." + (f" Failed: {', '.join(sorted(set(bad)))}." if bad else ""))


def engine_ticket():
    A = [(now() - time.mktime(time.strptime(t["at"], "%Y-%m-%d %H:%M"))) / HOUR for f in (AI / "logs/evolve/coach").glob("t*.json") if (t := load(f, {})).get("status") == "open"]
    return (1.0, "No ticket of the engine waits for an answer.") if not A else (min(1, 48 / max(A)), f"{len(A)} tickets of the engine wait, the oldest for {max(A):.0f} hours. It stops when two stand open.")


def engine_exam():
    h = (now() - (db(AI / "logs/evolve/evolve.db", "SELECT max(at) FROM runs")[0][0] or 0)) / HOUR
    return min(1, 48 / h) if h > 0 else 1.0, f"The last exam run ended {h:.0f} hours ago. 48 or less is enough."


def version():
    R = AI / "apps/harness"; n = sum(1 for p in R.rglob("*") if p.suffix in COUNTED and p.is_file() and not SKIP & set(p.relative_to(R).parts))
    return min(1, 80 / max(n, 1)), f"{n} files make a version of the code agent. More than 80 means that something else than its code is counted."


def report():
    c = (load(AI / "knowledge-bank/DOD-FM-Knowledge-Bank/_collector/state/learning.json") or next((x for f in sorted((AI / "knowledge-bank/DOD-FM-Knowledge-Bank/_collector").glob("*learning*.json")) if (x := load(f)) and "chain" in x), {})).get("chain") or {}
    n, w = c.get("collected_files") or 0, c.get("collected_not_yet_ingested")
    return (None, "The report was not written yet.") if not n or w is None else (max(0, 1 - w / n), f"{w:,} of {n:,} collected papers wait for the index" + (f". {c['stored_raw']:,} originals in _raw are counted apart." if "stored_raw" in c else ". Originals in _raw are still counted as waiting."))


def notes():
    t = time.strftime("%Y-%m-%d", time.gmtime(now() - 7 * DAY)); R = dict(pg("SELECT status, count(*) FROM brain.atoms WHERE formed_at >= ? GROUP BY 1", (t,))); n = sum(R.values()); g = n - sum(R.get(k, 0) for k in ("quarantined", "retired", "unsupported", "refuted"))
    return (None, f"{n} notes in seven days are too few to judge.") if n < 200 else (g / n, f"{g:,} of {n:,} notes of the last seven days may be used.")


def papers():
    import importlib.util
    f = AI / "knowledge-bank/DOD-FM-Knowledge-Bank/_collector/promote_papers.py"; s = importlib.util.spec_from_file_location("promote_papers", f); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
    want = {str(p.relative_to(m.BANK)) for r in m.RULES for p in (m.BANK / r["from"]).rglob("*") if p.is_file() and not p.name.startswith(".") and p.suffix.lower() in m.GOOD}
    have = {r[0] for r in pg("SELECT rel_path FROM kb.files WHERE collection = 'DOD-FM' AND status IN ('indexed', 'duplicate')")}
    return (None, "No paper was promoted yet.") if not want else (len(want & have) / len(want), f"{len(want & have)} of {len(want)} promoted papers (USSGL, SFIS, reprogramming actions) can be found by the search.")


def search():
    L = [x for x in lines(AI / "evals/retrieval/history.jsonl") if x.get("collection") == "DOD-FM" and x.get("gold") == "main" and x.get("variant") == "nightly"]
    T = lines(AI / "evals/retrieval/search-trials.jsonl"); W = {k for t in T for w in t["ways"] for k in w["way"]}; names = {"heads": "section headings", "pool": "a wider pool", "blend": "both orders together", "second": "a second wording"}
    tried = f" Ways tried on {T[-1]['questions']} practice questions: {', '.join(n for k, n in names.items() if k in W)}. " + ("One is proved and switched on." if any(t.get("on") for t in T) else "None was proved better.") if T else ""
    return (None, "No exam of the search yet.") if not L else (L[-1]["same@10"], f"The right text was among the first ten for {100 * L[-1]['same@10']:.0f} of 100 sealed questions. The bar is 88.{tried}")


def search2():
    """The same hundred questions, with those written again that two models could not understand (nightly/gold_review.py)."""
    L = [x for x in lines(AI / "evals/retrieval/history.jsonl") if x.get("gold") == "v2"]
    return (None, "The new set of questions did not run yet.") if not L else (L[-1]["same@10"], f"The right text was among the first ten for {100 * L[-1]['same@10']:.0f} of 100 clear questions.")


def missions():
    R = [r for r in (load(LAB / "self.json", {}).get("runs") or []) if r.get("end")][-10:]; g = sum((r.get("got") or 0) >= .03 for r in R)
    return (None, "No mission of its own yet.") if not R else (g / len(R), f"{g} of its last {len(R)} own missions moved their goal by three points or more.")


def loops():
    L = [x for x in lines(LAB / "loops.jsonl") if x.get("result")][-30:]; k = sum(x["result"] == "kept" for x in L)
    return (None, "No loop yet.") if not L else (k / len(L), f"{k} of the last {len(L)} loops brought something that was kept.")


def heldout():
    R = db(AI / "logs/evolve/evolve.db", "SELECT version, split, sum(ok), count(*), max(at) FROM runs GROUP BY 1, 2"); by = {}
    for v, s, ok, n, at in R: by.setdefault(v, {})[s] = (ok or 0, n, at)
    V = [(max(x[2] for x in d.values()), v, d) for v, d in by.items() if min(d.get("practice", (0, 0))[1], d.get("heldout", (0, 0))[1]) >= 24]
    if not V: return None, "No version has sat both halves of the exam."
    _, v, d = max(V); (a, n, _), (b, m, _) = d["heldout"], d["practice"]; p = luck(a, n, b, m)
    return min(1, p / .05), f"{a} of {n} right on the half it never saw, {b} of {m} on the other. Luck alone gives such a gap in {100 * p:.0f} of 100 cases. Under 5 it would be real."


def tickets():
    O = [t for f in (LAB / "coach").glob("[cr]*.json") if (t := load(f, {})).get("status") == "open"]; old = [t for t in O if now() - time.mktime(time.strptime(t["at"][:16], "%Y-%m-%d %H:%M")) > 3 * DAY]
    return 1 / (1 + len(old)), f"{len(O)} tickets of the bridge are open, {len(old)} of them for more than three days."


def names():
    bad, good = {}, set()
    for f in (AI / "logs/hub-jobs").glob("*.json"):
        j = load(f, {}); a = j.get("action") if isinstance(j, dict) else ""
        if a in ("library.add", "model.add", "skill.add", "repo.add") and now() - (j.get("started") or j.get("at") or f.stat().st_mtime) < 14 * DAY:
            p = str(next(iter((j.get("params") or {"": ""}).values()), "")).lower(); (good.add(p) if j.get("status") in ("done", "ok") else bad.update({p: 1}))
    have = {x["name"].lower() for x in (load(AI / "apps/harness/added-libraries.json", {}) or {}).get("packages", [])}
    import kh_tools
    open_ = sorted(p for p in bad if p not in good and kh_tools.CALLED.get(p, p) not in have)
    return 1 / (1 + len(open_)), f"{len(open_)} things asked for on the page Install are not here" + (f": {', '.join(open_)}." if open_ else ".")


def copies():
    r = ((load(AI / "logs/risks/risks.json", {}) or {}).get("risks") or {}).get("check|code.copied")
    return (None, "Not checked yet.") if not r else (1.0 if r["state"] == "cleared" else 0.0, str(r.get("proof", ""))[:300])


def known():
    A = load(HERE / "audits.json", []); a = A[-1] if A else None
    return (None, "No audit yet.") if not a else (a["known"] / a["faults"], f"The audit of {a['at']} found {a['faults']} faults. {a['known']} of them the framework had seen by itself.")


# ---- the nightly job (daily-cycle.sh). Until 2027-01-01 the framework read only whether it ended, and what it found went out by mail and nowhere else
def nightly():
    """The report as data (daily_report.py), or None when it is older than 30 hours: an old report says nothing about last night."""
    d = load(AI / "logs/daily-report/latest.json", {}); return d if d.get("stages") and now() - d.get("at", 0) < 30 * HOUR else None


def night_stages():
    d = nightly()
    if not d: return (0.0, "The nightly job left no report in the last 30 hours.") if (AI / "logs/daily-report").exists() else (None, "The nightly report was not kept as data yet.")
    bad = [x["id"] for x in d["stages"] if not x["ok"]]; n = len(d["stages"]); return (n - len(bad)) / n, f"{n - len(bad)} of {n} stages of the nightly job are in order." + (f" Not in order: {', '.join(bad).lower()}." if bad else "")


def night_owned():
    """Self-improvement begins where a finding gets an owner: a risk with a check, a plan and a day (kh_risk.py, Risks.night)."""
    d = nightly()
    if not d: return None, "There is no report of last night."
    R = (load(AI / "logs/risks/risks.json", {}) or {}).get("risks") or {}; F = [f["id"] for f in d["findings"]]; no = [f for f in F if f"night|{f}" not in R]
    return (len(F) - len(no)) / len(F) if F else 1.0, f"{len(F) - len(no)} of {len(F)} findings of the nightly report have a check, a plan and a day in the framework." + (f" Without: {', '.join(no[:4])}." if no else "") if F else "The nightly report found nothing."


def night_once():
    """Two programs took the same notes from the same line at the same time. A note that the second one rejects although it is already out of service was checked twice."""
    try: t = (AI / "logs/scheduler.log").read_text(encoding="utf-8", errors="replace")[-6_000_000:]
    except OSError: return None, "The learner left no log."
    day = time.strftime("%Y-%m-%d", time.localtime(now() - 7 * DAY)); n = two = 0
    for m in re.finditer(r"^\[scheduler (\d{4}-\d\d-\d\d) \S+\]\s+sourcecheck: (.*)$", t, re.M):
        if m[1] < day: continue
        x = {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", m[2])}; n += x.get("unsupported", 0); two += max(0, x.get("unsupported", 0) - x.get("out_of_service", 0))
    return (None, f"{n} rejected notes in seven days are too few to judge.") if n < 50 else (1 - two / n, f"{two} of {n:,} notes that the learner rejected in seven days had been rejected by the night shift already.")


def night_sources():
    d = nightly()
    if not d: return None, "There is no report of last night."
    s = d["sources"]; bad = [x if isinstance(x, str) else x["id"] for k in ("unasked", "empty", "failing") for x in s[k]]
    return (s["active"] - len(bad)) / max(1, s["active"]), f"{s['active'] - len(bad)} of {s['active']} sources bring something." + (f" Not: {', '.join(bad[:6])}." if bad else "")


ROWS = {"graph": graph, "steps": steps, "engine.ticket": engine_ticket, "engine.exam": engine_exam, "version": version, "report": report, "notes": notes, "papers": papers, "search": search, "search.v2": search2, "missions": missions, "loops": loops,
        "heldout": heldout, "tickets": tickets, "names": names, "copies": copies, "known": known,
        "night.stages": night_stages, "night.owned": night_owned, "night.once": night_once, "night.sources": night_sources}


def write(age=HOUR) -> list[dict]:
    """Count all. A row that can not be counted says why and is no zero. Not more than once an hour, because the loops ask often."""
    o = load(OUT, {})
    if o.get("rows") and now() - o.get("at", 0) < age: return o["rows"]
    R = []
    for k, f in ROWS.items():
        try: v, say = f()
        except Exception as e:  # noqa: BLE001  (one row may not take the others down)
            v, say = None, f"It could not be counted: {type(e).__name__}: {str(e)[:160]}"
        R.append({"id": k, "value": None if v is None else round(float(v), 4), "say": say})
    LAB.mkdir(parents=True, exist_ok=True); t = OUT.with_suffix(".tmp"); t.write_text(json.dumps({"at": now(), "rows": R}, indent=1, ensure_ascii=False), encoding="utf-8"); t.replace(OUT); return R


if __name__ == "__main__":
    for r in write(0): print(f"{r['id']:14} {'-' if r['value'] is None else r['value']:>7}  {r['say']}")
