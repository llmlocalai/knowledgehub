#!/usr/bin/env python3
"""knowledgehub_bridge.py - the Mac side of KnowledgeHub. Stdlib only.

Listens on 127.0.0.1:8790 (expose it with Tailscale Funnel). Every request needs
`Authorization: Bearer <KH_BRIDGE_TOKEN>`. Only the actions in ACTIONS can run, each as a
fixed argv list (no shell). Parameters are validated before they reach argv.

  GET  /health            bridge + host status
  GET  /inventory         raw and live file counts by domain (cached 5 min)
  GET  /sources           collector registry with per-source health
  GET  /jobs/<id>         status + last 200 log lines
  GET  /logs, /logs/<name>  known logs, tail of one
  GET  /downloads         in-progress downloads with progress, last line of each log
  GET  /models            Ollama installed + loaded models, mlx server, harness roles
  POST /jobs              {"action": "...", "params": {...}} -> {"id": ...}
  POST /jobs/<id>/cancel  stop a job this bridge started
  GET  /flows, /flows/<id>?since=N   missions run by kh_flows.py
  POST /flows             {"mission": "...", "params": {...}, "rounds": 2, "extra": []}
  POST /flows/<id>/signal {"signal": "approve|send_back|pause|resume|stop", "note": "..."}
  GET  /runs, /runs/<id>  harness runs: which wait for approval, the spec, the result
  GET  /lab               solutions, tuning rows, playbook, coach tickets
  GET  /solutions/<id>    one solution with its fact ledger
  POST /playbook          {"id": "r1", "on": false}   POST /autopilot {"on": true, "hour": 21}   POST /coach {"flow": "...", "note": "..."}
  GET  /scores            harness and mission results over time
  POST /sync              {"actions": [{"key", "kind", "body"}], "flow": {"id", "since"}, "jobs": [ids], "want": [parts]}
                          one grouped push and pull: runs the waiting actions, then returns the state of everything
  POST /search            {"mode": "kb"|"claims", "collection": "DOD-FM", "query": "..."} (read-only)
"""
from __future__ import annotations

import fcntl, hashlib, hmac, json, os, re, shutil, signal, subprocess, sys, threading, time, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kh_atlas  # noqa: E402
import kh_catalog, kh_coach, kh_follow_view, kh_graph, kh_ideas, kh_loop, kh_mind, kh_news
import kh_case  # noqa: E402
import kh_self  # noqa: E402
import kh_conductor  # noqa: E402
import kh_flows  # noqa: E402
import kh_risk  # noqa: E402
import kh_lab  # noqa: E402
import kh_fact  # noqa: E402
import kh_guide  # noqa: E402
import kh_identity  # noqa: E402
import kh_key  # noqa: E402
import kh_owner  # noqa: E402
import kh_ref  # noqa: E402
import kh_setup  # noqa: E402
import kh_signs  # noqa: E402
import kh_tasks  # noqa: E402
import kh_trace  # noqa: E402
import kh_zh  # noqa: E402

AI = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA"))
BANK = AI / "knowledge-bank/DOD-FM-Knowledge-Bank"
RAW = BANK / "_raw"
COLL = BANK / "_collector"
AGENT = AI / "apps/agent-server"
HARNESS = AI / "apps/harness"
VENV_PY = AGENT / "venv/bin/python3"
PY = str(VENV_PY) if VENV_PY.exists() else "/usr/bin/python3"
SYS_PY = "/usr/bin/python3"
JOBLOG = AI / "logs/hub-jobs"
TOKEN = os.environ.get("KH_BRIDGE_TOKEN", "")
PORT = int(os.environ.get("KH_BRIDGE_PORT", "8790"))
MAX_RUNNING = 3

LOGDIR = AI / "logs"
LOGS = {"collector": LOGDIR / "collector.log", "daily": LOGDIR / "daily-cycle.log", "engine": LOGDIR / "evolve/shift.log", "scans": LOGDIR / "evolve/know-scans.log"}
LOG_DAYS, LOG_BUSY = 7, 900   # a download log is listed for a week, and counts as running for 15 minutes after its last line


def logs() -> dict[str, Path]:
    """The two standing logs and every download log written to in the last week, newest first."""
    found = []
    for pat in ("*download*.log", "gap-fill*.log", "*backfill*.log", "fetch-large*.log", "sam-collect*.log", "sar-*.log"):
        for f in LOGDIR.glob(pat):
            name = re.sub(r"[^a-z0-9]+", "-", f.stem.lower()).strip("-")[:40]
            try:
                age = time.time() - f.stat().st_mtime
            except OSError:
                continue
            if age < LOG_DAYS * 86400 and len(name) > 1 and not name.startswith("embed"):
                found.append((age, name, f))
    return {**{k: v for k, v in LOGS.items() if v.exists()}, **{n: f for _, n, f in sorted(found, key=lambda x: x[0])[:14]}}


JOBS: dict[str, dict] = {}
PROCS: dict[str, subprocess.Popen] = {}
CANCELLED: set[str] = set()
LOCK = threading.Lock()


def _where(x: dict) -> str:
    """The web address a source is read from, without keys."""
    for k in ("index_url", "urls", "feeds", "patterns", "pages"):
        v = x.get(k)
        v = v[0] if isinstance(v, list) and v else v
        v = v.get("url") or v.get("pattern") if isinstance(v, dict) else v
        if isinstance(v, str) and v.startswith("http"):
            return kh_trace.link(v)[:200]
    return {"govinfo_search": "https://www.govinfo.gov", "federal_register": "https://www.federalregister.gov", "everycrs": "https://www.everycrsreport.com"}.get(x.get("method"), "")


def sources() -> list[dict]:
    s = json.loads((COLL / "sources.json").read_text())
    try:
        st = json.loads((COLL / "state.json").read_text()).get("sources", {})
    except Exception:
        st = {}
    out = []
    for x in s["sources"]:
        h = st.get(x["id"], {})
        out.append({"id": x["id"], "title": x["title"], "dest": x["dest"], "method": x["method"], "cadence": x.get("cadence"),
                    "manual": bool(x.get("manual_only")), "raw": x["dest"].startswith("_raw/"), "health": h.get("health"),
                    "last_run": h.get("last_run"), "total_files": h.get("total_files"), "why": str(x.get("why") or "")[:260], "tier": x.get("tier"),
                    "where": _where(x), "reason": str(x.get("manual_reason") or x.get("review_reason") or "")[:240]})
    return out


_inv_cache: dict = {"t": 0, "v": None}


def inventory(fresh=False) -> dict:
    if not fresh and time.time() - _inv_cache["t"] < 300 and _inv_cache["v"]:
        return _inv_cache["v"]
    def walk(root: Path, depth: int):
        acc: dict[str, list[int]] = {}
        for d, dn, fn in os.walk(root):
            dn[:] = [x for x in dn if not x.startswith(".") and x not in ("_collector", "__pycache__", "hermesagentwork", "_archive", "_raw")]
            rel = Path(d).relative_to(root).parts
            if not rel:
                continue
            k = "/".join(rel[:depth])
            for f in fn:
                if f.startswith("."):
                    continue
                try:
                    a = acc.setdefault(k, [0, 0]); a[0] += 1; a[1] += os.path.getsize(os.path.join(d, f))
                except OSError:
                    pass
        return [{"path": k, "files": v[0], "bytes": v[1]} for k, v in sorted(acc.items())]
    v = {"raw": walk(RAW, 2), "live": walk(BANK, 1), "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    _inv_cache.update(t=time.time(), v=v)
    return v


# ---------------------------------------------------------------- actions
class Bad(Exception):
    pass


def _source_id(p):
    sid = str(p.get("source", ""))
    ok = {s["id"]: s for s in sources()}
    if sid not in ok:
        raise Bad("unknown source id")
    if ok[sid]["manual"]:
        raise Bad("that source is manual_only")
    return sid


def _minutes(p):
    try:
        m = float(p.get("minutes", 10))
    except Exception:
        raise Bad("minutes must be a number")
    return str(max(1, min(120, m)))


def _ask(p):
    a = str(p.get("ask", "")).strip()
    if not 10 <= len(a) <= 8000:      # a mission adds the owner's notes to an ask of 2000
        raise Bad("ask must be 10-8000 characters")
    return a


def _run_id(p):
    r = str(p.get("run", ""))
    if not re.fullmatch(r"\d{8}-\d{6}-[a-z0-9-]{1,80}", r):
        raise Bad("bad run id")
    return r


def _raw_path(p):
    rel = str(p.get("path", "")).strip("/")
    if not re.fullmatch(r"\d\d-[A-Za-z0-9-]+(/[A-Za-z0-9._ ()-]+)*", rel) or ".." in rel:
        raise Bad("path must be a raw domain path like 01-Regulations/Treasury-CARS")
    src = RAW / rel
    if not src.exists():
        raise Bad("raw path not found")
    return rel


LAB = AI / "logs/hub-lab"


def _base_model() -> str:
    try:
        return str(json.loads((HARNESS / "contract.json").read_text())["roles"]["specialist"])
    except Exception:
        return ""


def _tune_dirs(p):
    f = str(p.get("flow", ""))
    if not kh_flows.ID.fullmatch(f) or not (LAB / "data" / f / "train.jsonl").exists():
        raise Bad("training starts from a tuning mission")
    return [str(LAB / "data" / f), str(LAB / "adapters" / f)]


def _package(p):
    s = str(p.get("package", "")).strip()
    if not kh_tools_pkg.fullmatch(s):
        raise Bad("a library is a name such as openpyxl, or name==version")
    return s


def _repo(p):
    s = re.sub(r"^https://github\.com/", "", str(p.get("repo", "")).strip()).strip("/").removesuffix(".git")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9._-]{1,100}", s) or ".." in s:
        raise Bad("give the repo as owner/name, or its github.com address")
    return s


