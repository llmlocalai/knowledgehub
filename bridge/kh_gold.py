#!/usr/bin/env python3
"""kh_gold.py - the gold fact table: what the program papers say in dollars, each value proven by the paper's own sums. Read only for every source. Run with the agent-server venv.
usage: kh_gold.py build [seconds]   read SARs, MSARs, ship cost sheets, P-1 and R-1 that are new, prove each table, write data/reference/gold.sqlite
       kh_gold.py ask               {"names": ["F-35"]} on stdin -> cards, conflicts, questions
       kh_gold.py card F-35         as text, for any agent
       kh_gold.py view              what the page shows

Two kinds of gold, never mixed.  Rules (kh_fact.py, facts.sqlite): words of law, regulation and guidance, made gold only by the owner.  Facts (this file, gold.sqlite): numbers of programs, made gold only by arithmetic.
One row: program, part of it, measure, kind of money, account, line, fiscal year, dollars of which year, what stage (request, estimate, actual, baseline), value, quantity, page, date of the paper, proof.

  gold   the table it stands in adds up to its own printed total, along the row and down the column where both are printed
  fixed  one cell broke its row and its column by the same amount: the scan misread it, and the sums say what it was
  twice  no sum was printed or it did not hold, but another paper of the program prints the same value for the same thing
  read   seen once and not proven. It may lead a search. It may not decide one
A cell of a workbook is not a scan and needs no sum: it is gold as the statement of that book.
A newer paper never erases an older one. Both stay, each with its date: an estimate that moved is a finding, not an error."""
from __future__ import annotations

import json, os, re, sqlite3, sys, time
from pathlib import Path

import kh_books, kh_raw
from kh_raw import AGENCY, BANK, printed
from kh_tables import AI, card, usd, words

DB = Path(os.environ.get("KH_GOLD", AI / "data/reference/gold.sqlite"))
SARS = BANK / "_raw/10-Congressional-Direction/Mandated-Reports/Selected-Acquisition-Reports"
ROOTS = (BANK / "11-Budget-Justification", BANK / "_raw/11-Budget-Justification")
VERSION = "3"
DDL = """CREATE TABLE IF NOT EXISTS gold(ref TEXT, paper TEXT, kind TEXT, program TEXT, part TEXT, measure TEXT, appn TEXT, account TEXT, ba TEXT, line TEXT, fy INT, dollars TEXT, stage TEXT, value REAL, qty REAL, asof TEXT, pb INT, state TEXT, proof TEXT);
CREATE INDEX IF NOT EXISTS g1 ON gold(program); CREATE INDEX IF NOT EXISTS g2 ON gold(paper); CREATE INDEX IF NOT EXISTS g3 ON gold(account, fy);
CREATE TABLE IF NOT EXISTS papers(paper TEXT PRIMARY KEY, sig TEXT, program TEXT, asof TEXT, tables INT, proven INT, bad TEXT, at REAL);"""
COLS = "ref paper kind program part measure appn account ba line fy dollars stage value qty asof pb state proof".split()
APPN = (("RDT&E", r"[RA]DT ?& ?E"), ("Procurement", r"Procurement"), ("MILCON", r"MILCON|MilCon"), ("O&M", r"(?:Acq\.? ?)?O ?& ?M(?!-)"))
DEP = {"navy": "017", "marine corps": "017", "army": "021", "air force": "057", "space force": "057", "defense-wide": "097", "defensewide": "097", "dod": "097", "defense": "097"}
MON = {m: i + 1 for i, m in enumerate("january february march april may june july august september october november december".split())}
TITLE = (re.compile(r"^(?:UNCLASSIFIED )?(.{2,70}?),? ((?:Jan|Febr)uary|March|April|May|June|July|August|September|October|November|December)(?: \d{1,2},)? (20\d\d) SAR\b", re.M), re.compile(r"^(.{2,70}?) SAR (\d{1,2})/\d{1,2}/(20\d\d)", re.M), re.compile(r"^(.{2,70}?) (?:UNCLASSIFIED )?MSAR, (\w+) \d{1,2}, (20\d\d)", re.M))
NUMS = re.compile(r"^\(?\$?-?\$?\(?\d[\d,]*(?:\.\d+)?\)?$")


def connect():
    DB.parent.mkdir(parents=True, exist_ok=True); c = sqlite3.connect(DB, timeout=30); c.executescript(DDL); c.row_factory = sqlite3.Row; return c


def val(t):
    """One printed cell. A dash is nothing, N/A is no number at all."""
    if t in ("-", "--", "$-", "–", "—"):
        return 0.0
    if not NUMS.match(t):
        return None
    v = float(re.sub(r"[^\d.]", "", t)); return -v if t.startswith("(") or "-" in t else v


def cells(line: str, label: str):
    """The numbers behind a label, or None when the label is not there. What is not a number (N/A, a scan error) stays a hole."""
    m = re.match(rf"^\W*(?:{label})(?=\W|$)\W*?(?=\s|$)(.*)$", line)
    if not m:
        return None
    t = [x for x in m[1].replace("$ ", "$").split() if not re.fullmatch(r"[1Il|\]\[J]", x)]      # the line between two columns is often read as a 1
    t = t[1:] if t and re.fullmatch(r"(?:19|20)\d\d", t[0]) else t                          # base year in a column of its own
    c = [val(x) for x in t]
    while c and c[-1] is None and re.fullmatch(r"(?i)none|yes|no|\W+", t[len(c) - 1]):
        c.pop()
    return c


def tidy(part: str) -> str:
    """The same part of a program has the same name in every paper."""
    p = re.sub(r"^(?:[BT]Y\$?|and Quantity)(?:\W+|$)", "", re.sub(r"^and Quantity\W*", "", part.strip(" |-"))); p = re.sub(r"\s+Subprogram$", "", p).strip(" |-"); return "" if re.search(r"Total Program", p) else p


