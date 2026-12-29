#!/usr/bin/env python3
"""kh_loa.py - the lines of accounting that follow from public papers alone, all years. Plain code, no model.
usage: kh_loa.py about 2001   |   kh_loa.py about Virginia Class      what the tables say about a budget line or a program
       kh_loa.py [first year] [last year]     -> data/reference/loa.sqlite (accounts, lines, symbols, additions) and loa-all-years.csv, and the proofs on screen. Without years: 1996 to the newest budget

A line of accounting has three kinds of parts:
  fixed by law and Treasury  department A1, main account A3, period of availability A27 A28 A29: the appropriations act names the account and the last day, the FAST Book gives its number
  fixed by the budget        budget activity B2, sub-activity B3, budget line or program element B4: the P-1, R-1, O-1, M-1, C-1. The NDAA authorizes the same line numbers and creates no money
  fixed inside the service   subhead manager, cost center, project, work order, unit, accounting station: no public paper holds them. They stay empty here
For the Navy one more part can be worked out: the ten characters of the Fund of Navy ERP (NAVSO P-1000, section 02400, edition of September 2016).

What each year has.  FY1996 on: accounts out of the acts that are held.  FY2008 on: budget lines, each with the request (book of the same year), the enacted amount (book of the next year) and the actual amount (book two years later)
Where no act names the period (a year under a continuing resolution), it is the one the same account had in the nearest year with an act, and the line says so.
Proofs.  1 the amount of each account in the act against the sum of its lines   2 each Treasury account against those that agencies reported: USAspending File A, SF 133, OMB apportionments   3 the examples that the Navy manual prints"""
from __future__ import annotations

import collections, csv, functools, io, os, re, shutil, sqlite3, subprocess, sys, zipfile
from pathlib import Path

AI = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA")); BANK = Path(os.environ.get("KH_BANK", AI / "knowledge-bank/DOD-FM-Knowledge-Bank")); OUT = Path(os.environ.get("KH_REF", AI / "data/reference"))
ACTS = {1996: ("104publ61", "104publ32"), 1997: ("104publ208", "104publ196"), 1998: ("105publ56", "105publ45"), 1999: ("105publ262", "105publ237"), 2000: ("106publ79", "106publ52"), 2001: ("106publ259", "106publ246"), 2002: ("107publ117", "107publ64"), 2003: ("107publ248", "107publ249"),
        2004: ("108publ87", "108publ132"), 2005: ("108publ287", "108publ324"), 2006: ("109publ148", "109publ114"), 2007: ("109publ289",), 2008: ("110publ116", "110publ161"), 2009: ("110publ329",), 2010: ("111publ118", "111publ117"), 2011: ("112publ10",), 2012: ("112publ74",), 2013: ("113publ6",), 2014: ("113publ76",),
        2015: ("113publ235",), 2016: ("114publ113",), 2017: ("115publ31", "114publ223"), 2018: ("115publ141",), 2019: ("115publ245", "115publ244"), 2020: ("116publ93", "116publ94"), 2021: ("116publ260",), 2022: ("117publ103",), 2023: ("117publ328",), 2024: ("118publ47", "118publ42"), 2025: ("119publ4",), 2026: ("119publ75", "119publ37")}
MORE = {2001: ("107publ20", "107publ38"), 2002: ("107publ206",), 2003: ("108publ11",), 2004: ("108publ106",), 2005: ("109publ13",), 2006: ("109publ234",), 2007: ("110publ28",), 2008: ("110publ252",), 2009: ("111publ32",), 2010: ("111publ212",), 2013: ("113publ2",), 2019: ("116publ20",), 2020: ("116publ123", "116publ136"), 2022: ("117publ43", "117publ70", "117publ128"), 2023: ("117publ180",), 2024: ("118publ50",), 2025: ("118publ158",)}      # supplemental acts
NDAA = {2010: "111publ84", 2011: "111publ383", 2012: "112publ81", 2013: "112publ239", 2014: "113publ66", 2015: "113publ291", 2016: "114publ92", 2017: "114publ328", 2018: "115publ91", 2019: "115publ232", 2020: "116publ92", 2021: "116publ283", 2022: "117publ81", 2023: "117publ263", 2024: "118publ31", 2025: "118publ159", 2026: "119publ60"}
DEPT = {"A": "021", "N": "017", "F": "057", "D": "097"}; ORG = {"A": "ARMY", "N": "NAVY", "F": "AF"}
# names that an act uses and Treasury does not
ALSO = {"ENVIRONMENTAL RESTORATION, DEFENSE-WIDE": "0810", "COOPERATIVE THREAT REDUCTION ACCOUNT": "0134", "FORMER SOVIET UNION THREAT REDUCTION ACCOUNT": "0134", "FORMER SOVIET UNION THREAT REDUCTION": "0134", "NATIONAL GUARD AND RESERVE EQUIPMENT ACCOUNT": "0350", "NATIONAL GUARD AND RESERVE EQUIPMENT": "0350", "DEFENSE WORKING CAPITAL FUNDS": "4930", "PENTAGON RESERVATION MAINTENANCE REVOLVING FUND": "4950", "HOMEOWNERS ASSISTANCE FUND": "4090", "MINE RESISTANT AMBUSH PROTECTED VEHICLE FUND": "0144",
        "DEPARTMENT OF DEFENSE BASE CLOSURE ACCOUNT": "0516", "DEPARTMENT OF DEFENSE BASE CLOSURE ACCOUNT 1990": "0510", "DEPARTMENT OF DEFENSE BASE CLOSURE ACCOUNT 2005": "0512", "DEPARTMENT OF DEFENSE ACQUISITION WORKFORCE DEVELOPMENT ACCOUNT": "0111", "DEPARTMENT OF DEFENSE ACQUISITION WORKFORCE DEVELOPMENT FUND": "0111", "DEFENSE ACQUISITION WORKFORCE DEVELOPMENT ACCOUNT": "0111", "NATIONAL SECURITY EDUCATION TRUST FUND": "8168", "SUPPORT FOR INTERNATIONAL SPORTING COMPETITIONS": "0838"}
