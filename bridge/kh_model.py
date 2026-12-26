#!/usr/bin/env python3
"""kh_model.py - one model call by role, through the harness's own h/llm.py, so the hub uses the same
models, endpoints, memory rule and retry as the harness. Run it with the agent-server venv.
usage: kh_model.py <worker|checker|specialist> [quick: no long thinking | medium | none: how long it may think]   messages (JSON list) on stdin -> JSON on stdout

The thinking and the answer share one limit, and the prompt and the reply share one window. The worker thinks as long as it likes unless told
otherwise, so a small answer can still hit a limit. room() gives each call what the window really leaves."""
import json, os, sys, urllib.request
HARNESS = os.environ.get("KH_HARNESS", "/Volumes/AI_DATA/apps/harness")
sys.path.insert(0, HARNESS)

WINDOW, MOST = int(os.environ.get("KH_WINDOW", 49152)), int(os.environ.get("KH_REPLY", 32000))      # the window Ollama serves here, and the longest reply worth waiting for (about 400 s at 80 tokens a second)


def window() -> int:
    """The window the server gives its loaded models right now. The small ones (search vectors) do not count."""
    try:
        with urllib.request.urlopen(os.environ.get("KH_OLLAMA", "http://127.0.0.1:11434") + "/api/ps", timeout=3) as r:
            w = [int(m.get("context_length") or 0) for m in json.load(r).get("models") or []]
        return min([x for x in w if x >= 8192] or [WINDOW])
    except Exception:  # noqa: BLE001  (not knowing is no reason to stop)
        return WINDOW


def room(role: str, msgs: list, win: int) -> int:
    """Tokens left for thinking and answer together. Three characters count as one token, which is on the safe side for English and numbers."""
    if role == "specialist":                                  # another server, and it does not think
        return 16000
    return max(4000, min(MOST, win - sum(len(str(m.get("content", ""))) for m in msgs) // 3 - 512))


if __name__ == "__main__":
    llm, most, win = None, 0, 0
    try:
        if sys.argv[1] not in ("worker", "checker", "specialist"):
            raise ValueError("unknown role")
        from h import llm
        if sys.argv[2:] == ["quick"] and sys.argv[1] != "specialist":   # the specialist never thinks long
            llm.config.CONTRACT.setdefault("role_options", {})[sys.argv[1]] = {"reasoning_effort": "none"}
        if sys.argv[2:] in (["medium"], ["none"]) and sys.argv[1] != "specialist":      # only the thinking changes, every other option of the role stays
            opts = llm.config.CONTRACT.setdefault("role_options", {})
            opts[sys.argv[1]] = {**(opts.get(sys.argv[1]) or {}), "reasoning_effort": sys.argv[2]}
        msgs = json.load(sys.stdin); win = window(); most = room(sys.argv[1], msgs, win)
        text = llm.chat(sys.argv[1], msgs, max_tokens=most)
        if sys.argv[2:] == ["quick"]: llm.USED.clear()      # a talk goes on: the model stays loaded until Ollama or the memory guard sends it to sleep
        out = {"text": text, "model": llm.CALLS[-1]["model"], "seconds": llm.CALLS[-1]["seconds"], "cut_off": llm.cut_off(), "limit": most, "window": win}
    except Exception as e:  # noqa: BLE001
        out = {"error": f"{type(e).__name__}: {e}"[:600]}
        try:                                                  # all of the room went into thinking, so there was no answer to return
            if llm.cut_off():
                out = {"text": "", "model": llm.CALLS[-1]["model"], "seconds": llm.CALLS[-1]["seconds"], "cut_off": True, "limit": most, "window": win}
        except Exception:  # noqa: BLE001
            pass
    print("@@KH@@" + json.dumps(out))
