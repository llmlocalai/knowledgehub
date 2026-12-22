#!/usr/bin/env python3
"""kh_guide_exam.py - 36 questions with known answers for the guide (guide-exam.json), asked the same way the site asks. Graded by plain code.

  RIGHT   every needed word is there and nothing forbidden        MISSED  a needed word is missing, or no answer came
  WRONG   the answer says something the exam knows to be false
It passes with no WRONG and at least 85% RIGHT. Report: data/reference/guide-exam.json      Run with the agent-server venv."""
from __future__ import annotations

import json, os, re, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
import kh_guide  # noqa: E402
AI = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA")); OUT = AI / "data/reference/guide-exam.json"


def grade(r: dict, text: str) -> tuple[str, str]:
    t = re.sub(r"\s*\[[\d,\s]+\]", "", text).strip()
    for p in r["never"]:
        if m := re.search(p, t, re.M): return "wrong", m[0][:80]
    if not r["must"]: return "right", "nothing made up"      # a trap: saying nothing is right too
    miss = [p for p in r["must"] if not re.search(p, t)]
    return ("missed", "no answer" if not t else "not said: " + ", ".join(miss)[:80]) if miss else ("right", "")


def main() -> int:
    import knowledgehub_bridge as k      # its model and search helpers only; the server is not started
    rows, t0 = [], time.time(); Q = json.loads((HERE / "guide-exam.json").read_text())
    for i, r in enumerate(Q):
        try: v = kh_guide.ask({"q": r["q"], "about": r["about"], "lang": "zh" if re.search(r"[\u3400-\u9fff]", r["q"]) else "en"}, lambda a, m: k.model(a, m, True), k.search, "")
        except Exception as e:  # noqa: BLE001
            v = {"answer": "", "note": type(e).__name__}
        if v.get("note") == "off": print("The model does not answer. Press Start the models, then try again."); return 1
        mark, why = grade(r, v.get("answer", "")); rows.append({"q": r["q"], "mark": mark, "why": why, "answer": v.get("answer", "")[:600]}); print(f"{mark.upper():7s} {i + 1}/{len(Q)} {r['q']}" + (f"  ({why})" if mark != "right" else ""), flush=True)
    n = {m: sum(x["mark"] == m for x in rows) for m in ("right", "missed", "wrong")}; ok = not n["wrong"] and n["right"] >= .85 * len(rows)
    OUT.parent.mkdir(parents=True, exist_ok=True); OUT.write_text(json.dumps({"at": time.time(), "n": len(rows), **n, "pass": ok, "rows": rows}, ensure_ascii=False))
    print(f"DONE {n['right']} of {len(rows)} right, {n['missed']} missed, {n['wrong']} wrong, in {(time.time() - t0) / 60:.0f} min. {'It passes.' if ok else 'It does not pass.'}"); return 0


if __name__ == "__main__":
    sys.exit(main())
