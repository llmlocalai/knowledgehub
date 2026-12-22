#!/usr/bin/env python3
"""kh_model.py - one model call by role, through the harness's own h/llm.py, so the hub uses the same
models, endpoints, memory rule and retry as the harness. Run it with the agent-server venv.
usage: kh_model.py <worker|checker|specialist> [quick: no long thinking]   messages (JSON list) on stdin -> JSON on stdout"""
import json, os, sys
HARNESS = os.environ.get("KH_HARNESS", "/Volumes/AI_DATA/apps/harness")
sys.path.insert(0, HARNESS)

if __name__ == "__main__":
    try:
        if sys.argv[1] not in ("worker", "checker", "specialist"):
            raise ValueError("unknown role")
        from h import llm
        if sys.argv[2:] == ["quick"] and sys.argv[1] != "specialist":   # the specialist never thinks long
            llm.config.CONTRACT.setdefault("role_options", {})[sys.argv[1]] = {"reasoning_effort": "none"}
        text = llm.chat(sys.argv[1], json.load(sys.stdin), max_tokens=16000)
        if sys.argv[2:] == ["quick"]: llm.USED.clear()      # a talk goes on: the model stays loaded until Ollama or the memory guard sends it to sleep
        out = {"text": text, "model": llm.CALLS[-1]["model"], "seconds": llm.CALLS[-1]["seconds"], "cut_off": llm.cut_off()}
    except Exception as e:  # noqa: BLE001
        out = {"error": f"{type(e).__name__}: {e}"[:600]}
    print("@@KH@@" + json.dumps(out))