def near(a, b, n=1) -> bool:
    return abs(a - b) <= .06 * max(n, 1) + 1e-6             # each printed cell is rounded to a tenth


def prove(rows: dict, total: list) -> tuple[str, dict]:
    """rows {label: [cells..., row total]}, total [cells..., grand total]. Adds along and down. One cell that breaks both by the same amount is put right."""
    k = len(total)
    if not rows or any(len(r) != k or None in r for r in rows.values()) or None in total:
        return "", rows
    R = {l: r[-1] - sum(r[:-1]) for l, r in rows.items()}; C = [total[j] - sum(r[j] for r in rows.values()) for j in range(k)]
    bad, off = [l for l, d in R.items() if not near(d, 0, k)], [j for j, d in enumerate(C) if not near(d, 0, len(rows))]
    if not bad and not off and near(total[-1], sum(total[:-1]), k):
        return "gold", rows
    if len(bad) == 1 and len(off) == 1:
        l, j = bad[0], off[0]
        if j < k - 1 and near(R[l], C[j], k) or j == k - 1 and near(-R[l], C[j], k):
            r = list(rows[l]); r[j] = round(r[j] + C[j], 1); out = {**rows, l: r}
            if near(r[-1], sum(r[:-1]), k):
                return "fixed", out
    return "", rows


# ---- one SAR or MSAR
def who(texts, f) -> tuple[str, str]:
    """The program and the date, as most page heads print them."""
    V: dict = {}
    for t in texts:
        for rx in TITLE:
            m = rx.search(t[:900])
            if m:
                mo = m[2].lower(); mo = MON.get(mo) or (int(mo) if mo.isdigit() else 12); k = (re.sub(r"^(?:UNCLASSIFIED|\W)+", "", m[1]).strip(), f"{m[3]}-{mo:02d}"); V[k] = V.get(k, 0) + 1; break
    if V:
        k, n = max(V.items(), key=lambda x: x[1])
        if n >= 2:
            return k
    if f is None:
        return ()
    n = re.sub(r"_20..-..-..$", "", f.stem); y = re.findall(r"(?<!\d)(20[0-3]\d)(?!\d)", f"{f.parent.name.replace('_', ' ')} {n}"); return " ".join(w for w in re.split(r"[_ ]+", re.sub(r"^\d\d-F-\d{4}|DOC \d+", "", n.replace("_", " "))) if not re.fullmatch(r"(?i)m?sars?|dec|20\d\d|final|full|v\d+|", w)), f"{y[-1]}-12" if y else ""


