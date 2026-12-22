#!/usr/bin/env python3
"""kh_ref.py - the FMR master list: every section, paragraph and subparagraph with its volume, chapter, page and words.
Run with the agent-server venv (PyMuPDF and pypdf). Reads the PDFs in the bank. Writes only data/reference/fmr.sqlite. No model.

  build [current|older|all]   read the PDFs, check every paragraph four ways, write the list
  exam [n]                    does search return the paragraph a title asks for, and from which edition?
  prefer on|off               rank the older volume files lower in search, or put them back
  home <edition> | unit <edition> <volume> <chapter> | find <words or reference>   -> JSON for the site

How a paragraph is checked: (1) a second PDF reader finds the same words on the same page, (2) no number is missing before it,
(3) the PDF's own bookmarks agree for sections and paragraphs, (4) it has words."""
from __future__ import annotations

import collections, hashlib, json, os, re, sqlite3, sys, time
from pathlib import Path

AI = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA"))
FMR = AI / "knowledge-bank/DOD-FM-Knowledge-Bank/01-Regulations/FMR-DoD-7000.14-R"
AUTH = AI / "knowledge-bank/source_authority.json"
OUT = AI / "data/reference"
DB = OUT / "fmr.sqlite"
SUM = OUT / "fmr-summary.json"
EDITION = {"current": "September 2026 edition, DoW 7000.14-R", "older": "Volume files downloaded in July 2026, DoD 7000.14-R"}
MON = "January|February|March|April|May|June|July|August|September|October|November|December"
HEAD = re.compile(r"Volume\s+(\d{1,2}[AB]?)(?:\s*,\s*(Chapter|Appendix|Addendum|Annex)\s+(\w+))?", re.I)
NUM = re.compile(r"^(\*?)\s*(\d{1,2}(?:\.\d{1,3}){1,7})(\.?)(?:\s+(.*))?$", re.S)
DOTS = re.compile(r"\.{6,}|(?:\. ){6,}")
WORD = re.compile(r"[a-z0-9$%§]+")

DDL = """
CREATE TABLE IF NOT EXISTS files(edition TEXT, name TEXT, sha TEXT, pages INT, at REAL, PRIMARY KEY(edition,name));
CREATE TABLE IF NOT EXISTS paras(id INTEGER PRIMARY KEY, edition TEXT, vol TEXT, ch TEXT, part INT, num TEXT, depth INT, title TEXT, text TEXT,
  page INT, page_end INT, label TEXT, issued TEXT, star INT, file TEXT, words REAL, gap TEXT, mark INT, ok INT, why TEXT, sha TEXT, twin INT, twin_score REAL);
CREATE INDEX IF NOT EXISTS u ON paras(edition,vol,ch,part);
CREATE INDEX IF NOT EXISTS n ON paras(num);
CREATE VIRTUAL TABLE IF NOT EXISTS fts USING fts5(title, text, content='paras', content_rowid='id', tokenize='porter unicode61');
"""


def words(t: str) -> list[str]:
    return WORD.findall(t.lower().replace("\u2011", "-"))


def runs(t: str, n=5) -> set[str]:
    w = words(t)
    return {" ".join(w[i:i + n]) for i in range(len(w) - n + 1)} if len(w) >= n else ({" ".join(w)} if w else set())


def lines(page) -> list[tuple]:
    """(x, y, text) for every printed line, parts of one line joined, top to bottom."""
    got = []
    for b in page.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            t = "".join(s["text"] for s in l["spans"] if s["size"] > 3).replace("\u00a0", " ").replace("\u202f", " ")
            if t.strip():
                got.append([l["bbox"][0], l["bbox"][1], t.strip()])
    got.sort(key=lambda r: (round(r[1] / 4), r[0]))
    out = []
    for x, y, t in got:
        if out and abs(out[-1][1] - y) < 4:
            out[-1][2] += " " + t
        else:
            out.append([x, y, t])
    return [tuple(r) for r in out]


def loud(t: str) -> bool:
    """Is this a section heading, in capitals? DoD, AvIP and the like may keep their small letters."""
    a = [ch for ch in t if ch.isalpha()]
    return bool(a) and sum(ch.isupper() for ch in a) / len(a) >= 0.7


