"""kh_trace.py - what ran, who started it, which script, which model, where it is and how it ended. Read only, stdlib only.

Everything here is read from files the Mac already writes: the collector's file list, job and mission records, the harness
runs, the projects, the nightly log, the LaunchAgents. A record that is missing is left out, so the page can say "no record".
Keys inside links and log lines are removed before anything leaves the Mac.
"""
from __future__ import annotations

import fcntl, json, plistlib, re, time
from datetime import datetime
from pathlib import Path

BANK = "knowledge-bank/DOD-FM-Knowledge-Bank"
SECRET = re.compile(r"(?i)((?:api[_-]?key|token|secret|password|passwd|signature|access[_-]?key)[\"']?\s*[=:]\s*[\"']?)[^&\s\"',}]+")


def clean(t: str) -> str:
    return SECRET.sub(r"\1(hidden)", str(t))


def link(u: str) -> str:
    """The public address of a source file, without its query: that is where keys sit."""
    u = str(u).split("?")[0].split("#")[0]
    return u if re.match(r"https?://[^/@]+(/|$)", u) else ""


def _tail(f: Path, size=60_000) -> str:
    with open(f, "rb") as h:
        h.seek(0, 2); h.seek(max(0, h.tell() - size))
        return h.read().decode("utf-8", "replace")


def _rows(f: Path, size=60_000) -> list[dict]:
    out = []
    try:
        text = _tail(f, size)
    except OSError:
        return out
    for line in text.splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if isinstance(r, dict):
            out.append(r)
    return out


