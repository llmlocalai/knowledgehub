"""kh_owner.py - the owner's part, in one place: the one goal, his asks, and everything that only a person can give.

The owner sets one goal. Benchmarks, bars, direction and choices are the system's own job (apps/evolve). This file keeps the owner's words, collects
what waits for a person from every program on this Mac, and hands each answer to the program that asked. No model is called here.

  apps/evolve/owner.json      what the owner set: purpose, direction, targets, what may go live alone, standing rules. Programs only read it
  logs/evolve/inbox/          decisions about changes to the harness. The engine takes them between two runs
  logs/hub-lab/decisions.jsonl   every decision, with its time
"""
from __future__ import annotations

import fcntl, json, os, re, subprocess, threading, time, uuid
from pathlib import Path

import kh_trace

import kh_key, kh_review

AI = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA"))
EVOLVE, STATE = AI / "apps/evolve", AI / "logs/evolve"
OWNER, INBOX, LOG = EVOLVE / "owner.json", STATE / "inbox", AI / "logs/hub-lab/decisions.jsonl"
FOR = ("all", "lead", "worker", "expert", "script")
CHANGE = re.compile(r"e\d{4}-\d{6}-[0-9a-f]{3}")


class Bad(Exception):
    pass


def _read(p: Path, d):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return d


def _write(p: Path, o) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    t = p.with_suffix(".tmp")
    t.write_text(json.dumps(o, indent=1, ensure_ascii=False), encoding="utf-8")
    t.replace(p)


def owner() -> dict:
    o = _read(OWNER, {})
    return {"purpose": "", "direction": "", "targets": {}, "modes": {}, "rules": [], **(o if isinstance(o, dict) else {})}


def note(what: str, text: str, **kw) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps({"at": time.time(), "what": what, "text": " ".join(str(text).split())[:300], **kw}, ensure_ascii=False) + "\n")


def decisions(n=12) -> list[dict]:
    out = []
    try:
        with open(LOG, "rb") as f:
            f.seek(0, 2); f.seek(max(0, f.tell() - 40_000))
            for line in f.read().decode("utf-8", "replace").splitlines():
                try:
                    out.append(json.loads(line))
                except ValueError:
                    continue
    except OSError:
        pass
    return out[-n:][::-1]


# ---- what the missions hear
def rules(kind: str) -> list[str]:
    """The owner's standing rules for one kind of step. A script gets them inside its ask."""
    return [r["text"] for r in owner()["rules"] if r.get("on") and r.get("for") in ("all", kind)]


def brief(p: dict) -> dict:
    """What the owner wrote next to the ask: when it is right, one example, where to look, what must not happen."""
    b = p.get("brief") or {}
    if not isinstance(b, dict):
        raise Bad("the brief must be one record")
    one = lambda k, n: " ".join(str(b.get(k) or "").split())[:n]
    out = {"right": [" ".join(str(x).split())[:220] for x in list(b.get("right") or [])[:6] if len(str(x).strip()) > 3], "example": one("example", 500), "where": one("where", 200), "never": one("never", 300)}
    return {k: v for k, v in out.items() if v}


def brief_text(b: dict) -> str:
    if not b:
        return ""
    return "\n\n" + "\n".join(filter(None, ["The owner calls it right only when:\n" + "\n".join(f"- {x}" for x in b["right"]) if b.get("right") else "", f"An example with a known answer: {b['example']}" if b.get("example") else "",
                                            f"Look first in: {b['where']}" if b.get("where") else "", f"This must not happen: {b['never']}" if b.get("never") else ""]))


def modes(o=None, ch=None) -> dict:
    """What may go on without him. Facts: he gave them to code and a second AI on 2026-12-28 (kh_review.py)."""
    o, ch = o or owner(), ch if ch is not None else _read(EVOLVE / "charter.json", {})
    return {"facts": os.environ.get("KH_FACTS") or o["modes"].get("facts") or "auto", **{t: o["modes"].get(t) or (ch.get("autonomy") or {}).get(t, "ask") for t in ("text", "code")}}


# ---- the engine
def _locked() -> bool:
    """True while a shift of the self-improvement engine runs."""
    try:
        with open(STATE / "engine.lock", "a") as f:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(f, fcntl.LOCK_UN)
        return False
    except BlockingIOError:
        return True
    except OSError:
        return False


