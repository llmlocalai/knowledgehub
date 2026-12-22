#!/usr/bin/env python3
"""kh_backup.py - is there a copy of the brain on another disk, and does a copy really open? Reads and reports. It never writes to a backup drive.

  check   the newest database copy, which drives are attached, and whether Time Machine carries the copies to its own disk
  test    put the newest copy into a throwaway database, count the rows against the live one, delete it (apps/ops/pg_restore_test.sh)

The drive BackUP belongs to Time Machine. macOS keeps every other program out of it on purpose, so do not change its permissions.
Report: data/reference/backup.json"""
from __future__ import annotations

import json, os, plistlib, re, subprocess, sys, time
from pathlib import Path

AI = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA")); OUT = AI / "data/reference/backup.json"; DUMPS = AI / "backups/postgres"
OPS = AI / "apps/ops"; VOLS = Path(os.environ.get("KH_VOLUMES", "/Volumes")); TM = Path("/Library/Preferences/com.apple.TimeMachine.plist")
DAY = 86400


def run(*a: str, t: int = 40) -> str:
    try: r = subprocess.run(a, capture_output=True, text=True, timeout=t); return (r.stdout + (("\n" + r.stderr) if r.returncode else "")).strip()
    except (OSError, subprocess.TimeoutExpired) as e: return f"error: {type(e).__name__}"


def stamp(s: str) -> float | None:
    """2026-12-22-013003 in a backup's name is local time."""
    m = re.search(r"(\d{4})-?(\d\d)-?(\d\d)-(\d\d)(\d\d)(\d\d)", s or "")
    return time.mktime(tuple(map(int, m.groups())) + (0, 0, -1)) if m else None


def disk(info: str) -> str:
    """The physical disk under a volume: two volumes with the same answer die together."""
    m = re.search(r"APFS Physical Store:\s*(disk\d+)", info) or re.search(r"Part of Whole:\s*(disk\d+)", info)
    return m[1] if m else ""


def drives() -> list[dict]:
    rows = []
    for v in sorted(VOLS.iterdir()) if VOLS.is_dir() else []:
        if not v.is_dir() or v.name.startswith("."): continue
        i = run("/usr/sbin/diskutil", "info", str(v)); g = lambda k: (re.search(rf"^\s*{k}:\s*(.+)$", i, re.M) or [0, ""])[1].strip()
        try: s = os.statvfs(v); free, size = s.f_bavail * s.f_frsize, s.f_blocks * s.f_frsize
        except OSError: free = size = 0
        rows.append({"name": v.name, "disk": disk(i), "format": g("File System Personality") or g("Type \\(Bundle\\)"), "where": g("Device Location"), "bus": g("Protocol"), "read_only": g("Volume Read-Only"), "write": os.access(v, os.W_OK), "free": free, "size": size, "link": v.is_symlink()})
    return rows


def machine() -> dict:
    """What Time Machine says. Some answers need Full Disk Access; then they stay empty and the report says so."""
    d = run("/usr/bin/tmutil", "destinationinfo"); l = run("/usr/bin/tmutil", "latestbackup"); st = run("/usr/bin/tmutil", "status"); last = [stamp(l)]
    try:
        for x in plistlib.loads(TM.read_bytes()).get("Destinations", []): last += [t.timestamp() - time.timezone if t.tzinfo is None else t.timestamp() for t in x.get("SnapshotDates", [])]
    except (OSError, ValueError, plistlib.InvalidFileException): pass
    kept = {p: run("/usr/bin/tmutil", "isexcluded", str(AI / p)).startswith("[Included]") for p in ("backups/postgres", "apps", "data", "pgdata", "models", "_to_delete")}
    return {"name": (re.search(r"Name\s*:\s*(.+)", d) or [0, ""])[1].strip(), "last": max([x for x in last if x] or [0]) or None, "running": "Running = 1" in st, "carries": kept, "said": l[:160]}


def newest() -> dict | None:
    f = sorted(DUMPS.glob("llmpowerhouse-*.pgdump"), key=lambda p: p.stat().st_mtime)
    return {"file": f[-1].name, "bytes": f[-1].stat().st_size, "at": f[-1].stat().st_mtime, "kept": len(f), "days": [time.strftime("%Y-%m-%d", time.localtime(p.stat().st_mtime)) for p in f]} if f else None