def paper(f: Path) -> tuple[list, dict]:
    import fitz
    ref0 = str(f.relative_to(BANK)); out, bad, T, P = [], [], 0, 0
    with fitz.open(f) as d:
        raw = [p.get_text() for p in d]; want = re.compile(r"Annual Funding|Appropriation (?:and Quantity )?Summary|Total Acquisition (?:Cost|Estimates)|Acquisition Budget Estimate|Total Quantity|Subtotal|PB 20\d\d Total")
        flat = [" ".join(t.split()) for t in raw]; txt = {i: printed(d[i]) for i, t in enumerate(flat) if want.search(t)}; heads = [printed(d[i]) if i not in txt else txt[i] for i in range(min(len(d), 14))]
    name, asof = who([*heads, *txt.values()], f); kind = "MSAR" if any("MSAR" in t for t in heads) else "SAR"
    base = {"paper": ref0, "kind": kind, "program": name, "asof": asof, "ba": "", "line": "", "account": "", "qty": None, "fy": 0, "pb": 0, "part": "", "appn": ""}
    put = lambda i, **k: out.append({**base, **({"program": own[i][0], "asof": own[i][1]} if many else {}), "ref": f"{ref0}::page {i + 1}", **k})
    own: dict = {}                                            # a bundle of many programs or many years: the page head says whose page it is, and of which date
    for i, t in txt.items():
        own[i] = who([t, t], None)
    for i in sorted(own):                                     # a page without a readable head belongs to its neighbours when both say the same, else to nobody
        if not own[i]:
            a, b = next((own[k] for k in range(i - 1, i - 12, -1) if own.get(k)), 0), next((own[k] for k in range(i + 1, i + 12) if own.get(k)), 0); own[i] = a if a and a == b else ("?", "")
    many = {n for n in own.values() if n[0] != "?" and sum(x == n for x in own.values()) >= 3}; many = many if len(many) > 1 and len(raw) > 110 else set()
    ann = None                                                # an Annual Funding table goes over pages, so it is kept open until its subtotal
    for i, t in sorted(txt.items()):
        ls = [" ".join(x.split()) for x in t.splitlines()]; j = 0
        while j < len(ls):
            l = ls[j]; j += 1
            m = re.match(r"^Annual Funding()$|^Annual Funding(?! By)\W+(.{2,60})$", l)
            if m:
                sub = tidy(m[2] or ""); at = " ".join(ls[j:j + 9]); a = re.search(r"\b(\d ?\d{3})[1Il|\]\[ ]*\s*[Il|]*\s*([RA]DT ?& ?E|Procurement|MILCON|(?:Acq\.? ?)?O ?& ?M)\b.{0,90}?\b(Navy|Marine Corps|Army|Air Force|Space Force|Defense-? ?Wide|DoD|Defense)\b", at)
                if a:
                    by = re.search(r"\b[B8]Y ?(\d{4})\b", at); w = "BY" + by[1] if by else "BY?" if re.search(r"\b[B8]Y\b", at) else "TY" if re.search(r"(?i)\bT[YV]\b", at) else "?"; ap = next((n for n, r in APPN if re.match(r, a[2])), a[2]); acc = f"{DEP[a[3].lower().replace(' ', '') if 'wide' in a[3].lower() else a[3].lower()]}-{a[1].replace(' ', '')}"
                    if not (ann and (ann["sub"], ann["acc"], ann["w"]) == (sub, acc, w)):
                        ann = {"sub": sub, "acc": acc, "ap": ap, "w": w, "rows": [], "i": i}
                continue
            if ann:
                m = re.match(r"^((?:19|20)\d\d) (.*?)(-?[\d,]+\.\d)$", l)
                if m:
                    q = re.match(r"^(\d[\d,]*) ", m[2]); ann["rows"].append((int(m[1]), val(m[3]), val(q[1]) if q else None, i)); continue
                m = re.match(r"^Subtotal\b(.*?)(-?[\d,]+\.\d)$", l)
                if m and ann["rows"]:
                    T += 1; tot, q = val(m[2]), re.match(r"^\W*(\d[\d,]*) ", m[1]); R = ann["rows"]; yr = [r[0] for r in R]; good = near(sum(r[1] for r in R), tot, len(R)) and len(set(yr)) == len(yr); P += good; qs = [r[2] for r in R if r[2] is not None]; qok = bool(q and qs and abs(sum(qs) - val(q[1])) < .5)
                    if not good:
                        bad.append(f"page {ann['i'] + 1}: {ann['sub']} {ann['acc']} {ann['w']}, the years give {sum(r[1] for r in R):,.1f} and the page prints {tot:,.1f}")
                    if ann["w"] != "BY?":                     # dollars of a year that cannot be read are no use
                        k = {"part": ann["sub"], "measure": "annual funding", "appn": ann["ap"], "account": ann["acc"], "dollars": ann["w"], "stage": "estimate", "state": "gold" if good else "read", "proof": f"{len(R)} years add up to the printed subtotal {tot:,.1f}" if good else ""}
                        for y, v, n, pg in R:
                            put(pg, **k, fy=y, value=v * 1e6, qty=n if qok else None)
                        put(i, **{**k, "measure": "annual funding, all years"}, value=tot * 1e6, qty=val(q[1]) if qok else None)
                    ann = None; continue
            # money by budget year: prior, six years, to complete, total
            m = re.match(r"^PB ?(20\d\d) Total (.*)$", l)
            if m and len(m[2].split()) >= 9:
                tot = [val(x) for x in m[2].split()][:9]; pb = int(m[1]); R = {}
                if any("." in x for x in m[2].split()):
                    up = 0
                    for b in reversed(ls[max(0, j - 14):j - 1]):
                        up += 1
                        for n, r in APPN:
                            c = cells(b, r)
                            if c and len(c) == 9 and n not in R:
                                R[n] = c
                        if re.match(r"^Appropriation\b", b) or re.match(r"^PB ?20\d\d Total", b):
                            break
                    if R and not (asof and not many and abs(int(asof[:4]) - pb) > 3):
                        T += 1; st, R2 = prove(R, tot); P += bool(st); h = next((re.match(r"^Funding Summary\W+(.{2,60})$", b) for b in reversed(ls[:j]) if re.match(r"^Funding Summary\W+\w", b)), None); part = tidy(h[1]) if h else next((tidy(b) for b in reversed(ls[:j]) if re.match(r"^(?:\(U\) )?.{2,50} Subprogram$", b)), "")
                        if not st:
                            bad.append(f"page {i + 1}: money by budget year, rows and columns do not add up")
                        else:
                            ys = [pb - 2, *range(pb - 1, pb + 5)]; pr = "rows and columns add up to the printed totals" + (", one misread cell put right by them" if st == "fixed" else "")
                            for n, r in [*R2.items(), ("Total", tot)]:
                                for z, v in enumerate(r):
                                    changed = st == "fixed" and n in R and R[n][z] != v
                                    put(i, part=part, appn=n, pb=pb, dollars="TY", state="fixed" if changed else "gold", proof=pr, value=v * 1e6, **({"measure": "funding by budget year", "fy": ys[z], "stage": "request" if ys[z] == pb else "estimate" if ys[z] > pb else "enacted"} if 1 <= z <= 6 else {"measure": ("funding, prior years", "", "", "", "", "", "", "funding, to complete", "funding, all years")[z], "stage": "estimate"}))
                            o = re.match(r"^PB ?(20\d\d) Total (.*)$", ls[j]) if j < len(ls) else None      # what the paper before it said, as this one repeats it
                            v = [val(x) for x in o[2].split()] if o else []
                            if len(v) == 9 and None not in v and near(sum(v[:-1]), v[-1], 9):
                                put(i, part=part, appn="Total", pb=int(o[1]), dollars="TY", state="gold", stage="estimate", measure="funding, all years, as repeated later", value=v[-1] * 1e6, proof="the row adds up to its printed total")
                continue
            # total acquisition cost: baseline, objective, threshold, current, in base-year and then-year dollars
            m = re.match(r"^(?:\(U\) )?Total Acquisition (Cost|Estimates and Quantities)\b\W*(.{0,60})$", l)
            if m:
                seg = ls[j:j + 32]; head = " ".join(seg[:10]); by = re.search(r"\b(?:BY|Base Year:?) ?(\d{4})", head) or re.search(r"\bRDT&E ((?:19|20)\d\d) [\$\d]", " ".join(seg)); R, tot, qt = {}, None, {}
                part = tidy(m[2]) if m[1] == "Cost" else next((tidy(b[4:]) for b in reversed(ls[:j - 1]) if re.match(r"^\(U\) .*(?:Subprogram|Program|Aircraft|Engine)", b)), "")
                for b in seg:
                    if re.match(r"^(?:\(U\) )?Total (?:Quantity|End Item)|^Program End-Item", b) and tot: break
                    for n, r in APPN:
                        c = cells(b, r)
                        if c and n not in R and len(c) >= 5: R[n] = c
                    c = cells(b, r"Total Acquisition|TOTAL|Total")
                    if c and tot is None and R and len(c) >= 4: tot = c
                w = max([len(r) for r in R.values()] or [0])
                if tot is None and R:                         # the word Total was misread: a line that adds the lines above it, column by column, is the total
                    for b in seg:
                        c = [val(x) for x in b.replace("$ ", "$").split()[1:]]
                        if len(c) in (w, w - 1) and None not in c and not any(cells(b, r) for _, r in APPN) and sum(near(sum(x[z] or 0 for x in R.values() if len(x) == w), c[z] if len(c) == w or z < 2 else c[z - 1], 5) for z in range(w) if len(c) == w or z != 2) >= max(3, len(c) - 1) and sum(map(abs, c)) > 0:
                            tot = c; break
                if tot and len(tot) == w - 1 and w in (5, 7): tot = [*tot[:2], None, *tot[2:]]          # no total stands under the threshold
                N = {7: [("baseline", 0), ("objective", 0), ("threshold", 0), ("current estimate", 0), ("baseline", 1), ("objective", 1), ("current estimate", 1)], 5: [("milestone baseline", 0), ("objective", 0), ("threshold", 0), ("current estimate", 0), ("current estimate", 1)]}.get(w)
                if R and N and by:
                    T += 1; ok = 0
                    for z, (st, ty) in enumerate(N):
                        c = {n: r[z] for n, r in R.items() if len(r) == w and r[z] is not None}
                        if len(c) != len(R): continue
                        good = bool(tot) and tot[z] not in (None, 0.0) and near(sum(c.values()), tot[z], len(c)); ok += good
                        for n, v in [*c.items(), *([("Total", tot[z])] if good else [])]:
                            if v or n == "Total":
                                put(i, part=part, measure="acquisition cost", appn=n, dollars="TY" if ty else f"BY{by[1]}", stage=st, value=v * 1e6, state="gold" if good else "read", proof="the kinds of money add up to the printed total" if good else "")
                    P += ok >= len(N) - 2 and ok > 0
                    if not ok:
                        bad.append(f"page {i + 1}: total acquisition cost {part}, no column adds up")
                continue
    seen, uniq = set(), []
    ty = {(r["program"], r["asof"], r["part"], r["account"]) for r in out if r["dollars"] == "TY" and r["measure"].startswith("annual")}; by_ = {(r["program"], r["asof"], r["part"], r["account"]) for r in out if r["dollars"][:2] == "BY" and r["measure"].startswith("annual")}
    for r in out:                                             # a table whose dollars are not readable is then-year money only when the paper prints its base-year twin and no other then-year table
        if r["dollars"] == "?":
            k = (r["program"], r["asof"], r["part"], r["account"]); r["dollars"] = "TY" if k in by_ and k not in ty else ""
    out = [r for r in out if r["dollars"] and r["program"] != "?"]
    for r in out:                                             # a table printed twice in one paper is one table
        k = tuple(r[c] for c in ("program", "asof", "part", "measure", "appn", "account", "fy", "dollars", "stage", "value", "pb"))
        if k not in seen:
            seen.add(k); uniq.append(r)
    return uniq, {"program": name, "asof": asof, "tables": T, "proven": P, "bad": bad}


