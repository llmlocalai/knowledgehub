#!/usr/bin/env python3
"""kh_graph.py - the graph: every program, contract, company, account and year of money as a thing, every proven relation between two of them as a link with its amount, day and page. Stdlib only.
usage: kh_graph.py build            from the gold table, the announcements, the tracer, the line of accounting and the onion
       kh_graph.py trace F-35       the ways from a program to its money, and what each way adds up to
       kh_graph.py near N0001920C0009 [depth]     what hangs on one thing
       kh_graph.py leads            {"names": [...]} on stdin: contracts that an announcement ties to a program and the tracer does not know yet

Why SQLite and not a graph server.  The questions are walks of two to five steps over some hundred thousand links. A recursive query answers them in a fraction of a second, there is no second server in 96 GB of memory, and one file is easy to copy and to test.
When a walk takes longer than five seconds, the same two tables load into a graph server without a change.

A link is drawn only when a table, a sum or a printed sentence holds it. It has a grade:  proven, said (one source says so), fits (it fits and is not proven, so it is never added up).
The same dollar can be reached on two ways. A way is never added to another one: they are held against each other, and that is the use of it."""
from __future__ import annotations

import json, os, re, sqlite3, sys, time
from pathlib import Path

import kh_news as W
from kh_follow_view import load

AI = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA")); LAB = Path(os.environ.get("KH_LAB", AI / "logs/hub-lab"))
DB = Path(os.environ.get("KH_GRAPH", AI / "data/reference/graph.sqlite"))
DDL = """CREATE TABLE things(id TEXT PRIMARY KEY, kind TEXT, name TEXT, more TEXT) WITHOUT ROWID;
CREATE TABLE links(a TEXT, rel TEXT, b TEXT, usd REAL, fy INT, day TEXT, grade TEXT, by TEXT, ref TEXT);"""
IDX = "CREATE INDEX la ON links(a, rel); CREATE INDEX lb ON links(b, rel);"
sid = lambda n: re.sub(r"[^a-z0-9]+", "-", n.lower()).strip("-")
firm = lambda s: re.sub(r"\b(INC|LLC|CORP|CORPORATION|CO|COMPANY|LTD|LP|THE)\b|[^A-Z0-9 ]", "", s.upper()).strip()
money = lambda v: f"${(v or 0) / 1e6:,.1f} million"


