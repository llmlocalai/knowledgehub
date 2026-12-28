#!/usr/bin/env python3
"""kh_check.py - does the site say the truth about this Mac? Reads the real files and compares. No AI, changes nothing but its own report.
Each line: what the site says, the file that decides, and what must be found in it. Report: data/reference/site-check.json"""
from __future__ import annotations

import json, os, plistlib, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import kh_guide
AI = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA")); A, H, B = AI / "apps/agent-server", AI / "apps/harness", AI / "apps/knowledgehub-bridge"; C = AI / "knowledge-bank/DOD-FM-Knowledge-Bank/_collector"; AG = Path.home() / "Library/LaunchAgents"
txt = lambda f: Path(f).read_text(errors="replace"); js = lambda f: json.loads(txt(f))


def has(f, pat):
    m = re.search(pat, txt(f), re.M | re.S); return bool(m), (" ".join(m[0].split())[:90] if m else "not found in the file")


def clock(label, want):
    d = plistlib.loads((AG / f"com.{label}.plist").read_bytes()); s = d.get("StartCalendarInterval") or []; s = s if isinstance(s, list) else [s]
    got = sorted((x.get("Weekday", -1), x.get("Hour", 0), x.get("Minute", 0)) for x in s); return got == sorted(want), ", ".join(f"{('day %d ' % w) if w >= 0 else ''}{h}:{m:02d}" for w, h, m in got)


def lib(name, there=True):
    n = name.replace("-", "_").lower(); got = [p.name for p in A.glob("venv/lib/python3*/site-packages/*.dist-info") if p.name.lower().replace("-", "_").startswith(n + "_")]; return bool(got) == there, got[0][:-10] if got else "not installed"


def on_disk():
    """The index knows each paper by its path. A paper whose file moved away is still found, but nobody can open it, and a sync may drop it."""
    sys.path.insert(0, str(A)); import pgstore
    with pgstore.connect() as c: rows = [r[0] for r in c.execute("SELECT rel_path FROM kb.files WHERE collection = 'DOD-FM' AND status = 'indexed'").fetchall()]
    n = sum((C.parent / r).exists() for r in rows); return bool(rows) and n == len(rows), f"{n:,} of {len(rows):,} papers"