def _skill_name(p):
    s = str(p.get("name", "")).strip().lower()
    if not re.fullmatch(r"[a-z][a-z0-9-]{2,39}", s):
        raise Bad("a skill name is 3 to 40 small letters, digits and hyphens")
    return s


def _skill_file(p):
    """The checked skill, put in a file for the job. Its text reaches the model only, never a shell."""
    one = lambda k, n: re.sub(r"\s+", " ", str(p.get(k, ""))).strip()[:n]
    body = str(p.get("body", "")).replace("\r", "").strip()
    if not 20 <= len(body) <= 4000:
        raise Bad("write the skill in 20 to 4000 characters")
    if body.startswith("---"):
        raise Bad("leave out the --- header, the form writes it")
    what = one("what", 200)
    if len(what) < 5:
        raise Bad("say in one line what the skill is for")
    s = {"name": _skill_name(p), "what": what, "triggers": ", ".join(x for x in re.findall(r"[a-z0-9][a-z0-9 .-]{1,30}", one("triggers", 200).lower())), "stages": ["spec", "build"], "body": body}
    f = LAB / "skill-in" / f"{s['name']}.json"
    f.parent.mkdir(parents=True, exist_ok=True); f.write_text(json.dumps(s))
    return str(f)


def _project(p):
    s = str(p.get("name", "")).strip().lower()
    if not re.fullmatch(r"[a-z][a-z0-9-]{2,39}", s):
        raise Bad("a project name is 3 to 40 small letters, digits and hyphens")
    return s


def _new_project(p):
    n = _project(p)
    if (WORK / "projects" / n / "project.json").exists():
        raise Bad("a project with that name exists")
    rel = str(p.get("data", "")).strip("/")
    root = BANK.resolve()
    d = (root / rel).resolve()
    if ".." in rel or not d.is_relative_to(root) or not re.match(r"(_raw/)?\d\d-", str(d.relative_to(root))) or not d.is_dir():
        raise Bad("pick a folder of the raw store or the library")
    return ["--name", n, "--ask", _ask(p), "--data", str(d)]


def _old_project(p):
    n = _project(p)
    if not (WORK / "projects" / n / "plan.json").exists():
        raise Bad("that project has no plan yet")
    return n


HERE = Path(__file__).resolve().parent
WORK = Path(os.environ.get("HARNESS_WORKSPACE", AI / "workspace"))
kh_tools_pkg = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,60}(==[A-Za-z0-9.+!_-]{1,30})?")
TOOLS = str(HERE / "kh_tools.py")
ONE = {"books.load": "books", "ocr.run": "ocr", "words.trial": "words", "words.off": "words", "library.add": "tools", "library.remove": "tools", "skill.add": "tools", "skill.switch": "tools", "project.plan": "project", "project.build": "project", "ref.build": "ref", "ref.prefer": "ref", "ref.exam": "ref", "fact.draft": "ref", "fact.redo": "ref", "model.use": "switch", "model.base": "switch", "fact.recheck": "ref", "model.pull": "model", "kb.embed": "kb", "kb.cites": "kb", "kb.defines": "kb", "eval.search": "eval", "eval.chat": "eval", "eval.claims": "eval", "eval.quiz": "eval", "eval.code": "eval", "search.improve": "eval", "notes.trial": "eval", "site.translate": "zh", "site.check": "site", "evolve.shift": "evolve", "key.prepare": "key"}   # only one job of a group at a time

def _won(p):
    f = str(p.get("flow", ""))
    if not kh_flows.ID.fullmatch(f) or not (LAB / "adapters" / f).is_dir():
        raise Bad("pick a trained add-on on the page Tuning")
    return f


def _paras(p):
    ids = [int(x) for x in list(p.get("ids") or [])[:12] if str(x).isdigit()]
    if not ids:
        raise Bad("pick at least one paragraph of the master list")
    return ",".join(map(str, ids))


def _tag(p):
    s = str(p.get("model", "")).strip()
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{1,60}(/[a-z0-9._-]{1,60})?(:[A-Za-z0-9._-]{1,60})?", s):
        raise Bad("a model is a name from ollama.com/library, such as qwen3:4b")
    return s


def _question(p):
    q = str(p.get("ask", "")).strip()
    if not 3 <= len(q) <= 600 or q.startswith("-"):
        raise Bad("type a question")
    return q


NIGHTLY = AGENT / "nightly"
USA_FYS = [a for fy in range(2008, 2021) for a in ("--fy", str(fy))]

ACTIONS = {
    "collect.source": lambda p: ([SYS_PY, str(COLL / "collect.py"), "--only", _source_id(p), "--force"], BANK),
    "collect.daily": lambda p: ([SYS_PY, str(COLL / "collect.py"), "--cadence", "daily"], BANK),
    "fetch.large": lambda p: ([SYS_PY, str(HERE / "kh_fetch.py")], BANK),
    "sam.collect": lambda p: ([SYS_PY, str(COLL / "sam_collect.py")], BANK),
    "usaspending.backfill": lambda p: ([SYS_PY, str(BANK / "usaspending_collect.py"), "--base", str(RAW / "04-Reference-Data/USAspending"), "--only", "awards", *USA_FYS], BANK),
    "kb.sync": lambda p: ([PY, str(AGENT / "kb_sync.py"), "--max-minutes", _minutes(p)], AGENT),
    "eval.quiz": lambda p: ([PY, str(AGENT / "nightly/agent_quiz.py"), "--write"], AGENT),
    "harness.ask": lambda p: ([PY, str(HARNESS / "ask2script.py"), "--ask", _ask(p)], HARNESS),
    "harness.approve": lambda p: ([PY, str(HARNESS / "ask2script.py"), "--run", _run_id(p), "--approve"], HARNESS),
    "train.adapter": lambda p: ([PY, str(Path(__file__).resolve().parent / "kh_tune.py"), "train", *_tune_dirs(p), _base_model(), str(max(50, min(3000, int(p.get("iters", 600)))))], AI),
    "train.exam": lambda p: ([PY, str(Path(__file__).resolve().parent / "kh_tune.py"), "exam", *_tune_dirs(p), _base_model()], AI),
    # turn the model services on; works with the screen locked
    "models.start": lambda p: ([SYS_PY, str(Path(__file__).resolve().parent / "kh_services.py")], AI),
    # the code agent's toolbox, and projects of several scripts
    "library.add": lambda p: ([PY, TOOLS, "library", "add", _package(p)], AI),
    "library.remove": lambda p: ([PY, TOOLS, "library", "remove", _package(p)], AI),
    "repo.add": lambda p: ([PY, TOOLS, "repo", "add", _repo(p)], AI),
    "skill.add": lambda p: ([PY, TOOLS, "skill", "add", _skill_file(p)], AI),
    "skill.switch": lambda p: ([PY, TOOLS, "skill", "on" if p.get("on") else "off", _skill_name(p)], AI),
    "project.plan": lambda p: ([PY, str(HARNESS / "ask2project.py"), *_new_project(p)], HARNESS),
    "project.build": lambda p: ([PY, str(HARNESS / "ask2project.py"), "--name", _old_project(p), "--approve"], HARNESS),
    # reference based truth: the master list and the gold facts
    "ref.build": lambda p: ([PY, str(HERE / "kh_ref.py"), "build", p.get("which") if p.get("which") in ("current", "older", "all") else "all"], AI),
    "ref.exam": lambda p: ([PY, str(HERE / "kh_ref.py"), "exam", "40"], AGENT),
    "ref.prefer": lambda p: ([PY, str(HERE / "kh_ref.py"), "prefer", "on" if p.get("on") else "off"], AI),
    "fact.draft": lambda p: ([PY, str(HERE / "kh_fact.py"), "draft", _paras(p)], AI),
    "fact.redo": lambda p: ([PY, str(HERE / "kh_fact.py"), "redo"], AI),
    "word.pdf": lambda p: ([PY, str(HERE / "kh_word.py"), "make"], AI),
    "model.use": lambda p: ([PY, str(HERE / "kh_switch.py"), "use", _won(p)], AI),
    "model.base": lambda p: ([PY, str(HERE / "kh_switch.py"), "base"], AI),
    "guide.exam": lambda p: ([PY, str(HERE / "kh_guide_exam.py")], AI),
    "fact.recheck": lambda p: ([PY, str(HERE / "kh_fact.py"), "recheck"], AI),
    # one button for each step of a build that ran only at night before
    "model.pull": lambda p: ([SYS_PY, TOOLS, "model", "pull", _tag(p)], AI),
    "model.try": lambda p: ([SYS_PY, TOOLS, "model", "try", _tag(p), _question(p)], AI),
    "kb.embed": lambda p: ([PY, str(NIGHTLY / "embed_backfill.py"), "--collection", "DOD-FM", "--max", "20000"], AGENT),
    "kb.cites": lambda p: ([PY, str(NIGHTLY / "citations.py"), "--index"], AGENT),
    "kb.defines": lambda p: ([PY, str(NIGHTLY / "defines.py"), "--index"], AGENT),
    # knowledge that proves itself: books with their tables, scans, and the word half of search
    "books.load": lambda p: ([PY, str(HERE / "kh_books.py"), "load"], AI),
    "ocr.run": lambda p: ([PY, str(HERE / "kh_ocr.py"), "run", _minutes(p)], AI),
    "words.trial": lambda p: ([PY, str(HERE / "kh_words.py"), "trial"], AI),
    "words.off": lambda p: ([PY, str(HERE / "kh_words.py"), "off"], AI),
    "eval.search": lambda p: ([PY, str(HERE / "kh_exam.py")], AGENT),
    "eval.chat": lambda p: ([PY, str(NIGHTLY / "chat_eval.py"), "--reps", "1"], AGENT),
    "eval.claims": lambda p: ([PY, str(NIGHTLY / "claim_fidelity.py"), "--n", "40"], AGENT),
    # the search and the notes improve themselves: one step each, tried on practice questions, proved on sealed ones, taken back when it does not hold
    "search.improve": lambda p: ([PY, str(NIGHTLY / "search_trial.py"), "--auto"], AGENT),
    "notes.trial": lambda p: ([PY, str(NIGHTLY / "notes_trial.py")], AGENT),
    "eval.code": lambda p: ([PY, str(HARNESS / "evals/run_bench.py"), "--label", "hub", "--tasks", "t01"], HARNESS),
    # the owner's part: find the pages of the answer key, and one shift of the self-improvement engine
    "key.prepare": lambda p: ([PY, str(HERE / "kh_key.py"), "prepare"], AI),
    "evolve.shift": lambda p: (["/usr/bin/caffeinate", "-i", PY, "-u", str(AI / "apps/evolve/evolve.py"), "wake", "--minutes", str(max(30, min(400, int(float(p.get("minutes", 120))))))], AI / "apps/evolve"),
    # the site itself: its Chinese, and whether it tells the truth about this Mac
    "site.translate": lambda p: ([PY, str(HERE / "kh_zh.py"), *(["--all", str(AI / "git/knowledgehub/public/foundry-app/zh-keys.json")] if p.get("all") else [])], AI),
    "brain.build": lambda p: ([PY, str(HERE / "kh_brain.py"), "build"], AI),
    "site.check": lambda p: ([PY, str(HERE / "kh_check.py")], AI),
    # the copies: is there one on another disk, and does it open
    "backup.check": lambda p: ([SYS_PY, str(HERE / "kh_backup.py"), "check"], AI),
    "backup.test": lambda p: ([SYS_PY, str(HERE / "kh_backup.py"), "test"], AI),
    # internal (run in a thread, logged like the others)
    "raw.audit": lambda p: ([SYS_PY, str(Path(__file__).resolve().parent / "raw_inventory.py"), *(["--full"] if p.get("full") else [])], AI),
    "raw.inventory": "internal",
    "promote.raw": "internal",
}