# NAVSO P-1000, section 02400: Treasury symbol -> the first two characters of the Fund
PBIS = {"1804": "21", "1106": "22", "1806": "23", "1107": "24", "0512": "B5", "8242": "FA", "5562": "FI", "1082": "FM", "1081": "IM", "1506": "31", "1507": "32", "1611": "33", "1810": "34", "1109": "35", "1508": "39", "4557": "80", "1236": "K1", "0380": "36", "1319": "41"}
BY_BA = {"1453", "1105", "1405", "1108", "1000", "1001", "1002", "1003", "1205", "1235"}      # personnel and construction: two characters of the budget activity in place of a line


def key(t: str) -> str:
    """One title in the act, the FAST Book and the exhibit: only its words count."""
    t = re.sub(r"\(.*?\)", " ", str(t)).upper().replace("&", " AND ").replace("DEFENSE-WIDE", "DEFENSE WIDE").replace("DEFENSEWIDE", "DEFENSE WIDE"); return " ".join(w for w in re.findall(r"[A-Z0-9]+", t) if w not in ("AND", "THE", "OF", "FOR"))


def navy_fund(main: str, first: int, last, line: str, ba="", advance=False, reimbursable=False) -> str:
    """The Fund of Navy ERP, ten characters. Empty when the manual gives no code for the account."""
    a = PBIS.get(main)
    if not a: return ""
    n = "X" if last is None else str(last - first + 1); line = str(line).strip()
    if main in BY_BA: return f"{a}{first % 100:02d}{n}{str(ba).zfill(2)}"
    if main == "1319":                                       # drop the first, third and last character of the program element: 0602782N -> 62782
        return f"{a}{first % 100:02d}{n}{(line[1] + line[3:-1])[:5]}" if re.fullmatch(r"\d{7}[A-Z]{1,3}", line) else ""
    return f"{a}{first % 100:02d}{n}{'R' if reimbursable else ''}{line[-4:]}{'C' if advance and not reimbursable else ''}" if line else ""


@functools.lru_cache(None)
def fast() -> tuple[dict, str]:
    """Treasury's own list: (department, main account) -> title."""
    import openpyxl
    p = sorted((BANK / "01-Regulations/Treasury-USSGL-TFM/FAST-Book").glob("*Part-II*.xlsx"))[-1]; T = {}
    for r in openpyxl.load_workbook(p, read_only=True, data_only=True)["Part II"].iter_rows(min_row=3, values_only=True):
        if r[0] is None or not str(r[0]).strip().isdigit(): continue
        d = str(r[0]).strip().zfill(3); m = str(r[1]).split(".")[0].zfill(4)
        if d in DEPT.values(): T.setdefault((d, m), str(r[5]).strip())
    return T, p.name


def pdf(p: Path, *how) -> str:
    x = shutil.which("pdftotext") or next((y for y in ("/opt/homebrew/bin/pdftotext", "/usr/local/bin/pdftotext") if os.path.exists(y)), "")
    if not x: sys.exit("pdftotext is not on this computer. Nothing was changed.")
    return subprocess.run([x, *how, str(p), "-"], capture_output=True, text=True, errors="replace").stdout


@functools.lru_cache(None)
def paper(n: str) -> tuple[str, str]:
    """The text of a public law, "" when it is not held."""
    p = next((q for d in ("09-Statute-and-Enactment/Appropriations-Acts", "09-Statute-and-Enactment/NDAA", "_raw/09-Statute-and-Enactment/Public-Laws", "09-Statute-and-Enactment", "_raw/09-Statute-and-Enactment") for q in (BANK / d).rglob(f"PLAW-{n}[_.]*pdf")), None)
    return (pdf(p), p.name) if p else ("", "")


NOISE = re.compile(r"VerDate|\d\d:\d\d |Jkt |PO \d|Frm |Fmt |Sfmt|PUBL|PUBLIC LAW|\d+ STAT|E:\\|dkrause|DSK|.* on \S+ with PUB|\((?:INCLUDING|TRANSFER|RESCISSION).*\)$|[A-Z][a-z]+(?: [a-z]+)?\.$")
HEAD = r"[A-Z][A-Z ,&\-–'’()]"
money = lambda x: int(x.replace(",", ""))
pl = lambda n: f"Public Law {n[:3]}-{n[7:]}"


