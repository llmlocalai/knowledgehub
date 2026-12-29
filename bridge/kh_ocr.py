#!/usr/bin/env python3
"""kh_ocr.py - read the scans. A scanned paper is a picture: search cannot see it until a program has read the letters. Run with the agent-server venv.

macOS reads each page by itself (Vision, on the chip's own engine). Nothing leaves the Mac and no language model is loaded, so it can run beside
everything else. The text is kept under the paper's own fingerprint in data/ocr, with how sure the reader was. When such a paper goes into the
library, nightly reading takes this text and does not read the page a second time. A page with an unsure reading is named, not hidden.

  run [minutes]   read what is still open, for that many minutes. Start it again and it goes on
  state           count. Writes data/ocr/state.json"""
from __future__ import annotations

import csv, hashlib, json, os, sys, time
from pathlib import Path

AI = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA"))
RAW = AI / "knowledge-bank/DOD-FM-Knowledge-Bank/_raw"
LIST = RAW / "_audit"
OUT = AI / "data/ocr"
SURE = .5                                                    # under this the reader itself was guessing


def papers() -> list[Path]:
    """The papers without readable text, from the newest audit of the raw store."""
    f = max(LIST.glob("needs-ocr-*.csv"), default=None)
    if not f:
        return []
    with open(f, encoding="utf-8-sig", newline="") as h:
        rows = [r.get("file") or "" for r in csv.DictReader(h)]
    return [p for p in (RAW / r for r in rows if r) if p.is_file()]


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def index() -> dict:
    try:
        return json.loads((OUT / "index.json").read_text())
    except (OSError, ValueError):
        return {}


def _put(p: Path, o) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    t = p.with_suffix(".tmp"); t.write_text(json.dumps(o)); t.replace(p)


def read_page(png: bytes) -> list[tuple[float, float, str, float]]:
    """(from top, from left, text, how sure) for each line of one page."""
    import Vision
    from Foundation import NSData
    h = Vision.VNImageRequestHandler.alloc().initWithData_options_(NSData.dataWithBytes_length_(png, len(png)), None)
    q = Vision.VNRecognizeTextRequest.alloc().init()
    q.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
    q.setUsesLanguageCorrection_(False)                      # it would "correct" account numbers and line items
    ok, _ = h.performRequests_error_([q], None)
    out = []
    for o in (q.results() or []) if ok else []:
        c = o.topCandidates_(1)
        if c:
            b = o.boundingBox()
            out.append((1 - b.origin.y - b.size.height / 2, b.origin.x, str(c[0].string()), float(c[0].confidence())))
    return out


def read_boxes(png: bytes) -> list[tuple[float, float, float, float, str]]:
    """The same eye, with the whole frame of each line: (left, top, right, bottom, text), 0 to 1 from the top left. A column of numbers is known by its right edge."""
    import Vision
    from Foundation import NSData
    h = Vision.VNImageRequestHandler.alloc().initWithData_options_(NSData.dataWithBytes_length_(png, len(png)), None)
    q = Vision.VNRecognizeTextRequest.alloc().init(); q.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate); q.setUsesLanguageCorrection_(False)
    ok, _ = h.performRequests_error_([q], None); out = []
    for o in (q.results() or []) if ok else []:
        c = o.topCandidates_(1)
        if c and str(c[0].string()).strip():
            b = o.boundingBox(); out.append((b.origin.x, 1 - b.origin.y - b.size.height, b.origin.x + b.size.width, 1 - b.origin.y, str(c[0].string())))
    return out


def rows(ls: list) -> str:
    """Pieces that stand at one height are one row, left to right. So a table keeps its rows."""
    out: list = []
    for y, x, t, _ in sorted(ls):
        if out and abs(out[-1][0] - y) < .006:
            out[-1][1].append((x, t))
        else:
            out.append([y, [(x, t)]])
    return "\n".join("  ".join(t for _, t in sorted(r)) for _, r in out)


def one(p: Path, page=read_page) -> dict:
    import pymupdf
    pages, sure = [], []
    with pymupdf.open(p) as d:
        for q in d:
            ls = page(q.get_pixmap(dpi=200).tobytes("png"))
            pages.append(rows(ls)); sure += [(len(t), c) for _, _, t, c in ls]
    n = sum(a for a, _ in sure)
    return {"pages": len(pages), "letters": n, "sure": round(sum(a * c for a, c in sure) / n, 3) if n else 0.0, "text": pages}


def state(say=print) -> dict:
    ps, ix = papers(), index()
    rel = {str(p.relative_to(RAW)) for p in ps}
    got = {k: v for k, v in ix.items() if k in rel}
    s = {"at": time.time(), "scans": len(ps), "read": len(got), "pages": sum(v["pages"] for v in got.values()), "unsure": sorted(k for k, v in got.items() if v["sure"] < SURE or v["letters"] < 40)[:200],
         "sure": round(sum(v["sure"] * v["letters"] for v in got.values()) / max(1, sum(v["letters"] for v in got.values())), 3)}
    s["n_unsure"] = sum(v["sure"] < SURE or v["letters"] < 40 for v in got.values())
    _put(OUT / "state.json", s)
    say(f"DONE {s['read']:,} of {s['scans']:,} scans are read, {s['pages']:,} pages. {s['n_unsure']:,} are unsure and stay on a list")
    return s


def run(minutes: float, page=read_page) -> int:
    end, ix, todo = time.time() + minutes * 60, index(), []
    for p in papers():
        if str(p.relative_to(RAW)) not in ix:
            todo.append(p)
    print(f"{len(todo):,} scans to read", flush=True)
    os.nice(10)
    t0 = time.time()
    for i, p in enumerate(todo, 1):
        if time.time() > end:
            print("The time is up. Start it again and it goes on here."); break
        k = str(p.relative_to(RAW))
        try:
            h = sha(p); f = OUT / h[:2] / f"{h}.json"
            r = json.loads(f.read_text()) if f.exists() else one(p, page)
            if not f.exists():
                _put(f, r)
            ix[k] = {"sha": h, "pages": r["pages"], "letters": r["letters"], "sure": r["sure"]}
        except Exception as e:  # noqa: BLE001  (one broken scan must not stop the others)
            ix[k] = {"sha": "", "pages": 0, "letters": 0, "sure": 0.0, "why": f"{type(e).__name__}: {e}"[:160]}
        if i % 10 == 0 or i == len(todo):
            _put(OUT / "index.json", ix)
            print(f"{i:,} of {len(todo):,}  {p.name[:70]}  {(time.time() - t0) / i:.1f} s each", flush=True)
            state(lambda *_: None)
    _put(OUT / "index.json", ix)
    state()
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["state"]: state(); sys.exit(0)
    if a[:1] == ["run"]: sys.exit(run(float(a[1]) if len(a) > 1 else 60))
    sys.exit(__doc__)