def tell_engine(py: str) -> str:
    """Let the engine read the inbox now, unless a shift runs: then it reads it by itself after the run it is doing."""
    if not any(INBOX.glob("*.json")) or not (EVOLVE / "evolve.py").exists():
        return ""
    if _locked():
        return "in line"
    try:
        p = subprocess.run([py, str(EVOLVE / "evolve.py"), "inbox"], cwd=EVOLVE, capture_output=True, text=True, timeout=90, stdin=subprocess.DEVNULL)
        return (p.stdout.strip().splitlines() or [""])[-1][:300]
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"the engine did not answer: {type(e).__name__}"


def engine() -> dict:
    s = _read(STATE / "self.json", {})
    line = {d.get("change"): d.get("do") for d in (_read(f, {}) for f in INBOX.glob("*.json"))}
    last = ""
    try:
        last = [x for x in (STATE / "shift.log").read_text(encoding="utf-8", errors="replace")[-6000:].splitlines() if x.strip()][-1].strip()[:240]
    except (OSError, IndexError):
        pass
    done = re.match(r"(\d\d:\d\d) exam:\w+:(\w+):(\w+):\d+: done \{\"ok\": (\d)", last)
    return {"on": bool(s), "running": _locked(), "stopped": (STATE / "STOP").exists(), "at": s.get("at"), "now": kh_trace.plain_now(s.get("now")), "ended": (s.get("ended") or {}).get("why", ""), "version": s.get("version"), "changes": s.get("changes") or {},
            "last": {"at": done[1], "task": done[3], "ok": done[4] == "1"} if done else None, "failures": (s.get("failures") or [])[:4], "tickets": s.get("tickets") or [],
            "nightly": (Path.home() / "Library/LaunchAgents/com.llmpowerhouse.evolve.plist").exists() if not os.environ.get("KH_AGENTS") else (Path(os.environ["KH_AGENTS"]) / "com.llmpowerhouse.evolve.plist").exists(),
            "waiting": [{**{k: c.get(k) for k in ("id", "surface", "cluster", "why", "idea", "edits", "stats", "tier")}, "sent": line.get(c.get("id"))} for c in s.get("waiting") or []]}


_asked = {"at": 0.0}