# ---- the ship cost sheets and the P-1 and R-1 workbooks
def ship_book(f: Path) -> tuple[list, dict]:
    r = kh_books.read(f); ref0 = str(f.relative_to(BANK)); out = []
    for s in r["ships"]:
        one = s["hulls"][0] if len(s["hulls"]) == 1 else ""
        for lab, v in s["rows"]:
            m = re.search(r"Advance Procurement.*?(20\d\d)", lab)
            out.append({"ref": f"{ref0}::page {s['page']}", "paper": ref0, "kind": "J-book P-5c", "program": one or f"{s['name']} FY{s['year']}", "part": ", ".join(s["hulls"]), "measure": "ship cost: " + re.sub(r"\s+", " ", lab), "appn": "Procurement", "account": "017-1611", "ba": "", "line": s["li"], "fy": s["year"], "dollars": "TY", "stage": "estimate",
                        "value": float(v.replace(",", "")) * 1e6, "qty": len(s["hulls"]) or None, "asof": f"{r['book'] - 1}-02", "pb": r["book"], "state": "gold", "proof": "the parts of the sheet add up to the printed total"})
    return out, {"program": "Shipbuilding", "asof": f"{r['book'] - 1}-02", "tables": len(r["ships"]) + len(r["bad"]), "proven": len(r["ships"]), "bad": r["bad"]}


def workbooks() -> dict:
    fs: dict = {}
    for root in ROOTS:
        for f in sorted(root.rglob("*.xlsx")) if root.exists() else []:
            m, y = re.match(r"(?i)(p1|r1)[_-]", f.name) or re.search(r"(?i)[_-](p1|p-1|r1|r-1)[_.-]", f.name), re.search(r"FY_?(\d{4})", str(f.relative_to(root)))
            if m and y and "_ooc" not in f.name.lower():
                k = (m[1].lower().replace("-", ""), int(y[1])); o = lambda g: ("display" not in g.name.lower(), len(str(g))); fs[k] = min([fs[k], f], key=o) if k in fs else f
    return fs