def _internal(job, action, params, log):
    if action == "raw.inventory":
        v = inventory(fresh=True)
        for r in v["raw"]:
            log.write(f"{r['path']:70s} {r['files']:8d} files {r['bytes']/1e9:8.2f} GB\n")
        return 0
    if action == "promote.raw":
        rel = _raw_path(params)
        src, dst = RAW / rel, BANK / rel
        n = skipped = 0
        items = [src] if src.is_file() else [Path(d) / f for d, _, fs in os.walk(src) for f in fs if not f.startswith(".")]
        for f in items:
            target = dst if src.is_file() else dst / f.relative_to(src)
            if target.exists():
                skipped += 1
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, target)
            n += 1
            if n % 100 == 0:
                log.write(f"  copied {n}\n"); log.flush()
        log.write(f"promoted {rel}: copied {n}, skipped {skipped} already present. Next kb_sync will extract them.\n")
        return 0
    return 1


def _finish(job: dict, rc: int) -> None:
    """Mark a job done or failed and keep a small record next to its log, so the result
    survives a bridge restart (JOBS lives in memory only)."""
    job.update(status="cancelled" if job["id"] in CANCELLED else "done" if rc == 0 else "failed", rc=rc, finished=time.time())
    PROCS.pop(job["id"], None)
    try:
        (JOBLOG / f"{job['id']}.json").write_text(json.dumps({k: v for k, v in job.items() if k != "log"}))
    except OSError:
        pass


def collector_busy() -> bool:
    """True while another collect.py run holds the collector lock."""
    try:
        with open(COLL / ".collect.lock", "a") as f:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(f, fcntl.LOCK_UN)
        return False
    except BlockingIOError:
        return True
    except OSError:
        return False


def job_view(jid: str) -> dict | None:
    j = JOBS.get(jid)
    if j:
        out = {**{k: v for k, v in j.items() if k != "log"}, "tail": tail(Path(j["log"]))}
        if j["status"] == "running" and not out["tail"] and j["action"].startswith("collect") and collector_busy():
            out["waiting"] = "collector lock is held by another run; this job starts when it is released"
        return out
    rec, log = JOBLOG / f"{jid}.json", JOBLOG / f"{jid}.log"
    if rec.exists():
        try:
            return {**json.loads(rec.read_text()), "tail": tail(log)}
        except (OSError, ValueError):
            pass
    if log.exists():
        # Started by an earlier bridge process that was restarted before the job ended.
        return {"id": jid, "status": "lost", "tail": tail(log) + ["lost: the bridge restarted while this job ran; check the log above"]}
    return None


def start_job(action: str, params: dict) -> dict:
    if action not in ACTIONS:
        raise Bad("action not allowed")
    with LOCK:
        if sum(1 for j in JOBS.values() if j["status"] == "running") >= MAX_RUNNING:
            raise Bad(f"{MAX_RUNNING} jobs already running")
        if ONE.get(action) and any(j["status"] == "running" and ONE.get(j["action"]) == ONE[action] for j in JOBS.values()):
            raise Bad("one like it is still running. Start this when it is done")
    jid = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
    JOBLOG.mkdir(parents=True, exist_ok=True)
    path = JOBLOG / f"{jid}.log"
    spec = ACTIONS[action]
    job = {"id": jid, "action": action, "params": params, "status": "running", "started": time.time(), "log": str(path), "rc": None}
    if spec == "internal":
        _internal_check = {"promote.raw": _raw_path}.get(action)
        if _internal_check:
            _internal_check(params)
        job["cmd"] = action
        def runner():
            with open(path, "w") as log:
                try:
                    rc = _internal(job, action, params, log)
                except Exception as e:  # noqa: BLE001
                    log.write(f"ERROR {e}\n"); rc = 1
            _finish(job, rc)
        threading.Thread(target=runner, daemon=True).start()
    else:
        argv, cwd = spec(params)
        job["cmd"] = " ".join(a if len(a) < 80 else a[:77] + "..." for a in argv[1:])
        log = open(path, "w")
        try:
            proc = subprocess.Popen(argv, cwd=cwd, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True,
                                    env={**os.environ, "PYTHONUNBUFFERED": "1"})
        except OSError as e:
            log.close()
            raise Bad(f"could not start {Path(argv[1]).name}: {e}") from e
        PROCS[jid] = proc
        def waiter():
            rc = proc.wait(); log.close()
            _finish(job, rc)
        threading.Thread(target=waiter, daemon=True).start()
    with LOCK:
        JOBS[jid] = job
    return job


def cancel_job(jid: str) -> bool:
    """Stop a job this bridge started: the whole process group, asked first, ended after 10 seconds."""
    p = PROCS.get(jid)
    if not p or p.poll() is not None:
        return False
    CANCELLED.add(jid)
    try:
        os.killpg(p.pid, signal.SIGTERM)
    except OSError:
        return False
    def hard():
        try:
            p.wait(10)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except OSError:
                pass
    threading.Thread(target=hard, daemon=True).start()
    return True


def tail(path: Path, n: int = 200) -> list[str]:
    try:
        with open(path, "rb") as f:
            f.seek(0, 2); size = f.tell(); f.seek(max(0, size - 64000))
            return [kh_trace.clean(l.replace("\r", "")) for l in f.read().decode("utf-8", "replace").splitlines()[-n:]]
    except OSError:
        return []


EXPECTED = {"usaspending-db_20261206.zip": 189_551_380_234, "usaspending-db-subset_20261206.zip": 89_813_965_197}  # Content-Length, 2026-12-19


def downloads() -> dict:
    """Files still being written (.part, curl targets) and how far along they are."""
    items = []
    dbdir = RAW / "04-Reference-Data/USAspending/Database-Download"
    for f in sorted(dbdir.glob("*.zip")) if dbdir.exists() else []:
        st = f.stat(); exp = EXPECTED.get(f.name)
        items.append({"name": f.name, "bytes": st.st_size, "expected": exp, "modified": st.st_mtime,
                      "active": time.time() - st.st_mtime < 120})
    for f in RAW.rglob("*.part"):
        st = f.stat()
        items.append({"name": str(f.relative_to(RAW)), "bytes": st.st_size, "expected": None, "modified": st.st_mtime,
                      "active": time.time() - st.st_mtime < 120})
    lg = {k: {"modified": v.stat().st_mtime, "last": (tail(v, 1) or [""])[0][:200],
              "active": k != "daily" and time.time() - v.stat().st_mtime < LOG_BUSY and not re.search(r"=== done|=== DONE|^DONE ", (tail(v, 1) or [""])[0])} for k, v in logs().items()}
    return {"items": items, "logs": lg, "free_gb": round(shutil.disk_usage(AI).free / 1e9)}


