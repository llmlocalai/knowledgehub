#!/usr/bin/env python3
"""kh_jbook.py - the justification books as data. DoD's budget system attaches its own XML to almost every procurement and research book since FY2013.
The PDF pages were read by eye and by OCR before. This reads the attachment: nothing is guessed, every number has its field name.

  item      one budget line or program element in one book: account, activity, line, title, program codes (MDAP), related program elements
  money     its money: measure x column (prior years, each year, five-year plan, to complete, total), $ millions
  project   projects inside a program element, with their own program code
  part      named items inside a line (P-40A, P-5, modifications), so a mixed line can be split by weapon as printed
  spare     P-18: spares by weapon, so a shared spares line can be split as printed
  words     what the book says about a line or a project (first 4,000 characters), so a line can be found by what it pays for
  contract  P-5a and R-3: who builds it, where, contract method, award date, quantity, unit cost, dollars
Usage: kh_jbook.py [first year] [last year]     reads new or changed books only. Output: data/reference/jbook.sqlite (derived, can be built again)"""
from __future__ import annotations
import io, os, re, sqlite3, sys, time, zipfile
import xml.etree.ElementTree as ET
from multiprocessing import Pool
from pathlib import Path
AI = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA"))
RAW = AI / "knowledge-bank/DOD-FM-Knowledge-Bank/_raw/11-Budget-Justification"
DB = Path(os.environ.get("KH_JBOOK") or AI / "data/reference/jbook.sqlite")
COL = {"AllPriorYears": "prior", "TotalPreviousYears": "prior", "PriorYear": -2, "CurrentYear": -1, "BudgetYearOne": 0, "BudgetYearTwo": 1, "BudgetYearThree": 2, "BudgetYearFour": 3, "BudgetYearFive": 4, "ToComplete": "to complete", "CostToComplete": "to complete", "Total": "total", "TotalCost": "total"}
tag = lambda e: e.tag.rsplit("}", 1)[-1]


def kid(e, *path):
    for p in path:
        e = next((c for c in e if tag(c) == p), None) if e is not None else None
    return e


def txt(e, *path):
    k = kid(e, *path); return re.sub(r"\s+", " ", (k.text or "")).strip() if k is not None else ""


def num(s):
    try:
        return float(str(s).replace(",", ""))
    except ValueError:
        return None


def cols(e, pb):
    """The columns under one measure: (name, fiscal year, value). 'Continuing' has no value and is kept as a word."""
    for c in e if e is not None else ():
        t = tag(c)
        if t in COL and len(c) == 0 and (c.text or "").strip():
            k = COL[t]; yield (k if isinstance(k, str) else "year", None if isinstance(k, str) else pb + k, num(c.text), (c.text or "").strip()[:20])


def say(e, *tags):
    out = []
    for c in e.iter():
        if tag(c) in tags and (c.text or "").strip():
            out.append(re.sub(r"\s+", " ", c.text).strip())
    return " | ".join(dict.fromkeys(out))[:4000]


def read(path):
    import pymupdf
    try:
        with pymupdf.open(path) as D:
            n = sorted((x for x in D.embfile_names() if "Justification Book" in x), key=lambda x: x.startswith("Master"))
            if not n:
                return path, None, "no attachment"
            z = zipfile.ZipFile(io.BytesIO(D.embfile_get(n[0]))); X = [z.read(i) for i in z.namelist() if i.lower().endswith(".xml")]
    except Exception as e:
        return path, None, f"{type(e).__name__}: {e}"[:120]
    out = []
    for b in X:
        try:
            r = ET.fromstring(b)
        except ET.ParseError as e:
            return path, None, f"XML: {e}"[:120]
        for e in r.iter():
            t = tag(e)
            if t == "LineItem" and txt(e, "LineItemNumber"):
                out.append(line(e))
            elif t == "ProgramElement" and txt(e, "ProgramElementNumber"):
                out.append(element(e))
    return path, out, "master" if n[0].startswith("Master") else ""