def titled(t: str) -> bool:
    w = [x for x in re.findall(r"[A-Za-z][A-Za-z'’/&()-]*", t) if len(x) > 3]
    return bool(w) and sum(x[0].isupper() for x in w) / len(w) >= 0.6


def split_title(rest: str, depth: int) -> tuple[str, str]:
    """'Fund Adjustments.  DoW policy ...' -> title and words. A lone short line is a title."""
    m = re.match(r"([A-Z(\"“][^.]{2,110}?)\.\s{1,}(?=[A-Z(\"“0-9])", rest)
    if m and len(m[1].split()) <= 14 and (titled(m[1]) or len(m[1].split()) <= 3):
        return m[1].strip(), rest[m.end():].strip()
    if len(rest) < 130 and titled(rest) and not rest.rstrip().endswith((".", ";", ":", ",", "and", "or")):
        return rest.strip(), ""
    return "", rest


def follows(prev: list[int] | None, new: list[int]) -> tuple[bool, str]:
    """May `new` come right after `prev`? Also says which number is missing, if one or two are."""
    if prev is None:
        return new == [1, 0], ""
    p = prev[:1] if len(prev) == 2 and prev[1] == 0 else prev
    if len(new) == 2 and new[1] == 0:
        d = new[0] - p[0]
        return 1 <= d <= 3, f"{new[0] - 1}.0" if d > 1 else ""
    same = 0
    while same < min(len(p), len(new)) and p[same] == new[same]:
        same += 1
    if same == len(p):                      # a child: x.1
        return len(new) == same + 1 and 1 <= new[same] <= 2, ".".join(map(str, new[:-1] + [1])) if new[-1] == 2 else ""
    if same == len(new) - 1 and same >= 1:  # the next one at this level or a level above
        d = new[same] - p[same]
        return 1 <= d <= 3, ".".join(map(str, new[:-1] + [new[-1] - 1])) if d > 1 else ""
    return False, ""


MISSED: dict[str, list] = {}


