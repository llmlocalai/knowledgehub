#!/usr/bin/env python3
"""kh_word.py - make a PDF from each Word paper that has none, so the PDF reader can read it and a page can be cited.

  list            which Word papers have no PDF next to them
  make [folder]   LibreOffice writes <name>__from-word.pdf next to the paper. Then a second program reads the paper itself, and both must hold the same words and numbers.
The Word file stays as it is. A PDF that does not match is thrown away. Record: _raw/_from-word.jsonl      Run with the agent-server venv (it has the PDF reader)."""
from __future__ import annotations

import collections, hashlib, json, os, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path

RAW = Path(os.environ.get("KH_BANK", "/Volumes/AI_DATA/knowledge-bank/DOD-FM-Knowledge-Bank")) / "_raw"; REC = RAW / "_from-word.jsonl"; MARK = "__from-word"
OFFICE = os.environ.get("KH_SOFFICE") or next((p for p in ("/Applications/LibreOffice.app/Contents/MacOS/soffice", shutil.which("soffice") or "") if p and Path(p).exists()), "")
TEXTUTIL = "/usr/bin/textutil"


def todo(root: Path) -> tuple[list[Path], int]:
    need, twin = [], 0
    for d, dirs, fs in os.walk(root):
        dirs[:] = [x for x in dirs if not x.startswith(".")]; have = {Path(f).stem.lower() for f in fs if f.lower().endswith(".pdf")}
        for f in sorted(fs):
            if not f.lower().endswith((".doc", ".docx")) or f.startswith(("~$", ".")): continue
            if Path(f).stem.lower() in have or f"{Path(f).stem}{MARK}".lower() in have: twin += 1
            else: need.append(Path(d) / f)
    return need, twin


def words(t: str) -> collections.Counter:
    return collections.Counter(re.findall(r"[a-z]{3,}|\d[\d,]*(?:\.\d+)?", t.lower().replace("\u00ad", "")))


def plain(f: Path, tmp: Path) -> str:
    """The paper's own words, read by another program than the one that made the PDF: Apple's textutil. Elsewhere LibreOffice's text export."""
    if Path(TEXTUTIL).exists(): return subprocess.run([TEXTUTIL, "-convert", "txt", "-stdout", str(f)], capture_output=True, timeout=120).stdout.decode("utf-8", "replace")
    subprocess.run([OFFICE, "--headless", f"-env:UserInstallation=file://{tmp}/p", "--convert-to", "txt:Text", "--outdir", str(tmp), str(f)], capture_output=True, timeout=180)
    return (tmp / f"{f.stem}.txt").read_text(errors="replace")


def same(a: str, b: str) -> tuple[bool, str]:
    """a: the paper, b: the PDF. Page headers repeat in a PDF, so more is allowed there and less is not."""
    x, y = words(a), words(b); n = sum(x.values())
    if n < 5: return False, "the paper has almost no words"
    miss = x - y; w = sum(miss.values()) / n; nums = [k for k in miss if k[0].isdigit() and len(k) > 1]; all_n = [k for k in x if k[0].isdigit() and len(k) > 1]
    ok = w <= .03 and len(nums) <= max(1, len(all_n) * .02)
    return ok, f"{100 * (1 - w):.1f}% of {n} words, {len(all_n) - len(nums)} of {len(all_n)} numbers" + (f", not found: {', '.join(nums[:5])}" if nums else "")


def make(f: Path) -> tuple[bool, str]:
    import pymupdf
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t); src = tmp / f"in{f.suffix.lower()}"; shutil.copyfile(f, src)
        r = subprocess.run([OFFICE, "--headless", f"-env:UserInstallation=file://{tmp}/p", "--convert-to", "pdf", "--outdir", str(tmp), str(src)], capture_output=True, text=True, timeout=300); pdf = tmp / "in.pdf"
        if not pdf.exists(): return False, "LibreOffice could not open it: " + (r.stderr or r.stdout).strip()[-120:]
        with pymupdf.open(pdf) as d: got = "\n".join(p.get_text() for p in d); pages = len(d)
        ok, why = same(plain(src, tmp), got)
        if not ok: return False, why
        out = f.with_name(f"{f.stem}{MARK}.pdf"); shutil.copyfile(pdf, out)
    with open(REC, "a", encoding="utf-8") as L: L.write(json.dumps({"from": str(f.relative_to(RAW)), "sha": hashlib.sha256(f.read_bytes()).hexdigest(), "pdf": out.name, "pages": pages, "check": why, "at": time.strftime("%Y-%m-%d %H:%M")}) + "\n")
    return True, f"{pages} pages, {why}"


def main() -> int:
    cmd, *a = sys.argv[1:] or ["list"]; root = (RAW / a[0]).resolve() if a else RAW.resolve()
    if not root.is_relative_to(RAW.resolve()) or not root.is_dir(): print("That folder is not in the raw store."); return 1
    need, twin = todo(root); print(f"{len(need) + twin} Word papers. {twin} have a PDF next to them. {len(need)} have none.", flush=True)
    if cmd == "list": [print("  " + str(f.relative_to(RAW.resolve()))) for f in need]; return 0
    if not OFFICE: print("LibreOffice is not installed. It is on the install list."); return 1
    good = 0
    for i, f in enumerate(need):
        try: ok, why = make(f)
        except (OSError, subprocess.TimeoutExpired, ValueError, RuntimeError) as e: ok, why = False, f"{type(e).__name__}"
        good += ok; print(f"{'OK  ' if ok else 'LOOK'} {i + 1}/{len(need)} {f.name}: {why}", flush=True)
    print(f"DONE {good} PDFs made, {len(need) - good} papers to look at. Let the folder in to make them searchable."); return 0


if __name__ == "__main__":
    sys.exit(main())
