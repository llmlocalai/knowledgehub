#!/usr/bin/env python3
"""kh_ideas.py - ideas of its own. It takes stock of all that is held, sees what no answer ever used, guesses what it could be good for, tries the guess on the data and keeps only what proves itself.
Run with the agent-server venv.  No source, form, service or weapon is named in this file: what a table means is found out by holding its numbers against the gold facts.

usage: kh_ideas.py run [seconds]     one round: stock, ideas, trials, and the facts of what was kept
       kh_ideas.py stock             what is held and what is used
       kh_ideas.py card F-35         what the adopted sources say about a program
       {"names": [...], "lines": [[account, line]]} on stdin -> the same for a mission

A source holds more than tables. Each held paper is looked through once for every kind of information (tables, pictures of pages, contract numbers, accounts, budget lines, programs, money in sentences, cited books), and what nothing takes yet is where the next idea comes from.
The five kinds of idea, each with its own trial:
  join      a held table nobody reads. Guess: it speaks of the same things as the gold facts. Trial: the same line, the same year, the same dollars, far more often than by chance.
            One column that is recognised gives the year, the unit and the key of the whole table. The other columns are then new knowledge
  layout    a table that has no partner in gold, but the same headings as one that was understood
  picture   pages without letters. Guess: the tables are printed as pictures. Trial: read them with the Mac's own eye, then join
  chain     columns that add up to another one in every row. So the way from the first number to the last is known, and each step has a name
  missing   a book that the held papers cite again and again and that is not held
Before each trial it writes down what it expects. After it, what came. A kind that brings nothing is tried later than one that does.
It downloads nothing, deletes nothing, changes no code. Files: data/reference/held.sqlite, logs/hub-lab/ideas.json"""
from __future__ import annotations

import csv, json, os, re, sqlite3, sys, time
from collections import Counter, defaultdict
from pathlib import Path

from kh_tables import AI, card, usd, words

BANK = Path(os.environ.get("KH_BANK", AI / "knowledge-bank/DOD-FM-Knowledge-Bank")); LAB = Path(os.environ.get("KH_LAB", AI / "logs/hub-lab"))
DB = Path(os.environ.get("KH_HELD", AI / "data/reference/held.sqlite")); GOLD = Path(os.environ.get("KH_GOLD", AI / "data/reference/gold.sqlite")); OCR = Path(os.environ.get("KH_PAGES", AI / "data/ocr/pages"))
HERE = Path(__file__).resolve().parent
VERSION = "13"
SKIP = re.compile(r"^(\.|_derived|_archive|_removed|_audit|_collector|_catalog|_tools|_lexar|_large|__pycache__|hermesagentwork)", re.I)
TIME = re.compile(r"^(FY)?-?(19|20)\d\d([-_].*)?$|^\d+$", re.I)                 # a folder that is only a year or a day does not make a new kind
READ = (".xlsx", ".xls", ".csv", ".pdf")
SHARE, LEAST, LUCK = .6, 6, .08                               # a guess holds when six of ten rows agree, over at least six rows, and the same rows shuffled agree in less than eight of a hundred
DDL = """CREATE TABLE IF NOT EXISTS papers(id INTEGER PRIMARY KEY, paper TEXT UNIQUE, source TEXT, sig TEXT, fy INT, asof TEXT, rows INT, fits REAL, note TEXT, at REAL);
CREATE TABLE IF NOT EXISTS terms(id INTEGER PRIMARY KEY, t TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS cells(p INT, place INT, account TEXT, line TEXT, title INT, col INT, name INT, means INT, value REAL, state INT);
CREATE INDEX IF NOT EXISTS h1 ON cells(line, account); CREATE INDEX IF NOT EXISTS h2 ON cells(p); CREATE INDEX IF NOT EXISTS h3 ON cells(title); CREATE INDEX IF NOT EXISTS h4 ON cells(account);
CREATE VIEW IF NOT EXISTS facts AS SELECT c.rowid AS rowid, p.source, p.paper, a.t AS place, p.fy, p.asof, c.account, c.line, b.t AS title, c.col, d.t AS name, e.t AS means, c.value, f.t AS state FROM cells c JOIN papers p ON p.id = c.p JOIN terms a ON a.id = c.place JOIN terms b ON b.id = c.title JOIN terms d ON d.id = c.name JOIN terms e ON e.id = c.means JOIN terms f ON f.id = c.state;
CREATE TABLE IF NOT EXISTS gist(paper TEXT PRIMARY KEY, kind TEXT, sig TEXT, pages INT, blank INT, tables INT, money INT, contracts INT, accounts INT, lines INT, programs INT, books INT, at REAL);
CREATE TABLE IF NOT EXISTS speaks(paper TEXT, page INT, what TEXT, thing TEXT);
CREATE INDEX IF NOT EXISTS s1 ON speaks(thing); CREATE INDEX IF NOT EXISTS s2 ON speaks(paper);"""
TOTAL = re.compile(r"(?i)^(sub)?-?\s*total|^grand\b")
plain = lambda h: re.sub(r"[^a-z]+", " ", re.sub(r"(?i)as of [\d-]+|\(in \w+\)|[^a-z /]", " ", h or "").lower()).strip()      # a heading without its day and its footnotes
flat = lambda t: re.sub(r"[^A-Z0-9]+", "", str(t or "").upper())
CODE = re.compile(r"^(?=.*\d)[0-9A-Z]{4,12}$")
NUM = re.compile(r"^[\[(]?[-–+]?\$?[-–]?\(?\d{1,3}(?:,\d{3})*(?:\.\d+)?\)?\]?$|^[-–+]?\d+(?:\.\d+)?$")


def named(x) -> bool:
    """Words, or a short name like F-35 C2D2. A bare code is none."""
    x = str(x); return bool(re.search(r"[A-Za-z]{3}", x)) and not re.match(r"^\d{4,}[A-Z]{1,3}$", x) or bool(re.match(r"^[A-Z]{1,4}[- ]?\d", x) and re.search(r"[- ]", x))


def connect():
    DB.parent.mkdir(parents=True, exist_ok=True); c = sqlite3.connect(DB, timeout=60); c.executescript(DDL); c.row_factory = sqlite3.Row; return c


def load(p, d):
    try: return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError): return d


def save(p, o):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True); t = p.with_suffix(".tmp"); t.write_text(json.dumps(o, indent=1, ensure_ascii=False, default=str), encoding="utf-8"); t.replace(p)


# ---- the stock
def kind_of(rel: Path) -> str:
    return "/".join([p for p in rel.parent.parts if p != "_raw" and not TIME.match(p)][:4]) + " " + rel.suffix.lower()


def stock() -> dict:
    """{kind: files, size, whether a reader of this framework opens it, whether a fact rests on it}. A name that stands in the code only as a place to put files does not count as read."""
    code = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in [*HERE.glob("kh_*.py"), HERE / "knowledgehub_bridge.py"] if p.exists() and p.stem not in ("kh_ideas", "kh_fetch", "kh_backup", "kh_setup", "kh_scout", "kh_signs", "kh_ocr"))
    cited, inside = Counter(), set(); base = lambda f: re.sub(r"_?20\d\d-\d\d-\d\d", "", f).lower()
    if GOLD.exists():
        c = sqlite3.connect(f"file:{GOLD}?mode=ro", uri=True); G_ = [Path(r[0].split("::")[0]) for r in c.execute("SELECT paper FROM papers")]; c.close(); cited.update(kind_of(p) for p in G_); inside = {base(p.name) for p in G_}
    own = Counter()
    if DB.exists():
        c = connect(); own.update(kind_of(Path(r[0])) for r in c.execute("SELECT paper FROM papers WHERE rows > 0")); c.close()
    S: dict = {}
    for d, ds, fs in os.walk(BANK):
        ds[:] = sorted(x for x in ds if not SKIP.match(x))
        for f in fs:
            p = Path(d) / f; e = p.suffix.lower()
            if f.startswith(".") or e not in READ: continue
            s = S.setdefault(kind_of(p.relative_to(BANK)), {"files": 0, "paths": []}); s["files"] += 1
            if base(f) in inside: cited[kind_of(p.relative_to(BANK))] += 1      # gold was made from this very paper, or from its twin in the raw store. To find it again proves nothing
            else: s["paths"].append(str(p.relative_to(BANK)))
    for k, s in S.items():
        parts = [x for x in k.rsplit(" ", 1)[0].split("/") if len(x) > 6]
        s["read"] = any(x in code for x in parts); s["cited"] = cited[k]; s["own"] = own[k]; s["used"] = bool(s["cited"] or s["own"] or s["read"])
    return S