def law(fy: int) -> list[dict]:
    """Every account paragraph of the acts of a year: title, amount, last fiscal year."""
    out = []
    for n in ACTS.get(fy, ()):
        t, name = paper(n); page = 1; L = []
        if not t: continue
        if n == "119publ4":                                  # the full-year resolution gives a list of levels, no paragraphs
            for m in re.finditer(r"\(\d+\) \$([\d,]+) for [‘“]+([^’”—]{8,120}?)[’”]", re.sub(r"\s+", " ", re.sub(r"(?m)^(?:PUBL.*|PUBLIC LAW.*|\d+ STAT.*|.* on \S+ with PUB.*)$", "", t))): out.append({"title": m[2], "tail": [], "amount": money(m[1]), "last": "?", "law": pl(n), "parts": "", "page": t[:t.find(m[2][:18])].count("\f") + 1, "file": name})
            continue
        for part in t.split("\f"):
            L += [(page, l.strip()) for l in part.splitlines() if l.strip() and not NOISE.match(l.strip())]; page += 1
        i = 0; on = False
        while i < len(L):
            x = L[i][1]
            if re.fullmatch(r"MILITARY (?:PERSONNEL|CONSTRUCTION), ARMY", x): on = True
            elif re.match(r"DIVISION [A-Z]+\b|DEPARTMENT OF VETERANS AFFAIRS$", x): on = False
            if not on: i += 1; continue
            h = []
            while i < len(L) and re.fullmatch(HEAD + "{5,}", L[i][1]) and not re.match(r"TITLE |DIVISION ", L[i][1]) or h and i < len(L) and re.fullmatch(r"ARMY|NAVY|DEFENSE|FORCE|CORPS|GUARD|WIDE", L[i][1]): h.append(L[i][1]); i += 1
            if not h or i >= len(L) or not re.match(r"For\b|To\b|Notwith|Funds", L[i][1]): i += not h; continue
            pg, body = L[i][0], []
            while i < len(L) and not re.fullmatch(HEAD + "{8,}", L[i][1]) and not re.match(r"SEC\. \d|DIVISION [A-Z]+\b", L[i][1]) and len(body) < 160: body.append(L[i][1]); i += 1
            b = re.sub(r"(\w)- (?=[a-z])", r"\1", " ".join(body)); h = [x for x in h if not re.search(r"TRANSFER OF|RESCISSION|^PROCUREMENT$|^OPERATION AND MAINTENANCE$|^MILITARY PERSONNEL$", x)]
            if re.match(r"For an additional amount", b): continue                       # money on top: more() reads it
            m = re.search(r"[Ii]n all: \$(\d[\d,]*\d)", b) or next((x for x in re.finditer(r"\$(\d[\d,]{3,}\d)", b) if not re.search(r"(?:not to exceed|not more than|up to|not less than|of which) $", b[max(0, x.start() - 16):x.start()])), None)
            if not m: continue
            rest = b[m.end():]; y = re.match(r"(?:, | \([^)]*\),? |, and )*to\s+remain\s+available[^:;$]{0,40}?until\s+(?:September\s+30,\s+(\d{4})|expended|transferred)", rest)      # the words right behind the amount. A later "of which" speaks of a part
            parts = [(money(x[0]), x[1] or "X") for x in re.findall(r"\$([\d,]{5,}),? (?:shall |to )?remain\s+available[^:;$]{0,60}?until\s+(?:September\s+30,\s+(\d{4})|expended|transferred)", rest)]
            out.append({"title": " ".join(h), "tail": [" ".join(h[j:]) for j in range(1, len(h))], "amount": money(m[1]), "last": None if y and not y[1] else int(y[1]) if y else fy, "law": pl(n), "parts": "; ".join(f"${v:,} until {w}" for v, w in parts), "page": pg, "file": name})
    return out


def more(fy: int) -> list[dict]:
    """"For an additional amount for X, $n": war titles of the yearly acts, and the supplemental acts."""
    out = []
    for n in (*ACTS.get(fy, ()), *MORE.get(fy, ())):
        t = paper(n)[0]
        t = re.sub(r"(\w)- (?=[a-z])", r"\1", " ".join(l.strip() for l in t.splitlines() if l.strip() and not NOISE.match(l.strip())))
        for m in re.finditer(r"[Aa]dditional amounts? for [‘“]+([^’”]{8,120}?),?[’”]+,? \$(\d[\d,]*\d)(?:,? (?:to|and shall|which shall)? ?remain available[^:;$]{0,40}?until (?:September 30, (\d{4})|(expended)))?", t):
            out.append({"fy": fy, "title": re.sub(r"^.*[—–]", "", m[1]), "amount": money(m[2]), "last": "X" if m[4] else int(m[3]) if m[3] else fy, "law": pl(n), "yearly": n in ACTS.get(fy, ())})
        for q in re.finditer(r"[Aa]dditional amounts? for the (?:following )?accounts and in the (?:following )?amounts specified((?:(?!SEC\. \d).)*?)(?=Provided|SEC\. \d)", t):      # one sentence, then a list of accounts
            y = re.search(r"until (?:September 30, ?(\d{4})|(expended))", q[1])
            for x in re.finditer(r"[‘“]+([^’”]{8,120}?),?[’”]+,? \$(\d[\d,]*\d)", q[1]): out.append({"fy": fy, "title": re.sub(r"^.*[—–]", "", x[1]), "amount": money(x[2]), "last": "X" if y and y[2] else int(y[1]) if y else fy, "law": pl(n), "yearly": n in ACTS.get(fy, ())})
    return out


def cuts(fy: int) -> dict:
    """"The amounts appropriated in title IV are hereby reduced by ... as follows": account title -> [(section, amount)]."""
    out = collections.defaultdict(list)
    for n in ACTS.get(fy, ())[:1]:
        t = re.sub(r"\s+", " ", re.sub(r"(?m)^(?:VerDate|Jkt|PO |Frm|Fmt|Sfmt|E:|\d\d:\d\d ).*$|^.* on \S+ with PUB ?LAW.*$", "", paper(n)[0]))
        for m in re.finditer(r"SEC\. (8\d\d\d)\. ((?:(?!SEC\. \d|TITLE [IVX]).)*?hereby reduced by \$(?:(?!SEC\. \d|TITLE [IVX]).)*)", t):
            for x in re.finditer(r"[‘“]+([^’”]{8,120}?),?[’”]+,? \$(\d[\d,]*\d)", m[2]): out[key(x[1])].append((m[1], money(x[2])))
    return out


CODE = {"p1": ("lineitem", "budgetlineitem"), "r1": ("pe", "pe/bli"), "o1": ("sag", "sag/bli"), "m1": ("budgetsubactivity", "bsa")}
WANT = {0: ("request", (r"(?:Disc|Discretionary) Request", r"Total Request", r"Total(?: \(Base \+ OCO\))?\*{0,3}", r"Request", r"Base\*?")),
        1: ("total", (r"Discretionary Enacted", r"Total Enact(?:ed|ment)\b.*", r"Base & OCO Enacted", r"Enact(?:ed|ment)\*{0,2}", r"Total")),
        2: ("actual", (r"Actuals?\*?", r"Base ?& ?OCO Actuals", r"\(?Base [&+] OCO\)?\*{0,2}"))}
BASE = (r"Discretionary Enacted", r"Base Enacted", r"Less Supplementals Enact(?:ed|ment)", r"Enact(?:ed|ment)\*{0,2}", r"Base")
flat = lambda h: re.sub(r"[\s]+", "", h).lower()


def sheets(p: Path):
    if p.suffix == ".xls":
        import xlrd
        b = xlrd.open_workbook(p, on_demand=True)
        for n in b.sheet_names(): yield n, (lambda n=n: (tuple(None if c == "" else c for c in b.sheet_by_name(n).row_values(i)) for i in range(b.sheet_by_name(n).nrows)))
    else:
        import openpyxl
        b = openpyxl.load_workbook(p, read_only=True, data_only=True)
        for w in b.worksheets: yield w.title, (lambda w=w: w.iter_rows(values_only=True))