def build() -> dict:
    t0 = time.time(); DB.parent.mkdir(parents=True, exist_ok=True); tmp = DB.with_suffix(".new"); tmp.unlink() if tmp.exists() else None; c = sqlite3.connect(tmp); c.executescript(DDL); T, E = {}, []
    def thing(i, kind, name="", **more):
        o = T.get(i); T[i] = (i, kind, name or (o or ("", "", i))[2] or i, json.dumps(more) if more else (o or ("", "", "", "{}"))[3]); return i
    def link(a, rel, b, usd=None, fy=None, day="", grade="said", by="", ref=""): E.append((a, rel, b, usd, fy, day, grade, by, ref))
    P = {}
    for f in sorted((LAB / "follow").glob("*.json")) if (LAB / "follow").exists() else []:      # programs and their contracts, as far as they were followed
        s = load(f, {})
        if not isinstance(s, dict) or not s.get("names"): continue
        p = thing("program:" + f.stem, "program", s["names"][0]); P[p] = (s["names"], set(s.get("contracts") or {}))
        for w in filter(None, (s.get("part_of") or {}).values()): link(p, "part of", thing("program:" + sid(w), "program", w), grade="proven", by="award file")
        for k, z in (s.get("contracts") or {}).items():
            link(p, "bought by", thing("contract:" + k, "contract", k), z.get("usd"), None, "", "proven" if z.get("grade") == "proven" else "said", "award file", ", ".join(z.get("ev") or []))
            if z.get("who"): link("contract:" + k, "won by", thing("company:" + firm(z["who"]), "company", z["who"]), grade="proven", by="award file")
    for f in sorted((LAB / "gold").glob("*.json")) if (LAB / "gold").exists() else []:          # where gold says that the money stands
        s = load(f, {}); p = "program:" + f.stem
        if not s.get("names"): continue
        thing(p, "program", s["names"][0]); P.setdefault(p, (s["names"], set()))
        for t in s.get("target") or []:
            m = thing(f"money:{t['account']}:{t['fy']}", "money", f"account {t['account']}, money of FY{t['fy']}"); link(m, "part of", thing("account:" + t["account"], "account", t["account"]), grade="proven", by="account code")
            link(p, "budgeted in" if not t["late"] else "completed from", m, t["value"], t["fy"], t["asof"], "proven", t["by"], t["ref"])
    for f in sorted((LAB / "peel").glob("*.json")) if (LAB / "peel").exists() else []:           # what the ledger leaves after every cut
        s = load(f, {})
        for e in s.get("cells") or [] if f.name not in ("ways.json", "checks.json") else []:
            if e.get("seen"): link("program:" + f.stem, "fits in", thing(f"money:{e['account']}:{e['year']}", "money", f"account {e['account']}, money of FY{e['year']}"), e.get("split") or e.get("roof"), e["year"], "", "fits", f"onion, {e['grade']}", "USAspending File B")
    import kh_ideas, kh_line                                  # money of each budget line after Congress and transfers, from the sources it adopted by itself
    L = {}
    for f in sorted((LAB / "line").glob("*.json")) if (LAB / "line").exists() else []:
        s = load(f, {})
        if isinstance(s, dict) and s.get("names"): L["program:" + f.stem] = (s["names"][0], {(f"{e['dept']}-{e['main']}", kh_ideas.flat(e["li"])) for e in s.get("elements") or [] if e.get("whose") == "own"})
    F = kh_ideas.funded(sorted({a for _, x in L.values() for a, _ in x}))
    for p, (name, own) in L.items():
        for (a, y), z in F.items():
            v = sum(u for l, u in z.items() if (a, l) in own)
            if v: thing(p, "program", name); link(p, "funded with", thing(f"money:{a}:{y}", "money", f"account {a}, money of FY{y}"), v, y, "", "proven", "own ideas", "held.sqlite")
    n = 0
    if W.DB.exists():
        w = W.connect(); fund: dict = {}
        for m in w.execute("SELECT * FROM money"): fund.setdefault(m["award"], []).append(dict(m))
        from kh_tables import words
        rx = {p: re.compile(words(ns) or r"(?!)", re.I) for p, (ns, _) in P.items()}
        for r in w.execute("SELECT * FROM awards"):
            n += 1; k = r["piid"] or "unnumbered " + r["id"]; a = thing("contract:" + k, "contract", r["piid"] or f"no number printed, {r['company']}, {r['announced']}"); par = [x for x in (r["parents"] or "").split(",") if x]
            for x in par: link(a, "order under", thing("contract:" + x, "contract", x), None, None, r["announced"], "said", "announcement", r["url"])
            if r["company"]: link(a, "won by", thing("company:" + firm(r["company"]), "company", r["company"]), r["value"], None, r["announced"], "said", "announcement", r["url"])
            for m in fund.get(r["id"], []):
                if m["account"] and m["fy0"] and m["amount"]:
                    b = thing(f"money:{m['account']}:{m['fy0']}", "money", f"account {m['account']}, money of FY{m['fy0']}"); link(b, "part of", thing("account:" + m["account"], "account", m["account"]), grade="proven", by="account code")
                    link(a, "paid from", b, m["amount"], m["fy0"], r["announced"], "said", "announcement", r["url"])
            for p, (ns, ks) in P.items():
                if rx[p].search(r["text"]) and r["piid"] not in ks:      # an award that names two programs is not all for one of them
                    link(p, "named with", a, r["value"], None, r["announced"], "said" if sum(bool(q.search(r["text"])) for q in rx.values()) == 1 else "fits", "announcement", r["url"])
        w.close()
    for a, _, b, *_ in E:
        for x in (a, b): T.get(x) or thing(x, x.split(":")[0], x.split(":", 1)[1])
    c.executemany("INSERT INTO things VALUES (?, ?, ?, ?)", T.values()); c.executemany("INSERT INTO links VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", set(E)); c.executescript(IDX); c.commit(); c.close(); tmp.replace(DB); v = view()
    return {**v, "seconds": round(time.time() - t0, 1)}


def connect():
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=20); c.row_factory = sqlite3.Row; return c