def _ts(s) -> float:
    try:
        return datetime.fromisoformat(str(s).strip().replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


def _json(f: Path, d=None):
    try:
        return json.loads(Path(f).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return d


# ---------------------------------------------------------------- pieces
def files(ai: Path, n=8) -> list[dict]:
    """The last files the collector saved, newest first."""
    out = []
    for r in reversed(_rows(ai / BANK / "_collector/manifest.jsonl")):
        p = str(r.get("path", ""))
        out.append({"at": _ts(r.get("ts")), "source": r.get("source_id"), "url": link(r.get("url", "")), "path": p, "bytes": r.get("bytes"), "raw": p.startswith("_raw/")})
        if len(out) >= n:
            break
    return out


def starters(ai: Path) -> dict[str, str]:
    """log file name -> the start file on the Mac that writes to it. Read from the start files themselves."""
    out: dict[str, str] = {}
    try:
        cmds = sorted(ai.glob("*.command"), key=lambda f: f.stat().st_mtime)
    except OSError:
        return out
    for c in cmds:
        if re.match(r"(Pause|Stop|Check|Resume-All)", c.name):      # these read or stop a log's job, they do not start it
            continue
        try:
            for m in re.findall(r"([A-Za-z0-9_.-]+\.log)\b", c.read_text(errors="replace")[:20000]):
                out[m] = c.name
        except OSError:
            pass
    return out


def night(ai: Path) -> dict:
    """The last nightly cycle: each step with its result and its minutes."""
    t = _tail(ai / "logs/daily-cycle.log", 3_000_000)
    i = t.rfind("daily-cycle start")
    e = t.rfind("daily-cycle end")
    if i < 0 and e < 0:
        return {}
    cut = i < 0                        # the log was rotated while the cycle ran, so its first steps are in the old file
    t = t[t.rfind("\n", 0, i) + 1:] if not cut else t[t.find("\n") + 1:]
    head = re.match(r"(\S+) \|.*?mode=(\w+)", t)
    if cut:
        head = re.search(r"^(\d{4}-\S+) \|()", t, re.M)
    steps, prev, end = [], _ts(head.group(1)) if head else 0, None
    first = prev
    for m in re.finditer(r"^(\d{4}-\S+) \| \[(\d+)/10\] ([^\n]*?) rc=(\d+)\s*$|^(\d{4}-\S+) \| =+ daily-cycle end \(rc=(\d+)\)", t, re.M):
        if m.group(5):
            end = {"at": _ts(m.group(5)), "ok": m.group(6) == "0"}
            break
        at = _ts(m.group(1))
        steps.append({"n": int(m.group(2)), "name": m.group(3), "ok": m.group(4) == "0", "min": round(max(0, at - prev) / 60, 1)})
        prev = at
    return {"at": first, "mode": head.group(2) if head else "", "steps": steps, "end": end, "cut": cut}


DAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _when(p: dict) -> str:
    c = p.get("StartCalendarInterval")
    c = c if isinstance(c, list) else [c] if c else []
    if c:
        def one(x):
            t = f"{x.get('Hour', 0) % 12 or 12}:{x.get('Minute', 0):02d} {'AM' if x.get('Hour', 0) < 12 else 'PM'}" if "Hour" in x else f"minute {x.get('Minute', 0)} of each hour"
            return (DAYS[x["Weekday"]] + " " if "Weekday" in x else "") + t
        return ", ".join(one(x) for x in c)
    if p.get("StartInterval"):
        s = int(p["StartInterval"])
        return f"every {s // 60} min" if s >= 120 else f"every {s} s"
    if p.get("WatchPaths"):
        return "when its folder changes"
    return "always on" if p.get("KeepAlive") else "at login"


def agents(folder: Path) -> list[dict]:
    """The installed LaunchAgents of this Mac. A comment inside such a file may hold two dashes: macOS reads it, Python does not. Because of that the learner was missing here until 2026-12-30."""
    out = []
    for f in sorted(Path(folder).glob("com.*.plist")):
        if not re.match(r"com\.(llmpowerhouse|macllp|dodfm|datamatter)\.", f.name):
            continue
        try:
            b = f.read_bytes()
            out.append({"Label": f.stem, **plistlib.loads(re.sub(rb"<!--.*?-->", b"", b, flags=re.S) if b.lstrip().startswith(b"<") else b)})
        except Exception:  # noqa: BLE001
            continue
    return out


def clock(folder: Path) -> list[dict]:
    """What the Mac starts by itself. Read from the installed LaunchAgents: name, time, script and log. No environment values."""
    out = []
    for p in agents(folder):
        args = [str(a) for a in p.get("ProgramArguments") or []]
        script = next((a for a in args if re.search(r"\.(py|sh|command)$", a)), " ".join(args[:4]))
        port = next((args[i + 1] for i, a in enumerate(args[:-1]) if a == "--port"), "")
        out.append({"label": p["Label"], "when": _when(p), "script": clean(script)[:200], "args": clean(" ".join(a for a in args[args.index(script) + 1:] if len(a) < 40))[:120] if script in args else "", "port": port, "log": p.get("StandardOutPath", "")})
    return out


def skills(harness: Path) -> list[dict]:
    out = []
    for home, on in (("skills", True), ("skills-off", False)):
        for f in sorted((harness / home).glob("*/SKILL.md")):
            t = f.read_text(errors="replace")
            m = re.match(r"^---\n(.*?)\n---\n(.*)$", t, re.S)
            meta = dict(re.findall(r"^(\w+):\s*(.*)$", m.group(1), re.M)) if m else {}
            out.append({"name": f.parent.name, "what": meta.get("description", ""), "stages": meta.get("stages", ""), "triggers": meta.get("triggers", ""), "always": meta.get("always", "").lower() == "true", "on": on, "text": (m.group(2) if m else t).strip()[:1200]})
    return out


def repos(ai: Path) -> list[dict]:
    out = []
    for home in ("git", "references", "projects", "apps"):
        for d in sorted((ai / home).glob("*")) if (ai / home).is_dir() else []:
            c = d / ".git/config"
            if not c.is_file():
                continue
            m = re.search(r"url\s*=\s*(\S+)", c.read_text(errors="replace"))
            u = re.sub(r"^git@github\.com:", "https://github.com/", m.group(1)) if m else ""
            u = re.sub(r"//[^/@]*@", "//", u).removesuffix(".git")
            note = _json(d / ".kh-repo.json", {}) or {}
            out.append({"name": d.name, "path": f"{home}/{d.name}", "url": u, "kind": "study copy" if home == "references" else "yours", "skills": note.get("skills", []), "licence": note.get("licence", ""), "at": note.get("at") or c.stat().st_mtime})
    return out


def tools(ai: Path) -> dict:
    h = ai / "apps/harness"
    c = _json(h / "contract.json", {}) or {}
    mcp = _json(ai / "apps/agent-server/mcp_servers.json", []) or []
    return {"python": c.get("python", ""), "packages": c.get("packages", []), "added": (_json(h / "added-libraries.json", {}) or {}).get("packages", []), "roles": c.get("roles", {}),
            "chat": (_json(ai / "apps/agent-server/model_roles.json", {}) or {}).get("roles", {}),
            "skills": skills(h), "repos": repos(ai), "mcp": [{"name": m.get("name"), "on": m.get("enabled", True)} for m in mcp if isinstance(m, dict)]}


def projects(workspace: Path) -> list[dict]:
    out = []
    root = Path(workspace) / "projects"
    for d in sorted(root.glob("*"), key=lambda d: -d.stat().st_mtime) if root.is_dir() else []:
        meta, plan, state = _json(d / "project.json", {}) or {}, _json(d / "plan.json"), _json(d / "state.json", {}) or {}
        if not meta:
            continue
        led = _rows(d / "ledger.jsonl") if (d / "ledger.jsonl").exists() else []
        done, ok = set(state.get("done", [])), (d / "approved").exists()
        last = next((r for r in reversed(led) if re.fullmatch(r"S\d+", str(r.get("stage")))), {})
        bad = last and last.get("stage") not in done and last.get("status") != "ran"
        st = (plan or {}).get("stages", [])
        rows = [{"id": s["id"], "script": s.get("script_name"), "what": str(s.get("purpose", ""))[:200],
                 "state": "done" if s["id"] in done else "failed" if bad and last.get("stage") == s["id"] else "next" if ok else "planned",
                 **({"out": Path(r["output"]).name, "bytes": r.get("bytes"), "seconds": r.get("seconds")} if (r := next((x for x in reversed(led) if x.get("stage") == s["id"] and x.get("output")), None)) else {})} for s in st]
        out.append({"name": d.name, "ask": str(meta.get("ask", ""))[:400], "data": meta.get("data", ""), "created": meta.get("created", ""), "at": max([d.stat().st_mtime] + [_ts(r.get("ts")) for r in led[-1:]]),
                    "status": "done" if st and len(done) >= len(st) else "planning" if not plan else "waiting" if not ok else "failed" if bad else "building", "why": clean(str(last.get("reason", "")))[:400] if bad else "", "stages": rows})
    return out[:12]


# ---------------------------------------------------------------- one list of everything that ran
JOBS = {"collect.source": ("Download a source", "_collector/collect.py"), "collect.daily": ("Download the daily feeds", "_collector/collect.py"), "fetch.large": ("Download the large files", "kh_fetch.py"),
        "sam.collect": ("Download SAM.gov", "_collector/sam_collect.py"), "usaspending.backfill": ("Download USAspending awards", "usaspending_collect.py"), "kb.sync": ("Read, cut and file new documents", "agent-server/kb_sync.py"),
        "eval.quiz": ("Quiz the agent", "nightly/agent_quiz.py"), "harness.ask": ("Write a spec", "harness/ask2script.py"), "harness.approve": ("Build and test a script", "harness/ask2script.py"), "train.adapter": ("Train an adapter", "kh_tune.py"),
        "train.exam": ("Sealed exam", "kh_tune.py"), "models.start": ("Start the models", "kh_services.py"), "raw.audit": ("Check the raw store", "raw_inventory.py"), "raw.inventory": ("Count the files", "knowledgehub_bridge.py"), "promote.raw": ("Move a folder into the library", "knowledgehub_bridge.py"),
        "library.add": ("Add a library", "kh_tools.py"), "library.remove": ("Remove a library", "kh_tools.py"), "repo.add": ("Copy a GitHub repo", "kh_tools.py"), "skill.add": ("Save a skill", "kh_tools.py"), "skill.switch": ("Switch a skill", "kh_tools.py"),
        "project.plan": ("Plan a project", "harness/ask2project.py"), "project.build": ("Build a project", "harness/ask2project.py"),
        "ref.build": ("Build the FMR master list", "kh_ref.py"), "ref.exam": ("FMR paragraph exam", "kh_ref.py"), "ref.prefer": ("Rank the FMR editions", "kh_ref.py"), "fact.draft": ("Draft gold facts", "kh_fact.py"), "fact.recheck": ("Check the gold facts", "kh_fact.py"), "fact.redo": ("Check the drafts again", "kh_fact.py"), "word.pdf": ("Make PDFs from Word papers", "kh_word.py"), "model.use": ("Put a trained add-on to work", "kh_switch.py"), "model.base": ("Back to the base model", "kh_switch.py"),
        "backup.check": ("Check the database copies", "kh_backup.py"), "backup.test": ("Test a restore", "kh_backup.py"), "guide.exam": ("Examine the guide", "kh_guide_exam.py"),
        "model.pull": ("Download a model", "kh_tools.py"), "model.try": ("Try a model", "kh_tools.py"), "kb.embed": ("Give cards their numbers", "nightly/embed_backfill.py"), "kb.cites": ("Link citations", "nightly/citations.py"), "kb.defines": ("Link definitions", "nightly/defines.py"),
        "books.load": ("Load the shipbuilding books", "kh_books.py"), "ocr.run": ("Read the scans", "kh_ocr.py"), "words.trial": ("Try the new word half", "kh_words.py"), "words.off": ("Back to the old word half", "kh_words.py"),
        "eval.search": ("Search exam", "nightly/retrieval_eval.py"), "eval.chat": ("Chat exam", "nightly/chat_eval.py"), "eval.claims": ("Check a sample of notes", "nightly/claim_fidelity.py"), "eval.code": ("Code exam", "harness/evals/run_bench.py"), "search.improve": ("The search tries a better way", "nightly/search_trial.py"), "notes.trial": ("Which notes may be read as facts", "nightly/notes_trial.py"),
        "site.translate": ("Translate into Chinese", "kh_zh.py"), "site.check": ("Check this site against the Mac", "kh_check.py")}
WORKER = {"harness.ask", "harness.approve", "project.plan", "project.build", "eval.code", "site.translate", "fact.draft", "fact.redo", "evolve.shift"}      # these load the largest model


def feed(ai: Path, workspace: Path, jobs: list[dict], flows: list[dict], nt: dict, pr: list[dict]) -> list[dict]:
    roles = (_json(ai / "apps/harness/contract.json", {}) or {}).get("roles", {})
    out = []
    seen = {j["id"] for j in jobs}
    old = [r for f in sorted((ai / "logs/hub-jobs").glob("2*.json"))[-60:] if (r := _json(f)) and r.get("id") not in seen]
    for j in jobs + old:
        if j.get("action") == "evolve.shift":                 # the engine has its own line, read from its log. The job that woke it is the same thing
            continue
        name, script = JOBS.get(j.get("action"), (j.get("action"), ""))
        p = j.get("params") or {}
        out.append({"id": j["id"], "at": j.get("started"), "end": j.get("finished"), "what": name, "of": clean(str(p.get("source") or p.get("path") or p.get("name") or p.get("package") or p.get("model") or p.get("repo") or p.get("run") or p.get("ask") or ""))[:160],
                    "by": "site", "script": script, "model": roles.get("worker", "") if j.get("action") in WORKER else "", "state": j.get("status"), "kind": "job"})
    for f in flows:
        out.append({"id": f["id"], "at": f.get("started"), "end": f.get("finished"), "what": f.get("mission"), "of": str(f.get("title") or "")[:160], "by": "evening" if f.get("auto") else "site", "script": "kh_flows.py",
                    "model": "mission", "state": f.get("status"), "why": str(f.get("why") or "")[:200], "kind": "flow"})
    own = {str(f.get("run") or "") for f in flows}
    for r in _rows(ai / "apps/harness/runs/runs.jsonl", 40_000)[-12:]:
        if r.get("run") not in own:
            t = _ts(r.get("ts"))
            out.append({"id": r.get("run"), "at": t - (r.get("seconds") or 0), "end": t, "what": "Ask to script", "of": str(r.get("ask", ""))[:160], "by": "mac", "script": "harness/ask2script.py", "model": r.get("worker", ""), "state": "done" if str(r.get("status", "")).startswith("delivered") else r.get("status"), "kind": "run"})
    st = starters(ai)
    now = time.time()
    for pat in ("*download*.log", "gap-fill*.log", "*backfill*.log", "fetch-large*.log", "sam-collect*.log", "sar-*.log"):
        for f in (ai / "logs").glob(pat):
            try:
                m = f.stat().st_mtime
                if now - m > 7 * 86400:
                    continue
                last = [x for x in _tail(f, 6000).splitlines() if x.strip()]
            except OSError:
                continue
            end = bool(last and re.search(r"\bDONE\b|\bdone\b|\bCOMPLETE\b", last[-1]))
            clocked = f.name.startswith("embed-")
            out.append({"id": f.stem, "at": m, "end": None if now - m < 900 and not end else m, "what": "Fill in passage numbers" if clocked else "Download", "of": f.name, "by": "clock" if clocked else "mac", "script": "nightly/embed_backfill.py" if clocked else st.get(f.name, ""),
                        "model": "qwen3-embedding:0.6b" if clocked else "", "state": "running" if now - m < 900 and not end and not clocked else "done" if end or clocked else "ended", "last": clean(last[-1])[:220] if last else "", "kind": "log"})
    for p in pr[:8]:
        out.append({"id": p["name"], "at": p["at"], "end": p["at"], "what": "Project", "of": p["name"], "by": "mac", "script": "harness/ask2project.py", "model": roles.get("worker", ""), "state": {"building": "stopped", "planning": "stopped"}.get(p["status"], p["status"]), "kind": "project"})
    if nt.get("at"):
        bad = [s["name"] for s in nt["steps"] if not s["ok"]]
        out.append({"id": "night", "at": nt["at"], "end": (nt.get("end") or {}).get("at"), "what": "Night shift", "of": f"{len(nt['steps'])} steps" + (f", {len(bad)} with an error" if bad else ""), "by": "clock", "script": "_collector/daily-cycle.sh", "model": "", "state": "running" if not nt.get("end") and now - nt["at"] < 8 * 3600 else "done" if (nt.get("end") or {}).get("ok") else "failed" if nt.get("end") else "stopped", "kind": "night"})
    out += engine(ai)
    # a project job and the project it works on are one line
    live = {o["of"] for o in out if o["kind"] == "job" and str(o["script"]).endswith("ask2project.py")}
    out = [o for o in out if not (o["kind"] == "project" and o["id"] in live)]
    return sorted(out, key=lambda o: (o["state"] != "running", -(o["at"] or 0)))[:80]


def plain_now(t: str) -> str:
    """What the engine does, without the number of the change. The number stands in the list of changes."""
    return re.sub(r"^e\d{4}-\d{6}-\w+(:| is)", lambda m: "One change:" if m[1] == ":" else "One change is", str(t or ""))


def engine(ai: Path) -> list[dict]:
    """The self-improvement engine and what runs beside it. The clock starts them, so no job of the site stands for them."""
    d, out = ai / "logs/evolve", []
    me = _json(d / "self.json", {}) or {}
    try:
        with open(d / "engine.lock", "a") as f:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); fcntl.flock(f, fcntl.LOCK_UN)
        on = False
    except BlockingIOError:
        on = True
    except OSError:
        return out
    log = d / "shift.log"
    if log.exists():
        last = next((x.strip() for x in reversed(_tail(log, 6000).splitlines()) if x.startswith("  ") or x.startswith("waiting")), "")
        out.append({"id": "engine", "at": log.stat().st_mtime, "end": None if on else log.stat().st_mtime, "what": "Self-improvement shift", "of": plain_now(me.get("now"))[:160] if on else str((me.get("ended") or {}).get("why") or "")[:160], "by": "clock", "script": "evolve/evolve.py", "model": (me.get("models") or {}).get("worker", ""), "state": "running" if on else "ended", "last": clean(last)[:220], "kind": "log"})
    st = ai / "data/ocr/state.json"; s = _json(st, {}) or {}
    if s.get("scans"):
        fresh = time.time() - st.stat().st_mtime < 1800 and s["read"] < s["scans"]
        out.append({"id": "scans", "at": st.stat().st_mtime, "end": None if fresh else st.stat().st_mtime, "what": "Read the scans", "of": f"{s['read']:,} of {s['scans']:,} scans", "by": "clock", "script": "kh_ocr.py", "model": "", "state": "running" if fresh else "done" if s["read"] >= s["scans"] else "ended", "last": "", "kind": "log"})
    return out


def learner(ai: Path) -> dict:
    m = re.findall(r"^\[scheduler ([\d-]+ [\d:]+)\]\s+corpus: stage=(\w+)[^\n]*?doc=(\S+?), ok=(\w+), atoms=(\d+)", _tail(ai / "logs/scheduler.log", 200_000), re.M)
    return {"at": _ts(m[-1][0]), "stage": m[-1][1], "doc": m[-1][2], "ok": m[-1][3] == "True", "notes": int(m[-1][4])}


def raw_store(ai: Path) -> dict:
    d = _json(ai / "logs/raw-inventory.json", {})
    return {"at": _ts(d["generated"]), **d["totals"], "domains": [{"path": str(x["path"]).split("/_raw/")[-1], "files": x["files"], "bytes": x["bytes"]} for x in d["domains"]][:12]}


def last_run(workspace: Path) -> dict:
    """The newest harness run that delivered: its files and its checks."""
    for d in sorted((p for p in Path(workspace).glob("2*") if (p / "evidence.json").exists()), reverse=True)[:40]:
        e = _json(d / "evidence.json", {}) or {}
        got = sorted(f.name for f in (d / "delivery").glob("*")) if (d / "delivery").is_dir() else []
        if got:
            ev = e.get("evidence") or []
            return {"run": d.name, "at": d.stat().st_mtime, "ask": (d / "ask.md").read_text(errors="replace")[:300] if (d / "ask.md").exists() else "", "files": got, "path": f"workspace/{d.name}/delivery", "passed": sum(bool(x.get("pass")) for x in ev if isinstance(x, dict)), "checks": len(ev)}
    return {}


def trace(ai, workspace, jobs, flows, agents) -> dict:
    ai, workspace = Path(ai), Path(workspace)
    out: dict = {"now": time.time()}
    def put(k, f):
        try:
            out[k] = f()
        except Exception:  # noqa: BLE001  (no record is an answer, and one bad file must not hide the rest)
            pass
    put("files", lambda: files(ai)); put("night", lambda: night(ai)); put("clock", lambda: clock(agents)); put("tools", lambda: tools(ai)); put("projects", lambda: projects(workspace))
    put("learner", lambda: learner(ai)); put("raw", lambda: raw_store(ai)); put("script", lambda: last_run(workspace)); put("paper", lambda: _json(ai / "logs/hub-lab/paper.json"))
    put("feed", lambda: feed(ai, workspace, jobs, flows, out.get("night") or {}, out.get("projects") or []))
    return out
