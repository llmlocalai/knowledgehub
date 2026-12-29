#!/usr/bin/env python3
"""kh_catalog.py - the book of sources: every kind of source and every document that is held, what became of it, what it is good for, and what is missing. Stdlib only. Reads only.
What a kind is good for stands in catalog-dod-fm.json, the file of this subject. All the rest is counted here: files, years, status, gaps, and the collector's own word.

Status of a document, the furthest it came:
  facts    its numbers stand in a table that is used      search   its text is in the search library
  looked   its pages were looked through once             held     it lies on the disk and nothing uses it
Verdict of a kind: in use, search only, not used yet, not held. Beside it, whether its collector still gets through.
usage: kh_catalog.py            build, and print the text
       kh_catalog.py indexed    the paths that the library really holds (agent-server venv, database)"""
from __future__ import annotations

import hashlib, json, os, re, sqlite3, sys, threading, time
from collections import Counter
from pathlib import Path

from kh_ideas import AI, BANK, SKIP, TIME, load

HERE = Path(__file__).resolve().parent; COLL = BANK / "_collector"; REF = AI / "data/reference"; LAB = Path(os.environ.get("KH_LAB", AI / "logs/hub-lab"))
DB = Path(os.environ.get("KH_CATALOG", REF / "catalog.sqlite")); WORLD = HERE / "catalog-dod-fm.json"
HOUR, LOCK = 3 * 3600, threading.Lock()
WORDS: dict = {}                                             # plain names for folder names, from the file of the subject
NOT = re.compile(r"\.(sh|py|bak|log|plist|part|tmp|lock|jsonl)$|^\.|\.bak", re.I)
STAMP = re.compile(r"_?20\d\d-\d\d-\d\d(?=(_r\w+)?\.\w+$)")
plain = lambda f: STAMP.sub("", f).lower()


def kind(rel: Path) -> str:
    """The folder without the raw store, years and days in between, three steps deep."""
    return "/".join([re.sub(r"-20\d\d-\d\d-\d\d$", "", p) for p in rel.parent.parts if p not in ("_raw", "_Archive", "_Year-Level") and not TIME.match(p)][:3])


def nice(k: str) -> str:
    """A folder name as words: 11-Budget-Justification/02_Army/30_Procurement -> Army: Procurement."""
    ps = [WORDS.get(p) or re.sub(r"^\d+[-_]|^_", "", p).replace("_", " ").replace("-", " ").strip() for p in k.split("/")[1:]]; ps = [WORDS.get(p, p) for p in ps if p]; ps = [WORDS.get("*" + k.split("/")[0], ""), *ps] if len(ps) == 1 else ps; return ": ".join(p[:1].upper() + p[1:] for p in ps if p) or WORDS.get("*", k)


def years(rel: str) -> list[int]:
    now = time.localtime().tm_year + 2; return [y for y in map(int, re.findall(r"(?<!\d)((?:19|20)\d\d)(?!\d)", STAMP.sub("", rel))) if 1940 <= y <= now]


def spans(ys: list[int]) -> str:
    """1999, 2001 to 2004"""
    out, ys = [], sorted(ys)
    for y in ys:
        if out and out[-1][1] == y - 1: out[-1][1] = y
        else: out.append([y, y])
    return ", ".join(str(a) if a == b else f"{a} to {b}" for a, b in out)


def rows(db: Path, q: str) -> list:
    if not db.exists(): return []
    try:
        c = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=5)
        try: return c.execute(q).fetchall()
        finally: c.close()
    except sqlite3.Error: return []