def head(e, kind, no, ti, ap, at):
    return dict(pb=int(num(txt(e, "BudgetYear")) or 0), kind=kind, service=txt(e, "ServiceAgencyName"), appn=txt(e, ap), account=txt(e, at), ba=txt(e, "BudgetActivityNumber"), ba_title=txt(e, "BudgetActivityTitle"), bsa=txt(e, "BudgetSubActivityNumber"), line=txt(e, no), title=txt(e, ti))


def line(e):
    h = head(e, "P", "LineItemNumber", "LineItemTitle", "AppropriationNumber", "AppropriationTitle"); pb = h["pb"]; M, S, K = [], [], []
    h["mdap"] = ", ".join(dict.fromkeys(c.text.strip() for c in e.iter() if tag(c).lower() == "mdapcode" and (c.text or "").strip())); h["p1"] = txt(e, "P1LineNumber")
    h["related"] = ", ".join(dict.fromkeys(c.text.strip() for g in e if tag(g) in ("OtherRelatedProgramElementList", "CodeBProgramElementList") for c in g if (c.text or "").strip()))
    for m in kid(e, "ResourceSummary") if kid(e, "ResourceSummary") is not None else ():
        M += [("", tag(m), *c) for c in cols(m, pb)]
    for sp in (x for x in e.iter() if tag(x) == "P18Item"):
        for g in sp:
            if tag(g) in ("InitialSpares", "ReplenishmentSpares"):
                for q in (x for x in g.iter() if tag(x) == "EndItem"):
                    S += [(tag(g), txt(q, "LineItemNumber"), txt(q, "Name"), c[1], c[2]) for c in cols(kid(q, "Cost"), pb) if c[1] and c[2] is not None]
    for it in (x for x in e.iter() if tag(x) in ("P5Item", "P40AItem", "Item", "P3AModificationItem")):
        for c in (x for x in it.iter() if tag(x) == "CostElement"):
            ma = [x for x in c.iter() if tag(x) == "Manufacturer"]
            for m in ma:
                for p in (x for x in m.iter() if tag(x) == "HistoryPlanning"):
                    K.append(("P-5a", f"{txt(it, 'Name')} / {txt(c, 'Name')}"[:160], txt(m, "Name"), txt(m, "Location"), txt(p, "ContractMethod"), txt(p, "ContractType"), txt(p, "PCOLocation"), txt(p, "AwardDate"), txt(p, "FirstDeliveryDate"), int(num(txt(p, "FiscalYear")) or 0) or None, num(txt(p, "Quantity")), num(txt(p, "UnitCost")), None))
    h["parts"] = parts(e, pb)
    h["words"] = [("", say(e, "Description", "Name"))]; return h, M, [], S, list(dict.fromkeys(K))


def parts(e, pb):
    out = []
    def go(x, path):
        for c in x:
            t = tag(c); n = txt(c, "Name") or txt(c, "Title") or txt(c, "ModificationTitle"); p = path
            if n and t in ("P40AItemGroup", "Category", "Item", "P5Item", "P3AModificationItem", "ModificationItem"):
                p = f"{path} / {n}" if path else n; m = kid(c, "ResourceSummary", "TotalCost"); m = m if m is not None else kid(c, "TotalCost", "TotalCost"); m = m if m is not None else kid(c, "CategorySubtotal", "TotalCost"); m = m if m is not None else kid(c, "ResourceSummary", "TotalObligationAuthority")
                out.extend((t, p[:200], y, v) for k, y, v, w in cols(m, pb) if k == "year" and v)
            go(c, p)
    go(e, "")
    # shipbuilding: outfitting and post delivery by class (P-29, P-30), and what it costs to complete ships of earlier years (P-27)
    for g in (x for x in e.iter() if tag(x) == "OutfittingAndDeliveryCost"):
        n = SHIP.get(txt(g, "ShipNomenclature", "ShipType"), txt(g, "ShipNomenclature", "ShipType"))
        for t, w in (("ShipClassOutfittingTotal", "Outfitting"), ("ShipClassDeliveryTotal", "Post delivery")):
            out.extend(("Ship", f"{w}: {n}", y, v) for k, y, v, _ in cols(kid(g, t), pb) if k == "year" and v)
    if h_line(e) == "5300":
        for g in (x for x in e.iter() if tag(x) == "OtherResourceSummaryEntry"):
            n = SHIP.get(txt(g, "Name"), txt(g, "Name")); out.extend(("Ship", f"Cost to complete: {n}", y, v) for k, y, v, _ in cols(kid(g, "Cost"), pb) if k == "year" and v)
    m: dict = {}
    for t, n, y, v in [x for x in out if x[0] == "Ship"]:
        m[t, n, y] = m.get((t, n, y), 0) + v                  # a class can stand on several sheets
    return list(dict.fromkeys(x for x in out if x[0] != "Ship")) + [(*k, round(v, 3)) for k, v in m.items()]