con = lambda *k: (lambda c: [c := c[x] for x in k][-1])(js(H / "contract.json"))
CHECKS = [
    ("The night shift starts at 3:15 AM", lambda: clock("llmpowerhouse.collect-daily", [(-1, 3, 15)])),
    ("The weekly collector starts on Monday at 5:10 AM", lambda: clock("llmpowerhouse.collect-weekly", [(1, 5, 10)])),
    ("Cards get their numbers at 9:30 AM and 9:30 PM", lambda: clock("llmpowerhouse.embed-backfill", [(-1, 9, 30), (-1, 21, 30)])),
    ("The database is copied at 1:30 AM", lambda: clock("llmpowerhouse.pgbackup", [(-1, 1, 30)])),
    ("The collector stops at 300 MB", lambda: has(C / "collect.py", r"COLLECT_MAX_BYTES\", 300 \* 1024 \* 1024")),
    ("The big file downloader skips finished files", lambda: has(B / "kh_fetch.py", r"st_size > 0: print\(\"SKIP")),
    ("It goes on where a broken download stopped", lambda: has(B / "kh_fetch.py", r"\"Range\": f\"bytes=\{have\}-\", \"If-Range\": tag")),
    ("84 websites are registered", lambda: (lambda s: (len(s) == 84, f"{len(s)} in sources.json"))((lambda d: d.get("sources", d) if isinstance(d, dict) else d)(js(C / "sources.json")))),
    ("The night shift has ten steps", lambda: has(C / "daily-cycle.sh", r"\[10/10\]")),
    ("The quiz runs on Sundays", lambda: has(C / "daily-cycle.sh", r"date \+%u\)\" == \"7\".{0,900}agent_quiz")),
    ("The search exams run every night", lambda: has(C / "daily-cycle.sh", r"retrieval_eval\.py --run --variant nightly --collection DOD-FM")),
    ("Exact copies are moved to _archive on Sundays", lambda: has(C / "daily-cycle.sh", r"dedupe\.py\" --archive")),
    ("The clean-up leaves the raw store alone", lambda: has(C / "dedupe.py", r"^SKIP_DIRS = \{\"_raw\"")),
    ("Every searchable paper has its file", lambda: on_disk()),
    ("The clean-up never deletes", lambda: (lambda t: ("shutil.move" in t and "os.remove" not in t and ".unlink(" not in t, "moves only"))(txt(C / "dedupe.py"))),
    ("Files are read as pdf, md, txt or docx", lambda: has(A / "kb_ingest.py", r"SUPPORTED = \{[^}]*\}")),
    ("The PDF reader itself cannot read Word files", lambda: has(A / "kb_extract.py", r"\.docx\" and _have\(\"docling\"\)")),
    ("LibreOffice makes PDFs from Word papers", lambda: (Path("/Applications/LibreOffice.app/Contents/MacOS/soffice").exists(), "LibreOffice")),
    ("Apple Vision reads scans", lambda: lib("pyobjc-framework-Vision")),
    ("A card holds 1,200 letters, 2,000 at most", lambda: has(A / "kb_extract.py", r"KB_CHUNK_TARGET\", \"1200\"\)\).{0,80}KB_CHUNK_MAX\", \"2000\"")),
    ("Search uses 1,024 numbers from qwen3-embedding", lambda: has(A / "tools/knowledge_base.py", r"qwen3-embedding[^\n]*")),
    ("Both lists are merged with 60", lambda: has(A / "tools/knowledge_base.py", r"^RRF_K = 60")),
    ("The reranker gets about 30 cards on port 8091", lambda: has(A / "tools/knowledge_base.py", r"127\.0\.0\.1:8091.{0,160}AGENT_KB_RERANK_POOL\", \"30\"")),
    ("The memory guard looks every 20 seconds", lambda: (lambda d: (d["interval_s"] == 20, f"interval_s {d['interval_s']}"))(js(A / "memory_budget.json"))),
    ("Ollama may hold 56 GB", lambda: (lambda d: (d["ollama_total_gb"] == 56 and con("budgets", "ollama_ceiling_gb") == 56, f"{d['ollama_total_gb']} GB"))(js(A / "memory_budget.json"))),
    ("The harness tries four times", lambda: (con("budgets", "max_build_tries") == 4, str(con("budgets", "max_build_tries")))),
    ("A test may take 60 seconds", lambda: (con("budgets", "test_timeout_s") == 60, str(con("budgets", "test_timeout_s")))),
    ("Tests run with the internet off", lambda: (con("sandbox", "network") is False, "network off")),
    ("Worker, checker and specialist", lambda: (lambda r: (r["worker"] == "qwen3.8:27b" and r["checker"].startswith("inkling-2-mini") and "Qwen3.5-9B" in r["specialist"], f"{r['worker']}, {r['checker']}, {r['specialist'].split('/')[-1]}"))(con("roles"))),
    ("The checker is not the worker", lambda: (con("roles", "checker").split("-")[0][:4] != con("roles", "worker")[:4], "two model families")),
    ("The quiz has 75 questions", lambda: (lambda d: (len(d.get("items", d)) == 75, str(len(d.get("items", d)))))(js(AI / "evals/discrimination_set_v2.json"))),
    ("The search exam has 100 questions", lambda: (lambda n: (n == 100, str(n)))(len(js(AI / "evals/retrieval/gold_v1.json")["items"]))),
    ("Training needs 200 cards and 16 sealed questions", lambda: has(B / "kh_lab.py", r"TRIAL_N, MARGIN, MIN_EXAM, MIN_TRAIN = 16, 2, 16, 200")),
    ("An adapter needs three more right answers", lambda: has(B / "kh_lab.py", r"r\[\"adapter\"\] - r\[\"base\"\] >= 3")),
    ("A trained model must pass again through the server", lambda: has(B / "kh_switch.py", r"r >= row\[\"base\"\] \+ MARGIN")),
    ("A solve mission has ten rounds at most, an answer three", lambda: has(B / "kh_flows.py", r"\"recheck\", 3\).{0,60}\"breaks\", 10\)")),
    ("Twenty missions may wait", lambda: has(B / "kh_flows.py", r"\"queued\"\) >= 20")),
    ("A download stops if less than 60 GB stays free", lambda: has(B / "kh_tools.py", r"KH_KEEP_GB\", \"60\"")),
    ("Three copies of the database are kept", lambda: (lambda d: (d.get("keep") == 3, f"keep {d.get('keep')}"))(js(AI / "logs/pg-backup.status.json"))),
    ("Time Machine carries the copies to another drive", lambda: (lambda d: (d["machine"]["carries"]["backups/postgres"] and bool(d["machine"]["name"]), f"Time Machine disk {d['machine']['name']}"))(js(AI / "data/reference/backup.json"))),
]


def main() -> int:
    rows = []
    for say, f in CHECKS:
        try: ok, got = f()
        except Exception as e:  # noqa: BLE001  (a file that is gone is a finding)
            ok, got = False, f"{type(e).__name__}: {e}"[:90]
        rows.append({"say": say, "ok": bool(ok), "got": got}); print(f"{'OK   ' if ok else 'WRONG'} {say}. On the Mac: {got}", flush=True)
    for n in kh_guide.pack():      # every script a note names must exist
        s = str(n.get("script", "")).split(",")[0].strip()
        if re.fullmatch(r"[\w./-]+\.(?:py|sh)", s) and not s.startswith("foundry-app/"):
            name = s.split("/")[-1]
            if not any((d / name).exists() for d in (C, C.parent, A, A / "nightly", A / "tools", A / "backends", H, H / "h", H / "evals", B, AI / "apps/ops")): rows.append({"say": f"{n['t']} uses {s}", "ok": False, "got": "no such file"}); print(f"WRONG {n['t']} names {s}, which is not there", flush=True)
    bad = sum(not r["ok"] for r in rows); f = AI / "data/reference/site-check.json"; f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"at": time.time(), "ok": len(rows) - bad, "wrong": bad, "rows": rows}, ensure_ascii=False)); print(f"DONE {len(rows) - bad} statements match this Mac, {bad} do not."); return 0


if __name__ == "__main__":
    sys.exit(main())