def pick(head, fy, wants, tail="") -> int | None:
    for w in wants:
        for i, h in enumerate(head):
            if re.fullmatch(rf"FY ?{fy} {w}{tail}", h): return i
    return None


def table(rows):
    it = iter(rows)
    for r in it:
        if r and str(r[0] or "").strip() == "Account": return [re.sub(r"\s+", " ", str(c or "")).strip() for c in r], it
    return None, it


def account(g) -> tuple[str, str]:
    a = g("Account").split(".")[0]; m = re.fullmatch(r"(\d{4})\d{0,2}([ANFDE]?)", a); t = g("Treasury Agency", "Mil Dept DW", "Mil Dept / DW", "Mil Dept/DW", "Treas Agency").split(".")[0]
    return ("097" if m[1] in ("0510", "0512", "0516") else DEPT.get(m[2] or t, "") or (t.zfill(3) if t.isdigit() else ""), m[1]) if m else ("", "")      # base closure money stands under the Defense department, whoever spends it


@functools.lru_cache(None)
def book(pb: int) -> list[dict]:
    """Every row of the exhibits of one budget: for each of its three years the amount, dollars."""
    out = []; D = BANK / f"11-Budget-Justification/_Archive/FY{pb}/_Year-Level"; num = lambda v: float(v) if isinstance(v, (int, float)) else float(re.sub(r"[^\d.\-]", "", str(v or "")) or 0)
    for k, codes in CODE.items():
        p = next(iter(sorted(D.glob(f"{k}_display*.xls*"))), None)
        if not p: continue
        head, it = next(((h, i) for n, f in sheets(p) for h, i in [table(f())] if h), (None, None))
        if not head: continue
        fl = [flat(h) for h in head]; ci = next(i for i, h in enumerate(fl) if h in codes); q = r"(?: Amount\*?)" if any(h.endswith("Amount") for h in head) else ""; A = {}
        for d, (name, w) in WANT.items(): A[d] = pick(head, pb - d, w, q)
        if A[1] is not None and re.search(r"Request|CR", head[A[1]]): A[1] = None
        ab = pick(head, pb - 1, BASE, q); qi = {d: pick(head, pb - d, [head[i][len(f"FY {pb - d} "):].replace(" Amount", "").rstrip("*").replace("(", r"\(").replace(")", r"\)").replace("+", r"\+")], r" Quantity\*?") if i is not None and q else None for d, i in A.items()}
        for r in it:
            g = lambda *H: next((str(r[head.index(h)]).strip() for h in H if h in head and r[head.index(h)] is not None), "")
            d, m = account(g)
            if not m: continue
            code = re.sub(r"\.0$", "", str(r[ci] if r[ci] is not None else "").strip()); bsa = re.sub(r"\.0$", "", g("BSA", "Budget Sub Activity", "AG / BSA", "AG/BSA")); ba = re.sub(r"\.0$", "", g("Budget Activity"))
            if k == "m1" and code.isdigit(): code = code.zfill(3); bsa = code
            x = {"pb": pb, "exhibit": k.upper()[0] + "-1", "dept": d, "main": m, "account": g("Account Title", "Account Short Title"), "org": ORG.get(g("Organization"), g("Organization")), "ba": ba.zfill(2) if ba.isdigit() else ba, "ba_title": g("Budget Activity Title", "Budget Activity Short Title"), "bsa": bsa, "line_no": re.sub(r"\.0$", "", g("Line Number")), "line": code, "title": str(r[ci + 1] or "").strip(), "cost_type": g("Cost Type Title"),
                 "add": not re.match(r"non", g("Add/Non-Add", "Add/ Non-Add"), re.I) and (g("Include In TOA", "Include in TOA") != "N" or str(r[ci + 1]).startswith("Less Reimb")), "file": p.name}
            for d_, i in A.items(): x[WANT[d_][0]] = None if i is None else round(num(r[i]) * 1000)
            x["base"] = None if ab is None or A[1] is None else round(num(r[ab]) * 1000); x.update({f"q{d_}": None if i is None else num(r[i]) for d_, i in qi.items()}); out.append(x)
    p = next((q for w in ("c1_display*", "c1_20*") for q in sorted(D.glob(w + ".xls*"))), None)
    for n, f in sheets(p) if p else []:                       # construction: one line for each project, with its place
        if re.search(r"Req|Amend|TOA|OOC|Direct War|Recon|Enactment$", n.strip()) and "OCO Enact" not in n: continue
        head, it = table(f())
        if not head: continue
        am = next((i for i, h in enumerate(head) if re.search(r"(?:Appropriation|Appn) Amount", h) and "Auth" not in h.replace("Authorization of Approp", "Auth")), None); sy = re.search(r"20\d\d", n); war = bool(re.search(r"OCO|Emergency", n))
        if am is None: continue
        for r in it:
            g = lambda *H: next((str(r[head.index(h)]).strip() for h in H if h in head and r[head.index(h)] is not None), "")
            d, m = account(g); y = re.sub(r"\.0$", "", g("Fiscal Year")); y = int(y) if y.isdigit() else int(sy[0]) if sy else 0
            if not m or not 0 <= pb - y <= 2: continue
            ba = re.sub(r"\.0$", "", g("Budget Activity")); v = round(num(r[am]) * 1000); w = WANT[pb - y][0]
            out.append({"pb": pb, "exhibit": "C-1", "dept": d, "main": m, "account": g("Account Title", "Account Short Title"), "org": ORG.get(g("Organization"), g("Organization")), "ba": ba.zfill(2) if ba.isdigit() else ba, "ba_title": g("Budget Activity Title", "Budget Activity Short Title"), "bsa": "", "line_no": "", "line": re.sub(r"\.0$", "", g("Construction Project")), "title": ", ".join(z for z in (g("Construction Project Title", "Project Title"), g("Location Title"), g("State Country Title", "State Country")) if z),
                        "cost_type": g("Facility Category Title"), "add": True, "file": p.name, "request": None, "total": None, "actual": None, "base": v if w == "total" and not war else 0 if w == "total" else None, w: v})
    return out