h_line = lambda e: txt(e, "LineItemNumber")
SHIP = {"CO CLASS": "Columbia class submarine", "Columbia Class Submarine": "Columbia class submarine", "VIRGINIA": "Virginia class submarine", "SSN": "Virginia class submarine", "CVN RCOH": "CVN Refueling Overhaul", "CVN-RCOH": "CVN Refueling Overhaul", "CVN": "CVN 78 Ford class", "TAO Fleet Oiler": "T-AO 205 Fleet Oiler",
        "TAO": "T-AO 205 Fleet Oiler", "T-AO": "T-AO 205 Fleet Oiler", "DDG": "DDG 51", "DDG-51": "DDG 51", "LPD Flight II": "LPD 17 Flight II", "LPD 17 FLT II": "LPD 17 Flight II", "LHA": "LHA 6 America class"}


def element(e):
    ap = "AppropriationCode" if txt(e, "AppropriationCode") else "AppropriationNumber"; h = head(e, "R", "ProgramElementNumber", "ProgramElementTitle", ap, "AppropriationName"); pb = h["pb"]; h["p1"] = txt(e, "R1LineNumber"); h["related"] = ""
    M = [("", "ProgramElementFunding", *c) for c in cols(kid(e, "ProgramElementFunding"), pb)]; J, K, codes = [], [], []
    for p in (x for x in e.iter() if tag(x) == "Project"):
        n = txt(p, "ProjectNumber"); md = [c.text.strip() for c in p.iter() if tag(c).lower() == "mdapcode" and (c.text or "").strip()]; codes += md
        J.append((n, txt(p, "ProjectTitle"), ", ".join(dict.fromkeys(md)))); M += [(n, "ProjectFunding", *c) for c in cols(kid(p, "ProjectFunding"), pb)]
        for i in (x for x in p.iter() if tag(x) == "CostCategoryItem"):
            for y, k in (("PriorYear", -2), ("CurrentYear", -1), ("BudgetYearOne", 0)):
                v = num(txt(i, "Cost", y, "Amount"))
                if v:
                    K.append(("R-3", f"{n} {txt(i, 'Name')}"[:160], txt(i, "PerformingActivity"), txt(i, "PerformingActivityLocation"), txt(i, "ContractMethod"), txt(i, "ContractType"), "", txt(i, "Cost", y, "AwardDate") or txt(i, "Cost", "BudgetYearOneBase", "AwardDate") * (k == 0), "", pb + k, None, None, v))
    h["mdap"] = ", ".join(dict.fromkeys(codes)); h["words"] = [("", say(e, "ProgramElementMissionDescription"))] + [(txt(p, "ProjectNumber"), txt(p, "ProjectTitle") + ". " + say(p, "ProjectMissionDescription", "Title")) for p in e.iter() if tag(p) == "Project"]; return h, M, J, [], K


