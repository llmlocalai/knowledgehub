#!/usr/bin/env python3
"""kh_services.py - turn the model services on. Started by the bridge action "models.start".

Fixed list, no arguments. Each service is a LaunchAgent that already exists on the Mac. One that is
not loaded is loaded; one that is loaded but does not answer is started again. A service that answers
is left alone, so this is safe to press at any time. launchd does the work, so the screen can be locked.
"""
from __future__ import annotations

import os, socket, subprocess, sys, time
from pathlib import Path

LAUNCHCTL = os.environ.get("KH_LAUNCHCTL", "/bin/launchctl")
AGENTS = Path(os.environ.get("KH_AGENTS", str(Path.home() / "Library/LaunchAgents")))
WAIT = float(os.environ.get("KH_WAIT", "120"))
SHIFT = int(os.environ.get("KH_PORT_SHIFT", "0"))  # tests only
# label, port (None: nothing to check), what it does. Order matters: the store first, the governor before the models.
SERVICES = [
    ("com.llmpowerhouse.postgres", 5432, "knowledge store"),
    ("com.llmpowerhouse.memgovernor", None, "memory governor"),
    ("com.llmpowerhouse.ollama", 11434, "Ollama: worker, checker, embeddings"),
    ("com.llmpowerhouse.mlx-fast", 8082, "MLX: specialist"),
    ("com.llmpowerhouse.rerank", 8091, "reranker"),
]


def answers(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port + SHIFT), 1.5):
            return True
    except OSError:
        return False


def ctl(*args: str) -> tuple[int, str]:
    r = subprocess.run([LAUNCHCTL, *args], capture_output=True, text=True, timeout=30)
    return r.returncode, (r.stderr or r.stdout).strip()[:200]


def main() -> int:
    gui, bad, wait = f"gui/{os.getuid()}", 0, []
    for label, port, what in SERVICES:
        loaded = ctl("print", f"{gui}/{label}")[0] == 0
        if loaded and (port is None or answers(port)):
            print(f"OK   {what}: already on")
            continue
        plist = AGENTS / f"{label}.plist"
        if not loaded and not plist.is_file():
            print(f"FAIL {what}: {plist.name} is not installed"); bad += 1
            continue
        rc, err = ctl("kickstart", f"{gui}/{label}") if loaded else ctl("bootstrap", gui, str(plist))
        if rc:
            print(f"FAIL {what}: launchctl {rc} {err}"); bad += 1
            continue
        print(f"     {what}: starting")
        if port is not None:
            wait.append((port, what))
    end = time.time() + WAIT
    while wait and time.time() < end:
        for item in [w for w in wait if answers(w[0])]:
            wait.remove(item); print(f"OK   {item[1]}: on")
        if wait:
            time.sleep(1)
    for _, what in wait:
        print(f"FAIL {what}: no answer after {WAIT:.0f} s"); bad += 1
    print("The models are on." if not bad else f"{bad} of {len(SERVICES)} did not start. Read the FAIL lines above.")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