def build(indexed=None) -> dict:
    """One walk over the disk. indexed: the paths in the library when the database said so, else the folder decides."""
    W = json.loads(WORLD.read_text(encoding="utf-8")); fed = re.compile(W["fed"]); rules = [(re.compile(r["m"]), r) for r in W["rules"]]; WORDS.clear(); WORDS.update(W["words"]); same = set(W["same"])
    facts = {r[0].split("::")[0].strip() for r in [*rows(REF / "gold.sqlite", "SELECT paper FROM papers"), *rows(REF / "held.sqlite", "SELECT paper FROM papers WHERE rows > 0")]}; twin = {plain(p.rsplit("/", 1)[-1]) for p in facts}
    G = {r[0]: r[1:] for r in rows(REF / "held.sqlite", "SELECT paper, pages, blank, tables, contracts, accounts, lines, programs FROM gist")}; D = []
    for d, ds, fs in os.walk(BANK):
        ds[:] = sorted(x for x in ds if x == "_Archive" and Path(d) != BANK and "Execution" not in d or not SKIP.match(x))      # a shelf called archive inside a subject is a shelf like any other
        for f in fs:
            if NOT.search(f): continue
            p = Path(d) / f; r = p.relative_to(BANK)
            if len(r.parts) < 2: continue
            try: n = p.stat().st_size
            except OSError: continue
            D.append((str(r), f, kind(r), n, "_raw" in r.parts))
    here = lambda r, raw: r in indexed if indexed is not None else not raw; key = lambda f, n: (Path(f).suffix.lower(), n)      # the raw copy and the working copy of one paper have two names. Same length and same bytes at three places make them one
    of: dict = {}
    for r, f, k, n, raw in D:
        if n > 5000 and (r in facts or here(r, raw)): of.setdefault(key(f, n), []).append((r, r in facts))
    marks: dict = {}
    def mark(r, n):
        if r not in marks:
            try:
                with open(BANK / r, "rb") as h: marks[r] = hashlib.md5(b"".join((h.seek(int(n * x)), h.read(4096))[1] for x in (0, .45, .9))).digest()
            except OSError: marks[r] = r
        return marks[r]
    def like(r, f, n):
        c = of.get(key(f, n)); m = mark(r, n) if c and not any(x == r for x, _ in c) else None; hit = [y for x, y in c if mark(x, n) == m] if m else []; return "facts" if any(hit) else "search" if hit else ""
    lib = {plain(f) for r, f, k, n, raw in D if (r in indexed if indexed is not None else not raw)}; out, K = [], {}
    for r, f, k, n, raw in D:
        t = like(r, f, n); s = "facts" if fed.search(k) or r in facts or plain(f) in twin or t == "facts" else "search" if here(r, raw) or plain(f) in lib or t else "looked" if r in G else "held"; ys = years(r); g = G.get(r)
        has = ", ".join(w for w, v in zip(("tables", "contracts", "accounts", "budget lines", "programs"), (g[2], g[3], g[4], g[5], g[6])) if v) if g else ""
        out.append((r, STAMP.sub("", f), k, k.split("/")[0], Path(f).suffix.lower()[1:], n, max(ys) if ys else None, s, has, g[0] if g else None, g[1] if g else None))
        x = K.setdefault(k, {"files": 0, "bytes": 0, "n": Counter(), "years": Counter(), "ext": Counter(), "has": Counter(), "blank": 0}); x["files"] += 1; x["bytes"] += n; x["n"][s] += 1; x["years"].update(set(ys)); x["ext"][Path(f).suffix.lower()[1:]] += 1; x["has"].update(h for h in has.split(", ") if h); x["blank"] += bool(g and g[1] > 2)
    I = load(LAB / "ideas.json", {}); idea = {}
    for i in (I.get("ideas") or {}).values():
        t = kind(Path(i["source"].rsplit(" ", 1)[0]) / "x"); idea[t] = i["state"] if idea.get(t) != "kept" else "kept"
    S = {x["id"]: x for x in load(COLL / "sources.json", {}).get("sources", [])}; H = load(COLL / "state.json", {}).get("sources", {}); at: dict = {}
    for i, x in S.items(): at.setdefault(kind(Path(x["dest"]) / "x"), []).append({"id": i, "title": x["title"], "why": str(x.get("why") or ""), "health": (H.get(i) or {}).get("health"), "last": (H.get(i) or {}).get("last_run"), "cadence": x.get("cadence")})
    kinds = []
    for k, x in K.items():
        c = at.get(k, []); r = next((r for rx, r in rules if rx.search(k)), None); n, f = x["n"], x["files"]
        ys = sorted(y for y, m in x["years"].items() if m >= 1 and y >= 1990); say = []; top = [y for y in ys if x["years"][y] >= max(1, .1 * max(x["years"].values()))]
        gap = [y for y in range(min(top), max(top)) if y not in x["years"]] if len(top) > 4 else []
        used = "use" if n["facts"] else "search" if n["search"] else "idle"
        say.append(f"{n['facts']:,} of {f:,} files feed a table." if n["facts"] and f > 1 else "It feeds a table." if n["facts"] else "Its one file can be searched and feeds no table." if f == 1 and n["search"] else "Its one file is not used yet." if f == 1 else f"No table is fed by it. {n['search']:,} of {f:,} files can be searched." if n["search"] else f"None of its {f:,} files is used yet.")
        if gap and len(gap) < 5 and f >= 10: say.append(f"Years with no file: {spans(gap)}.")
        if x["blank"]: say.append(f"{x['blank']:,} files have pages that are pictures.")
        bad = [y for y in c if y["health"] in ("paused", "needs_review")]; block = bool(bad) and len(bad) == len(c)
        if block: say.append("The site refuses the collector now, so new editions do not arrive by themselves.")
        if idea.get(k) == "kept": say.append("The framework found by itself how to read it.")
        nxt = "Keep it fresh by hand until the site answers again." if block else "Nothing to do." if used == "use" and n["facts"] >= .5 * f else "Read its tables into facts." if used == "use" or x["has"]["tables"] else "Its tables agree with nothing known. It needs a reader of its own." if idea.get(k) == "dropped" else "It stands in line: the framework tests its tables against the gold facts." if {"pdf", "xlsx", "xls", "csv"} & set(x["ext"]) else "It is text only. Search is its use."
        kinds.append({"id": k, "cat": k.split("/")[0], "name": nice(k), "files": f, "bytes": x["bytes"], "years": [min(top), max(top)] if top else [], "ext": [e for e, _ in x["ext"].most_common(3)], "n": dict(n), "status": used, "blocked": block, "value": (r or {}).get("v", 1),
                      "why": (r or {}).get("why") or next((y["why"][:240] for y in c if y["why"]), ""), "use": (r or {}).get("use") or [], "data": (r or {}).get("data") or "", "has": [h for h, _ in x["has"].most_common(5)], "say": say, "next": nxt, "last": max((str(y["last"] or "") for y in c), default="")[:10], "from": [y["title"] for y in c][:3]})
    for o in W["own"]:
        p = AI / "data" / o["path"]
        if not p.exists(): continue
        q = rows(p, f"SELECT count(*) FROM {o['table']}") if o["table"] else []; b = p.stat().st_size if p.is_file() else sum(f.stat().st_size for f in p.rglob("*.parquet"))
        kinds.append({"id": "own/" + o["path"], "cat": "own", "name": o["name"], "files": 1 if p.is_file() else sum(1 for _ in p.rglob("*.parquet")), "bytes": b, "years": [], "ext": [p.suffix[1:] or "parquet"], "n": {"facts": 1}, "status": "use", "blocked": False, "value": o["v"], "why": o["why"], "use": o["use"], "data": o["data"], "has": [], "say": [f"It holds {q[0][0]:,} rows."] if q else [], "next": "Nothing to do.", "last": time.strftime("%Y-%m-%d", time.localtime(p.stat().st_mtime)), "from": []})
    for w in W["want"]: kinds.append({"id": "want/" + w["name"], "cat": w["cat"], "name": w["name"], "files": 0, "bytes": 0, "years": [], "ext": [], "n": {}, "status": "want", "blocked": True, "value": w["v"], "why": w["why"], "use": [], "data": "", "has": [], "say": [], "next": w["next"], "last": "", "from": []})
    have = set(K)
    for i, x in S.items():                                    # a collector that never brought a file is a source that is missing
        k = kind(Path(x["dest"]) / "x")
        if i not in same and not any(h == k or h.startswith(k + "/") for h in have) and not any(w["id"] == "want/" + x["title"] for w in kinds):
            h = (H.get(i) or {}).get("health"); r = next((r for rx, r in rules if rx.search(k)), None)
            kinds.append({"id": "want/" + i, "cat": k.split("/")[0], "name": x["title"][:110], "files": 0, "bytes": 0, "years": [], "ext": [], "n": {}, "status": "want", "blocked": h in ("paused", "needs_review", "barren"), "value": (r or {}).get("v", 1), "why": (r or {}).get("why") or str(x.get("why") or "")[:240], "use": (r or {}).get("use") or [], "data": (r or {}).get("data") or "", "has": [],
                          "say": ["The site refuses the collector."] if h in ("paused", "needs_review") else ["The collector ran and found nothing."] if h else ["The collector has not run yet."], "next": "Download it by hand." if h in ("paused", "needs_review") else "Repair the address." if h else "Wait for the next night run.", "last": str((H.get(i) or {}).get("last_run") or "")[:10], "from": [x["title"]]})
    for m in (I.get("missing") or [])[:15]: kinds.append({"id": "want/" + m["book"], "cat": "02-DoD-Guidance", "name": m["book"], "files": 0, "bytes": 0, "years": [], "ext": [], "n": {}, "status": "want", "blocked": False, "value": 1, "why": f"{m['papers']} held papers cite it.", "use": [], "data": "", "has": [], "say": [], "next": "Add it to the collector.", "last": "", "from": []})
    names = dict(W["cats"]); kinds.sort(key=lambda k: (-k["value"], {"want": 0, "idle": 1, "search": 2, "use": 3}[k["status"]], -k["files"])); t = Counter(x[7] for x in out)
    V = {"at": time.time(), "by": "database" if indexed is not None else "folders", "docs": len(out), "bytes": sum(x[5] for x in out), "n": dict(t), "cats": [{"id": c, "name": names.get(c, nice("x/" + c)), "kinds": sum(k["cat"] == c for k in kinds), "files": sum(k["files"] for k in kinds if k["cat"] == c)} for c in dict.fromkeys([*names, *sorted({k["cat"] for k in kinds})]) if any(k["cat"] == c for k in kinds)], "kinds": kinds}
    DB.parent.mkdir(parents=True, exist_ok=True); tmp = DB.with_suffix(f".{os.getpid()}.new")
    if tmp.exists(): tmp.unlink()
    c = sqlite3.connect(tmp); c.execute("CREATE TABLE docs(path TEXT, name TEXT, kind TEXT, cat TEXT, ext TEXT, bytes INT, year INT, status TEXT, has TEXT, pages INT, blank INT)"); c.executemany("INSERT INTO docs VALUES (?,?,?,?,?,?,?,?,?,?,?)", out); c.execute("CREATE INDEX d1 ON docs(kind)"); c.execute("CREATE TABLE view(v TEXT)"); c.execute("INSERT INTO view VALUES (?)", (json.dumps(V, ensure_ascii=False),)); c.commit(); c.close(); tmp.replace(DB); return V