# ---- any table, as rows of cells with a place
def number(t):
    if isinstance(t, (int, float)): return float(t)
    t = str(t or "").strip()
    if not NUM.match(t): return None
    s = -1 if re.search(r"^[\[(]?[$]?[-–]|^\(", t) else 1
    v = re.sub(r"[^0-9.]", "", t)
    try: return s * float(v)
    except ValueError: return None


def sheets(p: Path):
    """[(place, rows of cells)]"""
    e = p.suffix.lower()
    if e == ".csv":
        with open(p, encoding="utf-8-sig", errors="replace", newline="") as h: yield p.stem, [r for _, r in zip(range(60000), csv.reader(h))]
    elif e == ".xls":
        import xlrd
        b = xlrd.open_workbook(str(p), logfile=open(os.devnull, "w"))
        for s in b.sheets(): yield s.name, [s.row_values(i) for i in range(s.nrows)]
    else:
        import openpyxl
        b = openpyxl.load_workbook(p, read_only=True, data_only=True)
        for s in b.worksheets:
            s.reset_dimensions(); yield s.title, [list(r) for _, r in zip(range(60000), s.iter_rows(values_only=True))]
        b.close()


def grid(place, R) -> dict | None:
    """The columns of numbers, the rows of text and the headings above the first row. A heading may run over several rows."""
    D = []
    for i, r in enumerate(R):
        n = {j: v for j, x in enumerate(r) if (v := number(x)) is not None}; t = {j: " ".join(str(x).split()) for j, x in enumerate(r) if x not in (None, "") and j not in n}
        if n and t and any(named(x) for x in t.values()): D.append((i, t, n))
    if len(D) < 5: return None
    cols = Counter(j for _, _, n in D for j in n); C = sorted(j for j, k in cols.items() if k >= max(3, .15 * len(D))) or sorted(cols)
    first = next((i for i, _, n in D if sum(j in n for j in C) >= max(2, .5 * len(C))), D[0][0]); H = {}
    for j in sorted(cols):                                    # the words above a column, at most eight rows up, nearest last
        H[j] = re.sub(r"\s*\([^()]{20,}\)?", "", " ".join(" ".join(str(R[i][j]).split()) for i in range(max(0, first - 8), first) if j < len(R[i]) and R[i][j] not in (None, "") and number(R[i][j]) is None and len(str(R[i][j])) < 90))[-90:]
    C = [j for j in sorted(cols) if j in C or H[j]]           # a column that is seldom filled counts when it has a heading
    for a, b in list(zip(C, C[1:])):                          # a merged heading over two columns that both print the number: one of them is an echo
        both = [(n.get(a), n.get(b)) for _, _, n in D if a in n or b in n]
        if len(both) >= 5 and sum(x == y for x, y in both) >= .95 * len(both) and sum(bool(x) for x, _ in both) and a in C:
            C.remove(b); H[a] = H[a] or H[b]
            for _, _, n in D: n.pop(b, None)
    return {"place": place, "cols": C, "heads": H, "rows": [(t, n, i) for i, t, n in D if i >= first]}


def page_rows(ws, w0):
    """Words with their places -> lines; a line's last run of numbers are its columns, known by their right edge."""
    L: list = []
    for w in sorted(ws, key=lambda w: ((w[1] + w[3]) / 2, w[0])):
        y = (w[1] + w[3]) / 2
        if L and abs(L[-1][0] - y) < max(1.5, .35 * (w[3] - w[1])): L[-1][1].append(w)
        else: L.append([y, [w]])
    out = []
    for y, l in L:
        l = [w for w in sorted(l, key=lambda w: w[0]) if not re.fullmatch(r"[.…_·\s]{2,}|\.", w[4])]; k = len(l)
        while k and (number(l[k - 1][4].strip(".")) is not None or l[k - 1][4] in ("]", ")", "[", "-", "–", "—")): k -= 1
        out.append((y, l[:k], [(w[2] / w0, number(w[4])) for w in l[k:] if number(w[4]) is not None], l))
    return out


def picture(page, t) -> bool:
    """A page whose content is an image. A running head in letters does not make it readable."""
    return len(t) < 200 or len(t) < 700 and bool(page.get_images())


def paper_grids(p: Path, eye=False, secs=100, most=400) -> list[dict]:
    """The tables of a PDF, one grid for a run of pages with the same columns."""
    import pymupdf
    G, cur, blank = [], None, 0; seen = load(OCR / f"{p.stem[:150]}.json", {}) if eye else {}; t0 = time.time()
    with pymupdf.open(p) as d:
        for i in range(len(d)):
            if time.time() - t0 > secs: break
            if str(i) in seen: ws, w0 = [(*(1000 * v for v in w[:4]), w[4]) for w in seen[str(i)]], 1000.0
            else:
                t = d[i].get_text()
                if picture(d[i], t): blank += 1
                if len(re.findall(r"\d,\d{3}\b", t)) < 8 or d[i].rotation: cur = None; continue
                ws, w0 = d[i].get_text("words"), d[i].rect.width
            L = page_rows(ws, w0); R = [x for x in L if x[2] and any(re.search("[A-Za-z]{3}", w[4]) for w in x[1])]
            if len(R) < 5: cur = None; continue
            E: list = []                                      # right edges that repeat are columns
            for x, _ in sorted((e for r in R for e in r[2]), key=lambda e: e[0]):
                if E and x - E[-1][0] < .02: E[-1][1] += 1; E[-1][0] = x
                else: E.append([x, 1])
            E = [e[0] for e in E if e[1] >= max(3, .12 * len(R))]
            if not E: cur = None; continue
            top = R[0][0]; above = [w for y, _, _, l in L if top - .075 * w0 < y < top for w in l][-60:]
            H = {j: " ".join(w[4] for w in above if (E[j - 1] if j else E[0] - .2) - .01 < (w[0] + w[2]) / 2 / w0 <= e + .02)[-60:] for j, e in enumerate(E)}
            rows = []
            for y, l, ns, _ in R:
                n = {}
                for x, v in ns:
                    j = min(range(len(E)), key=lambda j: abs(E[j] - x))
                    if abs(E[j] - x) < .03: n[j] = v
                if n:
                    a = [w[4] for w in l]; k = {0: a[0]} if len(a) > 1 and re.fullmatch(r"[0-9A-Z]{2,12}", a[0]) and re.search(r"\d", a[0]) else {}
                    rows.append(({**k, 1: " ".join(a[len(k):]).rstrip(" .")}, n, i + 1))
            if cur and len(cur["edges"]) == len(E) and all(abs(a - b) < .035 for a, b in zip(cur["edges"], E)): cur["rows"] += rows; cur["heads"] = {j: h or H.get(j, "") for j, h in cur["heads"].items()}
            else: cur = {"place": f"page {i + 1}", "cols": list(range(len(E))), "heads": H, "edges": E, "rows": rows}; G.append(cur)
            if len(G) > most: break
    for g in G: g["pages"] = True
    return [g for g in G if len(g["rows"]) >= 5] + ([{"blank": blank}] if blank else [])


def grids(p: Path, eye=False, secs=100) -> list[dict]:
    if p.suffix.lower() == ".pdf": return paper_grids(p, eye, secs)
    return [g for pl, R in sheets(p) if (g := grid(pl, R))]


# ---- what a table means, found out by its numbers
class Known:
    """The gold facts as partners: {year of money, stage}: {code or name: (value, account, line)}. A name that stands for two different amounts is no key."""
    def __init__(self):
        self.K, self.title, self.lines = {}, {}, set()
        if not GOLD.exists(): return
        c = sqlite3.connect(f"file:{GOLD}?mode=ro", uri=True)
        for fy, stage, line, name, value, acc, kind in c.execute("SELECT fy, stage, line, program, value, account, kind FROM gold WHERE measure = 'budget line' AND value <> 0"):
            k = self.K.setdefault((fy, stage), {}); self.title.setdefault((acc, line), name)
            for x in {flat(line), flat(name)}:
                if len(x) > 3: k[x] = None if x in k and k[x] and abs(k[x][0] - value) > 1 else (value, acc, line)
        c.close()
        self.lines = {(a, flat(l)) for a, l in self.title}
        for k in self.K.values():
            for x in [x for x, v in k.items() if v is None]: del k[x]


def little(g) -> set:
    """Columns that hold no money: whole numbers under 100,000 in every row. A line number stands in one of them."""
    if "little" not in g: g["little"] = {j for j in g["cols"] if not g.get("pages") and all(r[1].get(j, 0) == int(r[1].get(j, 0)) and 0 <= r[1].get(j, 0) < 1e5 for r in g["rows"])}
    return g["little"]


