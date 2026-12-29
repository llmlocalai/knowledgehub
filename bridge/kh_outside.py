"""What people outside a program say about it: GAO, CBO and the auditors, page by page, in one searchable file. No model.
    python kh_outside.py                 read new files
    python kh_outside.py "CVN[- ]?79"    sentences about it, the newest report first
"""
from __future__ import annotations
import os, re, sqlite3, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

AI = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA")); BANK = AI / "knowledge-bank/DOD-FM-Knowledge-Bank/_raw"
DB = Path(os.environ.get("KH_OUTSIDE") or AI / "data/reference/outside.sqlite")
ROOTS = ["12-Oversight", "07-Financial-Statements-and-Audit-Reports/DoD-OIG-Financial-Statement-Audits"]


def read(f):
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    try:
        with pymupdf.open(f) as d: return f, [re.sub(r"[ \t]*\n[ \t]*", " ", re.sub(r"(\w)-\n(\w)", r"\1\2", p.get_text().replace("\u03d0", "f").replace("\ufb01", "fi").replace("\ufb02", "fl"))) for p in d]
    except Exception:
        return f, None


def year(f) -> int:
    m = re.findall(r"FY(\d{4})", f) or re.findall(r"gao-(\d\d)-", f); return max([int(x) if len(x) == 4 else 2000 + int(x) for x in m] or [2026 if "/CBO/" in f else 0])


def build(limit=165):
    t0 = time.time(); c = sqlite3.connect(DB); c.execute("create table if not exists file(name text primary key, year int, pages int, note text)"); c.execute("create table if not exists page(file text, no int, text text)")
    have = {x for x, in c.execute("select name from file")}; fs = [str(f) for r in ROOTS for f in sorted((BANK / r).rglob("*.pdf")) if str(f.relative_to(BANK)) not in have and "_removed" not in str(f)]
    fs.sort(key=lambda f: -year(f)); n = 0
    with ProcessPoolExecutor(os.cpu_count()) as P:
        for i in range(0, len(fs), 40):
            if time.time() - t0 > limit: break
            for f, T in P.map(read, fs[i:i + 40]):
                k = str(Path(f).relative_to(BANK)); c.execute("insert or replace into file values(?,?,?,?)", (k, year(k), len(T or []), "" if T and any(T) else "no text")); c.executemany("insert into page values(?,?,?)", [(k, j + 1, t) for j, t in enumerate(T or []) if t.strip()]); n += 1
            c.commit()
    c.execute("create index if not exists pf on page(file)"); c.commit()
    left = len(fs) - n; print(f"{n} files read, {left} left,", c.execute("select count(*),sum(pages),sum(note<>'') from file").fetchone(), round(time.time() - t0), "s"); return left


SAY = re.compile(r"\$ ?[\d,.]+|\b20[2-4]\d\b|\bpercent\b|delay|late\b|overrun|weakness|not (?:reported?|recorded?|account)|cost (?:growth|increase)", re.I)


def said(rx, most=6, since=2022, also=None) -> list[dict]:
    """Whole sentences that name it and carry a figure, a date or a finding. The newest reports first, three sentences of one report at most."""
    if not DB.exists(): return []
    r = re.compile(rx, re.I); a = re.compile(also, re.I) if also else None; c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True); c.create_function("hit", 1, lambda t: bool(r.search(t))); out = []
    for f, y, no, t in c.execute("select file,year,no,text from page join file on file=name where year>=? and hit(text) order by year desc", (since,)):
        S = [re.sub(r"(?<=[.!?])\s*\d{1,3}\.?$", "", " ".join(x.split())) for x in re.split(r"(?<!\b[A-Z][.])(?<!U\.S\.)(?<=[.!?\u201d])(?:\d{1,3})?\s+(?=[A-Z\u201c])", t)]
        for i, s in enumerate(S):
            if not r.search(s): continue
            for k, s in enumerate(S[i:i + 4]):                # the next sentences may speak of it as "the ship" or "the aircraft" and hold the figure
                if k and (r.search(s) or not re.search(r"\$", s) or not re.search(r"\bthe (?:ship|aircraft|program|missile|submarine)(?:[\u2019']s (?:total )?cost| will cost| would cost| cost)", s, re.I)): continue
                if SAY.search(s) and (not a or a.search(s)) and 60 < len(s) < 420 and s[-1:] in ".!?0123456789" and s[0].isupper() and len(re.findall(r"\d[\d,.]*", s)) < 14 and "...." not in s:
                    out.append(dict(text=s, file=f, page=no, year=y, w=len(re.findall(r"\$", s)) * 2 + len(SAY.findall(s))))
    out.sort(key=lambda x: (-x["year"], -x["w"])); n: dict = {}; keep = []
    for x in out:
        if n.get(x["file"], 0) < 3 and not any(x["text"][:60] == k["text"][:60] for k in keep): keep.append(x); n[x["file"]] = n.get(x["file"], 0) + 1
    return keep[:most]


if __name__ == "__main__":
    if len(sys.argv) > 1:
        for x in said(sys.argv[1]): print(f"- {x['text']} ({x['file'].split('/')[-1]}, page {x['page']})")
    else: build()
