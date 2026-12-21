#!/usr/bin/env python3
"""kh_model.py - one model call by role, through the harness's own h/llm.py, so the hub uses the same
models, endpoints, memory rule and retry as the harness. Run it with the agent-server venv.
usage: kh_model.py <worker|checker|specialist>   messages (JSON list) on stdin -> JSON on stdout"""
import json, os, sys
HARNESS = os.environ.get("KH_HARNESS", "/Volumes/AI_DATA/apps/harness")
sys.path.insert(0, HARNESS)

if __name__ == "__main__":
    try:
        if sys.argv[1] not in ("worker", "checker", "specialist"):
            raise ValueError("unknown role")
        from h import llm
        text = llm.chat(sys.argv[1], json.load(sys.stdin), max_tokens=16000)
        out = {"text": text, "model": llm.CALLS[-1]["model"], "seconds": llm.CALLS[-1]["seconds"], "cut_off": llm.cut_off()}
    except Exception as e:  # noqa: BLE001
        out = {"error": f"{type(e).__name__}: {e}"[:600]}
    print("@@KH@@" + json.dumps(out))
