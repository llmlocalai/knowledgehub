#!/usr/bin/env python3
"""What the page Loops shows: the goals with their history, every task that improves the framework by itself (how often, last run, next run, result, end), every run with date and time, what is still open, and the clock of the sources. Reads only."""
from __future__ import annotations
import json, re, time
clean = lambda t: re.sub(r"^Open: [^()]*\([^()]*\)\. ", "", t or "")      # the first loops wrote the open amounts into the sentence


KIND = {"notes": "notes of the learner as signposts", "second": "a second wording of the question", "pool": "a wider pool", "blend": "both orders together", "keep": "the first finds kept", "heads": "section headings read too"}


def tuned(ai) -> tuple[list, list]:
    """Every trial by which the search and the use of the notes improve themselves (search_trial.py, notes_trial.py), as rows of the page."""
    def read(p):
        try: return [x for x in (json.loads(l) for l in (ai / p).read_text(encoding="utf-8").splitlines() if l.strip()) if isinstance(x, dict) and x.get("at")]
        except (OSError, ValueError): return []
    S, N = [], []
    for x in read("evals/retrieval/search-trials.jsonl")[-40:]:
        at = time.mktime(time.strptime(x["at"], "%Y-%m-%d %H:%M")); W = x.get("ways") or []; b = W[0] if W else {}
        if x.get("taken_back"): S.append({"at": at, "task": "tune", "name": "A way of the search is taken back", "result": "taken back", "text": str(x.get("why", ""))[:600]}); continue
        k = x.get("kind") or ("second" if any("second" in w["way"] for w in W) else ""); S.append({"at": at, "task": "tune", "name": f"The search tries: {KIND.get(k, 'several ways')}", "result": "kept" if x.get("on") else "refused", "text": f"Found today: {x.get('now')} of {x.get('questions')} practice questions. Best way: {b.get('found')}, with {b.get('more')} more and {b.get('less')} less. Luck explains that in {100 * b.get('luck', 1):.0f} of 100 cases." + (" The sealed questions agreed, so it is switched on." if x.get("on") else " Not proved, so nothing was changed."),
            "ways": [{"way": " + ".join(KIND.get(n, n) for n in w["way"]), "text": f"{w['found']} found, {w['more']} more, {w['less']} less", "ok": bool(x.get("on")) and w is b} for w in W[:6]]})
    for x in read("evals/claims/notes-trials.jsonl")[-40:]:
        N.append({"at": x["at"], "task": "notes", "name": "The new way of reading notes is taken back" if x.get("taken_back") else "Which notes may be read as facts", "result": "taken back" if x.get("taken_back") else "kept" if x.get("on") else "refused", "text": str(x.get("why", ""))[:600]})
    return S, N