def trace(name: str, c=None) -> dict:
    """For each account and year of money: what gold says, what the ledger leaves, and what announcements book there for contracts of the program. Three ways to the same place."""
    c = c or connect(); p = "program:" + sid(name); t0 = time.time(); M: dict = {}
    for r in c.execute("SELECT b, rel, usd, ref, by FROM links WHERE a = ? AND rel IN ('budgeted in', 'fits in', 'funded with')", (p,)):
        M.setdefault(r["b"], {})[{"budgeted in": "gold", "funded with": "funded"}.get(r["rel"], "ledger")] = r["usd"]; M[r["b"]]["ref_" + r["rel"][:2]] = r["ref"]
    # program -> contract -> orders under it, at most three steps down -> the money that an announcement names
    q = """WITH RECURSIVE k(id, grade, step) AS (SELECT b, grade, 0 FROM links WHERE a = ? AND rel IN ('bought by', 'named with') AND grade <> 'fits' UNION SELECT l.a, k.grade, k.step + 1 FROM links l JOIN k ON l.b = k.id AND l.rel = 'order under' WHERE k.step < 3)
           SELECT m.b money, sum(m.usd) usd, count(DISTINCT m.a) contracts, min(m.day) d0, max(m.day) d1 FROM (SELECT DISTINCT id FROM k) k JOIN links m ON m.a = k.id AND m.rel = 'paid from' GROUP BY 1"""
    for r in c.execute(q, (p,)): M.setdefault(r["money"], {}).update(announced=r["usd"], contracts=r["contracts"], days=[r["d0"], r["d1"]])
    rows = [{"account": k.split(":")[1], "fy": int(k.split(":")[2]), **v} for k, v in M.items()]; rows.sort(key=lambda r: (-(r.get("gold") or r.get("announced") or 0)))
    over = [r for r in rows if r.get("gold") and (r.get("announced") or 0) > 1.05 * r["gold"]]; both = [r for r in rows if r.get("gold") and r.get("announced")]
    return {"name": name, "rows": rows, "over": len(over), "both": len(both), "seconds": round(time.time() - t0, 3), "text": f"{name}: {len(rows)} accounts and years. {len(both)} are reached both from the budget papers and from announced contracts" + (f", {len(over)} of them hold more announced money than budget." if over else ".")}


def near(i: str, depth=2, c=None) -> list[dict]:
    c = c or connect(); i = i if ":" in i else next((r[0] for r in c.execute("SELECT id FROM things WHERE id IN (?, ?, ?) LIMIT 1", ("contract:" + i.replace("-", "").upper(), "program:" + sid(i), "account:" + i))), i)
    return [dict(r) for r in c.execute("""WITH RECURSIVE w(id, step) AS (SELECT ?, 0 UNION SELECT CASE WHEN l.a = w.id THEN l.b ELSE l.a END, w.step + 1 FROM links l JOIN w ON w.id IN (l.a, l.b) WHERE w.step < ? AND (w.step = 0 OR w.id NOT LIKE 'account:%' AND w.id NOT LIKE 'company:%'))
        SELECT DISTINCT l.*, x.name an, y.name bn FROM links l JOIN w ON w.id = l.a AND w.step < ? OR w.id = l.b AND w.step < ? JOIN things x ON x.id = l.a JOIN things y ON y.id = l.b LIMIT 400""", (i, depth, depth, depth))]


def leads(names) -> dict:
    """{contract: page}: an announcement ties the number to the program. The tracer tests it against the award file before it counts."""
    if not DB.exists() or not names: return {}
    c = connect(); return {r[0].split(":", 1)[1]: r[1] for r in c.execute("SELECT b, min(ref) FROM links WHERE a = ? AND rel = 'named with' AND grade = 'said' AND b NOT LIKE 'contract:unnumbered%' GROUP BY 1", ("program:" + sid(names[0]),))}