def exhibit(fy: int) -> dict:
    """One budget line for each key, with what the three books say about the year. The names come from the book that shows the enacted amount, else the request, else the actual."""
    G = {}
    for d in (1, 0, 2):
        w = WANT[d][0]
        for l in book(fy + d):
            if l.get(w) is None or not l["add"]: continue
            adv = l["exhibit"] == "P-1" and l["cost_type"].startswith("Advance Procurement (CY"); k = (l["dept"], l["main"], l["exhibit"], l["ba"] if l["exhibit"] == "M-1" else "", l["line"], adv, "" if l["exhibit"] in ("P-1", "C-1") else l["org"], l["title"] if l["exhibit"] == "C-1" and not l["line"] else "")
            g = G.setdefault(k, {**l, "adv": adv, "request": None, "base": None, "total": None, "actual": None, "qty": None, "from": w}); g[w] = (g[w] or 0) + l[w]
            if d == 1 and l["base"] is not None: g["base"] = (g["base"] or 0) + l["base"]
            if l.get(f"q{d}") and l["cost_type"].startswith("Weapon System") and g["from"] == w: g["qty"] = (g["qty"] or 0) + l[f"q{d}"]
    return {k: g for k, g in G.items() if any(g[x] for x in ("request", "base", "total", "actual"))}


@functools.lru_cache(None)
def symbols() -> dict:
    """Every Treasury account symbol of the department that a report shows: (department, first, last, main) -> what the reports say. No-year money: first and last are None."""
    S = {}; iy = lambda v: int(float(v)) if re.fullmatch(r"\d{4}(?:\.0)?", str(v or "").strip()) else None
    def at(d, b, e, m, title=""): x = S.setdefault((d, b, e, m), {"title": title, "File A": [], "SF 133": [], "OMB": []}); x["title"] = x["title"] or title; return x
    for z in ("_raw/04-Reference-Data", "04-Reference-Data"):
        for p in sorted((BANK / z / "USAspending/Budget-Execution-Account-Data").glob("FY*_DoD_AccountBalances_TAS_*.zip")):
            y = int(p.name[2:6]); Z = zipfile.ZipFile(p)
            for r in csv.DictReader(io.TextIOWrapper(Z.open(Z.namelist()[0]), "utf-8", errors="replace")):
                d = r["agency_identifier_code"].zfill(3)
                if d not in DEPT.values() or r["allocation_transfer_agency_identifier_code"]: continue
                x = at(d, iy(r["beginning_period_of_availability"]), iy(r["ending_period_of_availability"]), r["main_account_code"].zfill(4), r["treasury_account_name"]); x["File A"].append(y); q = x.setdefault("a", {}); f = lambda n: float(r[n] or 0)
                if q.get("y") != y: q.update(y=y, res=0, obl=0, out=0, app=0)
                q["res"] += f("total_budgetary_resources"); q["obl"] += f("obligations_incurred"); q["out"] += f("gross_outlay_amount"); q["app"] += f("budget_authority_appropriated_amount")
    try:
        import duckdb
        c = duckdb.connect(); c.execute("SET threads=2")
        for a, m, b, e, t, l in c.execute("SELECT agency_code, account_code, begin_year, end_year, any_value(omb_account), list(DISTINCT fiscal_year) FROM read_parquet(?) WHERE lpad(agency_code,3,'0') IN ('017','021','057','097') AND allocation_code IS NULL GROUP BY 1,2,3,4", [str(AI / "data/sf133/sf133_lines.parquet")]).fetchall():
            y2 = lambda v: None if not str(v or "").strip().isdigit() else 2000 + int(v) if int(v) < 70 else 1900 + int(v) if int(v) < 100 else int(v)
            e, b = y2(e), y2(b); at(a.zfill(3), b if b else e, e, str(m).zfill(4), re.sub(r"^[\d\- ]+", "", t or ""))["SF 133"] += l
    except Exception as x:  # noqa: BLE001
        print("SF 133 was not read:", str(x)[:120])
    p = OUT / "apportion.sqlite"
    if p.exists():
        c = sqlite3.connect(f"file:{p}?mode=ro&immutable=1", uri=True)
        for d, b, e, m, t, y, at_, n, v in c.execute("""SELECT l.dept, l.first, l.last, l.main, max(l.account), f.fy, max(f.approved), count(DISTINCT f.id), 0 FROM lines l JOIN files f ON f.id=l.file WHERE l.dept IN ('017','021','057','097') AND length(l.tas)<26 GROUP BY 1,2,3,4,6"""):
            x = at(d, iy(b) or iy(e), iy(e), m, t); x["OMB"].append(y); x["n"] = x.get("n", 0) + n; x["approved"] = max(x.get("approved") or "", at_ or "")
    return S


@functools.lru_cache(None)
def sf132() -> dict:
    """(fiscal year, account) -> the newest apportionment OMB approved, FY2022 on."""
    p = OUT / "apportion.sqlite"
    if not p.exists(): return {}
    c = sqlite3.connect(f"file:{p}?mode=ro&immutable=1", uri=True); c.row_factory = sqlite3.Row
    return {(r["fy"], r["tas"]): dict(r) for r in c.execute("SELECT * FROM latest")}