def stay_awake() -> bool:
    """Keep the Mac from idle sleep while the bridge runs, so the site and missions answer with the
    screen locked. The display may still turn off. caffeinate ends when this process ends."""
    try:
        subprocess.Popen(["/usr/bin/caffeinate", "-i", "-s", "-w", str(os.getpid())], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except OSError:
        return False


def models() -> dict:
    import urllib.request
    out = {"ollama": {}, "mlx": None}
    for k, path in (("installed", "/api/tags"), ("loaded", "/api/ps")):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:11434{path}", timeout=4) as r:
                d = json.loads(r.read())
            out["ollama"][k] = [{"name": m.get("name"), "size": m.get("size"), "vram": m.get("size_vram"),
                                 "family": (m.get("details") or {}).get("family"),
                                 "params": (m.get("details") or {}).get("parameter_size"),
                                 "quant": (m.get("details") or {}).get("quantization_level"),
                                 "expires": m.get("expires_at")} for m in d.get("models", [])]
        except Exception as e:  # noqa: BLE001
            out["ollama"][k + "_error"] = str(e)
    try:
        with urllib.request.urlopen("http://127.0.0.1:8082/v1/models", timeout=4) as r:
            out["mlx"] = json.loads(r.read())
    except Exception as e:  # noqa: BLE001
        out["mlx_error"] = str(e)
    try:
        out["contract_roles"] = json.loads((HARNESS / "contract.json").read_text()).get("roles")
    except Exception:
        pass
    return out


def search(body: dict) -> dict:
    mode = "claims" if body.get("mode") == "claims" else "kb"
    coll = str(body.get("collection", "DOD-FM"))
    if coll not in ("DOD-FM", "K12"):
        raise Bad("collection must be DOD-FM or K12")
    q = str(body.get("query", "")).strip()
    if not 3 <= len(q) <= 500:
        raise Bad("query must be 3-500 characters")
    helper = Path(__file__).resolve().parent / "kh_search.py"
    r = subprocess.run([PY, str(helper), mode, coll, q], cwd=AGENT, capture_output=True, text=True, timeout=90,
                       env={**os.environ, "KH_AGENT": str(AGENT), **kh_ref.search_env()})
    try:
        out = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return {"error": (r.stderr or r.stdout)[-600:]}
    if mode == "kb" and coll == "DOD-FM" and not out.get("error"):   # what is settled comes first: an approved fact, and the paragraph a question names
        try:
            out["results"] = kh_fact.cards(q) + kh_ref.cards(q) + (out.get("results") or [])
        except Exception:  # noqa: BLE001  (the library's own answer must not depend on these)
            pass
    return out


def books() -> dict | None:
    """What was learned about Files A, B and C (kh_ledger.py), for the page Knows."""
    try:
        k = json.loads((LAB / "tables-state.json").read_text()).get("ledger") or {}
        return {"at": k.get("at"), "proof": (k.get("proof") or {}).get("text", ""), "state": (k.get("proof") or {}).get("state", ""), "lines": [{"text": x["text"], "ok": x["ok"]} for x in k.get("lines") or []][:60], "new": k.get("new") or []}
    except (OSError, ValueError, KeyError):
        return None


TRACED = {"at": 0.0, "said": ""}


def patrol() -> dict:
    """One round of following a program through the files (kh_follow.py), with nobody asking. The subjects of the missions come first, then the programs that stand in the award file."""
    TRACED["at"] = time.time(); W = FLOWS.atlas; subs = []
    for w in W.worlds.values() if W else []:
        subs += [{"names": x["names"], "accounts": x.get("accounts") or [], "pages": kh_graph.leads(x["names"])} for x in w["subjects"]]
        subs += [{"names": x["names"][:1]} for i, x in W.know(w["id"])["subjects"].items() if x.get("names") and i not in {y["id"] for y in w["subjects"]}]
    r = tables({"subjects": subs[:40]}, "patrol", tool="kh_follow.py", wait=2400); TRACED["said"] = r.get("error") or r.get("text", "")
    y = tables({"subjects": subs[:40]}, "patrol", tool="kh_line.py", wait=1200)      # then the line of accounting of the program whose turn it is
    i = tables({}, "run", "1200", tool="kh_ideas.py", wait=2400)                     # its own ideas: what is held and unused, tried against gold, kept when it proves itself. Before the onion, which uses it
    g = tables({"subjects": subs[:40]}, "patrol", tool="kh_peel.py", wait=2400)     # the gold table takes in new papers, and the program whose turn it is is peeled against it
    k = tables({}, "build", tool="kh_graph.py", wait=600)                            # what is proven now becomes links
    if r.get("rest") and any(not x.get("rest") and not x.get("error") for x in (y, g, i)):
        r["rest"] = False
    TRACED["said"] = " ".join(str(x.get("error") or x.get("text", "")) for x in (r, y, i, g, k))[:1800]
    (LAB / "follow").mkdir(parents=True, exist_ok=True)
    with open(LAB / "follow/rounds.jsonl", "a", encoding="utf-8") as h:
        bad = {n: str(x["error"])[:300] for n, x in (("kh_follow.py", r), ("kh_line.py", y), ("kh_ideas.py", i), ("kh_peel.py", g), ("kh_graph.py", k)) if x.get("error")}      # a step that failed is written down. The graph had failed for two days and nobody was told
        h.write(json.dumps({"at": time.time(), **{k: r.get(k) for k in ("id", "text", "error", "papers", "rest", "seconds")}, "failed": bad}, ensure_ascii=False) + "\n")
    try: kh_coach.sweep()                                                            # a ticket whose cause is gone is closed with its proof
    except Exception as e: print(f"sweep of the tickets: {type(e).__name__}: {e}", flush=True)  # noqa: BLE001,E701
    return {**r, "ok": not r.get("error")}


def waiting_for_owner() -> tuple[dict, int]:
    with FLOWS.cv:
        ws = [s["params"].get("solution", "") for s in FLOWS.mem.values() if s["status"] == "waiting"]
    return {i: ws.count(i) for i in ws if i}, len(ws)


def pick_work(start=True) -> dict:
    """The framework chooses its own next problem (kh_self.py) and starts it. Reading only: what it finds waits for the owner's yes, the next run goes on without it."""
    S = kh_self.Self(LAB); sols = FLOWS.solutions(); w, n = waiting_for_owner(); led = {x["id"]: kh_case.kh_tie.tie(json.loads(json.dumps(FLOWS._get(f"ledgers/{x['id']}.json", []))))["breaks"][:3] for x in sols if x.get("breaks")}
    names, hold = FLOWS.names_fn() if FLOWS.names_fn else [], []
    for W in FLOWS.atlas.worlds.values() if FLOWS.atlas and names else []:
        c = {}
        for f in names:
            k = FLOWS.atlas.kind(W, f)
            if k:
                c[k["id"]] = c.get(k["id"], 0) + 1
        hold += [{"name": r["name"], "paths": r["paths"], "n": c.get(r["id"], 0)} for r in W["records"]]
    Z = kh_ideas.load(LAB / "ideas.json", {}).get("finds") or []      # what its own ideas brought to light is a problem like any other, and nobody had to give it
    if Z: led["own ideas"] = [{"text": f["what"]} for f in Z[:3]]
    ask = (kh_mind.load(LAB / "mind/mind.json", {}).get("questions") or [])[:12]      # what its own lessons left open goes first: nobody had to ask it
    if ask: led = {"own questions": [{"key": x["key"], "text": x["ask"], "about": x["about"], "search": x["search"]} for x in ask], **led}
    due = kh_mind.load(LAB / "asks-state.json", {}).get("owed") or []      # what the owner asked for and what is measured as not done stands before everything else (kh_ask.py)
    if due: led = {"asks of the owner": due, **led}
    for i, was, now in kh_case.recount(LAB / "case"):      # a case that was closed under the old measure is measured again
        S.log("measured again", id=i, was=was, now=now)
    if sum(r["at"] > time.time() - 86400 for r in S.s["runs"]) >= 4:      # four of its own runs a day: the engine and the learner need the models too
        return {"do": "follow", "id": "", "why": "four runs of its own today are enough"}
    x = S.choose(sols, w, n, make=lambda p: FLOWS._put(f"solutions/{p['id']}.json", kh_lab.clean_solution(p)), ledgers=led, holdings=hold)
    if start and x["do"] == "solve":
        FLOWS.start({"mission": "solve", "line": True, "auto": True, "rounds": 4, "params": {"solution": x["id"]}})
    return x


def patrols():
    """Every two hours while no mission runs. When all programs rest, twice a day: a new file or paper wakes them. logs/conductor/OFF stops this too."""
    rest = 0
    while True:
        time.sleep(600)
        try:
            with FLOWS.cv:
                busy = any(s["status"] in ("running", "queued") for s in FLOWS.mem.values())
            if busy or (AI / "logs/conductor/OFF").exists() or RISKS and RISKS.held("tables") or time.time() - TRACED["at"] < (43200 if rest else 7200):
                continue
            if time.time() - (kh_ideas.load(LAB / "ideas.json", {}).get("at") or 0) > 21600:      # its own ideas have their own turn, four times a day. Before, problems that were given always came first and nothing new was ever tried
                TRACED["said"] = (lambda r: r.get("error") or r.get("text", ""))(tables({}, "run", "1500", tool="kh_ideas.py", wait=2700))[:1500]; continue
            if kh_fact.table(1)["counts"].get("ready"):      # nobody has to say yes: code and a second AI settle them
                subprocess.run([PY, str(Path(__file__).resolve().parent / "kh_fact.py"), "settle"], cwd=HARNESS, capture_output=True, text=True, timeout=2400, env={**os.environ, "KH_HARNESS": str(HARNESS)})
            x = pick_work()                                  # it knows its problems and chooses. What is left of the time goes to following programs through the files
            if x["do"] == "solve":
                TRACED["at"] = time.time(); continue
            rest = bool(patrol().get("rest"))
        except Exception as e:  # noqa: BLE001  (it must not take the bridge down)
            TRACED["said"] = f"The round failed: {type(e).__name__}: {e}"[:300]


MIND = {"said": ""}


def school():
    """The part that learns has its own clock (kh_mind.py). It needs no model for its lessons, so it does not wait for a mission. For its guesses the model answers shortly while a mission runs. Before, everything that was not a mission waited until no mission ran."""
    time.sleep(240)
    while True:
        try:
            with FLOWS.cv:
                busy = any(s["status"] in ("running", "queued") for s in FLOWS.mem.values())
            M = kh_mind.load(LAB / "mind/mind.json", {}); due = time.time() - (M.get("at") or 0) > 3 * 3600; think = time.time() - (M.get("guessed") or 0) > 8 * 3600
            if not (AI / "logs/conductor/OFF").exists() and not (RISKS and RISKS.held("tables")) and (due or think):
                r = tables({}, "round", "1500", *(["quiet"] if not think else ["light"] if busy else []), tool="kh_mind.py", wait=2700); MIND["said"] = str(r.get("error") or r.get("text", ""))[:1500]
        except Exception as e:  # noqa: BLE001  (it must not take the bridge down)
            MIND["said"] = f"The round failed: {type(e).__name__}: {e}"[:300]
        time.sleep(900)


def debts():
    """Once a day, at night: the tables of all programs are built again from what is new, and every ask of the owner is held against them by code (kh_ask.py). Until 2026-12-29 nothing in here knew what the owner had asked for."""
    time.sleep(900)
    while True:
        try:
            s = kh_mind.load(LAB / "asks-state.json", {}); old = time.time() - (s.get("night") or 0); h = time.localtime().tm_hour
            inv = AI / "logs/raw-inventory.json"               # the page Raw store shows this count. Until 2026-12-29 only a button renewed it, so it stood still for eight days
            if not inv.exists() or time.time() - inv.stat().st_mtime > 86400:
                start_job("raw.audit", {})
            if not (AI / "logs/conductor/OFF").exists() and not (RISKS and RISKS.held("tables")) and (old > 72000 and 1 <= h < 6 or old > 129600):
                with BUILD: r = tables({}, "night", tool="kh_ask.py", wait=3500)
                MIND["asks"] = str(r.get("error") or r.get("text", ""))[:1500]
                s = kh_mind.load(LAB / "asks-state.json", {}); s.update(night=time.time(), said=MIND["asks"], owed=r.get("asks") or s.get("owed") or []); (LAB / "asks-state.json").write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")
        except Exception as e:  # noqa: BLE001  (it must not take the bridge down)
            MIND["asks"] = f"The round failed: {type(e).__name__}: {e}"[:300]
        time.sleep(1200)


BUILD = threading.Lock()                                       # the night's build and the loops write the same tables: one after the other
WAKE = threading.Event()


def loops():
    """The improvement loop (kh_loop.py): 3, 10, 30 or 100 times a day, spread over the day, or at once when the owner asks for it. It measures, picks a gap, tries, tests, keeps or takes back, and writes everything down."""
    WAKE.wait(420)                                            # after a start: seven minutes, or at once when he asks
    while True:
        try:
            if not (AI / "logs/conductor/OFF").exists() and not (RISKS and RISKS.held("tables")) and kh_loop.due():
                with BUILD:
                    r = tables({}, "tick", tool="kh_loop.py", wait=3400)
                MIND["loops"] = str(r.get("error") or r.get("text", ""))[:1500]
                if r.get("error"):                              # it could not run: not again at once
                    kh_loop.save(kh_loop.STATE, {**kh_loop.load(kh_loop.STATE, {}), "at": time.time(), "said": f"The loop could not run: {r['error'][-300:]}"})
        except Exception as e:  # noqa: BLE001  (it must not take the bridge down)
            MIND["loops"] = f"The round failed: {type(e).__name__}: {e}"[:300]
        WAKE.wait(300); WAKE.clear()


IMPROVE = LAB / "improver.json"


def improver():
    """Once a day, in the afternoon when the engine rests, the search and the notes take one step each by themselves (search_trial.py --auto, notes_trial.py). Until 2027-01-01 every
    trial waited for somebody to start it, and the number of the search stood still for weeks. Each step tries, proves, switches on or writes down why not. logs/conductor/OFF stops this too."""
    time.sleep(600)
    while True:
        try:
            s = kh_mind.load(IMPROVE, {}); h = time.localtime().tm_hour
            if not (AI / "logs/conductor/OFF").exists() and 14 <= h < 21 and not any(j["status"] == "running" and ONE.get(j["action"]) == "eval" for j in list(JOBS.values())):
                for a in ("search.improve", "notes.trial"):
                    if time.time() - s.get(a, 0) > 20 * 3600:
                        start_job(a, {}); s[a] = time.time(); IMPROVE.write_text(json.dumps(s), encoding="utf-8"); break      # one after the other: both use the small model
        except Exception as e:  # noqa: BLE001  (it must not take the bridge down)
            sys.stderr.write(f"improver: {type(e).__name__}: {e}\n")
        time.sleep(900)


def truth(b: dict) -> dict:
    """What the papers prove about a subject, and what the money files leave of it. Two readers, one answer for the mission."""
    a, p = tables(b, "ask", tool="kh_gold.py", wait=600), tables(b, tool="kh_peel.py", wait=900)
    if a.get("error") and p.get("error"):
        return a
    try:
        n = kh_graph.cards(b["names"][0])
    except Exception:  # noqa: BLE001  (without the graph the two others stand)
        n = []
    d = tables({k: b.get(k) for k in ("names", "lines")}, tool="kh_ideas.py", wait=300)      # the sources it adopted by itself: money of each line after Congress and transfers, and where the held papers speak of it
    m = tables({"names": b.get("names")}, tool="kh_mind.py", wait=120)      # what it taught itself about this subject: the account that has to add up, what broke the pattern, what it expects
    return {"text": " ".join(x.get("text", "") for x in (a, p, d, m) if not x.get("error")), "cards": [*(m.get("cards") or []), *(a.get("cards") or []), *(d.get("cards") or []), *(p.get("cards") or []), *n], "asks": [*(m.get("asks") or [])[:2], *(p.get("asks") or [])[:2], *(a.get("asks") or [])[:2]]}


def news():
    """Every business day the new contract announcements, and between them the older days, a few at a time. Once a day a look for sources that nobody has named. logs/conductor/OFF stops both."""
    time.sleep(300)
    while True:
        try:
            if not (AI / "logs/conductor/OFF").exists():
                v = kh_news.view(); t = time.localtime()
                if not v.get("refused") and (not v.get("looked") or time.time() - v["looked"] > 3 * 3600 and t.tm_wday < 5 and t.tm_hour >= 17 or time.time() - v["looked"] > 86400):
                    NEWS["said"] = tables({}, "new", tool="kh_news.py", wait=1500).get("text", "")
                elif not v.get("refused") and not v.get("complete"):
                    NEWS["said"] = tables({}, "back", "120", tool="kh_news.py", wait=1500).get("text", "")
                if time.time() - (kh_follow_view.load(LAB / "scout.json", {}).get("at") or 0) > 86400:
                    NEWS["scout"] = (lambda r: r.get("error") or r.get("text", ""))(tables({}, "6", tool="kh_scout.py", wait=900))
        except Exception as e:  # noqa: BLE001  (it must not take the bridge down)
            NEWS["said"] = f"The round failed: {type(e).__name__}: {e}"[:300]
        time.sleep(1200)


NEWS = {"said": "", "scout": ""}


def chains() -> dict | None:
    """How far each program was followed, for the page Knows and the risk watch."""
    try:
        v = kh_follow_view.view(LAB / "follow", TRACED); z = kh_follow_view.lines(LAB / "line"); t = kh_follow_view.truth(LAB, AI / "data/reference")
        return {**(v or {"at": None, "said": "", "n": 0, "programs": [], "ways": []}), "lines": z, **t} if v or z or t else None
    except Exception:  # noqa: BLE001
        return None


def risk_ticket(where: str, why: str, note: str) -> str:
    """A risk whose plan needs a change of code goes to the coach's desk, with what the check saw."""
    tid = "r" + time.strftime("%Y%m%d-%H%M%S-") + os.urandom(2).hex()
    FLOWS._put(f"coach/{tid}.json", {"id": tid, "at": time.strftime("%Y-%m-%d %H:%M"), "status": "open", "flow": "", "mission": "risk", "ask": f"Remove a risk: {where}", "note": note[:1500], "stopped_at": where, "why": why[:600],
                                     "events": [], "signals": [], "rules_in_force": [], "rules_that_failed": [], "reply": None})
    return tid


def tables(body: dict, *how, tool="kh_tables.py", wait=600) -> dict:
    """The big tables, read only. The agent's python has the engine that reads them (kh_tables.py)."""
    try:
        r = subprocess.run([PY, str(Path(__file__).resolve().parent / tool), *how], input=json.dumps(body), cwd=AGENT, capture_output=True, text=True, timeout=wait, env={**os.environ, "KH_AI_DATA": str(AI), "KH_FOLLOW": str(LAB / "follow"), "KH_LAB": str(LAB)})
    except subprocess.TimeoutExpired:
        return {"error": f"the tables gave no answer in {wait // 60} minutes"}
    x = r.stdout.rsplit("@@KH@@", 1)
    return json.loads(x[1]) if len(x) == 2 else {"error": (r.stderr or r.stdout)[-400:] or "no reply"}


def model(role: str, messages: list, quick=False, effort=None) -> dict:
    """One model call by role, through the harness (kh_model.py), with the harness's own memory rule."""
    helper = Path(__file__).resolve().parent / "kh_model.py"
    try:
        r = subprocess.run([PY, str(helper), role, *(["quick"] if quick else [effort] if effort else [])], cwd=HARNESS, input=json.dumps(messages), capture_output=True, text=True, timeout=1000,
                           env={**os.environ, "KH_HARNESS": str(HARNESS)})
        return json.loads(next(l for l in reversed(r.stdout.splitlines()) if l.startswith("@@KH@@"))[6:])
    except subprocess.TimeoutExpired:
        return {"error": "the model did not answer in 1000 seconds"}
    except Exception:  # noqa: BLE001
        return {"error": "the model helper failed"}


FLOWS: "kh_lab.Lab" = None  # type: ignore[assignment]
CONDUCTOR = None


def health() -> dict:
    du = shutil.disk_usage(AI)
    return {"ok": True, "host": os.uname().nodename, "keep_awake": globals().get("AWAKE", False), "ai_data_free_gb": round(du.free / 1e9),
            "flows": True, "sync": True, "missions": [k for k in kh_flows.MISSIONS],
            "waiting": sum(1 for f in FLOWS.list() if f["status"] == "waiting"),
            "running": [j["action"] for j in JOBS.values() if j["status"] == "running"]}


# ---------------------------------------------------------------- one grouped push and pull
SYNC_LOCK = threading.Lock()
SENT = AI / "logs/hub-jobs/sent-actions.json"   # key -> answer, so an action whose answer got lost on the way never runs twice
PARTS = {"flows": lambda: FLOWS.list(), "runs": lambda: FLOWS.runs(), "scores": lambda: FLOWS.scores(), "lab": lambda: FLOWS.lab(),
         "models": lambda: models(), "sources": lambda: sources(), "inventory": lambda: inventory(), "downloads": lambda: downloads(), "signs": lambda: kh_signs.signs(AI),
         "trace": lambda: kh_trace.trace(AI, WORK, list(JOBS.values()), FLOWS.list(), Path(os.environ.get("KH_AGENTS", str(Path.home() / "Library/LaunchAgents"))))}


AGENTS = Path(os.environ.get("KH_AGENTS", str(Path.home() / "Library/LaunchAgents")))
LOOPVIEW = {"at": 0.0, "v": None}


def loop_view() -> dict:
    """One sync shows the loops on two pages: read once, so both pages have the same numbers."""
    if time.time() - LOOPVIEW["at"] > 20:
        LOOPVIEW.update(v=kh_loop.view(), at=time.time())
    return LOOPVIEW["v"]


def flow_rows() -> list[dict]:
    with FLOWS.cv:
        return [{k: s.get(k) for k in ("mission", "started", "finished", "auto")} for s in FLOWS.mem.values() if s.get("started")]


def tally():
    """Count the tasks of this Mac twice an hour, also when no page is open. Reads only what the logs have written since."""
    time.sleep(45)
    while True:
        try:
            kh_tasks.update(AI, LAB, flow_rows(), AGENTS, loop_view()["tasks"])
        except Exception as e:  # noqa: BLE001  (it must not take the bridge down)
            sys.stderr.write(f"tasks: {type(e).__name__}: {e}\n")
        time.sleep(1800)


# The pages Loops, Source book, Raw store and Mac schedule read these. They come with the sync like all the others, so no page asks on its own.
PARTS.update({"loops": lambda: loop_view(), "schedule": lambda: kh_tasks.view(AI, LAB, AGENTS, flow_rows(), loop_view()["tasks"], wait=False), "identity": lambda: kh_identity.view(), "catalog": lambda: kh_catalog.view(lambda: tables({}, "indexed", tool="kh_catalog.py", wait=120).get("paths")),
              "raw-inventory": lambda: json.loads((AI / "logs/raw-inventory.json").read_text()) if (AI / "logs/raw-inventory.json").exists() else None})
PARTS.update(ref=lambda: json.loads(kh_ref.SUM.read_text()) if kh_ref.SUM.exists() else {"at": 0, "paras": 0, "editions": {}, "exam": []}, facts=lambda: kh_fact.table(), setup=lambda: kh_setup.setup(AI, BANK, COLL), lang=lambda: kh_zh.state(), guide=lambda: guide_state(), desk=lambda: desk())


def desk() -> dict:
    """The owner's part: what waits for a person, the goals, the limits and the answer key."""
    return {**kh_owner.desk(FLOWS, PY), "watch": CONDUCTOR.view() if CONDUCTOR else None, "books": books(), "chains": chains(), "cases": kh_case.view(LAB / "case"), "mind": kh_mind.view(LAB), "self": kh_self.view(LAB, FLOWS.solutions(), waiting_for_owner()[0]), "risks": CONDUCTOR.risks.view() if CONDUCTOR and CONDUCTOR.risks else None, "atlas": FLOWS.atlas.view() if FLOWS.atlas else None}


def told(kind: str, b: dict) -> None:
    """Every decision of the owner goes on one list, whichever page it came from."""
    if kind == "signal" and b.get("signal") in ("approve", "send_back", "stop"):
        t = next((f["title"] for f in FLOWS.list() if f["id"] == b.get("flow")), "")
        n = [v for v in (b.get("picks") or {}).values()] if isinstance(b.get("picks"), dict) else []
        kh_owner.note("mission", {"approve": "Yes", "send_back": "Sent back", "stop": "Stopped"}[b["signal"]] + f": {t}" + (f". {sum(1 for v in n if v)} of {len(n)} marked right" if n else "") + (f". {b['note']}" if b.get("note") else ""), flow=b.get("flow"))
    elif kind == "rate":
        t = next((f["title"] for f in FLOWS.list() if f["id"] == b.get("flow")), "")
        kh_owner.note("mark", f"{'Right' if b.get('good') else 'Wrong'}: {t}" + (f". {b['note']}" if b.get("note") else ""), flow=b.get("flow"))
    elif kind == "fact":
        kh_owner.note("fact", f"{'Gold' if b.get('yes') is True else 'Not gold'}: fact {b.get('id')}" + (f". {b['note']}" if b.get("note") else ""))
    elif kind == "job" and b.get("action") == "harness.approve":
        kh_owner.note("mission", f"Yes: build {(b.get('params') or {}).get('run')}")


def now_lines() -> str:
    """The state of the Mac in a few plain lines, for the guide."""
    m, t = models(), []; fl = FLOWS.list(); s = kh_signs.signs(AI); day = lambda k: time.strftime("%B %d", time.localtime(s[k]["at"])) if k in s else "no record"
    t.append("Ollama answers." if not m["ollama"].get("installed_error") else "Ollama is off. Press Start the models."); t.append("The specialist answers." if m.get("mlx") else "The specialist is off. Press Start the models.")
    for st, w in (("waiting", "waiting for the owner's decision"), ("running", "running"), ("queued", "in line")):
        r = [f["title"][:70] for f in fl if f["status"] == st]
        t.append(f"Missions {w}: {len(r)}" + (f" ({'; '.join(r[:3])})" if r else "") + ".")
    t.append("Buttons running now: " + (", ".join(j["action"] for j in JOBS.values() if j["status"] == "running") or "none") + ".")
    if "search" in s: t.append(f"Search exam, {day('search')}: {round(s['search']['value'] * 100)}% in the first ten.")
    if "quiz" in s: t.append(f"Quiz, {day('quiz')}: {s['quiz']['right']} of {s['quiz']['n']} right.")
    if "index" in s: t.append(f"Cards in the library: {s['index']['value']:,}.")
    if "nightly" in s: t.append(f"Last night shift, {day('nightly')}: {'finished well' if s['nightly']['ok'] else 'failed'}.")
    if "backup" in s: t.append(f"Last database copy, {day('backup')}: {'worked' if s['backup']['ok'] else 'failed'}.")
    c = FLOWS.lab()["tuning"]["counts"]; t.append(f"Study cards: {c['train']} of 200. Sealed questions: {c['exam']} of 16.")
    try:
        f = kh_fact.table(1); t.append("Gold facts: " + ", ".join(f"{v} {k}" for k, v in (f.get("counts") or {}).items()) + ".")
    except Exception:  # noqa: BLE001
        pass
    return "\n".join(t)


def guide_state() -> dict:
    f = AI / "data/reference/site-check.json"
    try:
        c = json.loads(f.read_text()); c["rows"] = [r for r in c["rows"] if not r["ok"]][:20]
    except (OSError, ValueError):
        c = None
    try:
        e = json.loads((AI / "data/reference/guide-exam.json").read_text()); e["rows"] = [r for r in e["rows"] if r["mark"] != "right"][:12]
    except (OSError, ValueError, KeyError):
        e = None
    return {"notes": len(kh_guide.pack()), "checked": c, "exam": e}


def chinese(keys: list) -> dict:
    """What the Mac has in Chinese, and a start for what it has not."""
    z = kh_zh.ask(keys)
    if z["left"] and not (FLOWS and FLOWS.lease_by) and not any(j["action"] == "site.translate" and j["status"] in ("running", "waiting", "queued") for j in JOBS.values()):
        try:
            start_job("site.translate", {})
        except Bad:
            pass
    return z


def reference(b: dict) -> dict:
    """Open one chapter of the master list, or find a paragraph. Nothing is changed."""
    if b.get("op") == "guide":       # a question about this stack, answered from its notes
        try:
            return kh_guide.ask(b, lambda r, m: model(r, m, True), search, now_lines())
        except ValueError as e:
            raise Bad(str(e)) from e
    if b.get("op") == "code":        # read one script of the fixed list
        try:
            return kh_setup.code(AI, str(b.get("name", "")), kh_trace.clean)
        except ValueError as e:
            raise Bad(str(e)) from e
    if b.get("op") == "rag":         # look inside one search
        r = subprocess.run([PY, str(HERE / "kh_rag.py"), _question({"ask": b.get("q")})], cwd=AGENT, capture_output=True, text=True, timeout=36, env={**os.environ, "KH_AGENT": str(AGENT)})
        v = json.loads(next((l for l in reversed(r.stdout.splitlines()) if l.startswith("@@KH@@")), '@@KH@@{"error": "the library did not answer"}')[6:])
        if v.get("error"):
            raise Bad(v["error"])
        return v
    if b.get("op") == "key":         # one page of a budget book with one line marked, for the answer key
        if not re.fullmatch(r"[a-z]{2,6}-\d{4}(-\d{1,4})?", str(b.get("slot", ""))):
            raise Bad("there is no such value")
        r = subprocess.run([PY, str(HERE / "kh_key.py"), "page", b["slot"]], cwd=AI, capture_output=True, text=True, timeout=36)
        v = json.loads(next((l for l in reversed(r.stdout.splitlines()) if l.startswith("@@KH@@")), '@@KH@@{"error": "the page could not be drawn"}')[6:])
        if v.get("error"):
            raise Bad(v["error"])
        return v
    if not kh_ref.DB.exists():
        raise Bad("the master list is not built yet. Press Build the master list")
    if b.get("op") == "unit":
        ed, vol, ch = (str(b.get(k, ""))[:20] for k in ("edition", "vol", "ch"))
        return kh_ref.unit(ed, vol, ch)
    q = str(b.get("q", "")).strip()
    if not 2 <= len(q) <= 300:
        raise Bad("type a few words, or a reference such as Volume 3, paragraph 8.6.3")
    return kh_ref.find(q, 20)


def act(kind: str, b: dict):
    v = _act(kind, b)
    try:
        told(kind, b)
    except Exception:  # noqa: BLE001  (the list is a record. It must never undo the decision itself)
        pass
    return v


def _act(kind: str, b: dict):
    if kind == "owner" and b.get("op") == "run.again":      # a specification that waited outside a mission: the same ask, with the owner's changes
        run, n = _run_id(b), str(b.get("note") or "").strip()[:1200]
        d = FLOWS.run_detail(run)
        if not d or len(n) < 5:
            raise Bad("say what should be different" if d else "no such run")
        v = FLOWS.start({"mission": "script", "params": {"ask": f"{d['ask'].strip()[:780]}\n\nWhat was wrong in the last specification:\n{n}"}})
        f = WORK / run / "state.json"
        f.write_text(json.dumps({**json.loads(f.read_text()), "status": "replaced", "replaced_by": v["id"]}))
        return {"id": v["id"], "status": v["status"]}
    if kind == "owner" and b.get("op") == "watch":
        if not CONDUCTOR:
            raise Bad("the conductor does not run")
        return CONDUCTOR.switch(b.get("on") is True)
    if kind == "owner" and b.get("op") == "loops":              # how many loops a day, a pause, or one now
        s = kh_loop.change({k: b[k] for k in ("limit", "paused", "now") if k in b}); WAKE.set()
        kh_owner.note("loops", f"Loops: {s['limit']} a day" + (", paused" if s["paused"] else "") + (", one now" if b.get("now") else "")); return {"id": "loops", "status": "one runs now" if b.get("now") else "changed"}
    if kind == "owner":
        try:
            return kh_owner.act(b, PY)
        except kh_owner.Bad as e:
            raise Bad(str(e)) from None
    if kind == "job":
        j = start_job(str(b.get("action", "")), dict(b.get("params") or {}))
        return {"id": j["id"], "cmd": j["cmd"], "status": j["status"]}
    if kind == "cancel":
        i = str(b.get("id", "")); ok, end = cancel_job(i), time.time() + 3
        while ok and JOBS.get(i, {}).get("status") == "running" and time.time() < end: time.sleep(.1)   # so that the same answer already shows the end
        return {"cancelled": ok}
    if kind == "flow":
        v = FLOWS.start(b)
        return {"id": v["id"], "status": v["status"]}
    if kind == "signal":
        v = FLOWS.signal(str(b.get("flow", "")), b)
        return {"id": v["id"], "status": v["status"]}
    if kind == "rate":
        return FLOWS.rate(b)
    if kind in ("playbook", "autopilot", "coach"):
        v = {"playbook": FLOWS.retire, "autopilot": FLOWS.set_autopilot, "coach": FLOWS.open_ticket}[kind](b)
        return {"id": v.get("id")}
    if kind == "paper":
        return paper(str(b.get("words", "")))
    if kind == "ref":
        return {"id": "ref", "ref": reference(b)}
    if kind == "fact":
        try:
            return kh_fact.mark(int(b.get("id", 0)), b.get("yes") is True, str(b.get("note", "")))
        except ValueError as e:
            raise Bad(str(e)) from e
    raise Bad("unknown kind of action")


def paper(words: str) -> dict:
    """Follow one paper through the library: its file, its passages, their numbers and its neighbours. Kept, so the page shows it next time."""
    words = words.strip()
    if len(words) > 300:
        raise Bad("use a few words from the title")
    r = subprocess.run([PY, str(HERE / "kh_paper.py"), words], cwd=AGENT, capture_output=True, text=True, timeout=35, env={**os.environ, "KH_AGENT": str(AGENT)})
    v = json.loads(next((l for l in reversed(r.stdout.splitlines()) if l.startswith("@@KH@@")), '@@KH@@{"error": "the library did not answer"}')[6:])
    if v.get("error"):
        raise Bad(v["error"])
    try:                                                                # where it came from: the collector's own record
        with open(COLL / "manifest.jsonl", encoding="utf-8", errors="replace") as f:
            for line in f:
                if v["path"] in line:
                    m = json.loads(line)
                    if str(m.get("path", "")).removeprefix("_raw/") == v["path"]:
                        v.update(url=kh_trace.link(m.get("url", "")), saved=kh_trace._ts(m.get("ts")), source=m.get("source_id"))
    except (OSError, ValueError):
        pass
    v["at"] = time.time()
    LAB.mkdir(parents=True, exist_ok=True)
    (LAB / "paper.json").write_text(json.dumps(v))
    return {"id": v["path"], "paper": v}


def sync(body: dict) -> dict:
    results = []; LOOPVIEW["at"] = 0.0
    acts = [a for a in list(body.get("actions") or [])[:20] if isinstance(a, dict)]
    if acts:
        with SYNC_LOCK:
            try:
                sent = json.loads(SENT.read_text())
            except (OSError, ValueError):
                sent = {}
            for a in acts:
                key = str(a.get("key", ""))
                if not re.fullmatch(r"[a-z0-9-]{8,60}", key):
                    results.append({"key": key[:60], "ok": False, "error": "bad action key"})
                    continue
                if a.get("kind") == "ref":       # reading only: nothing to run twice, nothing to keep
                    try:
                        results.append({"key": key, "ok": True, "value": act("ref", dict(a.get("body") or {}))})
                    except Exception as e:  # noqa: BLE001
                        results.append({"key": key, "ok": False, "error": str(e)[:300]})
                    continue
                if key not in sent:
                    try:
                        sent[key] = {"key": key, "ok": True, "value": act(str(a.get("kind", "")), dict(a.get("body") or {}))}
                    except (Bad, kh_flows.Bad) as e:
                        sent[key] = {"key": key, "ok": False, "error": str(e)}
                    except Exception as e:  # noqa: BLE001
                        sent[key] = {"key": key, "ok": False, "error": f"{type(e).__name__}: {e}"[:300]}
                    SENT.parent.mkdir(parents=True, exist_ok=True)
                    t = SENT.with_suffix(".tmp")
                    t.write_text(json.dumps(dict(list(sent.items())[-500:]))); t.replace(SENT)
                results.append(sent[key])
    out = {"at": time.time(), "results": results, "health": health(), "errors": {}, "tags": {}}
    have = body.get("have") if isinstance(body.get("have"), dict) else {}
    for k in list(body.get("want") or [])[:30]:
        if k in PARTS:
            try:
                v = PARTS[k](); out["tags"][k] = hashlib.md5(json.dumps(v, sort_keys=True).encode()).hexdigest()[:12]
                if have.get(k) != out["tags"][k]:                 # the browser holds this one already: it does not cross the line again
                    out[k] = v
            except Exception as e:  # noqa: BLE001  (one part that fails must not hide the others)
                out["errors"][k] = str(e)[:200]
    if isinstance(body.get("zh"), list):
        try:
            out["zh"] = chinese(body["zh"])
        except Exception as e:  # noqa: BLE001
            out["errors"]["zh"] = str(e)[:200]
    f = body.get("flow") or {}
    if isinstance(f, dict) and kh_flows.ID.fullmatch(str(f.get("id", ""))):
        out["flow"] = FLOWS.view(f["id"], int(f.get("since") or 0))
    g = str(body.get("log") or ""); lf = logs().get(g) if g else None
    if g: out["log"] = {"name": g, "tail": tail(lf) if lf and lf.exists() else ["This log is not there any more."]}
    out["jobs"] = {}
    for j in list(body.get("jobs") or [])[:20]:
        v = job_view(j) if re.fullmatch(r"[a-z0-9-]{4,40}", str(j)) else None
        out["jobs"][str(j)[:40]] = {**v, "tail": (v.get("tail") or [])[-80:]} if v else {"status": "lost", "tail": ["the bridge does not know this job"]}
    return out


def library_names() -> list[str]:
    """Every paper in the searchable tree, by its path."""
    out = []
    for d, dn, fn in os.walk(BANK):
        dn[:] = [x for x in dn if not x.startswith(".") and x not in ("_raw", "_archive", "_collector", "__pycache__")]
        out += [os.path.relpath(os.path.join(d, f), BANK) for f in fn if f.lower().endswith((".pdf", ".md", ".txt", ".docx", ".html"))]
    return out


def load_flows() -> None:
    global FLOWS
    FLOWS = kh_lab.Lab(AI / "logs/hub-flows", Path(os.environ.get("HARNESS_WORKSPACE", AI / "workspace")), HARNESS / "runs/runs.jsonl",
                           start_job, job_view, cancel_job, search, model, sources, inventory,
                       home=LAB, builtin=Path(__file__).resolve().parent / "solutions.json", base_model=_base_model())
    FLOWS.names_fn = library_names
    FLOWS.tables_fn = tables
    FLOWS.raw_fn = lambda b: tables(b, tool="kh_raw.py")
    FLOWS.ledger_fn = lambda b: tables(b, *(["learn"] if b.get("learn") else []), tool="kh_ledger.py")
    FLOWS.follow_fn = lambda b: tables(b, tool="kh_follow.py")
    FLOWS.line_fn = lambda b: tables(b, tool="kh_line.py", wait=900)
    FLOWS.truth_fn = truth
    FLOWS.study_fn = lambda b: tables(b, "study", tool="kh_case.py")
    FLOWS.atlas = kh_atlas.Atlas(LAB)                      # what the framework knows about its field, and what it knows it does not know
    FLOWS.atlas.card = kh_identity.card                    # what each paper is, read from the paper itself


class H(BaseHTTPRequestHandler):
    server_version = "KnowledgeHubBridge/1.0"

    def _send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)

    def _auth(self):
        h = self.headers.get("Authorization", "")
        return bool(TOKEN) and hmac.compare_digest(h, f"Bearer {TOKEN}")

    def log_message(self, fmt, *a):
        sys.stderr.write("%s %s\n" % (time.strftime("%H:%M:%S"), fmt % a))

    def do_GET(self):
        if not self._auth():
            return self._send(401, {"error": "unauthorized"})
        p = self.path.split("?")[0].strip("/")
        try:
            if p == "health":
                return self._send(200, health())
            if p == "inventory":
                return self._send(200, inventory())
            if p == "raw-inventory":
                f = AI / "logs/raw-inventory.json"
                if not f.exists():
                    return self._send(404, {"error": "no raw inventory yet: run the raw.audit action"})
                return self._send(200, json.loads(f.read_text()))
            if p == "catalog":
                return self._send(200, kh_catalog.view(lambda: tables({}, "indexed", tool="kh_catalog.py", wait=120).get("paths")))
            if p == "loops":
                return self._send(200, kh_loop.view())
            if p == "catalog-docs":
                g = {k: v[0][:200] for k, v in parse_qs(self.path.partition("?")[2]).items()}
                return self._send(200, kh_identity.told(kh_catalog.docs(g.get("q", ""), g.get("kind", ""), g.get("cat", ""), g.get("status", ""), int(g["page"]) if g.get("page", "").isdigit() else 0)))
            if p == "sources":
                return self._send(200, {"sources": sources()})
            if p == "downloads":
                return self._send(200, downloads())
            if p == "models":
                return self._send(200, models())
            if p == "flows":
                return self._send(200, {"flows": FLOWS.list()})
            if p == "runs":
                return self._send(200, {"runs": FLOWS.runs()})
            if p == "lab":
                return self._send(200, FLOWS.lab())
            m = re.fullmatch(r"solutions/([a-z0-9][a-z0-9-]{1,40})", p)
            if m:
                v = FLOWS.solution(m.group(1))
                return self._send(200, v) if v else self._send(404, {"error": "no such solution"})
            if p == "scores":
                return self._send(200, FLOWS.scores())
            m = re.fullmatch(r"flows/(\d{8}-\d{6}-[a-f0-9]{6})", p)
            if m:
                since = (parse_qs(self.path.partition("?")[2]).get("since") or ["0"])[0]
                v = FLOWS.view(m.group(1), int(since) if since.isdigit() else 0)
                return self._send(200, v) if v else self._send(404, {"error": "no such mission"})
            m = re.fullmatch(r"runs/(\d{8}-\d{6}-[a-z0-9-]{1,80})", p)
            if m:
                v = FLOWS.run_detail(m.group(1))
                return self._send(200, v) if v else self._send(404, {"error": "no such run"})
            if p == "logs":
                return self._send(200, {"logs": [{"name": k, "exists": True} for k in logs()]})
            m = re.fullmatch(r"jobs/([a-z0-9-]{4,40})", p)
            if m:
                v = job_view(m.group(1))
                return self._send(200, v) if v else self._send(404, {"error": "no such job"})
            m = re.fullmatch(r"logs/([a-z0-9-]{2,40})", p)
            f = logs().get(m.group(1)) if m else None
            if f:
                return self._send(200, {"name": m.group(1), "exists": f.exists(), "tail": tail(f) if f.exists() else [f"{f.name} does not exist yet"]})
            return self._send(404, {"error": "not found"})
        except Exception as e:  # noqa: BLE001
            return self._send(500, {"error": str(e)})

    def do_POST(self):
        if not self._auth():
            return self._send(401, {"error": "unauthorized"})
        route = self.path.strip("/")
        sig = re.fullmatch(r"flows/(\d{8}-\d{6}-[a-f0-9]{6})/signal", route)
        stop = re.fullmatch(r"jobs/([a-z0-9-]{4,40})/cancel", route)
        if route not in ("jobs", "search", "flows", "sync", "playbook", "autopilot", "coach") and not sig and not stop:
            return self._send(404, {"error": "not found"})
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if n > (100000 if route == "sync" else 20000):
                return self._send(413, {"error": "too large"})
            body = json.loads(self.rfile.read(n) or b"{}")
            if route == "search":
                return self._send(200, search(body))
            if route == "sync":
                return self._send(200, sync(body))
            if route == "flows":
                return self._send(200, FLOWS.start(body))
            if route in ("playbook", "autopilot", "coach"):
                return self._send(200, {"playbook": FLOWS.retire, "autopilot": FLOWS.set_autopilot, "coach": FLOWS.open_ticket}[route](body))
            if sig:
                return self._send(200, FLOWS.signal(sig.group(1), body))
            if stop:
                return self._send(200, {"cancelled": cancel_job(stop.group(1))})
            j = start_job(str(body.get("action", "")), dict(body.get("params") or {}))
            return self._send(200, {"id": j["id"], "cmd": j["cmd"], "status": j["status"]})
        except (Bad, kh_flows.Bad) as e:
            return self._send(400, {"error": str(e)})
        except Exception as e:  # noqa: BLE001
            return self._send(500, {"error": str(e)})


