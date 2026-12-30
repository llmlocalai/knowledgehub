"""kh_signs.py - the signs of life and quality that the Mac already records, in one small dict for the front end.

Reads the end of a few log and history files. No model, no database, nothing is written. A file that is missing
or unreadable leaves its sign out, so the page can say "no record" instead of guessing.
"""
from __future__ import annotations

import json, re, time
from datetime import datetime
from pathlib import Path


def _tail(f: Path, size: int) -> str:
    with open(f, "rb") as h:
        h.seek(0, 2)
        h.seek(max(0, h.tell() - size))
        return h.read().decode("utf-8", "replace")


def _ts(s: str) -> float:
    """Epoch seconds from the time formats the Mac's own scripts write. One without a zone is local time."""
    return datetime.fromisoformat(str(s).strip().replace("Z", "+00:00")).timestamp()


def _rows(f: Path, keep=lambda r: True, size=200_000) -> list[dict]:
    out = []
    for line in _tail(f, size).splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if isinstance(r, dict) and keep(r):
            out.append(r)
    return out


def _quiz(ai):
    r = _rows(ai / "evals/quiz-runs/agent-history.jsonl", lambda r: r.get("arm") == "agent" and r.get("n_items", 0) >= 50)
    return {"at": _ts(r[-1]["ts"]), "value": r[-1]["score"], "right": r[-1]["n_correct"], "n": r[-1]["n_items"], "prev": r[-2]["score"] if len(r) > 1 else None}


def _answers(ai):
    r = _rows(ai / "evals/chat/history.jsonl", lambda r: "delivered_bad" in r)
    return {"at": _ts(r[-1]["ts"]), "value": r[-1]["delivered_bad"], "n": r[-1].get("judged"), "prev": r[-2]["delivered_bad"] if len(r) > 1 else None}


def _search(ai):
    r = _rows(ai / "evals/retrieval/history.jsonl", lambda r: r.get("collection") == "DOD-FM" and r.get("gold") == "main" and r.get("variant") == "nightly")
    v = lambda x: x.get("same@10", x["hit@10"])      # another copy of the same passage is as good. The goal of the engine (search_found) counts in the same way
    return {"at": _ts(r[-1]["ts"]), "value": v(r[-1]), "exact": r[-1]["hit@10"], "n": r[-1]["n"], "prev": v(r[-2]) if len(r) > 1 else None}


def _claims(ai):
    r = _rows(ai / "logs/daily-cycle.log", lambda r: r.get("kind") == "verify" and "unsupported_rate" in r, 1_500_000)
    return {"at": _ts(r[-1]["ts"]), "value": r[-1]["unsupported_rate"], "n": r[-1]["checked"], "retired": r[-1].get("taken_out_of_service"), "prev": r[-2]["unsupported_rate"] if len(r) > 1 else None}


def _nightly(ai):
    m = re.findall(r"^(\S+) \| =+ daily-cycle (start|end)[^\n]*?(?:rc=(\d+))?\)? =+", _tail(ai / "logs/daily-cycle.log", 1_500_000), re.M)
    end = [x for x in m if x[1] == "end"][-1]
    return {"at": _ts(end[0]), "ok": end[2] == "0", "running": m[-1][1] == "start"}


def _learner(ai):
    m = re.findall(r"^\[scheduler (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\][^\n]*?atoms=(\d+)", _tail(ai / "logs/scheduler.log", 200_000), re.M)
    return {"at": _ts(m[-1][0]), "value": int(m[-1][1])}


def _index(ai):
    d = json.loads((ai / "logs/embed-backfill.status.json").read_text())
    return {"at": _ts(d["ts"]), "value": d["DOD-FM"]["total"], "ok": bool(d["DOD-FM"].get("complete"))}


def _copies(ai):
    try: d = json.loads((ai / "data/reference/backup.json").read_text()); return {"at": d["at"], "rows": d["rows"]}
    except (OSError, ValueError, KeyError): return None


def _backup(ai):
    d = json.loads((ai / "logs/pg-backup.status.json").read_text())
    return {"at": _ts(d["ts"]), "ok": d.get("rc") == 0, "value": d.get("bytes"), "report": _copies(ai)}


def _tests(ai):
    d = json.loads((ai / "logs/tests.status.json").read_text())
    t = {k: v for k, v in d.items() if k.startswith("test_")}
    return {"at": _ts(d["ts"]), "ok": bool(d.get("ok")), "value": sum(v == "pass" for v in t.values()), "n": len(t)}


def _memory(ai):
    d = json.loads((ai / "logs/mem-governor.status.json").read_text())
    return {"at": float(d["epoch"]), "value": d["free_pct"], "floor": d["budget"]["min_free_pct"]}


def _part(rel, n):
    """One small record that a script wrote about its own result."""
    def f(ai):
        d = json.loads((ai / rel).read_text())
        return {k: v for k, v in d.items() if k in n}
    return f


_books = _part("data/reference/scn-indexed.json", ("at", "books", "card_files", "cards", "numbered"))
_scans = _part("data/ocr/state.json", ("at", "scans", "read", "pages", "n_unsure", "sure"))
_words = _part("data/reference/search-words.json", ("at", "n", "before", "after", "won", "lost", "luck", "on", "why", "seconds", "sets"))

READERS = {"books": _books, "scans": _scans, "words": _words, "quiz": _quiz, "answers": _answers, "search": _search, "claims": _claims, "nightly": _nightly, "learner": _learner,
           "index": _index, "backup": _backup, "tests": _tests, "memory": _memory}


def signs(ai: Path) -> dict:
    out = {"now": time.time()}
    for k, f in READERS.items():
        try:
            out[k] = f(Path(ai))
        except Exception:  # noqa: BLE001  (no record is an answer, and one bad file must not hide the rest)
            pass
    return out
