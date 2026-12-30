"""What people outside a program say about it: GAO, CBO, the auditors and the Congressional Research Service, page by page, in one searchable file. No model.
Each report carries its own date (printed on its first pages), because the day it was downloaded says nothing about how old its numbers are.
    python kh_outside.py                 read new files
    python kh_outside.py "CVN[- ]?79"    sentences about it, the newest report first
"""
from __future__ import annotations
import os, re, sqlite3, sys, time
from datetime import date
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

AI = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA")); BANK = AI / "knowledge-bank/DOD-FM-Knowledge-Bank/_raw"
DB = Path(os.environ.get("KH_OUTSIDE") or AI / "data/reference/outside.sqlite")
ROOTS = ["12-Oversight", "07-Financial-Statements-and-Audit-Reports/DoD-OIG-Financial-Statement-Audits"]
LIVE = ["12-Oversight", "08-CRS-Congressional-Research-Service/Weapon-Systems"]      # the collector files new reports beside _raw, not in it. The GAO weapon assessment of July 2026 lay there unread until December 29
CRS = "08-CRS-Congressional-Research-Service/All-Reports"      # 22,000 reports on every subject. Those whose title speaks of the forces, their weapons and their money are read
ARMS = re.compile(r"_(?=.*(?:Navy|Air-Force|Army(?!-Corps)|Marine-Corps|Missile|Bomber|Fighter|Aircraft|Submarine|Destroyer|Frigate|Carrier|Shipbuild|Weapon|Defense-(?:Acq|Primer|Budget|Appro)|DOD|Golden-Dome|Iron-Dome|Hypersonic|Nuclear-(?:Forces|Weap|Armed)|Munition|Helicopter|Unmanned|Uncrewed|Drone|Space-Force|Sentinel|Virginia-Class|Columbia-Class|F-35|F-47|B-21|C-130|V-22|Artillery|Combat-Vehicle|Amphibious|Trident|Patriot|THAAD|Aegis|Military-(?:Aviation|Vehicle)|Selected-Acquisition|NDAA|National-Defense-Auth))", re.I)
MONTH = "January February March April May June July August September October November December".split()


def name(f) -> str:
    """A paper by its place: under _raw as before, beside it with bank/ in front."""
    f = Path(f); return str(f.relative_to(BANK)) if BANK in f.parents else "bank/" + str(f.relative_to(BANK.parent))


def own_day(T, known=0) -> str:
    """The date a report gives itself. The newest one on its first two pages, because an update stands beside the first edition."""
    t = " ".join(T[:2])[:6000]; t = re.sub(r"\b(" + "|".join(MONTH) + r")\b", lambda m: m[0].title(), t, flags=re.I); out = []
    for m in re.finditer(r"\b(" + "|".join(MONTH) + r")\s+(?:(\d{1,2}),\s*)?((?:19|20)\d\d)\b", t):
        try: out.append(date(int(m[3]), MONTH.index(m[1]) + 1, int(m[2] or 1)).isoformat())
        except ValueError: pass
    if not out:                                                # covers with spaced letters: "J A N U A R Y 2 9 , 2 0 1 6"
        for m in re.finditer("(" + "|".join(MONTH) + r")(\d{1,2}),((?:19|20)\d\d)", re.sub(r"\s+", "", t), re.I):
            try: out.append(date(int(m[3]), [x.lower() for x in MONTH].index(m[1].lower()) + 1, int(m[2])).isoformat())
            except ValueError: pass
    now = date.today().isoformat(); out = [d for d in out if d <= now]
    if known > 1980: out = [d for d in out if known - 1 <= int(d[:4]) <= known + 1]      # "annually through March 2018" in a report of 2013 is not its date
    return max(out, default="")


def made(f) -> str:
    """The day the file itself was made. Used only when the report prints no date."""
    import pymupdf
    try:
        with pymupdf.open(f) as d: m = re.match(r"D:(\d{4})(\d\d)(\d\d)", (d.metadata or {}).get("creationDate") or ""); return "-".join(m.groups()) if m and "1980" < m[1] else ""
    except Exception: return ""  # noqa: BLE001


def num(k) -> int:
    """The year in the number of a report: gao-13-311, DODIG-2023-070, D-2006-014, CRS files by their own day."""
    m = re.search(r"(?i)(?:^|/)(?:t-)?(?:gao|aimd|nsiad)[-_a-z]*-?(\d\d)-\d", k) or re.search(r"(?:DODIG|DOWIG|D)-((?:19|20)\d\d)-\d", k)
    return 0 if not m else int(m[1]) if len(m[1]) == 4 else (2000 if int(m[1]) < 60 else 1900) + int(m[1])


def undated(c, limit=120) -> int:
    """Reports without a date are asked again, with the newer reader of dates."""
    t0 = time.time(); n = 0
    for (k,) in c.execute("select name from file where coalesce(day,'')=''").fetchall():
        if time.time() - t0 > limit: break
        d = own_day([t for t, in c.execute("select text from page where file=? and no<=4 order by no", (k,))], num(k)) or made(BANK.parent / k[5:] if k.startswith("bank/") else BANK / k) or "0000"      # 0000: looked at, no date anywhere
        c.execute("update file set day=? where name=?", (d, k)); n += 1
    c.commit(); return n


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
    if "day" not in [x[1] for x in c.execute("pragma table_info(file)")]:
        c.execute("alter table file add column day text"); c.executemany("update file set day=? where name=?", [(own_day([t for t, in c.execute("select text from page where file=? and no<=2 order by no", (n,))]), n) for n in have]); c.commit()
    undated(c); fs += [str(f) for r in LIVE for f in sorted((BANK.parent / r).rglob("*.pdf")) if name(f) not in have]
    fs += [str(f) for f in sorted((BANK / CRS).glob("CRS-*.pdf")) if ARMS.search(f.name) and str(f.relative_to(BANK)) not in have]
    fs.sort(key=lambda f: -year(f)); n = 0
    with ProcessPoolExecutor(os.cpu_count()) as P:
        for i in range(0, len(fs), 40):
            if time.time() - t0 > limit: break
            for f, T in P.map(read, fs[i:i + 40]):
                k = name(f); d = own_day(T or [], num(k)) or made(f) or '0000'; c.execute("insert or replace into file(name,year,pages,note,day) values(?,?,?,?,?)", (k, int(d[:4] or 0) if "08-CRS" in k or k.startswith("bank/") and d else year(k), len(T or []), "" if T and any(T) else "no text", d)); c.executemany("insert into page values(?,?,?)", [(k, j + 1, t) for j, t in enumerate(T or []) if t.strip()]); n += 1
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