def refresh(py: str) -> None:
    """The engine's picture of itself is written when it works. When it is old, ask for a new one in the background, four times an hour at most."""
    s = _read(STATE / "self.json", {})
    if (EVOLVE / "evolve.py").exists() and ("compass" not in s or time.time() - (s.get("at") or 0) > 1800) and time.time() - _asked["at"] > 900:
        _asked["at"] = time.time()
        try:
            p = subprocess.Popen([py, str(EVOLVE / "evolve.py"), "status"], cwd=EVOLVE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
            threading.Thread(target=p.wait, daemon=True).start()
        except OSError:
            pass


def goals(o: dict) -> dict:
    ch, s = _read(EVOLVE / "charter.json", {}), _read(STATE / "self.json", {})
    seen, board = {g["id"]: g for g in s.get("goals") or []}, s.get("board") or []
    k = kh_key.state()
    out = []
    for g in (ch.get("goals") or []) + [p for p in ch.get("pool") or [] if p["id"] in (s.get("added") or [])]:
        m, less = seen.get(g["id"], {}), bool(g.get("less"))
        t = m.get("target", g["target"]) if (m.get("target", g["target"]) > g["target"]) != less else g["target"]          # the system may have raised it
        t, v = o["targets"].get(g["id"], t) if not g.get("fixed") else g["target"], m.get("value")
        if g["measure"] == "answer_key" and k["score"]:
            v = k["score"]["right"] if not k["score"]["wrong_accepted"] else 0
        met = v is not None and (v <= t if less else v >= t)
        out.append({"id": g["id"], "quality": g.get("quality", ""), "name": re.sub(r":.*", "", g["name"]), "less": less, "why": g["why"], "value": v, "target": t, "met": met, "say": m.get("say") or "", "raised": (s.get("bars") or {}).get(g["id"], 0),
                    "next": next(({"who": b["who"], "title": b["title"], "say": b["say"], "check": b["check"]} for b in board if b["goal"] == g["id"] and not b["ok"]), None)})
    return {"purpose": o["purpose"] or ch.get("purpose", ""), "direction": o["direction"], "list": out, "qualities": ch.get("qualities") or {}, "never": ch.get("never") or [], "compass": s.get("compass"), "tree": s.get("tree"), "ideas": s.get("ideas") or {},
            "modes": modes(o, ch)}


# ---- everything that waits for a person
def _facts(s: dict) -> tuple[list, dict]:
    """The new facts of a run, one by one, each with the passage it was taken from."""
    text = {p["ref"]: p["text"] for p in s["ctx"].get("passages") or [] if p.get("kind") != "claims"}
    fs = [f for f in s["ctx"].get("ledger") or [] if f.get("round") and f.get("by") != "table"][:60]
    return ([{**{k: str(f.get(k) or "")[:600] for k in ("id", "fact", "value", "period", "quote", "ref")}, "ok": f.get("ok", True), "why": str(f.get("why") or "")[:240]} for f in fs],
            {f["ref"]: text[f["ref"]][:1700] for f in fs if f["ref"] in text})


def spec_parts(d: dict) -> dict:
    """What a person can judge in a specification: the job in words, what counts as done, and what was assumed without asking."""
    say = lambda v: " ".join((str(v.get("check") or v.get("text") or v.get("id") or "") if isinstance(v, dict) else str(v)).split())[:320]
    many = lambda k, n: [say(v) for v in (d.get(k) or [])[:n] if say(v)] if isinstance(d.get(k), list) else []
    return {"title": say(d.get("title") or ""), "summary": " ".join(str(d.get("summary") or "").split())[:900], "checks": many("acceptance", 14), "assumes": many("assumptions", 10), "not": many("non_goals", 6), "asks": many("questions", 6)}


def waiting(flows) -> list[dict]:
    out = []
    with flows.cv:
        mem = [s for s in flows.mem.values() if s["status"] == "waiting" and s.get("gate")]
        for s in sorted(mem, key=lambda s: s.get("updated") or 0):
            g, c = s["gate"], s["ctx"]
            x = {"id": s["id"], "mission": s["mission"], "title": s["title"], "ask": s["ask"][:600], "at": s.get("updated"), "round": s["round"], "gate": {"title": g["title"], "body": g["body"][:9000], "needs_note": g.get("needs_note", False), "block": g["block"]}, "brief": s["params"].get("brief") or {}}
            if g["block"] == "approve" and s["mission"] == "solve":
                x["items"], x["texts"] = _facts(s)
            elif g["block"] == "approve" and s["mission"] == "teach":
                x["items"] = [{"id": f"R{i}", "fact": r["question"], "value": r["answer"], "quote": r["quote"][:600], "ref": r["ref"], "period": "", "ok": True, "why": "", "set": r["set"]} for i, r in enumerate([r for r in c.get("ledger") or [] if r.get("ok")][:60])]
            elif g["block"] == "approve" and s["mission"] == "script":
                x["spec"] = spec_parts(_read(flows.ws / str(c.get("run")) / "spec.json", {}))
            elif g.get("needs_note"):
                x["asks"] = [q.strip()[:500] for q in re.split(r"^- ", g["body"], flags=re.M) if q.strip()][:8]
            out.append(x)
    return out


def stopped(flows) -> list[dict]:
    """Missions that stopped in the middle and can go on from the same step."""
    with flows.cv:
        return [{"id": s["id"], "mission": s["mission"], "title": s["title"], "ask": s["ask"][:600], "at": s.get("updated"), "step": s["at"], "why": s.get("why") or "", "done": len(s["done"]), "of": len(s["plan"])} for s in sorted(flows.mem.values(), key=lambda s: -s["started"]) if s["status"] == "interrupted"][:4]


def finished(flows) -> list[dict]:
    """Finished work that only its owner can mark: he set his own points and one is not met. The rest was checked: facts one by one, an answer against its passages."""
    with flows.cv:
        fs = sorted((s for s in flows.mem.values() if s["status"] == "done" and not s.get("rating") and s["mission"] in ("answer", "script", "solve") and (modes()["facts"] == "ask" or (s["params"].get("brief") or {}).get("right") and not all(p.get("met") for p in s.get("own") or [{}]))), key=lambda s: -(s.get("finished") or 0))[:8]
        return [{"id": s["id"], "mission": s["mission"], "title": s["title"], "ask": s["ask"][:600], "at": s.get("finished"), "answer": str(s["ctx"].get("answer") or s.get("result") or "")[:3500],
                 "sources": [{"id": p["id"], "ref": p["ref"], "text": p["text"][:700]} for p in s["ctx"].get("passages") or [] if p["id"] in (s["ctx"].get("cited") or [])][:6], "right": (s["params"].get("brief") or {}).get("right") or [], "own": s.get("own") or []} for s in fs]


def runs(flows) -> list[dict]:
    out = []
    for r in flows.runs():
        if r["status"] == "awaiting_approval" and not r["flow"]:
            out.append({**r, "body": flows._run_file("spec.md", r["run"])[:9000], "spec": spec_parts(_read(flows.ws / r["run"] / "spec.json", {}))})
    return out[:6]


def by_hand() -> list[dict]:
    """Only a person at the Mac can do these. Each is ticked by a check, never by a click."""
    out, a, b = [], AI / "git/knowledgehub/bridge", AI / "apps/knowledgehub-bridge"
    if a.is_dir() and b.is_dir():
        old = [p.name for p in sorted(a.glob("k*.py")) if not (b / p.name).exists() or (b / p.name).read_bytes() != p.read_bytes()]
        if old:
            out.append({"id": "bridge", "what": "Install the newer bridge", "why": "The program that links this site to the Mac is older than the one that is ready.", "file": "git/knowledgehub/bridge/Start-KnowledgeHub-Bridge.command", "done": "The two copies are the same.", "say": f"{len(old)} files differ"})
    if (AI / "Evolve-Every-Night.command").exists() and not engine()["nightly"]:
        out.append({"id": "nightly", "what": "Let it improve every night", "why": "One shift from 10 PM to 3 AM. It steps aside for your missions.", "file": "Evolve-Every-Night.command", "done": "The clock of macOS has the entry.", "say": "not set up"})
    d = _read(AI / "logs/pg-restore-test.status.json", {})
    try:
        age = int((time.time() - time.mktime(time.strptime(str(d.get("ts"))[:10], "%Y-%m-%d"))) / 86400)
    except ValueError:
        age = None
    if age is None or age > 35 or not d.get("ok"):
        out.append({"id": "restore", "what": "Prove that a database copy opens", "why": "A copy nobody has opened is a hope. This opens the newest one beside the live database and counts its rows.", "job": ["backup.test", {}], "button": "Open a copy now", "done": "A test in the last 35 days.", "say": f"last test {age} days ago" if age is not None else "never tested"})
    return out


def desk(flows, py: str = "") -> dict:
    if py:
        tell_engine(py)
        refresh(py)
    o, e = owner(), engine()
    w, r, h = waiting(flows), runs(flows), by_hand()
    f, st = finished(flows), stopped(flows)
    now = len(st) + len(w) + len(r) + len([c for c in e["waiting"] if not c["sent"]])       # where work stands still until a person speaks
    return {"at": time.time(), "now": now, "waiting": w, "stopped": st, "runs": r, "finished": f, "hands": h, "engine": e, "goals": goals(o), "rules": o["rules"], "review": kh_review.view(), "key": kh_key.state(), "log": decisions(), "brain": [d for d in decisions(400) if d.get("what") == "brain"][:60]}


# ---- what the owner says
def act(b: dict, py: str) -> dict:
    op, o = str(b.get("op", "")), owner()
    text = " ".join(str(b.get("text") or "").split())
    if op == "target":
        ch = {g["id"]: g for g in _read(EVOLVE / "charter.json", {}).get("goals") or []}
        g = ch.get(str(b.get("id")))
        r = g.get("range") if g else None
        if not r:
            raise Bad("this bar is fixed" if g else "there is no such benchmark")
        try:
            v = float(b.get("to"))
        except (TypeError, ValueError):
            raise Bad("the bar must be a number") from None
        if not r[0] <= v <= r[1]:
            raise Bad(f"the bar must be between {r[0]:g} and {r[1]:g}")
        v = round(v, 2) if r[2] < 1 else int(v)
        o["targets"][g["id"]] = v
        say = f"{re.sub(r':.*', '', g['name'])}: bar {v:.0%}" if r[2] < 1 else f"{re.sub(r':.*', '', g['name'])}: bar {v}"
    elif op in ("purpose", "direction"):
        if (op == "purpose" and len(text) < 20) or len(text) > 600:
            raise Bad("write 20 to 600 characters" if op == "purpose" else "write 600 characters at most")
        o[op] = text
        say = f"{'Purpose' if op == 'purpose' else 'What matters most now'}: {text or 'cleared'}"
    elif op == "mode":
        t, to = b.get("tier"), b.get("to")
        if t not in ("text", "code", "facts") or to not in ("auto", "ask"):
            raise Bad("say which kind of change, and whether it may go live by itself")
        o["modes"][t] = to
        say = f"{'Facts: ' + ('code and a second AI judge them' if to == 'auto' else 'each waits for my yes') if t == 'facts' else ('Instructions' if t == 'text' else 'Python code') + ': ' + ('may go live by itself' if to == 'auto' else 'waits for my yes')}"
    elif op == "rule.add":
        f = b.get("for") if b.get("for") in FOR else "all"
        if not 10 <= len(text) <= 240:
            raise Bad("write a rule of 10 to 240 characters")
        if len(o["rules"]) >= 12:
            raise Bad("twelve rules are the most. Small models lose track of long lists. Remove one first")
        if any(r["text"].lower() == text.lower() for r in o["rules"]):
            raise Bad("that rule is there already")
        o["rules"].append({"id": "o" + uuid.uuid4().hex[:6], "text": text, "for": f, "on": True, "at": time.strftime("%Y-%m-%d")})
        say = f"New rule: {text}"
    elif op in ("rule.set", "rule.drop"):
        r = next((r for r in o["rules"] if r["id"] == str(b.get("id"))), None)
        if not r:
            raise Bad("no such rule")
        if op == "rule.set":
            r["on"] = b.get("on") is True
            say = f"Rule switched {'on' if r['on'] else 'off'}: {r['text']}"
        else:
            o["rules"].remove(r)
            say = f"Rule removed: {r['text']}"
    elif op == "engine":
        STATE.mkdir(parents=True, exist_ok=True)
        if b.get("to") == "stop":
            (STATE / "STOP").write_text(time.strftime("%F %T")); say = "Self-improvement stopped"
        elif b.get("to") == "go":
            (STATE / "STOP").unlink(missing_ok=True); say = "Self-improvement allowed again"
        else:
            raise Bad("say stop or go")
        note("limits", say)
        return {"id": "engine", "status": b["to"]}
    elif op == "change":
        cid, do, why = str(b.get("id", "")), str(b.get("do", "")), str(b.get("why") or "").strip()[:400]
        if not CHANGE.fullmatch(cid) or do not in ("approve", "refuse", "undo"):
            raise Bad("say which change, and yes or no")
        if do != "approve" and len(why) < 5:
            raise Bad("say why in a few words. The next change learns from it")
        _write(INBOX / f"{cid}.json", {"change": cid, "do": do, "why": why, "at": time.time()})
        note("change", f"{'Yes' if do == 'approve' else 'No' if do == 'refuse' else 'Take back'} to change {cid}. {why}")
        said = tell_engine(py)
        return {"id": cid, "status": "in line. The engine takes it after the run it is doing" if said == "in line" else said or "in line"}
    elif op == "key":
        try:
            v = kh_key.put(str(b.get("slot", "")), str(b.get("typed", "")), b.get("sure") is True)
        except ValueError as e:
            raise Bad(str(e)) from None
        if v["state"] != "differs":
            note("key", f"Read from the page: {b.get('slot')} is {str(b.get('typed'))[:24]}")
        return {**v, "status": v["state"]}
    elif op == "brain":                                       # a decision on the page Brain: what was on screen, what he expects, why. The outcome is filled in by code when the next book is there
        who, pb, want, why = str(b.get("ship", ""))[:120], str(b.get("pb", "")), b.get("expect"), " ".join(str(b.get("why") or "").split())[:400]
        if want not in ("higher", "same", "lower") or not re.fullmatch(r"20\d\d", pb) or not who:
            raise Bad("say which ship and budget, and whether the next one is higher, the same or lower")
        if len(why) < 5:
            raise Bad("say why in a few words. A decision without its reason teaches nothing")
        seen = b.get("seen") if isinstance(b.get("seen"), dict) and len(json.dumps(b["seen"])) < 4000 else {}
        note("brain", f"{who}, after the budget of FY {pb}: the next one is {want}. {why}", ship=who, pb=pb, expect=want, why=why, seen=seen)
        return {"id": "brain", "status": "kept"}
    elif op == "key.drop":
        return kh_key.drop(str(b.get("slot", "")))
    else:
        raise Bad("unknown request")
    o["at"] = time.strftime("%Y-%m-%d %H:%M")
    _write(OWNER, o)
    note("rule" if op.startswith("rule") else "limits" if op == "mode" else "goal", say)
    return {"id": op, "status": say}