def keys(t: dict, n: dict, cols) -> list[str]:
    out = [flat(x) for x in t.values() if len(flat(x)) > 3]
    return out + [str(int(v)).zfill(4) for j, v in n.items() if j in cols and v == int(v) and 99 < v < 99999]


def meaning(gs: list[dict], known: Known) -> dict | None:
    """The year, the unit and the columns that gold recognises. Every year and every stage is tried; nobody tells it which."""
    H, N, P = Counter(), Counter(), {}
    for g in gs:
        B, code = {}, {}                                      # one line may stand in two rows (the item, and what was bought ahead for it). The books give it once
        for t, n, _ in g["rows"]:
            ks = tuple(keys(t, n, little(g)))
            if any(TOTAL.search(x) for x in t.values()): continue
            B.setdefault(ks, []).append(n)
            for k in ks:
                if CODE.match(k): code.setdefault(k, []).append((ks, n))
        T = [(ks, n) for ks, ns in B.items() for n in ns]
        T += [((k,), {j: sum(n.get(j, 0) for _, n in v) for j in {j for _, n in v for j in n}}) for k, v in code.items() if 1 < len(v) < 6]
        for ks, n in T:
            for y, idx in known.K.items():
                v = next((idx[k] for k in ks if k in idx), None)
                if not v: continue
                for j, x in n.items():
                    if x and abs(x) >= 100:
                        N[(y, j)] += 1; P.setdefault((y, j), []).append((x, v[0]))
                        for u in (1, 1e3, 1e6):
                            if abs(x * u - v[0]) <= .6 * max(u, 1e3 if v[0] % 1000 == 0 else 1): H[(y, j, u)] += 1; break
    best = {}
    for (y, j, u), h in H.items():
        s = h / N[(y, j)]
        if h >= LEAST and s >= SHARE:
            z = P[(y, j)]; k = max(1, len(z) // 3); luck = sum(abs(x * u - z[(i + k) % len(z)][1]) <= .6 * max(u, 1) for i, (x, _) in enumerate(z)) / len(z)
            if luck <= LUCK: best[(y, j)] = (h, s, u, luck)
    if not best: return None
    fy = Counter()
    for (y, j), b in best.items(): fy[y[0]] = max(fy[y[0]], b[0] * b[1])
    F = fy.most_common(1)[0][0]; C = {}
    for (y, j), b in sorted(best.items(), key=lambda x: x[1][0] * x[1][1]):
        if y[0] == F and b[1] >= max(z[1] for q, z in best.items() if q[0] == y): C[j] = {"means": y[1], "hits": b[0], "share": round(b[1], 3), "unit": b[2], "luck": round(b[3], 3)}
    a = max(C.values(), key=lambda c: c["hits"]); return {"fy": F, "unit": a["unit"], "cols": C, "hits": a["hits"], "share": a["share"]}


def chain(gs: list[dict]) -> dict | None:
    """The column that is the sum of a run of columns before it, in nearly every row where the sum is not trivial."""
    W = {}
    for g in gs:
        C = g["cols"]
        for e in range(2, len(C)):
            for s in range(e - 1):
                ok = n = 0
                for _, r, _ in g["rows"]:
                    v = [r.get(j, 0) for j in C[s:e]]
                    if sum(bool(x) for x in v) > 1: n += 1; ok += abs(sum(v) - r.get(C[e], 0)) <= max(1.5, 1e-9 * abs(sum(v)))
                k = (tuple(C[s:e]), C[e]); a = W.setdefault(k, [0, 0]); a[0] += ok; a[1] += n
    W = {k: v for k, v in W.items() if v[1] >= 8 and v[0] >= .9 * v[1]}
    if not W: return None
    k = max(W, key=lambda k: (W[k][0], -len(k[0]))); return {"parts": list(k[0]), "sum": k[1], "ok": W[k][0], "of": W[k][1]}


def when(rel: str, gs) -> str:
    """The day of a paper: a folder that is a day, or a day in its own name. The day on which it was fetched, at the end of the name, is none."""
    m = re.search(r"/((?:19|20)\d\d-\d\d-\d\d)/", rel)
    if m: return m[1]
    m = re.search(r"(?<!\d)(\d{1,2})[_-](\d{1,2})[_-]((?:19|20)\d\d)(?!\d)", rel.rsplit("/", 1)[-1]); return f"{m[3]}-{int(m[1]):02d}-{int(m[2]):02d}" if m else ""


def year_in(rel: str):
    m = re.search(r"(?<!\d)((?:19|20)\d\d)(?!\d)", re.sub(r"_(?:19|20)\d\d-\d\d-\d\d(?=\.\w+$)", "", rel.rsplit("/", 1)[-1])); return int(m[1]) if m else None


def take(p: Path, rel: str, src: str, known: Known, way: dict | None, eye=False, secs=100) -> tuple[list, dict]:
    """The facts of one paper. Its own numbers must agree with gold. Where gold has no partner, the headings must be those of a table that was understood."""
    G = grids(p, eye, secs); gs = [g for g in G if "rows" in g]; blank = sum(g.get("blank", 0) for g in G)
    if not gs: return [], {"blank": blank, "note": "no table with letters", "rows": 0, "fits": None, "fy": None, "asof": ""}
    m = None; M = {}
    if gs[0].get("pages"):                                    # a paper holds many tables. Each is asked for itself
        for g in gs:
            x = meaning([g], known)
            if x: M[id(g)] = x
        F = Counter()
        for x in M.values(): F[x["fy"]] += x["hits"]
        if F: fy = F.most_common(1)[0][0]; M = {k: x for k, x in M.items() if x["fy"] == fy}; m = max(M.values(), key=lambda x: x["hits"])
    else:
        m = meaning(gs, known); M = {id(g): m for g in gs} if m else {}
    N = (way or {}).get("names") or {}
    if not m and N and not gs[0].get("pages"):
        hit = {N[plain(h)] for g in gs for h in g["heads"].values() if plain(h) in N}
        if len(hit) >= 3 and year_in(rel):
            m = {"fy": year_in(rel), "unit": way["unit"], "cols": {}, "hits": 0, "share": None}; M = {id(g): m for g in gs}
    if not m: return [], {"blank": blank, "note": "its numbers agree with nothing that is known", "rows": 0, "fits": None, "fy": None, "asof": ""}
    asof, out = when(rel, gs), []; ch = None if gs[0].get("pages") else chain(gs)
    home = Counter()                                          # the accounts this paper is about: those whose dollars it prints. A catch-all code of another account does not pull a row there
    find = lambda x, ks: next((k[q] for s in ("request", "enacted or estimate", "actual") if (k := known.K.get((x["fy"], s))) for q in ks if q in k), None)
    for g in gs:
        x = M.get(id(g))
        for t, n, _ in g["rows"] if x else []:
            v = find(x, keys(t, n, little(g)))
            if v and any(abs(n.get(j, 0) * x["unit"] - v[0]) <= .6 * max(x["unit"], 1000) for j in x["cols"]): home[v[1]] += 1
    home = {a for a, k in home.items() if k >= max(2, .02 * sum(home.values()))} or set(home)
    for g in gs:
        x = M.get(id(g))
        if not x: continue
        c = ch or chain([g]); acc = ""; tally = little(g) if x["unit"] == 1 else set()      # a running number is no money
        for t, n, at in g["rows"]:
            name = max((v for v in t.values() if named(v)), key=lambda v: (not CODE.match(v), len(v)), default=""); ks = keys(t, n, little(g))
            if not name or any(TOTAL.search(v) for v in t.values()): continue
            v = find(x, ks); v = v if v and (v[1] in home or not home) else None
            code = v[2] if v else next((q for q in ks if any((a, q) in known.lines for a in home)), "") or next((q for z in t.values() if not re.match(r"^\d{4}\s*[-/]\s*\d{4}$", z) and CODE.match(q := flat(z))), "") or next((str(int(z)).zfill(4) for j, z in n.items() if j in little(g) and z == int(z) and 99 < z < 99999), "")
            if v: acc = v[1]
            elif code and (m1 := re.match(r"^(.*\d)[A-Z]{1,2}$", code)) and len(m1[1]) > 3 and (w := find(x, [m1[1]])) and (w[1] in home or not home) and flat(name).startswith(flat(known.title.get((w[1], w[2]), "?"))): code, acc = m1[1], w[1]      # 2013AP is what was bought ahead for line 2013
            good = c and sum(bool(n.get(j)) for j in c["parts"]) and abs(sum(n.get(j, 0) for j in c["parts"]) - n.get(c["sum"], 0)) <= 1.5
            for j in g["cols"]:
                if j in n and j not in tally:
                    w = x["cols"].get(j); val = n[j] * x["unit"]; same = bool(v and w and abs(val - v[0]) <= .6 * max(x["unit"], 1000))
                    out.append((src, rel, f"{g['place'] if not g.get('pages') else 'page ' + str(at)}", x["fy"], asof, v[1] if v else acc or (next(iter(home)) if len(home) == 1 else ""), code, name[:120], j, g["heads"].get(j, "")[:90], "sum" if c and j == c["sum"] else N[plain(g["heads"].get(j))] if plain(g["heads"].get(j)) in N else w["means"] if w else "step" if c and j in c["parts"] else "", val,
                                "gold" if same else "adds up" if good and (j in c["parts"] or j == c["sum"]) else "read"))
    big = max(gs, key=lambda g: len(g["rows"]))
    return out, {"note": "", "rows": len({(o[2], o[6], o[7]) for o in out}), "fits": m["share"], "fy": m["fy"], "asof": asof, "unit": m["unit"], "hits": m["hits"], "heads": big["heads"], "cols": {str(j): c for j, c in m["cols"].items()}, "chain": {**ch, "names": [big["heads"].get(j, "") for j in ch["parts"]], "to": big["heads"].get(ch["sum"], "")} if ch else None}


# ---- the trial of one source
def spread(ps: list[str], n: int, turn=0) -> list[str]:
    """Half of the samples from everywhere, half from the largest files: tables make a paper long."""
    ps = sorted(ps); ps = ps[turn::turn + 1] or ps; big = sorted(ps, key=lambda p: -(BANK / p).stat().st_size if (BANK / p).exists() else 0)[:n // 2]
    return list(dict.fromkeys([*big, *(ps[round(i * (len(ps) - 1) / max(1, n - 1))] for i in range(min(n - len(big), len(ps))))]))


def try_source(k: str, paths: list[str], known: Known, way=None, n=10, until=9e9, turn=0) -> dict:
    fit, notes, best, blank, rows, V = 0, Counter(), None, 0, 0, {}; S = list(dict.fromkeys(spread(paths, n, turn)))
    for rel in S:
        try:
            if time.time() > until: notes["no time left"] += 1; continue
            o, z = take(BANK / rel, rel, k, known, way, False, 25); blank += z.get("blank", 0)
        except Exception as e:  # noqa: BLE001  (a broken file is an answer too)
            notes[f"{type(e).__name__}: {e}"[:110]] += 1; continue
        for j, h in (z.get("heads") or {}).items() if o else []:      # what each heading turned out to mean, paper by paper. The sum of a row beats a likeness to gold
            c, w = z.get("chain"), z["cols"].get(str(j)); a = "sum" if c and j == c["sum"] else w["means"] if w else "step" if c and j in c["parts"] else ""
            if a and len(plain(h)) > 2: V.setdefault(plain(h), Counter())[a] += 3 if a == "sum" else 1
        if o: fit += 1; rows += z["rows"]; best = z if not best or (z.get("hits") or 0) > (best.get("hits") or 0) else best
        else: notes[z["note"]] += 1
    if best: best["names"] = {h: v.most_common(1)[0][0] for h, v in V.items()} or (way or {}).get("names") or {}
    return {"tried": len(S), "fit": fit, "rows": rows, "way": best, "blank": blank, "notes": [f"{a} ({b})" for a, b in notes.most_common(3)]}


def mend(until=9e9) -> dict:
    """Four mistakes of reading, put right where the facts are kept, so that every reader gets the same numbers.
    A workbook that lists the same rows on two sheets was counted twice. A sheet that holds two years of money, one under the other, had them added up. A row of advance procurement had lost its line. A sheet whose unit was read wrong is off by a thousand on nearly every line that gold knows."""
    c = connect(); n = Counter(); terms = lambda *t: [r[0] for r in c.execute(f"SELECT id FROM terms WHERE t IN ({', '.join('?' * len(t))})", t)]
    if "mended" not in [r[1] for r in c.execute("PRAGMA table_info(papers)")]: c.execute("ALTER TABLE papers ADD COLUMN mended TEXT")
    P = c.execute("SELECT id, fy, asof FROM papers WHERE mended IS NULL AND rows > 0").fetchall(); G = defaultdict(set)
    if P and GOLD.exists():
        g = sqlite3.connect(f"file:{GOLD}?mode=ro", uri=True)
        for a, l, y, v in g.execute("SELECT account, line, fy, sum(value) FROM gold GROUP BY account, line, fy, stage, pb, kind HAVING sum(value) <> 0"): G[(a, str(l), y)].add(v)
        g.close()
    money = set(terms("sum", "request", "enacted or estimate", "actual")); ahead = {r[0]: flat(re.split(r"(?i)[ -]*\(?advance proc", r[1])[0]) for r in c.execute("SELECT id, t FROM terms WHERE t LIKE '%_dvance _roc%'")}; name = {r[0]: flat(r[1]) for r in c.execute("SELECT id, t FROM terms WHERE id IN (SELECT title FROM cells)")} if P else {}
    for p, fy, day in P:
        if time.time() > until: break
        R = c.execute("SELECT rowid, place, account, line, title, name, means, value FROM cells WHERE p = ?", (p,)).fetchall(); S = defaultdict(lambda: defaultdict(float)); ids = defaultdict(list); say = []
        for i, pl, a, l, t, nm, m, v in R: S[pl][(a, l, t, nm)] += v; ids[(pl, a, l, t, nm)].append(i)
        home = {(a, name.get(t)): l for _, _, a, l, t, _, _, _ in R if l and t not in ahead}; lost = [(l, r[0]) for r in R if not r[3] and r[4] in ahead and ahead[r[4]] and (l := home.get((r[2], ahead[r[4]])))]      # what is bought ahead belongs to the line it is bought for
        if lost: say.append(f"{len(lost)} numbers of advance procurement had no line"); n["ahead"] += len(lost)
        gone = set(); O = sorted(S, key=lambda q: -len(S[q]))
        for j, b in enumerate(O[1:], 1):
            for a in O[:j]:
                both = S[a].keys() & S[b].keys(); full = [k for k in both if S[a][k] or S[b][k]]
                if len(full) >= 12 and len(both) >= .6 * len(S[b]) and sum(abs(S[a][k] - S[b][k]) <= 1500 for k in full) >= .8 * len(full):      # the same list on another sheet. Two sheets that share the money of a line print other numbers
                    for k in both: gone.update(ids[(b, *k)])
                    break
        if gone: say.append(f"{len(gone)} numbers stood on two sheets and are counted once"); n["again"] += len(gone); n["sheets"] += 1
        other = []                                            # two years of money, one under the other on one sheet, were added up
        for pl in S if day else ():                           # a report of one day. In a budget book the years stand side by side, and the headings tell them apart
            B = []
            for r in sorted((r for r in R if r[1] == pl and r[0] not in gone), key=lambda r: r[0]):
                if not B or B[-1][0] != (r[2], r[3], r[4]) or r[5] in B[-1][3]: B.append(((r[2], r[3], r[4]), [], [], set()))
                B[-1][1].append(r[0]); B[-1][3].add(r[5])
                if r[6] in money and r[7]: B[-1][2].append(r[7])
            if len({b[0] for b in B}) > .8 * len(B) or not fy: continue
            fits = lambda b, y, f: None if not b[2] or not (T := G.get((b[0][0], b[0][1], y))) else any(abs(v * f / w - 1) <= .02 for v in b[2] for w in T); best = None
            for f in (1, 1000., .001):
                now = [fits(b, fy, f) for b in B]
                for y in (fy - 1, fy + 1):
                    old = [fits(b, y, f) for b in B]
                    for first in (True, False):
                        u, w = (old, now) if first else (now, old); k = q = 0; right = sum(x is True for x in w); of = sum(x is not None for x in w); at = (0, 0, 0)
                        for i in range(len(B)):
                            if k >= 6 and right >= 6 and k >= .6 * q and right >= .6 * of and k + right > at[0]: at = (k + right, i, f)
                            k += u[i] is True; q += u[i] is not None; right -= w[i] is True; of -= w[i] is not None
                        A, Z_ = {b[0] for b in B[:at[1]]}, {b[0] for b in B[at[1]:]}
                        if at[0] and len(A & Z_) >= .3 * min(len(A), len(Z_)) and min(len(A), len(Z_)) >= .2 * len(A | Z_) and (best is None or at[0] > best[0]): best = (at[0], y, [j for b in (B[:at[1]] if first else B[at[1]:]) for j in b[1]])
            if best: other.append(best[1:])
        far = {i for _, I_ in other for i in I_}
        L = defaultdict(lambda: defaultdict(float))
        for i, pl, a, l, t, nm, m, v in R:
            if i not in gone and m in money and l: L[(a, i in far)][(l, nm)] += v
        fix = []; year = {i: y for y, I_ in other for i in I_}; there = next(iter(year.values()), fy)
        for (a, o), M in L.items():
            hit = {f: set() for f in (1, 1000., .001)}; seen = set()
            for (l, nm), v in M.items():
                T = G.get((a, l, there if o else fy))
                if not v or not T: continue
                seen.add(l)
                for f in hit:
                    if any(abs(v * f / w - 1) <= .05 for w in T): hit[f].add(l)
            for f in (1000., .001):
                if len(seen) >= 4 and len(hit[f]) >= .6 * len(seen) and len(hit[1]) <= .1 * len(seen): fix.append((a, f, o)); say.append(f"{a}: the unit was read wrong, times {f:g}"); n["units"] += 1
        with c:
            c.executemany("DELETE FROM cells WHERE rowid = ?", [(i,) for i in gone]); c.executemany("UPDATE cells SET line = ? WHERE rowid = ?", lost)
            for a, f, o in fix: c.executemany("UPDATE cells SET value = value * ? WHERE rowid = ?", [(f, r[0]) for r in R if r[2] == a and r[0] not in gone and (r[0] in far) == o])
            for y in {y for y, _ in other}:
                I_ = [i for z, J in other if z == y for i in J]; q = c.execute("INSERT INTO papers(paper, source, sig, fy, asof, rows, fits, note, at, mended) SELECT paper || ?, source, sig, ?, asof, ?, fits, note, at, ? FROM papers WHERE id = ?", (f" (its part for FY{y})", y, len(I_), "the other year of a sheet that holds two", p)).lastrowid
                c.executemany("UPDATE cells SET p = ? WHERE rowid = ?", [(q, i) for i in I_]); say.append(f"{len(I_)} numbers belong to FY{y} and had been added to FY{fy}"); n["years"] += 1
            c.execute("UPDATE papers SET mended = ? WHERE id = ?", (". ".join(say), p))
        n["papers"] += 1
    twin = defaultdict(list)                                  # the same paper in two folders
    for r in c.execute("SELECT p.id, p.source, p.fy, p.asof, p.rows, count(*) k, round(sum(c.value)) v, p.paper FROM papers p JOIN cells c ON c.p = p.id GROUP BY p.id ORDER BY length(p.paper), p.paper") if n["papers"] else []: twin[(r["source"], r["fy"], r["asof"], r["rows"], r["k"], r["v"])].append((r["id"], r["paper"]))
    for T in twin.values():
        for i, _ in T[1:]:
            with c: c.execute("DELETE FROM cells WHERE p = ?", (i,)); c.execute("UPDATE papers SET mended = ? WHERE id = ?", (f"The same paper is held twice. Its numbers are kept once, from {T[0][1]}", i))
            n["twins"] += 1
    c.close(); return dict(n)


def adopt(k: str, paths: list[str], known: Known, way: dict, until: float) -> dict:
    c = connect(); have = {r[0]: r[1] for r in c.execute("SELECT paper, sig FROM papers WHERE source = ?", (k,))}; new = left = 0; T: dict = {}
    for rel in sorted(paths, key=lambda r: (when(r, None) or str(year_in(r)), r), reverse=True):
        p = BANK / rel; s = f"{p.stat().st_size}|{VERSION}|{int((OCR / (p.stem[:150] + '.json')).exists())}"
        if have.get(rel) == s: continue
        if time.time() > until: left += 1; continue
        try: o, z = take(p, rel, k, known, way, True)
        except Exception as e:  # noqa: BLE001
            o, z = [], {"note": f"{type(e).__name__}: {e}"[:160], "rows": 0, "fits": None, "fy": None, "asof": ""}
        with c:
            old = c.execute("SELECT id FROM papers WHERE paper = ?", (rel,)).fetchone()
            for q in [r[0] for r in c.execute("SELECT id FROM papers WHERE substr(paper, 1, ?) = ?", (len(rel) + 13, rel + " (its part fo"))] + ([old[0]] if old else []): c.execute("DELETE FROM cells WHERE p = ?", (q,)); c.execute("DELETE FROM papers WHERE id = ?", (q,))
            n = c.execute("INSERT INTO papers(paper, source, sig, fy, asof, rows, fits, note, at) VALUES (?,?,?,?,?,?,?,?,?)", (rel, k, s, z["fy"], z["asof"], z["rows"], z["fits"], z["note"], time.time())).lastrowid
            o = [x for x in o if x[11] or x[10] in ("request", "sum")]      # a step of nothing is not written down
            for t in {t for x in o for t in (x[2], x[7], x[9], x[10], x[12])} - T.keys():
                c.execute("INSERT OR IGNORE INTO terms(t) VALUES (?)", (t,)); T[t] = c.execute("SELECT id FROM terms WHERE t = ?", (t,)).fetchone()[0]
            c.executemany("INSERT INTO cells VALUES (?,?,?,?,?,?,?,?,?,?)", [(n, T[x[2]], x[5], x[6], T[x[7]], x[8], T[x[9]], T[x[10]], x[11], T[x[12]]) for x in o])
        new += 1
    n, f, pr = c.execute("SELECT count(*), count(DISTINCT paper), count(*) FILTER (WHERE state <> 'read') FROM facts WHERE source = ?", (k,)).fetchone(); c.close()
    return {"new": new, "left": left, "facts": n, "papers": f, "proven": pr}


def look(rel: str, until: float) -> int:
    """The Mac's own eye reads the pages of one paper that have no letters. What was read is kept, page by page, so it goes on where it stopped."""
    import pymupdf
    from kh_ocr import read_boxes
    f = OCR / f"{Path(rel).stem[:150]}.json"; S = load(f, {}); n = 0
    with pymupdf.open(BANK / rel) as d:
        for i in range(len(d)):
            if str(i) in S or time.time() > until: continue
            if not picture(d[i], d[i].get_text()): continue
            W = []
            for x0, y0, x1, y1, t in read_boxes(d[i].get_pixmap(dpi=220).tobytes("png")):      # the eye gives lines; words get their share of the width
                for m in re.finditer(r"\S+", t): W.append([round(v, 5) for v in (x0 + (x1 - x0) * m.start() / len(t), y0, x0 + (x1 - x0) * m.end() / len(t), y1)] + [m[0]])
            S[str(i)] = W; n += 1
            if n % 20 == 0: save(f, S)
    save(f, S); return n


# ---- every other kind of information a paper holds
PIID = re.compile(r"\b([A-Z][0-9A-Z]{5}-?\d{2}-?[A-HJ-NP-Z]-?[0-9A-Z]{4})\b"); ACCT = re.compile(r"\b(0?(?:17|21|57|97)-(?:\d{2,4}/\d{2,4}-|X-)?\d{4})\b|\b(\d{4})(?=\s?[ANMF]\b)"); CASH = re.compile(r"\$\s?\d[\d,.]*(?:\s?(?:thousand|million|billion))?")
WHAT = {"tables": "tables", "blank": "pages printed as pictures", "money": "money in sentences", "contracts": "contract numbers", "accounts": "Treasury accounts", "lines": "budget lines", "programs": "programs by name", "books": "books it cites"}


def called() -> dict:
    """The programs that gold and the followed programs know, each with one pattern. A new program there is looked for here without anyone saying so."""
    N: dict = {}
    if GOLD.exists():
        c = sqlite3.connect(f"file:{GOLD}?mode=ro", uri=True)
        for r in c.execute("SELECT DISTINCT program FROM gold WHERE kind NOT IN ('P-1', 'R-1')"): N[re.sub(r"\s+", " ", r[0]).strip()] = [r[0]]
        c.close()
    for f in (LAB / "follow").glob("*.json") if (LAB / "follow").exists() else []:
        x = load(f, {})
        if isinstance(x, dict) and x.get("names"): N[x["names"][0]] = x["names"]
    out = {}
    for n, ns in N.items():
        w = words([re.sub(r"\(.*?\)", "", x).strip() for x in ns if len(x) < 40])
        if w and re.search(r"\d|[A-Z]{3}", n): out[n] = (w, [set(re.findall(r"[A-Za-z]+|\d+", re.sub(r"\(.*?\)", "", x))) for x in ns if len(x) < 40 and words([re.sub(r"\(.*?\)", "", x).strip()])])
    return out


def gist(S: dict, until: float) -> dict:
    """Reads each held PDF once and writes down what kinds of information it has and which contracts, accounts, lines and programs it speaks of, page by page. Goes on where it stopped, the smallest kinds first, so every kind is seen early."""
    import pymupdf
    c = connect(); have = {r[0]: r[1] for r in c.execute("SELECT paper, sig FROM gist")}; N = called(); names = list(N); toks = lambda t: set(re.findall(r"[A-Za-z]{1,40}|\d+", t)); RX = [(n, re.compile(N[n][0]), N[n][1]) for n in names]; done = 0      # a name is looked for only where all its words stand on the page
    codes = set()
    if GOLD.exists():
        g = sqlite3.connect(f"file:{GOLD}?mode=ro", uri=True); codes = {flat(r[0]) for r in g.execute("SELECT DISTINCT line FROM gold WHERE kind = 'R-1'")}; g.close()
    codes = {x for x in codes if len(x) >= 8 and x != "9" * len(x)}; Q = {k: [p for p in s["paths"] if p.endswith(".pdf") and p not in have] for k, s in S.items()}; turn = 0
    while time.time() < until and any(Q.values()):
        for k in sorted((k for k in Q if Q[k]), key=lambda k: len(Q[k])):
            for rel in [Q[k].pop() for _ in range(min(len(Q[k]), 3 if turn == 0 else 12))]:
                if time.time() > until: break
                z = Counter(); T = []; n = 0
                try:
                    with pymupdf.open(BANK / rel) as d:
                        n = len(d)
                        for i in range(min(n, 1500)):
                            t = d[i].get_text(); z["blank"] += picture(d[i], t); z["tables"] += len(re.findall(r"\d,\d{3}\b", t)) >= 12; z["money"] += len(CASH.findall(t)); Bk = {re.sub(r"\s+", " ", m).strip(" .-") for m in BOOK.findall(t)}; P = {("book", b) for b in Bk if len(re.sub(r"\D", "", b)) > 3}
                            for m in PIID.finditer(t): P.add(("contract", m[1].replace("-", "")))
                            for m in ACCT.finditer(t):
                                if m[1]: P.add(("account", f"{m[1].split('-')[0].zfill(3)}-{m[1][-4:]}"))
                            for w in set(re.findall(r"\b\d{7}[A-Z]\w{0,3}\b", t)) & codes: P.add(("line", w))
                            w = toks(t)
                            for a, q, z_ in RX:
                                if any(y <= w for y in z_) and q.search(t): P.add(("program", a))
                            for a, b in P: T.append((rel, i + 1, a, b)); z[a + "s"] += 1
                            if len(T) > 6000 or time.time() > until + 20: break
                except Exception:  # noqa: BLE001  (a broken paper is written down as empty)
                    pass
                with c:
                    c.execute("DELETE FROM speaks WHERE paper = ?", (rel,)); c.executemany("INSERT INTO speaks VALUES (?,?,?,?)", T)
                    c.execute("INSERT OR REPLACE INTO gist VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", (rel, k, VERSION, n, *(z[x] for x in WHAT), time.time()))
                done += 1
        turn += 1
    H = {r["kind"]: {x: r[x] for x in ("papers", *WHAT)} for r in c.execute(f"SELECT kind, count(*) papers, {', '.join(f'sum({x}) {x}' for x in WHAT)} FROM gist GROUP BY kind")}
    n = c.execute("SELECT count(*) FROM gist").fetchone()[0]; m = c.execute("SELECT count(*), count(DISTINCT thing) FROM speaks").fetchone(); c.close()
    return {"new": done, "read": n, "of": sum(len([p for p in s["paths"] if p.endswith(".pdf")]) for s in S.values()), "mentions": m[0], "things": m[1], "kinds": H}


def cover(S: dict, H: dict, facts: dict) -> list[dict]:
    """For each source: which kinds of information it holds, and which of them nothing takes yet. This is the list the next ideas come from."""
    out = []
    for k, s in S.items():
        h = H.get(k) or {}; got = {"contracts", "accounts", "lines", "programs", "books"} if h else set()
        if facts.get(k) or s["cited"]: got.add("tables")
        has = [x for x in WHAT if h.get(x, 0) >= max(3, .05 * h["papers"])] if h else ["tables"] if k.endswith((".xlsx", ".xls", ".csv")) else []
        out.append({"source": k, "files": s["files"], "looked": h.get("papers", 0), "has": has, "open": [x for x in has if x not in got], "used": s["used"]})
    return sorted(out, key=lambda x: (-len(x["open"]), -x["files"]))


def about(names, most=12) -> list[dict]:
    """Which papers speak of a thing, whatever kind of source they are: a card for a mission that says where to open."""
    if not DB.exists(): return []
    c = connect(); K = [n for n in called() if any(words([x]) and re.search(words([x]), n) for x in names)] or list(names); R: dict = {}
    for p, g, k in c.execute(f"SELECT s.paper, s.page, g.kind FROM speaks s JOIN gist g USING (paper) WHERE s.thing IN ({', '.join('?' * len(K))})", K): R.setdefault(k, {}).setdefault(p, []).append(g)
    c.close(); return [{"source": k, "papers": len(ps), "best": [(p, sorted(set(v))[:6], len(set(v))) for p, v in sorted(ps.items(), key=lambda x: -len(set(x[1])))[:3]]} for k, ps in sorted(R.items(), key=lambda x: -len(x[1]))][:most]


# ---- books that are cited and not held
BOOK = re.compile(r"\b((?:DFAS|NAVSO|SECNAVINST|OPNAVINST|DAFMAN|AFMAN|DAFI|AFI|DoDI|DoDM|DoDD|DoD|AR|FM|TFM|DLM|OMB Circular)(?:-[A-Z]{2,4})?(?: Manual| Regulation| Instruction| Directive| Publication| Pamphlet| Guidebook)?(?: No\.?)? ?(?:P-)?[A-Z]?-?\d[\dA-Z]*(?:[.\-]\d[\dA-Z]*)*)")


def cited(S: dict) -> list[dict]:
    """Which books the held papers name, and which of them no file name holds. It comes from the same look at every paper, so no list of books is needed."""
    if not DB.exists(): return []
    names = flat(" ".join(p for s in S.values() for p in s["paths"])); B: dict = {}; c = connect()
    for paper, book, n in c.execute("SELECT paper, thing, count(*) FROM speaks WHERE what = 'book' GROUP BY 1, 2"):
        core = re.sub(r"^[A-Z]+?(?=P?\d)", "", flat(book)); x = B.setdefault(core, {"book": book, "papers": set(), "times": 0}); x["papers"].add(re.sub(r"_?20\d\d-\d\d-\d\d", "", Path(paper).stem)); x["times"] += n; x["book"] = min(x["book"], book, key=len)
    c.close()
    return [{"book": x["book"], "papers": len(x["papers"]), "times": x["times"], "in": sorted(x["papers"])[:3]} for k, x in sorted(B.items(), key=lambda x: (-len(x[1]["papers"]), -x[1]["times"])) if len(x["papers"]) >= 2 and len(k) > 3 and k not in names][:60]


# ---- one round
def run(seconds=1200) -> dict:
    t0 = time.time(); end = t0 + seconds; Z = load(LAB / "ideas.json", {"ideas": {}, "kinds": {}, "runs": []}); I = Z["ideas"]; S = stock(); known = Known(); did = []; fixed = Counter(mend(t0 + .4 * seconds))
    def rate(kind):
        k = Z["kinds"].get(kind, {"kept": 0, "tried": 0}); return (k["kept"] + 1) / (k["tried"] + 2)
    def close(i, x, state, got):
        k = Z["kinds"].setdefault(x["kind"], {"kept": 0, "tried": 0}); k["tried"] += 1; k["kept"] += state == "kept"; x.update(state=state, got=got, at=time.time(), sig=sig(x["source"])); I[i] = x; did.append(x)
        Z["ideas"] = I; save(LAB / "ideas.json", Z)
    sig = lambda k: f"{S.get(k, {}).get('files', 0)}|{VERSION}|{len(known.K)}"
    for k, s in S.items():                                    # every source that no reader opens is an idea; so is one whose files changed since the trial
        i = "join " + k; old = I.get(i)
        if not s["paths"] or s["cited"] >= .5 * s["files"] or s["read"] and not s["own"] and s["files"] < 3: continue
        if not old or old["state"] == "dropped" and (old.get("sig") != sig(k) or time.time() - old["at"] > 14 * 86400 and old.get("turn", 0) < 3):
            I[i] = {"kind": "join", "source": k, "state": "new", "turn": (old or {}).get("turn", -1) + 1, "born": (old or {}).get("born") or t0, "what": f"{s['files']:,} files are held and no fact rests on them: {k}. If they speak of the same lines, years and dollars as the gold facts, every other column in them is new knowledge."}
    ways = [x["way"] for x in I.values() if x["state"] == "kept" and x.get("way")]
    for i, x in sorted(((i, x) for i, x in I.items() if x["state"] == "kept" and x["source"] in S), key=lambda z: z[1].get("last", 0)):      # what was kept goes on: new files, and those there was no time for
        if time.time() > end - .35 * seconds: break
        x["adopted"] = adopt(x["source"], S[x["source"]]["paths"], known, x["way"], end - .35 * seconds); x["last"] = time.time()
        if x["adopted"]["new"]: did.append(x)
    pre = lambda x: (rate(x["kind"]), x["source"].endswith((".xlsx", ".xls", ".csv")), min(S.get(x["source"], {}).get("files", 0), 500))
    for i, x in sorted(((i, x) for i, x in I.items() if x["state"] == "new" and x["source"] in S), key=lambda z: pre(z[1]), reverse=True):
        if time.time() > end - .3 * seconds: break
        ps = S[x["source"]]["paths"]
        if x["kind"] == "picture":
            rel = x["paper"]
            try: x["pages"] = x.get("pages", 0) + look(rel, min(end, time.time() + .4 * seconds))
            except ImportError: x["note"] = "the eye of the Mac is not here"; continue
            o, z = take(BANK / rel, rel, x["source"], known, None, True)
            if o: x["way"] = z; x["adopted"] = adopt(x["source"], [rel], known, z, end)
            close(i, x, "kept" if o else "dropped", f"{x['pages']} pages read, {z['rows']} rows understood" if o else z["note"]); continue
        x["expect"] = round(rate(x["kind"]), 2); r = try_source(x["source"], ps, known, None, 16 if x["source"].endswith(".pdf") else 10, end - .05 * seconds, x.get("turn", 0)); how = "join"
        if not r["fit"]:
            for w in ways if x["source"].endswith((".xls", ".xlsx", ".csv")) else []:                                    # no partner in gold: does it look like something that was understood?
                q = try_source(x["source"], ps, known, w, 3, end)
                if q["fit"]: r, how = q, "layout"; r["way"] = {**(q["way"] or {}), "unit": w["unit"], "names": w["names"]}; break
        x["tried"], x["fit"], x["notes"] = r["tried"], r["fit"], r["notes"]
        if not r["fit"] and any("no time" in y for y in r["notes"]): x["note"] = "the round ended before the trial did"; continue
        if r["way"] and (r["fit"] >= .3 * r["tried"] or (r["way"].get("hits") or 0) >= 20):      # each paper is judged by itself later. One that agrees twenty times is no accident
            x["how"], x["way"] = how, r["way"]; x["adopted"] = adopt(x["source"], ps, known, r["way"], end); x["last"] = time.time(); ways.append(r["way"])
            close(i, x, "kept", f"{r['fit']} of {r['tried']} samples agree with gold" + (" by the same headings" if how == "layout" else "") + f". {x['adopted']['facts']:,} facts from {x['adopted']['papers']:,} papers")
        else: close(i, x, "dropped", "; ".join(r["notes"]) or "no agreement")
        if r["blank"] > 30:
            for rel in sorted((p for p in ps if p.endswith(".pdf")), key=lambda p: (when(p, None) or str(year_in(p) or ""), (BANK / p).stat().st_size), reverse=True)[:40]:
                j = "picture " + rel
                if j not in I: I[j] = {"kind": "picture", "source": x["source"], "paper": rel, "state": "new", "born": t0, "what": f"{rel.rsplit('/', 1)[-1][:90]} has pages without letters. Its tables may be printed as pictures. The Mac can read them itself."}
    fixed.update(mend(end)); Z["mended"] = {k: Z.get("mended", {}).get(k, 0) + v for k, v in {**dict.fromkeys(Z.get("mended", {}), 0), **fixed}.items()}; H = gist(S, end); Z["missing"] = cited(S); c = connect(); own = dict(c.execute("SELECT source, sum(rows) FROM papers GROUP BY 1").fetchall()); c.close(); Z["gist"] = {k: v for k, v in H.items() if k != "kinds"}; Z["cover"] = cover(S, H["kinds"], own)
    use = [s for s in S.values()]; Z["stock"] = {"kinds": len(use), "files": sum(s["files"] for s in use), "used": sum(s["used"] for s in use), "used_files": sum(s["files"] for s in use if s["used"])}
    Z["ideas"] = I; Z["finds"] = finds(known); n = Counter(x["state"] for x in I.values())
    Z["text"] = f"{Z['stock']['files']:,} files of {len(use)} kinds are held, {Z['stock']['used']} kinds are read by something. Own ideas: {n['kept']} kept, {n['dropped']} dropped, {n['new']} not yet tried." + (f" {len(Z['missing'])} books are cited and not held." if Z.get("missing") else "")
    Z["text"] += f" {H['read']:,} of {H['of']:,} PDFs are looked through for every kind of information: {H['mentions']:,} mentions of {H['things']:,} contracts, accounts, lines and programs, each with its page."
    w = Z["mended"]; Z["text"] += f" It found reading mistakes of its own in the held tables and put them right: {w.get('sheets', 0)} workbooks listed the same rows on two sheets, {w.get('twins', 0)} papers were held twice, {w.get('years', 0)} sheets held two years, {w.get('units', 0)} accounts had the wrong unit, {w.get('ahead', 0):,} numbers of advance procurement had no line." if any(w.get(k) for k in ("sheets", "twins", "years", "units", "ahead")) else ""
    Z["at"] = time.time(); Z["runs"] = Z["runs"][-60:] + [{"at": Z["at"], "seconds": round(time.time() - t0), "kept": n["kept"], "dropped": n["dropped"], "new": n["new"], "used": Z["stock"]["used"], "kinds": len(use), "did": [f"{x['kind']} {x['source']}: {x['state']}" for x in did][:20]}]
    save(LAB / "ideas.json", Z); return {"text": Z["text"], "did": [{k: x.get(k) for k in ("kind", "source", "state", "got", "expect")} for x in did], "finds": Z["finds"][:6], "missing": (Z.get("missing") or [])[:8], "rest": not did and not H["new"]}


# ---- what the adopted facts say
def ways_of(c, rows) -> list[dict]:
    """The newest paper of each source and year for one line, its columns in order."""
    G: dict = {}
    for r in rows: G.setdefault((r["source"].rsplit(" ", 1)[0], r["fy"], r["account"], r["line"] or r["title"]), {}).setdefault((r["asof"], r["paper"], r["place"]), []).append(r)
    out = []
    for (s, fy, a, l), ps in G.items():
        k = max(ps); R = []
        for r in sorted(ps[k], key=lambda r: r["col"]):       # the item and what was bought ahead for it are one line of the budget
            if R and R[-1]["col"] == r["col"]: R[-1]["value"] += r["value"]
            else: R.append(dict(r))
        out.append({"source": s, "fy": fy, "account": a, "line": l, "title": R[0]["title"], "asof": k[0], "ref": f"{k[1]} :: {k[2]}", "papers": len(ps), "cells": [(short(r["name"]) or r["means"] or f"column {r['col'] + 1}", r["value"], r["means"], r["state"]) for r in R]})
    return sorted(out, key=lambda x: (x["account"], x["line"], x["fy"], x["source"]))


def short(t) -> str:
    return re.sub(r"\s+", " ", re.sub(r"\([^)]*$|^[^(]*\)", "", t or "")).strip(" -:")[-70:]


def finds(known, most=30) -> list[dict]:
    """The largest steps between the first number of a line and the last, and where the last one is far from what the budget books say."""
    if not DB.exists(): return []
    c = connect(); out = []
    mine = {(a, flat(l)) for k in known.K.values() for _, a, l in k.values()}
    for r in c.execute("""WITH f AS (SELECT *, max(asof) OVER (PARTITION BY source, fy, line, account) m FROM facts WHERE means IN ('step', 'sum', 'request') AND line <> '') SELECT source, fy, account, line, min(title) title, max(asof) asof, max(paper) paper,
        sum(value) FILTER (WHERE means = 'request') req, sum(value) FILTER (WHERE means = 'sum') net FROM f WHERE asof = m GROUP BY source, fy, account, line HAVING req IS NOT NULL AND net IS NOT NULL AND abs(net - req) > 5e7 ORDER BY abs(net - req) DESC LIMIT ?""", (most * 8,)):
        if (r["account"], r["line"]) not in mine: continue     # a footnote with a number is no budget line
        st = [(short(x[0]), x[1]) for x in c.execute("SELECT name, sum(value) FROM facts WHERE paper = ? AND line = ? AND account = ? AND means = 'step' GROUP BY col, name HAVING sum(value) <> 0 ORDER BY col", (r["paper"], r["line"], r["account"]))]
        out.append({"size": r["net"] - r["req"], "fy": r["fy"], "account": r["account"], "line": r["line"], "title": r["title"], "asof": r["asof"], "ref": r["paper"],
                    "what": f"{r['title']}, account {r['account']}, line {r['line']}, FY{r['fy']}: asked {usd(r['req'])}, after all steps {usd(r['net'])}" + (f" ({'; '.join(f'{a}: {usd(v)}' for a, v in st[:6])})" if st else "") + f". As of {r['asof'] or 'the paper'}."})
        if len(out) >= most: break
    c.close(); return out


def shared(names) -> set:
    """The budget lines whose books carry a cost sheet of one ship: account and line, found by the dollars of the ship's own sheet against the lines of the same year."""
    if not GOLD.exists(): return set()
    c = sqlite3.connect(f"file:{GOLD}?mode=ro", uri=True); rx = re.compile(words(names) or r"(?!)", re.I); out = Counter()
    S = [r for r in c.execute("SELECT account, line, program, fy, value FROM gold WHERE kind LIKE 'J-book%' AND value > 0") if rx.search(r[2])]
    for a, l, _, _, _ in S:
        if a and l: out[(a, str(l))] += 1
    if not out:                                               # the sheet names no line: a line that holds its yearly money in at least three years
        T = {}
        for a, l, y, v in c.execute("SELECT account, line, fy, max(value) FROM gold WHERE kind = 'P-1' GROUP BY 1, 2, 3"): T.setdefault((a, y), []).append((l, v))
        for a, _, _, y, v in S:
            for l, x in T.get((a, y), []):
                if abs(x - v) <= .02 * v: out[(a, str(l))] += 1
        out = Counter({k: n for k, n in out.items() if n >= 3})
    c.close(); return set(out)


def ask(b) -> dict:
    names = [str(n)[:80] for n in b.get("names") or [] if words([n])][:8]
    if not DB.exists() or not (names or b.get("lines")): return {"cards": [], "text": "No source has been adopted yet."}
    import kh_line
    s = load(kh_line.HOME / f"{kh_line.sid(names)}.json", {}) if names else {}; L = {(a, str(l)) for a, l in b.get("lines") or []} | {(f"{e['dept']}-{e['main']}", str(e["li"])) for e in s.get("elements") or [] if e.get("whose") == "own"}; sh = shared(names); whole = bool(sh - L); L |= sh      # one ship of a class has no line of its own: its cost sheet stands in a line that is shared
    c = connect(); rx = re.compile(words(names) or r"(?!)", re.I); T = [r[0] for r in c.execute("SELECT DISTINCT title FROM facts") if rx.search(r[0])]; R = {}
    for i in range(0, len(T), 400): R.update({r["rowid"]: r for r in c.execute(f"SELECT rowid, * FROM facts WHERE title IN ({', '.join('?' * len(T[i:i + 400]))})", T[i:i + 400])})
    for a, l in L: R.update({r["rowid"]: r for r in c.execute("SELECT rowid, * FROM facts WHERE account = ? AND line = ?", (a, l))})
    W = ways_of(c, R.values()); c.close(); out, by = [], {}
    for w in W: by.setdefault(w["source"], []).append(w)
    n = names[0] if names else "the lines asked for"
    for s_, ws in by.items():
        F = []
        for w in sorted(ws, key=lambda w: (-w["fy"], w["account"], w["line"]))[:16]:
            F.append({"fact": f"{w['title']}, account {w['account'] or 'not printed'}, line {w['line']}, FY{w['fy']}{', as of ' + w['asof'] if w['asof'] else ''}: " + "; ".join(f"{a} {usd(v)}" for a, v, _, _ in w["cells"] if v) + f". [{w['ref'].rsplit('/', 1)[-1]}]"})
        out.append(card(ws[0]["ref"], f"What {' '.join(s_.split('/')[-2:]).replace('-', ' ')} says about {n}, line by line.", F, [*(["The line is shared with other ships of the class. It is no amount of this ship alone."] if whole else []), "The framework found this source and its meaning by itself: one column agrees with the budget books line by line, so year, unit and key are known. The headings are the paper's own.", "This is money made available, not money obligated."]))
    A = about(names)
    if A: out.insert(3, card(A[0]["best"][0][0], f"Where the held papers speak of {n}, source by source, with the pages. These are places to open, not facts.", [{"fact": f"{a['source']}: {a['papers']} papers. Most in " + "; ".join(f"{p.rsplit('/', 1)[-1]} on {k} pages, first {', '.join(map(str, g[:4]))}" for p, g, k in a["best"][:2]) + "."} for a in A], []))
    return {"text": f"{n}: {len(W)} lines and years in {len(by)} adopted sources." if W else f"{n}: the adopted sources do not name it.", "cards": out[:6], "rows": W[:400]}


def funded(accounts) -> dict:
    """{(account, year): {line: money after all steps}} from the newest paper, for the onion: how the money of an account is really split."""
    if not DB.exists() or not accounts: return {}
    c = connect(); out: dict = {}
    for r in c.execute(f"SELECT account, fy, line, asof, sum(value) v FROM facts WHERE means = 'sum' AND line <> '' AND account IN ({', '.join('?' * len(accounts))}) GROUP BY 1, 2, 3, 4 ORDER BY asof", list(accounts)): out.setdefault((r["account"], r["fy"]), {})[r["line"]] = r["v"]
    c.close(); return out


def view(lab=LAB) -> dict | None:
    Z = load(Path(lab) / "ideas.json", None)
    if not Z: return None
    I = sorted(Z["ideas"].values(), key=lambda x: (x["state"] != "kept", -(x.get("at") or 0)))
    return {"text": Z.get("text", ""), "at": Z.get("at"), "stock": Z.get("stock"), "kinds": Z.get("kinds"), "ideas": [{"kind": x["kind"], "source": x["source"].rsplit(" ", 1)[0].split("/", 1)[-1].replace("-", " "), "state": x["state"], "got": x.get("got", ""), "facts": (x.get("adopted") or {}).get("facts", 0)} for x in I if x["state"] != "new"][:24],
            "gist": Z.get("gist"), "cover": [{"source": x["source"].rsplit(" ", 1)[0].split("/", 1)[-1].replace("-", " ").replace("_raw/", ""), "files": x["files"], "has": [WHAT[k] for k in x["has"]], "open": [WHAT[k] for k in x["open"]]} for x in Z.get("cover") or [] if x["has"]][:16],
            "finds": [f["what"] for f in Z.get("finds") or []][:12], "missing": [{"book": m["book"], "papers": m["papers"]} for m in Z.get("missing") or []][:12]}


if __name__ == "__main__":
    a = sys.argv[1:]
    try:
        if a[:1] == ["run"]: o = run(int(a[1]) if len(a) > 1 else 1200)
        elif a[:1] == ["mend"]: o = mend(); Z = load(LAB / "ideas.json", {"ideas": {}, "kinds": {}, "runs": []}); Z["mended"] = {k: Z.get("mended", {}).get(k, 0) + o.get(k, 0) for k in {**Z.get("mended", {}), **o}}; save(LAB / "ideas.json", Z)
        elif a[:1] == ["stock"]: o = {k: {x: v for x, v in s.items() if x != "paths"} for k, s in sorted(stock().items(), key=lambda x: (x[1]["used"], -x[1]["files"]))}
        elif a[:1] == ["card"]: o = ask({"names": [" ".join(a[1:])]}); print("\n\n".join([o["text"], *(c["text"] for c in o["cards"])])); sys.exit()
        else: o = ask(json.load(sys.stdin))
    except Exception as e:  # noqa: BLE001
        o = {"error": f"{type(e).__name__}: {e}"[:400]}
    print("@@KH@@" + json.dumps(o, default=str))