def read_pdf(path: Path, edition: str, say=print) -> list[dict]:
    import pymupdf
    from pypdf import PdfReader
    import logging; logging.getLogger("pypdf").setLevel(logging.ERROR)
    doc = pymupdf.open(path)
    marks: dict[int, set] = collections.defaultdict(set)
    for _, t, p in doc.get_toc():
        m = re.match(r"\*?\s*(\d{1,2}\.\d{1,3})\b", t.strip())
        if m:
            marks[p].add(m[1])
    paras: list[dict] = []; cur = None; prev = None; unit = None; part = 0; refs = False
    for i, page in enumerate(doc):
        ls = lines(page)
        top = " ".join(t for _, y, t in ls if y < 80); h = HEAD.search(top)
        if not h:
            cur = None; continue
        vol = h[1].upper(); ch = (h[3] if (h[2] or "").lower() == "chapter" else f"{h[2]} {h[3]}" if h[2] else "") or ""
        d = re.search(rf"(\*?)\s*((?:{MON})\s+\d{{4}})", top); lab = next((t for _, y, t in reversed(ls) if y > 700 and re.fullmatch(r"[0-9A-Z]{1,4}[A-Z]?-[0-9A-Z-]{1,6}", t)), "")
        if (vol, ch) != unit:
            unit, prev, cur, part, refs = (vol, ch), None, None, 0, False
        body = [(x, y, t) for x, y, t in ls if not (y < 80 and (HEAD.search(t) or "7000.14" in t or re.fullmatch(rf"\*?\s*(?:{MON})\s+\d{{4}}", t))) and not (y > 700 and t == lab)]
        if sum(1 for _, _, t in body if DOTS.search(t)) >= 3:
            continue                         # a contents page
        for x, y, t in body:
            m = NUM.match(t) if x < 60 + 45 * 7 else None
            if m:
                n = [int(k) for k in m[2].split(".")]; rest = (m[4] or "").strip()
                big = len(n) == 2 and n[1] == 0
                if big and re.match(r"[–—-]\s", rest) or n == [1, 0] and prev and vol[0] == "7" and re.search(r"U\.S\.C|Public Law", rest):
                    refs, cur = True, None   # the list of laws behind a pay chapter, not the rule itself
                if refs:
                    continue
                if n == [1, 0] and rest and loud(rest) and prev is not None:
                    prev = None; part += 1   # an annex or a second text in the same chapter starts again at 1.0
                ok, gap = follows(prev, n)
                if ok and big and rest and not loud(rest):
                    ok = False
                if ok and not big and not rest and len(n) > 2:
                    ok = False
                if ok and gap and rest and rest[0].islower():
                    ok = False               # a reference that wrapped to a new line, not a new paragraph
                if ok:
                    title, first = split_title(rest, len(n))
                    cur = {"vol": vol, "ch": ch, "part": part, "num": m[2], "depth": 1 if big else len(n), "title": title, "text": first, "page": i + 1, "page_end": i + 1, "label": lab,
                           "issued": d[2] if d else "", "star": int(bool(m[1])), "gap": gap, "file": path.name, "row": y}
                    paras.append(cur); prev = n; continue
            if cur is None or refs:
                continue
            if vol[0] == "7" and re.fullmatch(r"(?:CHAPTER \w+\s*[-–]?\s*)?(?:REFERENCES|BIBLIOGRAPHY)", t):
                refs, cur = True, None; continue
            if cur["depth"] <= 2 and not cur["text"] and cur["title"] and cur["page"] == i + 1 and y - cur["row"] < 18 and len(t) < 90 and (loud(t) if cur["depth"] == 1 else x > 100 and not t.endswith(".")):
                cur["title"] += " " + t; cur["row"] = y; continue
            cur["text"] += ("\n" if re.match(r"[A-Z0-9a-z•]{1,3}[.)]\s|•|Table |Figure ", t) else " ") + t; cur["page_end"] = i + 1
        if i % 300 == 299:
            say(f"  {path.name}: page {i + 1} of {len(doc)}, {len(paras)} paragraphs so far", flush=True)
    # the four checks
    rd = PdfReader(str(path)); txt: dict[int, str] = {}
    def page2(p):
        if p not in txt:
            try:
                txt[p] = rd.pages[p - 1].extract_text() or ""
            except Exception:  # noqa: BLE001
                txt[p] = ""
        return txt[p]
    at = collections.defaultdict(set)
    for p in paras:
        at[p["num"]].add(p["page"])
    MISSED[path.name] = [{"num": m[1], "title": m[2][:90], "page": pg} for _, t, pg in doc.get_toc() for m in [re.match(r"\*?\s*(\d{1,2}\.\d{1,3})\.?\s+(.*)", t.strip())] if m and m[2][:1] not in "–—-" and not any(abs(q - pg) <= 1 for q in at.get(m[1], ()))]
    has_marks = sum(len(v) for v in marks.values()) > 20
    near = lambda p, n: any(n in marks.get(q, ()) for q in (p - 1, p, p + 1))
    kids = collections.Counter((p["vol"], p["ch"], p["part"], p["num"].rsplit(".", 1)[0]) for p in paras if p["depth"] > 2)
    for k, p in enumerate(paras):
        p["text"] = re.sub(r"[ \t]+", " ", p["text"]).strip()
        want = [f"{p['title']} {p['text']}".strip()]
        other = "".join(WORD.findall(" ".join(page2(q) for q in range(p["page"], min(p["page_end"], p["page"] + 12) + 1)).lower()))
        w = words(want[0]); step = max(1, len(w) // 60); tests = ["".join(w[j:j + 4]) for j in range(0, max(1, len(w) - 3), step)] if w else []
        p["words"] = round(sum(t in other for t in tests) / len(tests), 3) if tests else 0.0
        p["mark"] = 1 if not has_marks or p["depth"] > 2 or near(p["page"], p["num"]) else 0
        why = []
        if p["words"] < 0.9: why.append(f"the second reader found {p['words']:.0%} of the words")
        if p["gap"]: why.append(f"{p['gap']} is missing before it")
        if not p["mark"]: why.append("the PDF's own bookmarks do not list it here")
        nxt = paras[k + 1] if k + 1 < len(paras) else None
        if not p["text"] and not (nxt and nxt["num"].startswith(p["num"].removesuffix(".0") + ".") and nxt["vol"] == p["vol"]) and not p["title"]: why.append("no words")
        p["ok"], p["why"] = int(not why), "; ".join(why)
        if k % 2000 == 1999:
            say(f"  checked {k + 1} of {len(paras)}", flush=True)
    return paras


def sources(which: str) -> list[tuple[str, Path]]:
    cur = sorted(FMR.glob("Full-FMR-Policy-PDF_*.pdf"))[-1:]
    old = sorted(FMR.glob("FMR-Vol*.pdf"))
    return [("current", f) for f in cur if which in ("current", "all")] + [("older", f) for f in old if which in ("older", "all")]


def connect(ro=False):
    if ro:
        c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    else:
        OUT.mkdir(parents=True, exist_ok=True); c = sqlite3.connect(DB); c.executescript(DDL)
    c.row_factory = sqlite3.Row
    return c


COLS = "edition vol ch part num depth title text page page_end label issued star file words gap mark ok why sha".split()


def build(which: str) -> int:
    todo = sources(which)
    if not todo:
        print("No FMR PDF is in the library folder. Download it first."); return 1
    for ed, f in todo:
        t = time.time(); print(f"reading {f.name}", flush=True)
        paras = read_pdf(f, ed)
        c = connect()
        with c:
            c.execute("DELETE FROM paras WHERE edition=? AND " + ("1=1" if ed == "current" else "file=?"), (ed,) if ed == "current" else (ed, f.name))
            c.executemany(f"INSERT INTO paras({','.join(COLS)}) VALUES({','.join('?' * len(COLS))})",
                          [[{**p, "edition": ed, "sha": hashlib.sha256(p["text"].encode()).hexdigest()[:16]}[k] for k in COLS] for p in paras])
            c.execute("INSERT OR REPLACE INTO files VALUES(?,?,?,?,?)", (ed, f.name, hashlib.sha256(f.read_bytes()).hexdigest(), max((p["page_end"] for p in paras), default=0), time.time()))
            c.execute("INSERT INTO fts(fts) VALUES('rebuild')")
        good = sum(p["ok"] for p in paras)
        print(f"  {len(paras)} paragraphs, {good} passed every check, {len(paras) - good} to look at, {time.time() - t:.0f} s", flush=True)
        c.close()
    twins(); s = summary()
    print(f"DONE {s['paras']} paragraphs in {DB}")
    return 0


def twins() -> None:
    """For each older paragraph, the current paragraph with the most of its words, so an old reference can be carried over."""
    c = connect()
    cur = c.execute("SELECT id,vol,title,text FROM paras WHERE edition='current'").fetchall()
    old = c.execute("SELECT id,vol,title,text FROM paras WHERE edition='older'").fetchall()
    if not cur or not old:
        c.close(); return
    print("matching older paragraphs to current ones", flush=True)
    base = lambda v: re.sub(r"[AB]$", "", v) if not v.startswith("7") else v
    idx: dict = collections.defaultdict(list); size = {}
    for r in cur:
        s = runs(r["text"]) if len(words(r["text"])) >= 8 else set()
        size[r["id"]] = len(s)
        for x in s: idx[x].append(r["id"])
    out = []
    for r in old:
        s = runs(r["text"]) if len(words(r["text"])) >= 8 else set()
        hit = collections.Counter(i for x in s for i in idx.get(x, ())[:40])
        best = max(((n / max(1, min(len(s), size[i])) * min(1, 0.4 + n / max(1, len(s))), i) for i, n in hit.most_common(12)), default=(0, None))
        out.append((best[1] if best[0] >= 0.3 else None, round(min(1.0, best[0]), 2), r["id"]))
    with c: c.executemany("UPDATE paras SET twin=?, twin_score=? WHERE id=?", out)
    c.close()


def natural(v: str):
    m = re.match(r"(\d+)?(.*)", v or ""); return (int(m[1] or 999), m[2])


def summary() -> dict:
    c = connect(ro=True); eds = {}
    for ed in EDITION:
        rows = c.execute("SELECT vol, ch, COUNT(*) n, SUM(ok) ok, MIN(page) a, MAX(page_end) b, MAX(issued) issued, SUM(depth=1) s, MIN(file) file FROM paras WHERE edition=? GROUP BY vol, ch", (ed,)).fetchall()
        if not rows: continue
        first = {(r["vol"], r["ch"]): r["issued"] for r in c.execute("SELECT vol, ch, issued FROM paras WHERE edition=? GROUP BY vol, ch HAVING id=MIN(id)", (ed,))}
        units = sorted(({"vol": r["vol"], "ch": r["ch"], "n": r["n"], "ok": r["ok"], "pages": [r["a"], r["b"]], "issued": first.get((r["vol"], r["ch"]), ""), "sections": r["s"]} for r in rows), key=lambda u: (natural(u["vol"]), natural(u["ch"])))
        why = collections.Counter()
        for (w,) in c.execute("SELECT why FROM paras WHERE edition=? AND ok=0", (ed,)):
            for x in w.split("; "):
                why["the second reader disagrees" if "second reader" in x else "a number is missing before it" if "missing" in x else "not in the PDF's bookmarks" if "bookmarks" in x else "no words"] += 1
        t = c.execute("SELECT SUM(twin IS NOT NULL AND twin_score>=.8), SUM(twin IS NOT NULL AND twin_score<.8), SUM(twin IS NULL) FROM paras WHERE edition=? AND length(text)>40", (ed,)).fetchone()
        eds[ed] = {"name": EDITION[ed], "n": sum(u["n"] for u in units), "ok": sum(u["ok"] for u in units), "units": units, "why": dict(why), "moved": {"same": t[0] or 0, "changed": t[1] or 0, "gone": t[2] or 0} if ed == "older" else None,
                   "files": [dict(r) for r in c.execute("SELECT name, pages, at FROM files WHERE edition=?", (ed,))]}
    c.close()
    old = json.loads(SUM.read_text()) if SUM.exists() else {}
    s = {"missed": {**old.get("missed", {}), **{k: v[:60] for k, v in MISSED.items()}}, "at": time.time(), "paras": sum(e["n"] for e in eds.values()), "editions": eds, "exam": old.get("exam", []), "prefer": preferring()}
    save(SUM, s)
    return s


def save(f: Path, obj) -> None:
    t = f.with_suffix(".tmp"); t.write_text(json.dumps(obj)); t.replace(f)


def ref(r) -> str:
    return f"{'DoW' if r['edition'] == 'current' and not r['vol'].startswith('7') else 'DoD'} FMR Vol. {r['vol']}" + (f", Ch. {r['ch']}" if r["ch"] else "") + f", para. {r['num']}" + (f" (part {r['part'] + 1})" if r["part"] else "")


def view(r, full=True) -> dict:
    d = {k: r[k] for k in ("id", "edition", "vol", "ch", "part", "num", "depth", "title", "page", "page_end", "label", "issued", "star", "ok", "why", "words", "file", "twin_score")}
    return {**d, "ref": ref(r), "text": r["text"] if full else r["text"][:260]}


def unit(ed: str, vol: str, ch: str) -> dict:
    c = connect(ro=True)
    rows = c.execute("SELECT * FROM paras WHERE edition=? AND vol=? AND ch=? ORDER BY id", (ed, vol, ch)).fetchall()
    tw = {r["id"]: ref(r) for r in c.execute("SELECT * FROM paras WHERE id IN (SELECT twin FROM paras WHERE edition=? AND vol=? AND ch=?)", (ed, vol, ch))}
    out = [{**view(r), "now": tw.get(r["twin"])} for r in rows]
    c.close()
    return {"edition": ed, "vol": vol, "ch": ch, "rows": out}


ASK = re.compile(r"(?i)(?:vol(?:ume|\.)?\s*)(\d{1,2}[ab]?)(?:\s*,?\s*(?:ch(?:apter|\.)?\s*)(\w+))?(?:\s*,?\s*(?:para(?:graph|\.)?|section|sec\.?|§)?\s*(\d{1,2}(?:\.\d{1,3})+))?")


def find(q: str, n=12, only="") -> dict:
    c = connect(ro=True); m = ASK.search(q); rows = []
    if m and m[3]:
        rows = c.execute("SELECT * FROM paras WHERE num=? AND (vol=? OR vol LIKE ?) AND (?='' OR ch=?) ORDER BY edition, id LIMIT ?", (m[3], m[1].upper(), m[1].upper() + "_", m[2] or "", m[2] or "", n)).fetchall()
    if not rows:
        stop = {"the", "a", "an", "of", "for", "to", "in", "is", "are", "what", "how", "does", "do", "and", "or", "fmr", "say", "about", "when", "can", "be", "on", "it", "i", "with", "dod", "dow", "financial", "management", "regulation", "department", "defense", "war"} if re.search(r"(?i)financial management regulation|\bfmr\b", q) else {"the", "a", "an", "of", "for", "to", "in", "is", "are", "what", "how", "does", "do", "and", "or", "say", "about", "when", "can", "be", "on", "it", "i", "with"}
        w = [x for x in words(q) if x not in stop and len(x) > 1][:12]
        for glue in (" AND ", " OR "):
            if w and not rows:
                rows = c.execute(f"SELECT p.* FROM fts JOIN paras p ON p.id=fts.rowid WHERE fts MATCH ? AND (? = '' OR p.edition = ?) ORDER BY bm25(fts, 3.0, 1.0) + (p.edition='older') * 2.0 LIMIT ?", (glue.join(f'"{x}"' for x in w), only, only, n)).fetchall()
    tw = {r["id"]: ref(r) for r in c.execute(f"SELECT * FROM paras WHERE id IN ({','.join('?' * len(rows)) or 'NULL'})", [r["twin"] for r in rows])}
    out = [{**view(r), "now": tw.get(r["twin"])} for r in rows]
    c.close()
    return {"q": q, "rows": out}


def cards(q: str, n=3) -> list[dict]:
    """The paragraph a question names, word for word. When it only says FMR, the closest paragraphs of the edition in force."""
    if not DB.exists():
        return []
    m = ASK.search(q); named = bool(m and m[3])
    if not named and not re.search(r"(?i)\bfmr\b|financial management regulation|7000\.14", q):
        return []
    rows = find(q, n)["rows"] if named else [r for r in find(q, 8, "current")["rows"] if len(r["text"]) > 60][:n]
    return [{"source": f"{r['ref']} [{EDITION[r['edition']].split(',')[0]}]", "chunk": r["id"], "text": f"{r['title']}. {r['text']}".strip(". ")[:1600], "relevance": 1.0 if named else 0.9, "source_authority": ("master list, exact paragraph" if named else "master list, edition in force") + (f"; now {r['now']}" if r["now"] else "")} for r in rows]


def one(pid: int):
    c = connect(ro=True); r = c.execute("SELECT * FROM paras WHERE id=?", (pid,)).fetchone(); c.close()
    return r


# ------------------------------------------------ which edition does search bring back?
RANK = OUT / "search-authority.json"   # this site's own copy. The shared file also steers the nightly learner, so it is never changed from here
OLD_RULES = [{"pattern": f"01-Regulations/FMR-DoD-7000.14-R/{p}", "tier": 3, "label": "older FMR edition; the September 2026 edition replaced it"} for p in ("FMR-Vol", "Download-FMR")]


def preferring() -> bool:
    return RANK.exists()


def search_env() -> dict:
    return {"AGENT_SOURCE_AUTHORITY_FILE": str(RANK)} if RANK.exists() else {}


def prefer(on: bool) -> int:
    if on:
        d = json.loads(AUTH.read_text()); d["DOD-FM"] = OLD_RULES + d["DOD-FM"]; OUT.mkdir(parents=True, exist_ok=True); save(RANK, d)
    elif RANK.exists():
        RANK.replace(RANK.with_suffix(".off"))
    if SUM.exists():
        summary()
    print(f"DONE the older volume files rank {'below' if on else 'the same as'} the September 2026 edition for every search and mission on this site.\nThe chat server and the nightly learner keep their own ranking.")
    return 0


def exam(n: int) -> int:
    """No model writes the questions. A question is a paragraph's own title, asked in a plain sentence. The answer key is the paragraph."""
    import asyncio, random
    agent = os.environ.get("KH_AGENT", str(AI / "apps/agent-server")); sys.path.insert(0, agent); os.chdir(agent)
    os.environ.setdefault("AGENT_KB_TRACE_TAG", "hub-ref-exam"); os.environ.update(search_env())
    from tools.knowledge_base import search_knowledge_base
    c = connect(ro=True)
    pool = c.execute("""SELECT * FROM paras p WHERE edition='current' AND ok=1 AND depth BETWEEN 2 AND 4 AND length(text) BETWEEN 250 AND 2500 AND length(title) BETWEEN 14 AND 90 AND vol NOT LIKE '7%'
      AND (SELECT COUNT(*) FROM paras q WHERE q.edition='current' AND q.title=p.title)=1 ORDER BY id""").fetchall()
    c.close()
    if len(pool) < 10:
        print("Build the master list first."); return 1
    random.seed(7); pick = random.sample(pool, min(n, len(pool)))
    async def go():
        rows = []
        for k, p in enumerate(pick):
            q = f"What does the DoD Financial Management Regulation say about {p['title'][0].lower() + p['title'][1:]}?"
            r = await search_knowledge_base("DOD-FM", q, top_k=8)
            hits = r.get("results", []); want = runs(p["text"])
            got = [len(want & runs(h.get("text") or "")) / max(1, min(len(want), len(runs(h.get("text") or "")))) for h in hits]
            at = next((i + 1 for i, g in enumerate(got) if g >= .5), None)
            src = [str(h.get("source", "")) for h in hits]; kind = ["current" if "Full-FMR" in s else "older" if "FMR-Vol" in s or "Download-FMR" in s else "other" for s in src]
            book = [x["id"] for x in find(q, 3, "current")["rows"]]
            rows.append({"ref": ref(p), "q": q, "at": at, "book": p["id"] in book, "first": kind[0] if kind else "none", "top3": kind[:3]})
            print(f"{k + 1}/{len(pick)} {'found at ' + str(at) if at else 'not in the first 8'}; first card: {rows[-1]['first']} | {p['title'][:60]}", flush=True)
        return rows
    rows = asyncio.run(go()); m = len(rows)
    res = {"at": time.time(), "n": m, "top1": sum(r["at"] == 1 for r in rows), "top3": sum(bool(r["at"]) and r["at"] <= 3 for r in rows), "top8": sum(bool(r["at"]) for r in rows),
           "book3": sum(r["book"] for r in rows), "older_first": sum(r["first"] == "older" for r in rows), "current_first": sum(r["first"] == "current" for r in rows), "prefer": preferring(), "missed": [{"ref": r["ref"], "q": r["q"], "first": r["first"]} for r in rows if not r["at"]][:12]}
    s = json.loads(SUM.read_text()); s["exam"] = (s.get("exam", []) + [res])[-12:]; save(SUM, s)
    print(f"DONE right paragraph in the first 3: {res['top3']} of {m}; in the first 8: {res['top8']} of {m}; an older edition came first {res['older_first']} times; the master list alone has it in its first 3 for {res['book3']}")
    return 0


if __name__ == "__main__":
    cmd, *a = sys.argv[1:] or ["home"]
    if cmd == "build": sys.exit(build(a[0] if a else "all"))
    if cmd == "exam": sys.exit(exam(int(a[0]) if a else 40))
    if cmd == "prefer": sys.exit(prefer(a[0] == "on"))
    try:
        if not DB.exists():
            raise FileNotFoundError("The master list is not built yet.")
        out = unit(*a) if cmd == "unit" else find(" ".join(a)) if cmd == "find" else summary()
    except Exception as e:  # noqa: BLE001
        out = {"error": str(e)[:300]}
    print("@@KH@@" + json.dumps(out))