def ndaa(fy: int) -> dict:
    """Tables of the funding division: money authorized for each line. The act numbers its lines as the request of the same year did, so the line number leads to the budget line through that book. For R&D the program element stands in the table itself."""
    p = next(iter(BANK.glob(f"09-Statute-and-Enactment/**/PLAW-{NDAA.get(fy)}_*.pdf")), None) or next(iter(BANK.glob(f"_raw/09-Statute-and-Enactment/**/PLAW-{NDAA.get(fy)}_*.pdf")), None)
    if not p: return {}
    old = {(key(l["account"]), int(l["line_no"])): (l["dept"], l["main"], l["line"]) for l in book(fy) if l["line_no"].isdigit() and l["request"] is not None}
    t = pdf(p, "-layout"); out, acct = {}, ""
    for l in t.splitlines():
        s = l.strip(); m = re.match(r"(\d{3})\s+(\d{7}[A-Z]\w{0,2}\s+)?(\S.*?)\s*\.{2,}\s*([\d,]+)\s+([\d,]+)\s*$", s)
        if m:
            k = ("PE", m[2].strip()) if m[2] else old.get((acct, int(m[1]))); ap = bool(re.search(r"\bAP\b|ADVANCE PROC", m[3].upper()))
            if k: out.setdefault((*k, ap), {"title": m[3].strip(), "authorized": 0}); out[(*k, ap)]["authorized"] += money(m[5]) * 1000
        elif re.fullmatch(r"[A-Z][A-Z ,&\-–]{8,}", s) and re.search(r"ARMY|NAVY|MARINE|AIR FORCE|SPACE FORCE|DEFENSE|GUARD|CORPS", s): acct = key(s)
    return out


def names() -> dict:
    """title -> the accounts that carry it: FAST Book, exhibits and reports."""
    N = collections.defaultdict(list)
    def put(t, k): 
        if key(t) and k[0] and k not in N[key(t)]: N[key(t)].append(k)
    for t, m in ALSO.items(): put(t, ("097", m))
    F = {k for k in N}
    for k, t in fast()[0].items():
        if key(t) not in F: put(t, k)
    F = {k for k, v in N.items() if len(v) == 1}             # Treasury's name decides. Exhibits and reports only add names that Treasury does not have
    for pb in range(2010, 2040):
        for l in book(pb):
            if key(l["account"]) not in F: put(l["account"], (l["dept"], l["main"]))
    for (d, _, _, m), x in symbols().items():
        if key(x["title"]) not in F: put(x["title"], (d, m))
    return N


SPAN: dict = collections.defaultdict(dict)                   # (department, main) -> {law year: length in years, "X" for no-year money}, out of the acts that name it


def build(fy: int, N: dict) -> dict:
    F = fast()[0]; acts = law(fy); add = more(fy); less = cuts(fy); G = exhibit(fy); S = symbols(); auth = ndaa(fy) if G else {}; A, miss = {}, []
    sums = {w: collections.Counter() for w in ("request", "base", "total", "actual")}; have = set(); label = {}
    for g in G.values():
        k = (g["dept"], g["main"]); have.add(k); label.setdefault(k, g["account"])
        for w in sums: sums[w][k] += g[w] or 0
    seen = {(d, m) for d, b, e, m in S}
    def one(titles):
        c = next((N[key(t)] for t in titles if key(t) in N), []); return ([x for x in c if x in have] or [x for x in c if x in seen] or c)
    for a in acts:
        c = one([a["title"], *a["tail"]])
        if len(c) != 1: miss.append(a); continue
        if c[0] not in A: A[c[0]] = {**a, "key": next(key(t) for t in [a["title"], *a["tail"]] if key(t) in N)}
    ex = collections.Counter(); su = collections.Counter(); extra = []
    for x in add:
        c = one([x["title"]])
        if len(c) == 1: (ex if x["yearly"] else su)[c[0]] += x["amount"]; extra.append({"fy": fy, "tas": f"{c[0][0]}-{'X' if x['last'] == 'X' else f'{fy}/' + str(x['last'])}-{c[0][1]}-000", "title": x["title"], "amount": x["amount"], "law": x["law"], "in the yearly act": "yes" if x["yearly"] else ""})
    for k in have: A.setdefault(k, None)
    for k, a in A.items():
        if a and k[1][0] == "4" and a["last"] == fy: a["last"] = None                   # a revolving fund has no last year, and its paragraph does not say so
    for k, a in A.items():
        if a and a["last"] != "?": SPAN[k][fy] = "X" if a["last"] is None else a["last"] - fy + 1
    acc, rows, T = [], [], {}
    for (d, m), a in sorted(A.items()):
        if not d: continue
        if a and a["last"] != "?": n, how = SPAN[(d, m)][fy], "the act"
        else:
            Y = SPAN.get((d, m)) or {}; rep = [(e - fy + 1) if e else "X" for (d2, b, e, m2), x in S.items() if (d2, m2) == (d, m) and (b == fy or e is None and fy in x["File A"])]
            if Y and (not rep or Y[min(Y, key=lambda y: abs(y - fy))] in rep): y = min(Y, key=lambda y: abs(y - fy)); n, how = Y[y], f"the act of FY{y}"
            elif rep: n = max((r for r in rep if r != "X"), default="X"); how = "the reports"
            elif any((d2, m2) == (d, m) for d2, _, _, m2 in S): n = collections.Counter("X" if e is None else e - b + 1 for (d2, b, e, m2) in S if (d2, m2) == (d, m)).most_common(1)[0][0]; how = "the reports of other years"
            else: n, how = "?", "not known"
        last = "" if n in ("X", "?") else fy + n - 1; tas = f"{d}-{'X' if n == 'X' else f'{fy}/{last}' if last else '?'}-{m}-000"; x = S.get((d, None, None, m) if n == "X" else (d, fy, last, m)); who = [w for w in ("File A", "SF 133", "OMB") if x and x[w]]
        c = sum(v for _, v in less.get(a["key"], [])) if a else 0; s = {w: sums[w][(d, m)] if (d, m) in have else None for w in sums}; am = a["amount"] if a else None; fit = ""
        if a and s["total"] is not None:                     # the exhibits show an amount once before and once after the money on top
            for v, w in ((am, "act"), (am - c, "act less its cuts"), (am + ex[(d, m)], "act with its additional amounts"), (am - c + ex[(d, m)], "act less cuts with additional amounts"), (am + ex[(d, m)] + su[(d, m)], "act with supplementals")):
                if v and v in (s["base"], s["total"]): fit = w; break
        acc.append({"tas": tas, "A1 department": d, "A3 main account": m, "A4 sub-account": "000", "A27 first year": fy if last else "", "A28 last year": last, "A29 availability": "X" if n == "X" else "", "account title": F.get((d, m)) or label.get((d, m)) or (a["title"].title() if a else ""), "period from": how, "law": a["law"] if a else "", "page of the PDF": a["page"] if a else "", "parts with another period": a["parts"] if a else "", "amount in the act": am, "cuts in the act": c or None, "additional amounts, same act": ex[(d, m)] or None, "supplemental acts": su[(d, m)] or None,
                    "request, exhibits": s["request"], "enacted base, exhibits": s["base"], "enacted total, exhibits": s["total"], "actual, exhibits": s["actual"], "agrees to the dollar with": fit, "left over": None if not a or not s["total"] else 0 if fit else min((am - c - s["base"], am - c + ex[(d, m)] - s["total"]), key=abs), "apportioned by OMB in the year": (sf132().get((fy, tas)) or {}).get("resources"), "approvals": (sf132().get((fy, tas)) or {}).get("approvals"), "reported in": ", ".join(who) or ("before the reports begin" if last and last < 2012 else "no")}); T[(d, m)] = acc[-1]
    for l in G.values():
        a = T.get((l["dept"], l["main"]))
        if not a: continue
        z = auth.get(("PE", l["line"], False)) if l["exhibit"] == "R-1" else auth.get((l["dept"], l["main"], l["line"], l["adv"])) if l["exhibit"] in ("P-1", "O-1") else None; last = a["A28 last year"] or None
        rows.append({"tas": a["tas"], "A1 department": l["dept"], "A3 main account": l["main"], "A4 sub-account": "000", "A27 first year": a["A27 first year"], "A28 last year": a["A28 last year"], "A29 availability": a["A29 availability"], "B2 budget activity": l["ba"], "B3 sub-activity": l["bsa"], "B4 budget line": l["line"], "advance procurement": "yes" if l["adv"] else "", "line title": l["title"], "budget activity title": l["ba_title"], "account title": l["account"], "exhibit": l["exhibit"], "line number": l["line_no"], "organization": l["org"],
                     "quantity": l["qty"], "request": l["request"], "enacted base": l["base"], "enacted total": l["total"], "actual": l["actual"], "authorized, NDAA": z["authorized"] if z else None, "NDAA title": z["title"] if z else "", "Navy ERP fund": navy_fund(l["main"], fy, last, l["line"], l["ba"], l["adv"]) if (l["dept"] == "017" or l["main"] == "0512" and l["org"] == "NAVY") and "?" not in a["tas"] else "", "law": a["law"], "book": f"FY{l['pb']} {l['file']}"})
    return {"fy": fy, "accounts": acc, "lines": rows, "miss": miss, "additions": extra, "acts": [n for n in ACTS.get(fy, ()) if paper(n)[0]], "missing": [n for n in (*ACTS.get(fy, ()), *MORE.get(fy, ())) if not paper(n)[0]], "ndaa": len(auth)}


