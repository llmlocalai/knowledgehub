#!/usr/bin/env python3
"""kh_switch.py - let the specialist on port 8082 use a trained add-on, or go back to the base model. Every step can be undone.

  use <mission id>   only an add-on that won its sealed exam. After the switch the same exam is taken again THROUGH the server.
  base               the plain model again
  serve ...          internal: how launchd starts the server while an add-on is in use

Why "serve" exists: mlx_lm.server hands out an add-on only to a request for "default_model". Every program here asks for the model by its full name,
so --adapter-path alone changes nothing and says nothing. serve gives the add-on to the full name too, and the exam proves it.
If the server does not answer, or the exam falls below the base model plus three, the old start file goes back in by itself. State: logs/hub-lab/serving.json"""
from __future__ import annotations

import json, os, plistlib, re, subprocess, sys, time, urllib.request
from pathlib import Path

AI = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA")); LAB = AI / "logs/hub-lab"; STATE = LAB / "serving.json"
PLIST = Path(os.environ.get("KH_AGENTS", str(Path.home() / "Library/LaunchAgents"))) / "com.llmpowerhouse.mlx-fast.plist"; LABEL = "com.llmpowerhouse.mlx-fast"
CTL = os.environ.get("KH_LAUNCHCTL", "/bin/launchctl"); URL = os.environ.get("KH_MLX", "http://127.0.0.1:8082"); WAIT = float(os.environ.get("KH_WAIT", "240")); MARGIN = 3


def say(model: str, msgs: list[dict], n=220, t=180) -> str:
    b = json.dumps({"model": model, "messages": msgs, "max_tokens": n, "temperature": 0, "chat_template_kwargs": {"enable_thinking": False}}).encode()
    with urllib.request.urlopen(urllib.request.Request(URL + "/v1/chat/completions", b, {"Content-Type": "application/json"}), timeout=t) as r: return json.load(r)["choices"][0]["message"].get("content") or ""


def argv(p: dict) -> tuple[str, list[str], str]:
    """model, the server's own arguments without an add-on, the add-on"""
    a = list(p["ProgramArguments"]); a = a[a.index("serve") + 1:] if "serve" in a else a[1:]; ad = ""
    if "--adapter-path" in a: i = a.index("--adapter-path"); ad = a[i + 1]; del a[i:i + 2]
    return a[a.index("--model") + 1], a, ad


def restart() -> None:
    g = f"gui/{os.getuid()}"; subprocess.run([CTL, "bootout", f"{g}/{LABEL}"], capture_output=True, timeout=60); time.sleep(float(os.environ.get("KH_PAUSE", "3")))
    for _ in range(5):
        if subprocess.run([CTL, "bootstrap", g, str(PLIST)], capture_output=True, timeout=60).returncode == 0: return
        time.sleep(2)


def answers(model: str) -> bool:
    end = time.time() + WAIT
    while time.time() < end:
        try:
            if say(model, [{"role": "user", "content": "Say yes."}], 8, 60).strip(): return True
        except (OSError, ValueError, KeyError, IndexError): time.sleep(2)
    return False


def exam(model: str, f: str) -> tuple[int, int]:
    e = json.loads((LAB / "data" / f / "exam.json").read_text()); norm = lambda s: re.sub(r"[^a-z0-9.%$]+", " ", str(s).lower()).strip(); right = 0
    for i, r in enumerate(e["rows"]):
        t = say(model, [{"role": "system", "content": e["system"]}, {"role": "user", "content": r["question"]}]); right += norm(r["key"]) in norm(re.sub(r"<think>.*?</think>", "", t, flags=re.S)); print(f"  {i + 1} of {len(e['rows'])}: {right} right", flush=True)
    return right, len(e["rows"])


def write(p: dict) -> None:
    t = PLIST.with_suffix(".tmp"); t.write_bytes(plistlib.dumps(p)); t.chmod(0o644); t.replace(PLIST)


def switch(new: dict, model: str, prove) -> int:
    old = PLIST.read_bytes(); write(new); print("The start file is changed. The server starts again. Questions wait about a minute.", flush=True); restart()
    try: ok, why = (prove() if answers(model) else (False, "the server did not answer"))
    except (OSError, ValueError, KeyError) as e: ok, why = False, f"the exam broke off ({type(e).__name__})"
    print(why, flush=True)
    if ok: return 0
    PLIST.write_bytes(old); restart(); print("Undone. " + ("The model from before answers again." if answers(model) else "THE SERVER DOES NOT ANSWER. Press Turn the models on.")); return 1


def main() -> int:
    cmd, *a = sys.argv[1:] or [""]
    if cmd == "serve": return serve(a)
    p = plistlib.loads(PLIST.read_bytes()); model, rest, now = argv(p); inner = str(Path(p["ProgramArguments"][0]).parent)
    if cmd == "base":
        if not now: print("The base model is already in use."); return 0
        rc = switch({**p, "ProgramArguments": [f"{inner}/mlx_lm.server", *rest]}, model, lambda: (True, "The base model answers.")); 
        if not rc: STATE.write_text(json.dumps({"adapter": "", "at": time.time()}))
        return rc
    f = a[0] if a else ""; row = next((r for r in reversed(json.loads((LAB / "adapters.json").read_text()) if (LAB / "adapters.json").exists() else []) if r["id"] == f), None); d = LAB / "adapters" / f
    if not row: print("That mission has no add-on on record."); return 1
    if row["verdict"] != "won": print("That add-on did not win its exam, so it is not put to work."); return 1
    if row["base_model"] != model or not (d / "adapters.safetensors").exists(): print("That add-on belongs to another base model, or its file is gone."); return 1
    def prove():
        r, n = exam(model, f); return r >= row["base"] + MARGIN, f"Through the server it gets {r} of {n}. The base model had {row['base']}, and {row['base'] + MARGIN} are needed."
    rc = switch({**p, "ProgramArguments": [f"{inner}/python3", str(Path(__file__).resolve()), "serve", *rest, "--adapter-path", str(d)]}, model, prove)
    if not rc: STATE.write_text(json.dumps({"adapter": f, "at": time.time(), "base": row["base"], "score": row["adapter"], "n": row["n"]})); print("The trained specialist is at work. Take the FM quiz next, and press Back to the base model if it dropped.")
    return rc


def serve(a: list[str]) -> int:
    from mlx_lm import server
    P = server.ModelProvider; first = P.load
    def load(self, model_path, adapter_path=None, draft_model_path=None):
        if adapter_path is None and model_path in ("default_model", self.cli_args.model): adapter_path = self.cli_args.adapter_path
        if model_path == "default_model": model_path = self.cli_args.model
        return first(self, model_path, adapter_path, draft_model_path)
    P.load = load; sys.argv = ["mlx_lm.server", *a]; server.main(); return 0


if __name__ == "__main__":
    sys.exit(main())