def view(L) -> dict:
    """L is kh_loop.py. All times are seconds, so that the page writes them in the reader's own way."""
    now = time.time(); s = L.state(); G = L.log(); A = L.load(L.LAB / "asks-state.json", {}); hist = A.get("history", {}); D = (L.load(L.OUT / "loop-day.json", {}).get("rows") or [{}])[0]; T, R = [], []; H = 3600; off = (L.AI / "logs/conductor/OFF").exists()
    goals = []
    for a in A.get("asks") or []:
        for p in a["parts"]:
            h = [x for x in hist.get(f"{a['id']}: {p['what']}", []) if isinstance(x[1], (int, float))][-30:]; goals.append({"ask": a["id"], "asked": a["asked"], "what": p["what"], "value": p["value"] if isinstance(p["value"], (int, float)) else None, "want": p["want"], "step": p.get("step"), "state": p["state"], "missing": p.get("missing") or [], "limit": p.get("limit") or "", "say": p.get("say") or "", "next": (p.get("untried") or [""])[0], "points": h})

    def task(i, every, last, result, seconds=None, runs=(), nxt=None, on=True):
        week = [r for r in runs if now - r["at"] < 7 * 86400]; T.append({"id": i, "every": every, "last": last or None, "seconds": seconds, "result": (result or "")[:400], "next": None if off or not on else nxt or ((last + every) if last and every else None), "week": len(week), "today": sum(L.day(r["at"]) == L.day() for r in runs), "on": bool(on and not off)}); R.extend(runs)

    runs = [{"at": x["at"], "task": "loops", "id": x["id"], "kind": x["kind"], "name": x["name"], "result": x.get("result"), "text": clean(x.get("text"))[:600], "gap": x.get("gap"), "seconds": x.get("seconds"), "by": x.get("by"), "ways": [{"way": w["way"], "text": w["text"][:300], "ok": w["ok"]} for w in x.get("ways") or []], "refs": [{k: r[k] for k in ("text", "file", "page") if r.get(k)} for r in (x.get("refs") or [])[:6]], "goals": x.get("goals") or [], "applied": x.get("applied"), "why": x.get("why")} for x in G]
    nxt = None if s["paused"] or D.get("waiting") == 0 and s.get("empty") else max(now, (s.get("at") or now) + min(s["every"], 12 * H)) if s["today"] < s["limit"] else time.mktime(time.strptime(L.day(now + 86400), "%Y-%m-%d"))
    task("loops", s["every"], G[-1]["at"] if G else None, s.get("said"), sum(x.get("seconds") or 0 for x in G if L.day(x["at"]) == L.day()), runs, nxt, not s["paused"])
    task("asks", 86400, A.get("night"), A.get("said"), runs=[{"at": A["night"], "task": "asks", "name": "Tables of all weapon programs built again, every ask measured", "result": "done", "text": A.get("said", "")[:600]}] if A.get("night") else [], nxt=(lambda d: time.mktime(time.strptime(L.day(d) + " 01:00", "%Y-%m-%d %H:%M")))(now + 86400))
    M = L.load(L.LAB / "mind/mind.json", {}); lg = [{"at": x["at"], "task": "mind", "name": "Lessons from the money files, tested on cases it had not seen", "result": "done", "text": "; ".join(x.get("did") or [])[:600], "seconds": x.get("seconds")} for x in (M.get("log") or [])[-60:]]; task("mind", 3 * H, M.get("at"), lg[-1]["text"] if lg else "", lg[-1]["seconds"] if lg else None, lg)
    I = L.load(L.LAB / "ideas.json", {}); lg = [{"at": x["at"], "task": "ideas", "name": "Own ideas: new joins and new kinds of paper", "result": "kept" if any(str(d).endswith("kept") for d in x.get("did") or []) else "refused", "text": f"{sum(str(d).endswith('kept') for d in x.get('did') or [])} kept, {sum(str(d).endswith('dropped') for d in x.get('did') or [])} dropped. " + "; ".join(x.get("did") or [])[:480], "seconds": x.get("seconds")} for x in (I.get("runs") or [])[-40:] if isinstance(x, dict)]; task("ideas", 6 * H, I.get("at"), lg[-1]["text"] if lg else I.get("text"), lg[-1].get("seconds") if lg else None, lg)
    try: F = [json.loads(x) for x in (L.LAB / "follow/rounds.jsonl").read_text(encoding="utf-8").splitlines()[-60:]]
    except (OSError, ValueError): F = []
    lg = [{"at": x["at"], "task": "follow", "name": f"Money followed: {x.get('id', '').replace('-', ' ')}", "result": "stopped" if x.get("error") else "done", "text": (x.get("error") or x.get("text") or "")[:600], "seconds": x.get("seconds")} for x in F if x.get("at")]; task("follow", 2 * H, lg[-1]["at"] if lg else None, lg[-1]["text"] if lg else "", lg[-1]["seconds"] if lg else None, lg)
    S = L.load(L.LAB / "self.json", {}); lg = [{"at": x["at"], "task": "missions", "name": x.get("name", ""), "result": "better" if (x.get("got") or 0) > .005 else "no gain" if x.get("end") else "running", "text": f"Chosen by itself: {x.get('why', '')}." + (f" It brought {100 * x['got']:.0f} points." if x.get("got") is not None else ""), "seconds": round(x["end"] - x["at"]) if x.get("end") else None} for x in (S.get("runs") or [])[-40:] if x.get("at")]; task("missions", 6 * H, lg[-1]["at"] if lg else None, f"{lg[-1]['name']}. {lg[-1]['text']}" if lg else "", lg[-1]["seconds"] if lg else None, lg)
    C = L.load(L.LAB / "scout.json", {}); task("scout", 86400, C.get("at"), C.get("text"), runs=[{"at": C["at"], "task": "scout", "name": "Search for sources that nobody has named", "result": "done", "text": C.get("text", "")[:600]}] if C.get("at") else [])
    try:
        import kh_news; N = kh_news.view(); task("news", 86400, N.get("looked"), N.get("text"), runs=[{"at": N["looked"], "task": "news", "name": "New contract announcements read", "result": "done", "text": N.get("text", "")[:600]}] if N.get("looked") else [], on=not N.get("refused"))
    except Exception: pass  # noqa: BLE001,E722  (without the news the rest stands)
    IM = L.load(L.LAB / "improver.json", {}); tune, notes = tuned(L.AI)      # the two steps the bridge starts every afternoon (improver in knowledgehub_bridge.py)
    for i, a, lg in (("tune", "search.improve", tune), ("notes", "notes.trial", notes)):
        d = max([x for x in (IM.get(a), lg[-1]["at"] if lg else None) if x], default=None); due = time.mktime(time.strptime(L.day(now + (86400 if d and L.day(d) == L.day() or time.localtime(now).tm_hour >= 21 else 0)) + " 14:00", "%Y-%m-%d %H:%M"))
        task(i, 86400, d, lg[-1]["text"] if lg else "No trial yet.", runs=lg, nxt=max(now, due))
    f = L.AI / "logs/evolve/shift.log"
    if f.exists():
        E = L.load(L.AI / "logs/evolve/self.json", {}); t = [x for x in f.read_text(encoding="utf-8", errors="replace")[-4000:].splitlines() if x.startswith("Changes so far")]; task("engine", 0, f.stat().st_mtime, t[-1] if t else str(E.get("now") or "")[:300], runs=[{"at": f.stat().st_mtime, "task": "engine", "name": "Exam of a change to its own code", "result": "done", "text": (t[-1] if t else "")[:600]}])
    ev = L.AI / "logs/conductor/events.jsonl"; lg = []
    try: E = [json.loads(x) for x in ev.read_bytes()[-60000:].decode("utf-8", "replace").splitlines()[1:]]
    except (OSError, ValueError): E = []
    for x in [x for x in E if x.get("what") == "move"][-40:]:
        try: lg.append({"at": time.mktime(time.strptime(x["t"], "%Y-%m-%d %H:%M:%S")), "task": "watch", "name": f"Something went wrong at {x.get('where', '')}: {x.get('kind', '')}", "result": "acted", "text": f"What it did: {x.get('move', '')}. {x.get('why', '')} {x.get('result', '')}".strip()[:500]})
        except (KeyError, ValueError): continue
    b = L.load(L.AI / "logs/conductor/beat.json", {}); task("watch", 60, b.get("at") if isinstance(b.get("at"), (int, float)) else (lg[-1]["at"] if lg else None), lg[-1]["text"] if lg else "Nothing to do.", runs=lg)
    last = {}                                                  # each gap with its last loop: what stays open and why
    for x in G: last[x["key"]] = x
    n = {}
    for x in G: n[x["key"]] = n.get(x["key"], 0) + 1
    open_ = sorted(({"name": x["name"], "kind": x["kind"], "at": x["at"], "times": n[k], "gap": x.get("gap"), "text": clean(x.get("text"))[:420], "size": max([abs(v) for v in x.get("gap") or [0]])} for k, x in last.items() if x.get("result") in ("refused", "nothing found", "taken back") and x["kind"] in ("row", "cost", "source", "idea")), key=lambda x: -x["size"])
    clock = [{k: c.get(k) for k in ("source", "feeds", "as_of", "until", "published", "read", "due", "state", "age", "note", "files", "paper")} for c in L.load(L.WORK / "clock.json", None) or L.load(L.OUT / "clock.json", {}).get("rows") or []]
    mv = [m for m in L.load(L.WORK / "moves.json", None) or L.load(L.OUT / "moves.json", {}).get("rows") or [] if m.get("moved") is not None and m.get("asked")]; mv = sorted(mv, key=lambda m: -abs((m["used"] if m.get("used") is not None else m["enacted"]) - m["asked"]))[:14]
    q = lambda r: sum(x.get("result") == r for x in G); W = D.get("waiting")
    return {"at": now, "limit": s["limit"], "limits": list(L.LIMITS), "paused": s["paused"], "off": off, "today": s["today"], "every": s["every"], "next": nxt, "waiting": W, "done_by": now + 86400 * W / s["limit"] if W and not s["paused"] else None, "count": {"all": len(G), "kept": q("kept"), "explained": q("explained"), "refused": q("refused"), "nothing": q("nothing found"), "back": q("taken back"), "first": min([x["at"] for x in G], default=None)},
            "goals": goals, "tasks": T, "runs": sorted(R, key=lambda x: -x["at"])[:320], "open": open_[:60], "clock": clock, "moves": mv}