def save(R: list[dict]) -> Path:
    """All tables again, in a new file that takes the place of the old one."""
    OUT.mkdir(parents=True, exist_ok=True); import tempfile
    t = Path(tempfile.mkdtemp()) / "l.sqlite"; c = sqlite3.connect(t)
    sym = [{"tas": f"{d}-{'X' if e is None else f'{b}/{e}'}-{m}-000", "department": d, "main account": m, "first year": b, "last year": e, "title": fast()[0].get((d, m)) or x["title"], "years in File A": " ".join(map(str, sorted(set(x["File A"])))), "years in SF 133": " ".join(map(str, sorted(set(x["SF 133"])))), "years OMB apportioned": " ".join(map(str, sorted(set(x["OMB"])))), "approvals by OMB": x.get("n"), "newest approval": x.get("approved"), "newest year in File A": x.get("a", {}).get("y"), "appropriated": x.get("a", {}).get("app"), "resources": x.get("a", {}).get("res"), "obligations": x.get("a", {}).get("obl"), "outlays": x.get("a", {}).get("out")} for (d, b, e, m), x in sorted(symbols().items(), key=lambda z: (z[0][0], z[0][3], z[0][1] or 0, z[0][2] or 0))]
    for name, rows in (("accounts", [{"fy": r["fy"], **x} for r in R for x in r["accounts"]]), ("lines", [{"fy": r["fy"], **x} for r in R for x in r["lines"]]), ("additions", [x for r in R for x in r["additions"]]), ("symbols", sym)):
        if not rows: continue
        cols = list(rows[0]); q = ",".join(f'"{x}"' for x in cols); c.execute(f"CREATE TABLE {name}({q})"); c.executemany(f"INSERT INTO {name}({q}) VALUES({','.join('?' * len(cols))})", [[r[x] for x in cols] for r in rows])
    c.executescript('CREATE INDEX a1 ON accounts(fy, tas); CREATE INDEX i1 ON lines("B4 budget line"); CREATE INDEX i2 ON lines(fy, tas);'); c.commit(); c.close()
    p = OUT / "loa.new"; p.write_bytes(t.read_bytes()); p.replace(OUT / "loa.sqlite"); p = OUT / "loa-all-years.csv"; L = [{"fy": r["fy"], **x} for r in R for x in r["lines"]]
    with open(p, "w", newline="", encoding="utf-8") as f: w = csv.DictWriter(f, list(L[0])); w.writeheader(); w.writerows(L)
    return p