def workbook(ex: str, pb: int, f: Path) -> tuple[list, dict]:
    """Every line of the book, for each year it prints: two years back is the actual, one year back the enacted or the estimate, the year itself the request."""
    ref0 = str(f.relative_to(BANK)); out = []
    for (acc, line, title), ys in kh_raw.book(f, re.compile("")).items():
        m = re.fullmatch(r"(\d{4})([A-Z])", acc)
        if m and m[2] in AGENCY:
            for y, (v, n) in ys.items():
                if v and pb - 2 <= y <= pb:
                    out.append({"ref": ref0, "paper": ref0, "kind": "P-1" if ex == "p1" else "R-1", "program": title, "part": "", "measure": "budget line", "appn": "Procurement" if ex == "p1" else "RDT&E", "account": f"{AGENCY[m[2]]}-{m[1]}", "ba": "", "line": line, "fy": y, "dollars": "TY", "stage": {0: "request", 1: "enacted or estimate", 2: "actual"}[pb - y], "value": v * 1e3, "qty": n or None, "asof": f"{pb - 1}-02", "pb": pb, "state": "gold", "proof": "a cell of the workbook, nothing to misread"})
    return out, {"program": f"{ex.upper()} FY{pb}", "asof": f"{pb - 1}-02", "tables": 1, "proven": int(bool(out)), "bad": [] if out else ["no line could be read"]}


def todo() -> list:
    L = [(f, "sar", None) for f in sorted(SARS.rglob("*.pdf"), key=lambda f: str(f), reverse=True)] if SARS.exists() else []
    return [*((f, "wb", k) for k, f in sorted(workbooks().items(), reverse=True)), *((f, "ship", None) for f in reversed(kh_books.books())), *L]