def main(a=2013, b=2030):
    c = sqlite3.connect(DB, timeout=60)
    c.executescript("""create table if not exists book(id integer primary key,paper text unique,sig text,pb int,items int,note text,at real);
    create table if not exists item(id integer primary key,book int,pb int,kind text,service text,appn text,account text,ba text,ba_title text,bsa text,line text,title text,p1 text,mdap text,related text);
    create table if not exists money(item int,project text,measure text,col text,fy int,value real,word text);
    create table if not exists project(item int,number text,title text,mdap text);
    create table if not exists spare(item int,kind text,line text,name text,fy int,value real);
    create table if not exists contract(item int,exhibit text,what text,contractor text,location text,method text,type text,pco text,award text,first text,fy int,qty real,unit real,dollars real);
    create table if not exists part(item int,kind text,name text,fy int,value real); create index if not exists a1 on part(item);
    create table if not exists words(item int,project text,words text); create index if not exists w1 on words(item);
    create index if not exists i1 on item(line,pb); create index if not exists m1 on money(item); create index if not exists p1 on project(item); create index if not exists s1 on spare(item); create index if not exists k1 on contract(item);""")
    F = [f for y in range(a, b + 1) for f in sorted((RAW / f"FY{y}").glob("0*/[34]0_*/*.pdf"))]; sig = {str(f.relative_to(RAW)): f"{f.stat().st_size}-{int(f.stat().st_mtime)}" for f in F}
    old = dict(c.execute("select paper,sig from book")); todo = [f for f in F if old.get(str(f.relative_to(RAW))) != sig[str(f.relative_to(RAW))]]; t = time.time(); print(f"{len(F)} books, {len(todo)} to read", flush=True)
    with Pool(int(os.environ.get("KH_JBOOK_CPU", 3)), maxtasksperchild=8) as P:
        for i, (f, out, note) in enumerate(P.imap_unordered(read, todo)):
            p = str(Path(f).relative_to(RAW)); r = c.execute("select id from book where paper=?", (p,)).fetchone()
            if r:
                for tb in ("money", "project", "spare", "contract", "words", "part"):
                    c.execute(f"delete from {tb} where item in(select id from item where book=?)", r)
                c.execute("delete from item where book=?", r); c.execute("delete from book where id=?", r)
            k = c.execute("insert into book(paper,sig,pb,items,note,at) values(?,?,?,?,?,?)", (p, sig[p], int(p[2:6]), len(out or []), note, time.time())).lastrowid
            for h, M, J, S, K in out or []:
                n = c.execute("insert into item(book,pb,kind,service,appn,account,ba,ba_title,bsa,line,title,p1,mdap,related) values(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (k, *(h[x] for x in ("pb", "kind", "service", "appn", "account", "ba", "ba_title", "bsa", "line", "title", "p1", "mdap", "related")))).lastrowid
                c.executemany("insert into part values(?,?,?,?,?)", [(n, *w) for w in h.get("parts", [])])
                c.executemany("insert into words values(?,?,?)", [(n, *w) for w in h["words"] if w[1]])
                c.executemany("insert into money values(?,?,?,?,?,?,?)", [(n, *m) for m in M]); c.executemany("insert into project values(?,?,?,?)", [(n, *j) for j in J])
                c.executemany("insert into spare values(?,?,?,?,?,?)", [(n, *s) for s in S]); c.executemany("insert into contract values(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", [(n, *q) for q in K])
            c.commit()
            if i % 50 == 49:
                print(f"{i + 1} read, {time.time() - t:.0f} s", flush=True)
    print({x: c.execute(f"select count(*) from {x}").fetchone()[0] for x in ("book", "item", "money", "project", "spare", "contract")}, f"{time.time() - t:.0f} s", "without data:", c.execute("select count(*) from book where items=0").fetchone()[0]); return 0


if __name__ == "__main__":
    sys.exit(main(*map(int, sys.argv[1:3])))