def fresh(ask=None) -> None:
    """Make the book again when it is older than an hour, beside the answer and not in front of it."""
    def go():
        if not LOCK.acquire(blocking=False): return
        try:
            x = ask() if ask else None; build(set(x) if x else None)
        except Exception as e:  # noqa: BLE001  (the last book stays)
            sys.stderr.write(f"catalog: {type(e).__name__}: {e}\n")
        finally: LOCK.release()
    threading.Thread(target=go, daemon=True).start()


def view(ask=None) -> dict:
    if not DB.exists():
        fresh(ask); return {"at": 0, "making": True, "docs": 0, "bytes": 0, "n": {}, "cats": [], "kinds": []}
    V = json.loads(rows(DB, "SELECT v FROM view")[0][0])
    if time.time() - V["at"] > HOUR: fresh(ask)
    return V


def docs(q="", kind_="", cat="", status="", page=0, most=50) -> dict:
    """Documents by name, kind, category or status, fifty at a time. Every word of the question must stand in the path."""
    if not DB.exists(): return {"n": 0, "rows": []}
    w, a = [], []
    for t in q.split()[:8]: w.append("path LIKE ? ESCAPE '\\'"); a.append("%" + re.sub(r"([%_\\])", r"\\\1", t[:60]) + "%")
    for f, v in (("kind", kind_), ("cat", cat), ("status", status)):
        if v: w.append(f"{f} = ?"); a.append(v)
    s = " WHERE " + " AND ".join(w) if w else ""; c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=5); c.row_factory = sqlite3.Row
    try:
        n = c.execute("SELECT count(*) FROM docs" + s, a).fetchone()[0]; r = [dict(x) for x in c.execute("SELECT * FROM docs" + s + " ORDER BY year IS NULL, year DESC, name LIMIT ? OFFSET ?", [*a, most, max(0, page) * most])]
    finally: c.close()
    return {"n": n, "page": page, "rows": r}


def indexed() -> list[str]:
    sys.path.insert(0, os.environ.get("KH_AGENT", str(AI / "apps/agent-server")))
    import pgstore
    with pgstore.connect() as c: return [r["rel_path"] for r in c.execute("SELECT rel_path FROM kb.files WHERE collection = ? AND chunks > 0", ("DOD-FM",)).fetchall()]


if __name__ == "__main__":
    if sys.argv[1:] == ["indexed"]: print("@@KH@@" + json.dumps({"paths": indexed()}))
    else:
        v = build(); print(f"{v['docs']:,} documents, {v['n']}, {len(v['kinds'])} kinds"); [print(k["value"], k["status"], "BLOCKED" if k["blocked"] else "", k["files"], k["name"], "|", " ".join(k["say"]), "|", k["next"]) for k in v["kinds"]]