def verdict(n: dict | None, tm: dict, test: dict, now: float) -> list[dict]:
    r = []; add = lambda ok, say, fix="": r.append({"ok": ok, "say": say, "fix": "" if ok else fix})
    add(bool(n) and now - n["at"] < 1.5 * DAY, f"The newest database copy is {(now - n['at']) / 3600:.0f} hours old." if n else "There is no database copy.", "Read logs/pg-backup.log.")
    add(tm["carries"].get("backups/postgres", False), "Time Machine includes the database copies." if tm["carries"].get("backups/postgres") else "Time Machine does not include the database copies.", "System Settings, General, Time Machine, Options: take backups off the list of exclusions.")
    if tm["last"]: add(now - tm["last"] < 2 * DAY and bool(n) and tm["last"] > n["at"] - 1.5 * DAY, f"Time Machine finished its last backup {(now - tm['last']) / 3600:.0f} hours ago.", "Open the Time Machine menu and press Back Up Now. If it fails, the disk may be full.")
    else: r.append({"ok": None, "say": "macOS did not tell this program when Time Machine last finished.", "fix": "Look at the Time Machine menu at the top of the screen."})
    t = stamp(str(test.get("dump", ""))); add(bool(test.get("ok")) and bool(t) and now - t < 35 * DAY, f"A copy was opened and counted on {time.strftime('%B %d', time.localtime(t))}." if t else "No copy was ever opened.", "Press Test a restore. A copy nobody opened is a hope.")
    return r


def check() -> int:
    now = time.time(); n, tm, dr = newest(), machine(), drives()
    try: test = json.loads((AI / "logs/pg-restore-test.status.json").read_text())
    except (OSError, ValueError): test = {}
    home = next((d["disk"] for d in dr if d["name"] == AI.name), ""); spare = [d["name"] for d in dr if d["disk"] and d["disk"] != home and d["write"] and d["name"] != tm["name"] and not d["link"]]
    v = verdict(n, tm, test, now)
    for x in v: print(("OK    " if x["ok"] else "?     " if x["ok"] is None else "FIX   ") + x["say"] + (" " + x["fix"] if x["fix"] else ""), flush=True)
    print("\nDrives on this Mac")
    for d in dr: print(f"  {d['name']:20s} {d['disk'] or '?':7s} {d['format'] or '?':18s} {d['where'] or '?':9s} {d['free'] / 1e9:7.0f} GB free of {d['size'] / 1e9:.0f}  {'can be written' if d['write'] else 'not writable'}{'  (Time Machine)' if d['name'] == tm['name'] else ''}{'  same disk as AI_DATA' if d['disk'] and d['disk'] == home and d['name'] != AI.name else ''}")
    print(f"\nTime Machine: disk {tm['name'] or 'not told'}, {'running now' if tm['running'] else 'resting'}. It carries: " + ", ".join(k for k, x in tm["carries"].items() if x)); print("tmutil said: " + tm["said"])
    print("A drive that could hold one more copy: " + (", ".join(spare) or "none"))
    OUT.parent.mkdir(parents=True, exist_ok=True); OUT.write_text(json.dumps({"at": now, "rows": v, "copy": n, "machine": tm, "drives": dr, "spare": spare, "test": test}, ensure_ascii=False))
    print(f"DONE {sum(x['ok'] is True for x in v)} of {len(v)} good."); return 0


def test() -> int:
    n = newest()
    if not n: print("There is no database copy to open."); return 1
    if os.statvfs(AI).f_bavail * os.statvfs(AI).f_frsize < 150e9: print("Less than 150 GB is free on AI_DATA, so the test copy might not fit. Nothing was done."); return 1
    print(f"Opening {n['file']} in a throwaway database. The live one is only read.", flush=True)
    rc = subprocess.call(["/bin/zsh", str(OPS / "pg_restore_test.sh"), str(DUMPS / n["file"])]); check(); return rc


if __name__ == "__main__":
    sys.exit(test() if sys.argv[1:] == ["test"] else check())
