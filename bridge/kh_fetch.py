#!/usr/bin/env python3
"""kh_fetch.py - save the files over 300 MB that the collector skipped, and go on where a broken download stopped.

Reads _collector/state.json (dead_urls of the kind "too_large") and changes nothing in it. Uses the folders, the key and the name of _collector/fetch_large.py.
A broken file keeps its part (.part) and a note of which version it was (.part.json). Next time the site is asked for the rest only (HTTP Range with If-Range).
A site that cannot do that, or that has a new version, sends the whole file, and it starts again. Finished means: the promised size, and it opens as a PDF."""
from __future__ import annotations

import datetime, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

BANK = Path(os.environ.get("KH_BANK", "/Volumes/AI_DATA/knowledge-bank/DOD-FM-Knowledge-Bank")); COLL, RAW = BANK / "_collector", BANK / "_raw"
UA = "AI_DATA-knowledge-collector/2.0 (personal research archive)"; TRIES = int(os.environ.get("KH_TRIES", "4")); REST = float(os.environ.get("KH_REST", "20"))
KEEP = float(os.environ.get("KH_KEEP_GB", "60")) * 1e9


def key() -> str:
    try: return next((l.split("=", 1)[1].strip().strip('"') for l in (COLL / "collector.env").read_text().splitlines() if l.startswith("DATA_GOV_API_KEY=")), "")
    except OSError: return ""


def dest(u: str) -> Path:
    for mark, d in (("CHRG-", "10-Congressional-Direction/Hearings/_large"), ("CPRT-", "10-Congressional-Direction/Committee-Prints/_large"), ("CRPT-", "10-Congressional-Direction/Committee-and-Conference-Reports/_large"),
                    ("Selected_Acquisition_Reports", "10-Congressional-Direction/Mandated-Reports/Selected-Acquisition-Reports/_large")):
        if mark in u: return RAW / d
    return RAW / "_large-other"


def name(u: str) -> str:
    m = re.search(r"packages/([^/]+)/", u); return (m[1] if m else Path(urllib.parse.unquote(urllib.parse.urlparse(u).path)).stem) + ".pdf"


def pull(url: str, out: Path) -> tuple[bool, str]:
    """One go. True when the file is whole."""
    part, note = out.with_suffix(".pdf.part"), out.with_suffix(".pdf.part.json"); have = part.stat().st_size if part.exists() else 0
    try: tag = json.loads(note.read_text()).get("tag", "")
    except (OSError, ValueError): tag = ""
    if not tag: have = 0      # without a mark of its version the old part cannot be trusted
    h = {"User-Agent": UA}
    if have: h.update({"Range": f"bytes={have}-", "If-Range": tag})
    with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=120) as r:
        on = have and r.status == 206 and re.match(rf"bytes {have}-", r.headers.get("Content-Range", ""))
        size = int((r.headers.get("Content-Range", "").rsplit("/", 1)[-1] if on else r.headers.get("Content-Length")) or 0) if (on and r.headers["Content-Range"][-1] != "*") or not on else 0
        fresh = r.headers.get("ETag") or r.headers.get("Last-Modified") or ""
        if fresh.startswith("W/"): fresh = r.headers.get("Last-Modified") or ""      # a weak mark does not prove the same bytes
        if not on:
            if have: print("     the site sent the whole file again, so it starts from zero", flush=True)
            have = 0; note.write_text(json.dumps({"tag": fresh, "size": size}))
        else: print(f"     goes on at {have / 1e6:.0f} of {size / 1e6:.0f} MB", flush=True)
        with open(part, "ab" if on else "wb") as f:
            step = have
            while b := r.read(1 << 20):
                f.write(b); have += len(b)
                if have - step > 1e8: step = have; print(f"     {have / 1e6:.0f}" + (f" of {size / 1e6:.0f}" if size else "") + " MB", flush=True)
    if size and have != size: return False, f"the line broke at {have / 1e6:.0f} of {size / 1e6:.0f} MB"
    with open(part, "rb") as f:
        head = f.read(1024); f.seek(max(0, have - 2048)); tail = f.read()
    if b"%PDF-" not in head or b"%%EOF" not in tail: part.unlink(); note.unlink(missing_ok=True); return False, "what came is not a whole PDF, so it was thrown away"
    part.replace(out); note.unlink(missing_ok=True); return True, f"{have / 1e6:.0f} MB"


def main() -> int:
    try: dead = json.loads((COLL / "state.json").read_text()).get("dead_urls", {})
    except (OSError, ValueError) as e: print(f"The collector's list could not be read: {type(e).__name__}"); return 1
    k, bad = key(), 0; todo = [u for u, v in dead.items() if v.get("kind") == "too_large"]; print(f"{len(todo)} big files on the list", flush=True)
    for u in todo:
        d = dest(u); n = name(u); out = d / n
        if out.exists() and out.stat().st_size > 0: print("SKIP " + n); continue
        d.mkdir(parents=True, exist_ok=True); s = os.statvfs(RAW)
        if s.f_bavail * s.f_frsize < KEEP: print(f"STOP less than {KEEP / 1e9:.0f} GB would stay free"); return 1
        print("GET  " + n, flush=True); ok, why = False, ""
        for i in range(TRIES):
            try: ok, why = pull(u.replace("api_key=REDACTED", f"api_key={k}"), out)
            except urllib.error.HTTPError as e:
                why = f"the site answered {e.code}"
                if e.code in (401, 403, 404, 410): break      # a no is a no: it is not asked again
                if e.code == 416: out.with_suffix(".pdf.part.json").unlink(missing_ok=True)
            except (OSError, ValueError) as e: why = f"the line broke ({type(e).__name__})"      # never the address: it holds the key
            if ok: break
            print(f"     try {i + 1}: {why}", flush=True)
            if i + 1 < TRIES: time.sleep(REST * (i + 1))
        if ok:
            print(f"OK   {n} {why}", flush=True)
            with open(RAW / "_large-files.jsonl", "a") as L: L.write(json.dumps({"url": u, "path": str(out), "bytes": out.stat().st_size, "ts": datetime.datetime.now().isoformat()}) + "\n")
        else: bad += 1; print(f"FAIL {n}: {why}. The part that came is kept, and the next run goes on from there." if out.with_suffix(".pdf.part").exists() else f"FAIL {n}: {why}", flush=True)
    print(f"DONE {len(todo) - bad} of {len(todo)} are here."); return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