def cards(name: str) -> list[dict]:
    """For a mission: the announcements of the program, and the three ways to its money side by side."""
    if not DB.exists(): return []
    c = connect(); t = trace(name, c); p = "program:" + sid(name); out = []; F = []
    if W.DB.exists():
        w = W.connect(); K = {r[0].split(":", 1)[1]: r[1] for r in c.execute("SELECT b, rel FROM links WHERE a = ? AND rel IN ('bought by', 'named with')", (p,))}; v = W.view(w); R = []
        for r in w.execute("SELECT * FROM awards WHERE obligated IS NOT NULL OR value IS NOT NULL"):
            if r["piid"] in K or "unnumbered " + r["id"] in K: R.append(dict(r))
        for r in sorted(R, key=lambda r: -(r["obligated"] or 0))[:14]:
            ms = [f"FY{m['fy0']} {m['appn']} (account {m['account']}) {money(m['amount'])}" for m in w.execute("SELECT * FROM money WHERE award = ? AND amount IS NOT NULL AND account <> '' AND fy0 IS NOT NULL", (r["id"],))]
            F.append({"fact": f"Announced {r['announced']}" + (f", awarded {r['awarded']}" if r["awarded"] else "") + f": {r['company']}, contract {r['piid'] or 'without a printed number'}{' change ' + r['mod'] if r['mod'] else ''}, value {money(r['value'])}" + (f", ceiling {money(r['ceiling'])}" if r["ceiling"] else "") + (f", obligated that day {money(r['obligated'])}" if r["obligated"] else ", nothing obligated that day") + (f": {'; '.join(ms)}" if ms else "") + ".", "subject": f"{name} contract {r['piid']} {r['mod']} announced", "period": r["announced"], "value": money(r["obligated"] or r["value"])})
        if F: out.append({"ref": f"war.gov/News/Contracts :: {name}, {v['from']} to {v['to']}", "facts": F, "head": f"Contract announcements that name {name} or one of its contracts, the largest first. {len(R)} in all.", "notes": ["The value is what may become due. The obligated amount is what was booked that day.", "Only awards of $7.5 million or more are announced. The site holds them from July 1, 2014." + ("" if v["complete"] else f" So far this copy holds {v['from']} to {v['to']}."), *([f"{sum(bool(r['checks']) for r in R)} of them have a line that does not prove itself."] if any(r["checks"] for r in R) else [])]})
    L = [r for r in t["rows"] if r.get("gold") and (r.get("announced") or r.get("ledger"))][:14]
    if L: out.append({"ref": f"graph :: {name}, three ways to its money", "facts": [{"fact": f"{name}, account {r['account']}, money of FY{r['fy']}: the budget papers say {money(r['gold'])}" + (f", the ledger cut down to the program leaves {money(r['ledger'])}" if r.get("ledger") else "") + (f", {r['contracts']} announced contracts book {money(r['announced'])}" if r.get("announced") else ", no announced contract names this money") + "."} for r in L], "head": f"The same money of {name}, reached on three ways that do not know of each other.", "notes": ["The ways are held against each other and never added.", "Announcements leave out awards under $7.5 million and later changes, so they are a floor."]})
    return [{"ref": k["ref"], "text": "\n".join([k["head"], *(f"- {f['fact']}" for f in k["facts"]), *(f"Note: {n}" for n in k["notes"])]), "facts": [{**f, "quote": f["fact"], "by": "table"} for f in k["facts"] if f.get("value")]} for k in out]

def view() -> dict:
    if not DB.exists(): return {"text": "The graph is not built yet.", "things": 0}
    c = connect(); K = dict(c.execute("SELECT kind, count(*) FROM things GROUP BY 1").fetchall()); R = dict(c.execute("SELECT rel, count(*) FROM links GROUP BY 1 ORDER BY 2 DESC").fetchall()); G = dict(c.execute("SELECT grade, count(*) FROM links GROUP BY 1").fetchall()); ps = [r[0] for r in c.execute("SELECT name FROM things t WHERE kind = 'program' AND EXISTS (SELECT 1 FROM links WHERE a = t.id AND rel = 'budgeted in') ORDER BY 1 LIMIT 40")]
    tr = [trace(p, c) for p in ps]; slow = max([t["seconds"] for t in tr] or [0])
    return {"at": DB.stat().st_mtime, "things": sum(K.values()), "links": sum(R.values()), "kinds": K, "rels": R, "grades": G, "slowest": slow, "programs": [{"name": t["name"], "text": t["text"].split(": ", 1)[1], "rows": t["rows"][:12]} for t in sorted(tr, key=lambda t: -t["both"])[:20]], "text": f"Graph: {sum(K.values()):,} things, {sum(R.values()):,} links, {G.get('proven', 0):,} of them proven. The longest walk took {slow:.2f} seconds." + (" That is too long for one file: a graph server is due." if slow > 5 else "")}


if __name__ == "__main__":
    a = sys.argv[1:]
    try:
        if a[:1] == ["trace"]:
            t = trace(" ".join(a[1:])); print(t["text"]); [print(f"- account {r['account']}, FY{r['fy']}: gold {money(r.get('gold'))}, ledger {money(r.get('ledger'))}, announced {money(r.get('announced'))} on {r.get('contracts', 0)} contracts") for r in t["rows"][:40]]; sys.exit()
        if a[:1] == ["near"]:
            [print(f"{r['an']} -[{r['rel']}{', ' + money(r['usd']) if r['usd'] else ''}, {r['grade']}]-> {r['bn']}  ({r['by']})") for r in near(a[1], int(a[2]) if len(a) > 2 else 2)]; sys.exit()
        o = {"leads": leads(json.load(sys.stdin).get("names"))} if a[:1] == ["leads"] else build()
    except Exception as e:  # noqa: BLE001
        o = {"error": f"{type(e).__name__}: {e}"[:300]}
    print("@@KH@@" + json.dumps(o))