if __name__ == "__main__":
    if len(TOKEN) < 24:
        sys.exit("KH_BRIDGE_TOKEN missing or shorter than 24 characters")
    load_flows()
    AWAKE = stay_awake()
    if os.environ.get("KH_CONDUCTOR") != "off":              # the orchestrator: sees what goes wrong, acts, checks, learns
        CONDUCTOR = kh_conductor.Conductor(AI, FLOWS, start_job, lambda: [job_view(i) or {} for i in list(JOBS)], model)
        CONDUCTOR.risks = RISKS = kh_risk.Risks(AI, FLOWS, lambda: tables({}, "look"), model, risk_ticket, lambda: CONDUCTOR.s["helps"], fetch=lambda: tables({}, "fetch"), learn=lambda: tables({}, "learn", tool="kh_ledger.py"), absorb=lambda: tables({}, "absorb", tool="kh_ledger.py"), chains=chains, patrol=patrol, me=lambda: kh_self.view(LAB, FLOWS.solutions(), waiting_for_owner()[0]), ask=lambda ids: [start_job("collect.source", {"source": i}) for i in ids], job=start_job)
        FLOWS.held_fn = RISKS.held
        CONDUCTOR.start(); threading.Thread(target=patrols, daemon=True, name="patrols").start(); threading.Thread(target=school, daemon=True, name="school").start(); threading.Thread(target=debts, daemon=True, name="debts").start(); threading.Thread(target=loops, daemon=True, name="loops").start(); threading.Thread(target=tally, daemon=True, name="tally").start(); threading.Thread(target=news, daemon=True, name="news").start(); threading.Thread(target=improver, daemon=True, name="improver").start()

    def shift_again():
        """Within ten minutes of the stop, and once. The engine keeps its queue on disk, so only the run at work is lost."""
        time.sleep(20)
        try:
            w = json.loads(AGAIN.read_text()); AGAIN.write_text("{}")
            if w.get("at", 0) > time.time() - 600 and not (AI / "logs/evolve/STOP").exists():
                start_job("evolve.shift", {"minutes": w["minutes"]})
        except (OSError, ValueError, KeyError, Bad):
            pass
    AGAIN = AI / "logs/evolve/again.json"
    threading.Thread(target=shift_again, daemon=True, name="shift-again").start()

    def bye(*_):                       # launchd stops us with SIGTERM: take our jobs down too, so none runs unseen
        FLOWS.closing = True
        try:                           # a shift of the engine that runs now goes on after the start. Until 2026-12-30 every installation ended the shift for the day
            t = time.localtime(); mine = [j for j in JOBS.values() if j["action"] == "evolve.shift" and j["status"] == "running"]
            if mine:
                AGAIN.write_text(json.dumps({"at": time.time(), "minutes": (14 - t.tm_hour) * 60 - t.tm_min if 0 <= t.tm_hour < 13 else 120}))
        except (OSError, KeyError):
            pass
        for p in list(PROCS.values()):
            try:
                os.killpg(p.pid, signal.SIGTERM)
            except OSError:
                pass
        os._exit(0)
    signal.signal(signal.SIGTERM, bye)
    print(f"KnowledgeHub bridge on 127.0.0.1:{PORT}  AI_DATA={AI}  python={PY}")
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