def about(names, keys) -> list[tuple[str, str, list[dict]]]:
    """For any agent: what this table and the apportionments say about a program. keys: {(department, main account, budget line)}. -> [(reference, head, facts)]"""
    out = []; usd = lambda v: "nothing" if not v else f"${v / 1e9:,.3f} billion" if abs(v) >= 1e9 else f"${v / 1e6:,.1f} million"; db = lambda n: sqlite3.connect(f"file:{OUT / n}?mode=ro&immutable=1", uri=True)
    if keys and (OUT / "loa.sqlite").exists():
        c = db("loa.sqlite"); c.row_factory = sqlite3.Row; F = []
        for d, m, l in sorted(keys):
            for r in c.execute('SELECT * FROM lines WHERE "B4 budget line"=? AND "A1 department"=? AND "A3 main account"=? ORDER BY fy DESC LIMIT 12', (l, d, m)):
                v = [f"{w} {usd(r[k])}" for w, k in (("requested", "request"), ("authorized", "authorized, NDAA"), ("enacted", "enacted total"), ("actual", "actual")) if r[k] is not None]
                F.append({"fact": f"FY{r['fy']}, {r['exhibit']} line {l}{' advance procurement' if r['advance procurement'] else ''}, {r['line title']}: Treasury account {r['tas']}, " + ", ".join(v) + (f". Navy ERP fund by the 2016 rule {r['Navy ERP fund']}" if r["Navy ERP fund"] else "") + ".", "subject": f"Budget line {l} {r['line title']}, whole line", "period": f"FY{r['fy']}", "value": usd(r["enacted total"] or r["actual"] or r["request"])})
        if F: out.append((f"loa.sqlite :: budget lines {', '.join(sorted({k[2] for k in keys}))[:80]}", "The budget lines behind the subject, every year: request, authorization, enacted and actual amount, with the Treasury account that holds the money.", F[:60]))
    P = [re.sub(r"[^a-z0-9]+", "%", n.lower()).strip("%") for n in names if len(n) >= 4]
    if P and (OUT / "apportion.sqlite").exists():
        c = db("apportion.sqlite"); F = []; seen = set(); rx = re.compile("|".join(r"\b" + r"[^a-z0-9]{0,2}".join(p.split("%")) + r"(?![0-9])" for p in P), re.I)
        for what, usd_, tas, acct, fy, at, f in c.execute(f"SELECT l.what, l.usd, l.tas, l.account, f.fy, f.approved, f.file FROM lines l JOIN files f ON f.id=l.file WHERE l.line BETWEEN '6001' AND '6189' AND ({' OR '.join(['l.what LIKE ?'] * len(P))}) ORDER BY f.approved DESC", [f"%{p}%" for p in P]):
            if not rx.search(what) or (k := (tas, fy, what)) in seen: continue
            seen.add(k); F.append({"fact": f"OMB apportioned {usd(usd_)} for \"{what}\" in account {tas} ({acct}), FY{fy}, approved {at[:10]}.", "subject": f"Apportionment: {what[:90]}", "period": f"FY{fy}", "value": usd(usd_), "ref": f"OMB-Apportionments/{f}"})
        for t, tas, fy, at, f in c.execute(f"SELECT DISTINCT n.text, l.tas, f.fy, f.approved, f.file FROM notes n JOIN files f ON f.id=n.file JOIN lines l ON l.file=f.id WHERE {' OR '.join(['n.text LIKE ?'] * len(P))} ORDER BY f.approved DESC", [f"%{p}%" for p in P]):
            m = rx.search(t)
            if not m or (k := (tas, t[:200])) in seen: continue
            seen.add(k); a = max(0, t.rfind(".", 0, m.start()) + 1, m.start() - 160); F.append({"fact": f"A footnote of the apportionment of {tas}, FY{fy}, approved {at[:10]}, says: {' '.join(t[a:a + 320].split())}", "subject": f"Apportionment footnote, {tas}", "period": f"FY{fy}", "value": "footnote", "ref": f"OMB-Apportionments/{f}"})
        if F: out.append((f"apportion.sqlite :: {names[0]}", "Money that OMB released by program line, and the conditions it set (SF 132). It is the newest approval of each line. An apportionment is permission to obligate, not a cost.", F[:40]))
    return out


def main(first=1996, final=None) -> list[dict]:
    final = final or max(int(p.name[2:]) for p in (BANK / "11-Budget-Justification/_Archive").glob("FY20[0-9][0-9]") if any(p.glob("_Year-Level/p1_display*"))); N = names(); R = []
    for fy in range(first, final + 1):                       # a first pass only for the periods, so that a year without an act can look to both sides
        for a in law(fy):
            c = next((N[key(t)] for t in [a["title"], *a["tail"]] if key(t) in N), [])
            if len(c) == 1 and a["last"] != "?" and c[0][1][0] != "4": SPAN[c[0]].setdefault(fy, "X" if a["last"] is None else a["last"] - fy + 1)
    for fy in range(first, final + 1):
        r = build(fy, N); R.append(r); A = r["accounts"]; t = [a for a in A if a["amount in the act"] and a["enacted total, exhibits"]]
        print(f"FY{fy}: {len(A):3} accounts ({sum(a['period from'] == 'the act' for a in A)} period from the act, {sum('?' in a['tas'] for a in A)} not known), {len(r['lines']):5} lines. Act and exhibits: {sum(bool(a['agrees to the dollar with']) for a in t)} of {len(t)} to the dollar. In a report: {sum(a['reported in'] not in ('no', 'before the reports begin') for a in A)}, not in one: {sum(a['reported in'] == 'no' for a in A)}. NDAA joined {sum(l['authorized, NDAA'] is not None for l in r['lines'])}. Paragraphs without one account {len(r['miss'])}. Acts not held {r['missing'] or 'none'}", flush=True)
    return R


if __name__ == "__main__":
    assert navy_fund("1506", 2008, 2010, "0525") == "310830525" and navy_fund("1804", 2008, 2008, "1B4B") == "210811B4B" and navy_fund("1319", 2008, 2009, "0602782N") == "4108262782"      # the examples the manual prints
    if sys.argv[1:2] == ["about"]:                           # kh_loa.py about 2001 | kh_loa.py about CVN 79
        t = " ".join(sys.argv[2:]); c = sqlite3.connect(f"file:{OUT / 'loa.sqlite'}?mode=ro&immutable=1", uri=True)
        for ref, head, F in about([t], set(c.execute('SELECT DISTINCT "A1 department", "A3 main account", "B4 budget line" FROM lines WHERE "B4 budget line"=?', (t,)))): print(f"\n{head}  [{ref}]\n" + "\n".join(f"- {f['fact']}" for f in F))
        sys.exit()
    R = main(*(int(x) for x in sys.argv[1:3])); print(save(R))