def build(seconds=1500, say=lambda s: None) -> dict:
    t0, c = time.time(), connect(); new = 0; left = 0; broke = []
    have = {r["paper"]: r["sig"] for r in c.execute("SELECT paper, sig FROM papers")}; W = todo()
    for f, how, k in W:
        p = str(f.relative_to(BANK)); s = f"{f.stat().st_size}|{VERSION}"
        if have.get(p) == s:
            continue
        if time.time() - t0 > seconds:
            left += 1; continue
        try:
            rows, z = workbook(*k, f) if how == "wb" else ship_book(f) if how == "ship" else paper(f)
        except Exception as e:  # noqa: BLE001  (one broken paper stops nothing)
            rows, z = [], {"program": "", "asof": "", "tables": 0, "proven": 0, "bad": [f"could not be read: {type(e).__name__}: {e}"[:160]]}; broke.append(p)
        with c:
            c.execute("DELETE FROM gold WHERE paper = ?", (p,)); c.executemany(f"INSERT INTO gold VALUES ({', '.join('?' * len(COLS))})", [[r[x] for x in COLS] for r in rows])
            c.execute("INSERT OR REPLACE INTO papers VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (p, s, z["program"], z["asof"], z["tables"], z["proven"], json.dumps(z["bad"][:12]), time.time()))
        new += 1; say(f"{p.split('/')[-1][:60]}: {len(rows)} values, {z['proven']} of {z['tables']} tables proven")
    if new:
        with c:                                               # a value without a sum is held up by a second paper that prints the same
            c.execute("UPDATE gold SET state = 'twice', proof = 'another paper of the program prints the same value' WHERE state = 'read' AND value <> 0 AND EXISTS (SELECT 1 FROM gold o WHERE o.program = gold.program AND o.paper <> gold.paper AND o.measure = gold.measure AND o.appn = gold.appn AND o.account = gold.account AND o.fy = gold.fy AND o.dollars = gold.dollars AND o.stage = gold.stage AND o.part = gold.part AND o.value = gold.value)")
    n, g = c.execute("SELECT count(*), count(*) FILTER (WHERE state <> 'read') FROM gold").fetchone(); t, pr, ps = c.execute("SELECT sum(tables), sum(proven), count(*) FROM papers").fetchone(); c.close()
    return {"new": new, "left": left, "values": n, "gold": g, "tables": t or 0, "proven": pr or 0, "papers": ps, "broke": broke[:10], "text": f"Gold fact table: {g:,} of {n:,} values are proven, from {ps:,} papers. {pr or 0:,} of {t or 0:,} tables add up." + (f" {left} papers wait for the next round." if left else ""), "seconds": round(time.time() - t0, 1)}


# ---- the table, asked
class Gold:
    """All that the papers print about one program. For one ship of a class its own cost sheet comes first, and the SAR of the class is kept apart."""
    def __init__(self, names, kin=(), lines=()):
        self.names, self.kin = [str(n) for n in names][:8], [str(n) for n in kin][:4]; self.c = connect(); self.finds, self.asks = [], []
        progs = [r[0] for r in self.c.execute("SELECT DISTINCT program FROM gold WHERE kind NOT IN ('P-1', 'R-1')")]
        pick = lambda ns: [p for p in progs if ns and words(ns) and re.search(words(ns), p, re.I) and not re.search(r"(?i)Quarterly|Supplement", p)]
        rows = lambda ps, own: [{**dict(r), "own": own} for i in range(0, len(ps), 300) for r in self.c.execute(f"SELECT * FROM gold WHERE kind NOT IN ('P-1', 'R-1') AND program IN ({', '.join('?' * len(ps[i:i + 300]))})", ps[i:i + 300])]
        self.R = rows(pick(self.names), True); self.K = rows([p for p in pick(self.kin) if p not in set(pick(self.names))], False)
        self.sheet = [r for r in self.R if r["kind"] == "J-book P-5c"]; self.sar = [r for r in self.R if r["kind"] in ("SAR", "MSAR")]
        if self.sar: self.sheet = []                          # DDG 51 is a class with its own SAR, and also the hull of its first ship
        L = {(a, str(l)) for a, l in lines}; rx = re.compile(words(self.names) or r"(?!)", re.I)
        self.B = [dict(r) for r in self.c.execute("SELECT * FROM gold WHERE kind IN ('P-1', 'R-1')") if (r["account"], r["line"]) in L or rx.search(r["program"])]

    def total(self, rows=None) -> dict:
        """{budget: (whole then-year estimate, row)} over all papers."""
        S = self.sar if rows is None else rows; own, late = {}, {}
        for r in S:
            if r["appn"] == "Total" and r["measure"] == "funding, all years": own.setdefault(r["pb"], {})[r["part"]] = r
            if r["appn"] == "Total" and r["measure"] == "funding, all years, as repeated later": late.setdefault(r["pb"], {})[r["part"]] = r
        full = {pb: len([p for p in {**late.get(pb, {}), **own.get(pb, {})} if p]) for pb in {*own, *late}}; most = max(full.values(), default=0); out: dict = {}
        for pb in full:                                       # the whole as printed, else as the next paper repeats it, else the sum of the parts when none is missing
            P = own.get(pb, {}); w = P.get("") or late.get(pb, {}).get("")
            if w: out[pb] = (w["value"], w)
            elif len(P) >= min(most, 2) or most < 2 and P: out[pb] = (sum(r["value"] for r in P.values()), max(P.values(), key=lambda r: r["value"]))
        return out

    def units(self, paper) -> float:
        """How many the paper buys: the quantities of its annual tables, for the largest part."""
        by: dict = {}
        for r in (self.sar or self.K):
            if r["paper"] == paper and r["measure"] == "annual funding, all years" and r["dollars"] == "TY" and r["qty"]: by[r["part"]] = by.get(r["part"], 0) + r["qty"]
        return max(by.values(), default=0)

    def target(self) -> dict:
        """Where the money of the program should stand in the books: {(account, year of the money): value, quantity, page}. A ship by its cost sheet, any other program by the newest SAR, later years by the budget lines."""
        T: dict = {}
        if self.sheet:
            pb = max(r["pb"] for r in self.sheet); S = [r for r in self.sheet if r["pb"] == pb]; a = S[0]["account"]; y0 = S[0]["fy"]
            for r in S:
                m = re.search(r"^ship cost: (?:Less|Plus) (.*?)(?:FY ?)?(20\d\d)$", r["measure"]); net = r["measure"].startswith("ship cost: Net P-1"); late = bool(m and re.search(r"Cost to Complete|Completion", m[1]))
                if not m and not net: continue
                y = y0 if net else int(m[2]); k = (a, y, late); t = T.setdefault(k, {"value": 0.0, "qty": None, "what": [], "ref": r["ref"], "asof": r["asof"], "state": r["state"], "late": late, "by": "ship cost sheet"}); t["value"] += r["value"] if net or r["measure"].startswith("ship cost: Less") else 0; t["what"].append(r["measure"][11:])
            return T
        A = [r for r in self.sar if r["measure"] == "annual funding" and r["dollars"] == "TY" and r["state"] != "read"]; when: dict = {}
        for r in A: when.setdefault(r["account"], {}).setdefault(r["asof"], set()).add(r["part"])
        use = set()                                           # one paper, with all its parts. A program that was one piece in 2010 and two pieces in 2011 must not count three times
        for a, h in when.items():
            d = sorted(h); use |= {(a, d[-1], p) for p in h[d[-1]]}
            if len(d) > 1 and int(d[-1][:4]) - int(d[-2][:4]) <= 1 and "" not in h[d[-1]] | h[d[-2]]: use |= {(a, d[-2], p) for p in h[d[-2]] - h[d[-1]]}      # a part whose table could not be read this time
        for r in A:
            if (r["account"], r["asof"], r["part"]) in use:
                t = T.setdefault((r["account"], r["fy"], False), {"value": 0.0, "qty": None, "what": [], "ref": r["ref"], "asof": r["asof"], "state": r["state"], "late": False, "by": "SAR"})
                if (r["part"], r["value"]) not in t["what"]:
                    t["value"] += r["value"]; t["qty"] = max(t["qty"] or 0, r["qty"] or 0) or None; t["what"].append((r["part"], r["value"]))
        y1 = {a: max([int(t["asof"][:4]) for (b, _, _), t in T.items() if b == a] or [0]) for a in {k[0] for k in T} | {r["account"] for r in self.B}}
        T = {k: t for k, t in T.items() if k[1] <= int(t["asof"][:4])}                             # what lies after the paper was a plan
        for (a, y), (v, n, r) in self.lines().items():
            if y > y1.get(a, 0):
                T[(a, y, False)] = {"value": v, "qty": n, "what": [("", v)], "ref": r["ref"], "asof": r["asof"], "state": "gold", "late": False, "by": f"budget lines, {r['stage']}"}
        return T

    def lines(self) -> dict:
        """{(account, year): (sum of the program's budget lines, quantity, row)} out of the newest book that prints the year."""
        new: dict = {}
        for r in self.B:
            k = (r["account"], r["fy"]); new[k] = max(new.get(k, 0), r["pb"])
        out: dict = {}
        for r in self.B:
            k = (r["account"], r["fy"])
            if r["pb"] == new[k]:
                v, n, _ = out.get(k, (0.0, 0, r)); out[k] = (v + r["value"], n + (r["qty"] or 0), r)
        return out

    def conflicts(self) -> list[dict]:
        """Every place where two papers, or two tables of one paper, do not say the same. Each with the causes that were tested."""
        out = []; n = self.names[0]; S = self.sar or self.K; who = n if self.sar else f"{self.kin[0] if self.kin else n} (the class)"; m = lambda v: f"{v / 1e6:,.1f}"; TT = self.total(S); self.same = [0, 0]
        F = {(r["pb"], r["part"]): r for r in S if r["measure"] == "funding, all years" and r["appn"] == "Total"}
        for r in S:                                           # what the next paper says that this one said
            if r["measure"] == "funding, all years, as repeated later" and (r["pb"], r["part"]) in F:
                o = F[(r["pb"], r["part"])]; ok = near(o["value"] / 1e6, r["value"] / 1e6, 2); self.same[not ok] += 1
                if not ok:
                    out.append({"kind": "repeat", "size": abs(o["value"] - r["value"]), "cause": self.why(o["value"], r["value"], S, r["part"]), "what": f"{who}{', ' + r['part'] if r['part'] else ''}, FY{r['pb']} budget: the paper itself says ${m(o['value'])} million, the next one says it said ${m(r['value'])} million.", "refs": [o["ref"], r["ref"]]})
        for pb in {k[0] for k in F}:                          # parts against the whole
            P = [F[k] for k in F if k[0] == pb and k[1]]
            if (pb, "") in F and len(P) > 1:
                a, b = F[(pb, "")]["value"], sum(p["value"] for p in P); ok = near(a / 1e6, b / 1e6, 3); self.same[not ok] += 1
                if not ok:
                    out.append({"kind": "parts", "size": abs(a - b), "cause": "a part is missing or a table was not readable", "what": f"{who}, FY{pb} budget: the parts give ${m(b)} million, the whole is ${m(a)} million.", "refs": [F[(pb, "")]["ref"]]})
        ys = sorted(TT)
        for a, b in zip(ys, ys[1:]):                          # an estimate that moved
            u, v = TT[a][0], TT[b][0]
            if u and abs(v - u) > .03 * u:
                def kinds(pb):                                # the whole by kind of money
                    Z = [r for r in S if r["measure"] == "funding, all years" and r["pb"] == pb and r["appn"] != "Total"]; Z = [r for r in Z if not r["part"]] or Z; return {x: sum(r["value"] for r in Z if r["appn"] == x) for x, _ in APPN}
                ka, kb = kinds(a), kinds(b); D = {x: kb[x] - ka[x] for x in ka}; x = max(D, key=lambda k: abs(D[k])); p, w = self.units(TT[a][1]["paper"]), self.units(TT[b][1]["paper"]); more = f"the quantity went from {p:g} to {w:g}, and " if p and w and abs(w - p) > .01 * p else ""
                out.append({"kind": "moved", "size": abs(v - u), "cause": more + f"most of it in {x}: {D[x] / 1e6:+,.1f} million" if any(ka.values()) and any(kb.values()) else more + "the older paper has no table by kind of money that proves itself", "what": f"{who}: the whole estimate went from ${m(u)} million (FY{a} budget) to ${m(v)} million (FY{b} budget), {100 * (v - u) / u:+.1f} percent.", "refs": [TT[a][1]["ref"], TT[b][1]["ref"]]})
        H: dict = {}
        for r in S:                                           # a year that is over should stand still
            if r["measure"] == "annual funding" and r["dollars"] == "TY" and r["state"] != "read" and int(r["asof"][:4]) >= r["fy"] + 2:
                H.setdefault((r["part"], r["account"], r["fy"]), {})[r["asof"]] = r
        for (p, a, y), h in H.items():
            h = [h[k] for k in sorted(h)]; u, v = h[0]["value"], h[-1]["value"]
            if len(h) > 1 and abs(v - u) > max(.03 * abs(u), 10e6):
                out.append({"kind": "past", "size": abs(v - u), "cause": self.why(u, v, S, p), "what": f"{who}{', ' + p if p else ''}, account {a}, money of FY{y}: ${m(u)} million in the paper of {h[0]['asof'][:4]}, ${m(v)} million in the paper of {h[-1]['asof'][:4]}, although the year was over.", "refs": [h[0]["ref"], h[-1]["ref"]]})
        if self.sar and self.B:                               # SAR against the budget lines, a year at a time
            L = self.lines(); A: dict = {}
            for (a, y, _), t in Gold.target(self).items():
                if t["by"] == "SAR": A[(a, y)] = t
            for k in sorted(set(L) & set(A)):
                u, (v, _, r) = A[k]["value"], L[k]; close = abs(u - v) <= max(.05 * max(u, v), 5e6); self.same[not close] += 1
                if not close and r["stage"] == "actual" and u > 50e6:
                    out.append({"kind": "book", "size": abs(u - v), "cause": "the SAR counts money that stands in other lines (spares, support, a share of a common line)" if u > v else "the lines hold money that is not in the acquisition program (modifications after baseline, other users)", "what": f"{n}, account {k[0]}, FY{k[1]}: the SAR says ${m(u)} million, its budget lines give ${m(v)} million.", "refs": [A[k]["ref"], r["ref"]]})
        T: dict = {}
        for r in self.sheet:                                  # a ship from book to book
            if r["measure"] == "ship cost: Total Ship Estimate": T[r["pb"]] = r
        for a, b in zip(sorted(T), sorted(T)[1:]):
            u, v = T[a]["value"], T[b]["value"]
            if abs(v - u) > .01 * u:
                P = lambda pb: {r["measure"][11:]: r["value"] for r in self.sheet if r["pb"] == pb and not re.match(r"ship cost: (Less|Net|Plus|Full|Total)", r["measure"])}; x, y = P(a), P(b); D = {k: y.get(k, 0) - x.get(k, 0) for k in {*x, *y}}; k = max(D, key=lambda k: abs(D[k]))
                out.append({"kind": "moved", "size": abs(v - u), "cause": f"most of it in {k}: {D[k] / 1e6:+,.1f} million", "what": f"{n}: the total ship estimate went from ${m(u)} million (FY{a} book) to ${m(v)} million (FY{b} book), {100 * (v - u) / u:+.1f} percent.", "refs": [T[a]["ref"], T[b]["ref"]]})
        return sorted(out, key=lambda x: -x["size"])

    def why(self, u, v, S, part) -> str:
        """The usual causes, each tested. What passes no test is a real change or an open question."""
        a, b = f"{abs(u) / 1e6:.1f}", f"{abs(v) / 1e6:.1f}"
        if any(r["part"] != part and near(r["value"] / 1e6, v / 1e6, 2) and v for r in S if r["measure"] == "funding, all years"): return "the second number is that of another part of the program"
        if any(r["dollars"][:2] == "BY" and near(r["value"] / 1e6, v / 1e6) and v for r in S if r["part"] == part and r["measure"].startswith("annual funding")): return "the second number is in base-year dollars"
        if len(a) == len(b) and sum(x != y for x, y in zip(a, b)) == 1: return "one digit is different: a misprint or a misread digit"
        return "no usual cause fits: money was moved, taken back or added later"

    def cards(self) -> list[dict]:
        out = []; n = self.names[0]; T = self.target(); S = self.sar or self.K; m = lambda v: usd(v)
        for rows, w in ((self.sar, n), (self.K if not self.sar else [], f"{self.kin[0] if self.kin else ''} class")):
            C = [r for r in rows if r["measure"] == "acquisition cost" and r["state"] != "read"]
            if not C: continue
            new = max(r["asof"] for r in C); L = []
            for r in C:
                if r["asof"] == new and r["appn"] == "Total" and (r["dollars"] == "TY" or r["stage"] in ("objective", "current estimate")):
                    L.append({"fact": f"{w}{', ' + r['part'] if r['part'] else ''}: total acquisition cost, {r['stage']}, {m(r['value'])} in {'then-year' if r['dollars'] == 'TY' else 'base-year ' + r['dollars'][2:]} dollars (paper of {r['asof']}).", "subject": f"{w} {r['part']} total acquisition cost, {r['stage']}, {r['dollars']}", "period": r["asof"][:4], "value": m(r["value"])})
            if L: out.append(card(next(r["ref"] for r in C if r["asof"] == new and r["appn"] == "Total"), f"Gold facts of {w} from its newest {C[0]['kind']}. The kinds of money add up to each total.", L[:12]))
        by: dict = {}
        for (a, y, late), t in sorted(T.items()):
            by.setdefault(t["ref"], []).append({"fact": f"{n}, account {a}, money of FY{y}{', cost to complete' if late else ''}: {m(t['value'])}" + (f", {t['qty']:g} units" if t["qty"] and t["by"] != "ship cost sheet" else "") + f" ({t['by']}).", "subject": f"{n} {a} money of FY{y}{' cost to complete' if late else ''}", "period": f"FY{y}", "value": m(t["value"])})
        size = lambda L: sum(float(re.sub(r"[^\d.]", "", x["value"])) for x in L[-8:])
        for ref, L in sorted(by.items(), key=lambda x: -size(x[1]))[:6]:
            out.append(card(ref, f"Gold facts: where the money of {n} should stand in the books, account by account and year by year.", L[-14:], ["Then-year dollars. It is budget authority, not obligations. This is what the money files are held against."]))
        return out


def ask(b) -> dict:
    import kh_line
    names = [str(n)[:80] for n in b.get("names") or [] if words([n])][:8]
    if not names or not DB.exists():
        return {"cards": [], "finds": [], "asks": [], "text": "The gold fact table is not built yet." if names else "No name to look for."}
    s = kh_line.load(kh_line.HOME / f"{kh_line.sid(names)}.json", {}); f = kh_line.load(kh_line.FOLLOW / f"{kh_line.sid(names)}.json", {}); kin = [w for w in (f.get("part_of") or {}).values() if w]
    g = Gold(names, kin, [(f"{e['dept']}-{e['main']}", e["li"]) for e in s.get("elements") or [] if e["whose"] == "own"]); C = g.conflicts(); k = len(g.R); n = names[0]; T = g.total(); fs = [r for r in g.R if r["state"] != "read"]
    ps = len({r["paper"] for r in g.R}); text = f"{n}: {len(fs):,} proven values from {ps} papers" + (f" and {len(g.K):,} of its class" if g.K else "") + f". {g.same[0]} comparisons between papers agree, {g.same[1]} do not." if k or g.K else f"{n}: no paper with a table that proves itself."
    out = {"id": kh_line.sid(names), "names": names, "at": time.time(), "text": text, "values": k, "same": g.same, "conflicts": C[:30], "cards": g.cards(), "finds": [{"kind": c["kind"], "what": c["what"] + f" Tested cause: {c['cause']}."} for c in C[:12]], "asks": [f"{n} {'baseline change cost growth reason' if c['kind'] == 'moved' else 'reprogramming rescission adjustment'} {re.findall(r'FY(20..)', c['what'])[-1]}" for c in C[:4] if re.findall(r"FY(20..)", c["what"])],
           "target": [{"account": a, "fy": y, "late": l, **{x: t[x] for x in ("value", "qty", "ref", "asof", "by")}} for (a, y, l), t in sorted(g.target().items())], "totals": {str(k): v[0] for k, v in sorted(T.items())}}
    if C:
        out["cards"].append(card(C[0]["refs"][0], f"Where the papers about {n} do not say the same.", [{"fact": c["what"] + f" Tested cause: {c['cause']}."} for c in C[:14]], ["Both numbers are kept, each with its paper. Use the one whose date, scope and dollars fit the question."]))
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    try:
        if a[:1] == ["build"]:
            o = build(int(a[1]) if len(a) > 1 else 1500, print if sys.stdout.isatty() else (lambda s: None))
        elif a[:1] == ["card"]:
            o = ask({"names": [" ".join(a[1:])]}); print("\n\n".join([o["text"], *(c["text"] for c in o["cards"])])); sys.exit()
        else:
            o = ask(json.load(sys.stdin))
    except Exception as e:  # noqa: BLE001
        o = {"error": f"{type(e).__name__}: {e}"[:400]}
    print("@@KH@@" + json.dumps(o, default=str))
