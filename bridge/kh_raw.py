#!/usr/bin/env python3
"""kh_raw.py - what was downloaded and is not in the searchable library. Read only. Run with the agent-server venv (it has the PDF reader).
usage: {"names": ["F-35"], "short": ["JSF"], "words": ["unit cost"], "kinds": {"jproc": "aircraft"}} on stdin -> JSON on stdout

Downloaded and searchable are two things. An index takes days, a mission can not wait for it, so this opens the few papers that matter:
  lines    the P-1 and R-1 workbooks: what was asked for, line by line, year by year. Plain code adds them
  pages    papers of the raw store whose name says the subject (SAR, GAO, CRS), and budget books of the right kind: the pages that name it and carry amounts
Nothing is moved, copied or put into the library: that stays behind the owner's gate."""
from __future__ import annotations

import json, os, re, sys, time, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

from kh_tables import card, q, usd, words  # noqa: F401  (one way to name a subject and one way to write a card)

AI = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA"))
BANK = Path(os.environ.get("KH_BANK", AI / "knowledge-bank/DOD-FM-Knowledge-Bank"))
M = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
AGENCY = {"A": "021", "N": "017", "M": "017", "F": "057", "D": "097"}
SECONDS = 240


def flat(h) -> str:
    return re.sub(r"[\s/\-]+", "", str(h or "")).lower()


def rows(path):
    """The first sheet, row by row, as stored. No library needed."""
    def at(ref):
        n = 0
        for ch in ref:
            if not ch.isalpha():
                break
            n = n * 26 + ord(ch.upper()) - 64
        return n - 1
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        text = ["".join(t.text or "" for t in si.iter(M + "t")) for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(M + "si")] if "xl/sharedStrings.xml" in names else []
        sheet = min((n for n in names if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)), key=lambda n: int(re.findall(r"\d+", n)[-1]))
        with z.open(sheet) as h:
            for _, el in ET.iterparse(h):
                if el.tag != M + "row":
                    continue
                out = []
                for i, c in enumerate(el.iter(M + "c")):
                    k = at(c.get("r")) if c.get("r") else i; v = c.find(M + "v"); t = c.get("t")
                    x = "".join(y.text or "" for y in c.iter(M + "t")) if t == "inlineStr" else None if v is None else text[int(v.text)] if t == "s" else v.text
                    out += [None] * (k - len(out)) + [x]
                yield out
                el.clear()


def num(v) -> float:
    try:
        return float(re.sub(r"[^0-9.\-]", "", str(v)) or 0) if v not in (None, "") else 0.0
    except ValueError:
        return 0.0


def book(path, rx) -> dict:
    """One P-1 or R-1 workbook: {(account, line, title): {year: [thousands, quantity]}} for the lines that name the subject.
    Money that a book prints twice is taken once: rows marked Non-Add or memo, and the advance procurement subtotal when its years stand below it."""
    head, out, ap = None, {}, {}
    for r in rows(path):
        if head is None:
            if r and str(r[0]).strip() == "Account":
                head = [str(x or "") for x in r]; k = {flat(h): i for i, h in enumerate(head)}
                col = lambda *al: next((k[a] for a in al if a in k), None)
                bli, tit = col("budgetlineitem", "lineitem", "pebli", "programelementbudgetlineitem(bli)", "programelement", "pe"), next((i for a, i in k.items() if a.endswith("title") and ("lineitem" in a or "programelement" in a)), None)
                add, toa, ct = col("addnonadd"), col("includeintoa"), col("costtypetitle")
                yrs: dict = {}
                for i, h in enumerate(head):
                    m = re.search(r"FY\s*(\d{4})", h)
                    if m:
                        yrs.setdefault(int(m[1]), {"a": [], "q": []})["q" if "Quantity" in h else "a"].append(i)
                for y, c in yrs.items():                      # a total column holds the others. Without one the columns are parts and are added
                    for s in ("a", "q"):
                        t = [i for i in c[s] if "Total" in head[i]]; c[s] = t[-1:] if t else c[s]
                if bli is None or tit is None or not yrs:
                    return {}
            continue
        g = lambda i: str(r[i] or "").strip() if i is not None and i < len(r) else ""
        kind = g(ct)
        if not rx.search(g(tit)) or g(add) == "Non-Add" or g(toa) == "N" or "MEMO NON ADD" in kind.upper():
            continue
        key = (g(0), g(bli), " ".join(g(tit).split())); L = out.setdefault(key, {})
        for y, c in yrs.items():
            a, n = sum(num(r[i]) for i in c["a"] if i < len(r)), sum(num(r[i]) for i in c["q"] if i < len(r))
            if kind == "Advance Procurement (CY)" or re.match(r"C \(FY", kind):
                w = ap.setdefault((key, y), {"sub": 0.0, "by": 0.0}); w["sub" if kind.startswith("Adv") else "by"] += a
            else:
                e = L.setdefault(y, [0.0, 0.0]); e[0] += a; e[1] += n
    for (key, y), w in ap.items():
        out[key].setdefault(y, [0.0, 0.0])[0] += w["by"] or w["sub"]
    return {k: {y: v for y, v in L.items() if v[0] or v[1]} for k, L in out.items() if any(v[0] for v in L.values())}


def lines(names, short, out, notes) -> None:
    rx = re.compile("|".join(x for x in [words(names), *(rf"\b{re.escape(s)}\b" for s in short)] if x) or r"(?!)", re.I)
    found: dict = {}
    for root in (BANK / "11-Budget-Justification", BANK / "_raw/11-Budget-Justification"):
        for f in sorted(root.rglob("*.xlsx")) if root.exists() else []:
            m, y = re.match(r"(?i)(p1|r1)[_-]", f.name) or re.search(r"(?i)[_-](p1|p-1|r1|r-1)[_.-]", f.name), re.search(r"FY_?(\d{4})", str(f.relative_to(root)))
            if m and y and "_ooc" not in f.name.lower():
                found.setdefault((int(y[1]), m[1].lower().replace("-", "")), []).append(f)
    if not found:
        return notes.append("P-1 and R-1 workbooks: none found.")
    sums, seen = {}, 0
    for (pb, ex) in sorted(found, reverse=True)[:16]:
        f = sorted(found[(pb, ex)], key=lambda f: ("display" not in f.name.lower(), len(str(f))))[0]
        try:
            b = book(f, rx)
        except Exception as e:  # noqa: BLE001
            notes.append(f"{f.name}: could not be read, {type(e).__name__}."); continue
        if not b:
            continue
        seen += 1; ref = str(f.relative_to(BANK)); L = []
        what = "procurement (Exhibit P-1)" if ex == "p1" else "research and development (Exhibit R-1)"
        for (acc, line, title), ys in sorted(b.items()):
            for y in (pb,):
                if y in ys:
                    a = f"{AGENCY.get(acc[-1:], '')}-{acc[:4]}" if re.fullmatch(r"\d{4}[A-Z]", acc) else acc
                    L.append({"fact": f"The FY{pb} President's Budget requests {usd(ys[y][0] * 1e3)} for FY{y} on line {line}, {title}, account {a}" + (f", {ys[y][1]:g} units" if ys[y][1] else "") + ".", "subject": f"{names[0]} request, line {line} {title}", "period": f"FY{y}", "value": usd(ys[y][0] * 1e3)})
        for y in sorted({y for ys in b.values() for y in ys}):
            t, n = sum(ys.get(y, [0, 0])[0] for ys in b.values()), sum(ys.get(y, [0, 0])[1] for ys in b.values()); sums[(pb, ex, y)] = t
            role = "requests" if y == pb else "shows for the year before the request" if y == pb - 1 else "shows as the actual"
            L.append({"fact": f"All {names[0]} lines together, {what}: the FY{pb} President's Budget {role} {usd(t * 1e3)} for FY{y}" + (f", {n:g} units" if n else "") + ".", "subject": f"{names[0]} {ex.upper()} total in the FY{pb} budget", "period": f"FY{y}", "value": usd(t * 1e3)})
        out["cards"].append(card(f"{ref}::{names[0]} lines", f"Budget lines whose title names {names[0]}, from the workbook of the FY{pb} President's Budget.", L, ["A request is not what Congress gave.", "Operation and maintenance has no line for one weapon."]))
    if not seen:
        return notes.append(f"P-1 and R-1 workbooks: {len(found)} read, no line names {names[0]}.")
    try:                                                      # known totals, as for the contract tables
        A = json.loads(Path(os.environ.get("KH_ANCHORS", Path(__file__).resolve().parent / "anchors.json")).read_text()).get("budget") or []
    except (OSError, ValueError):
        A = []
    hit = [(a, sums[(a["pb"], a["ex"], a["fy"])]) for a in A if a["name"] == names[0] and (a["pb"], a["ex"], a["fy"]) in sums]; bad = [(a, g) for a, g in hit if abs(a["thousand"] - g) > 1]
    out["lines_proof"] = {"state": "none" if not hit else "failed" if bad else "proven", "text": f"{len(hit) - len(bad)} of {len(hit)} known budget totals come out right." + "".join(f" FY{a['fy']} in the FY{a['pb']} {a['ex'].upper()}: known {a['thousand']:,}, here {g:,.0f}." for a, g in bad[:3])}
    if bad:                                                   # wrong sums do not leave here
        out["cards"] = [c for c in out["cards"] if not c["ref"].endswith(" lines")]; notes.append("The budget lines get known totals wrong, so none is used. " + out["lines_proof"]["text"])
    asked = {}
    for (pb, ex, y), t in sorted(sums.items()):
        asked[y] = {**asked.get(y, {}), ex: t * 1e3, "pb_" + ex: pb}            # the newest book has the last word on a year
    out["asked"] = {} if bad else asked


def printed(page) -> str:
    """A page as its printed lines. The plain text of a budget table has each cell on a line of its own, and no row is left to read."""
    out: list = []
    for w in sorted(page.get_text("words"), key=lambda w: ((w[1] + w[3]) / 2, w[0])):
        y = (w[1] + w[3]) / 2
        if out and abs(out[-1][0] - y) < max(1.5, .3 * (w[3] - w[1])):
            out[-1][1].append(w)
        else:
            out.append([y, [w]])
    return "\n".join(" ".join(w[4] for w in sorted(ws, key=lambda w: w[0])) for _, ws in out)


def pages(names, short, about, kinds, out, notes, most=30) -> None:
    import fitz
    t0, rx = time.time(), re.compile("|".join(x for x in [words(names), *(rf"\b{re.escape(s)}\b" for s in short)] if x) or r"(?!)", re.I)
    live = {f.name for d, _, fs in os.walk(BANK) if not re.search(r"/(_raw|_archive|_collector)(/|$)", d[len(str(BANK)):]) for f in map(Path, fs)}
    mine, books = [], []
    for f in (BANK / "_raw").rglob("*.pdf"):
        if f.name in live or any(x.startswith("_") for x in f.relative_to(BANK / "_raw").parts):
            continue                                          # the library has it, a search finds it
        if rx.search(re.sub(r"[_]+", " ", f.name)):
            mine.append(f)
    for k, how in kinds.items():
        fs = sorted((f for f in (BANK / "_raw/11-Budget-Justification").glob("FY20*/0[2345]*/*/*.pdf") if f.name not in live and re.search(how, str(f.relative_to(BANK)), re.I)), key=lambda f: f.parts[-4], reverse=True)
        books += fs[:4]
    year = lambda f: max([int(y) for y in re.findall(r"(?<!\d)((?:19|20)\d\d)(?!\d)", f.name)] or [0])
    by: dict = {}
    for f in sorted(mine, key=year, reverse=True):            # some of each kind, the newest first: 20 CRS papers must not push out the one SAR
        by.setdefault(f.relative_to(BANK / "_raw").parts[0], []).append(f)
    pick = [f for i in range(6) for g in by.values() for f in g[i:i + 1]][:14] + books
    w = [x for a in about for x in re.findall(r"[a-z&]{4,}", a.lower())]; got = []; opened = 0
    for f in pick:
        if time.time() - t0 > SECONDS:
            notes.append(f"Raw papers: {len(pick) - opened} were not opened, the time was up."); break
        try:
            with fitz.open(f) as d:
                opened += 1; best = []
                for i, p in enumerate(d):
                    t = p.get_text()
                    if (f in books and not rx.search(t)) or len(t) < 200:
                        continue
                    n = len(re.findall(r"\$ ?\d|\d{1,3},\d{3}|\d+\.\d", t)); s = 3 * len(rx.findall(t)) + min(n, 30) + 4 * sum(x in t.lower() for x in set(w))
                    if n:
                        best.append((s, i + 1, printed(p)))
                got += [(s, f, i, t) for s, i, t in sorted(best, reverse=True)[:4]]
        except Exception as e:  # noqa: BLE001
            notes.append(f"{f.name}: could not be opened, {type(e).__name__}.")
    got.sort(key=lambda x: -x[0])
    for s, f, i, t in got[:most]:
        out["pages"].append({"ref": f"{f.relative_to(BANK)}::page {i}", "text": f"[{f.stem}, page {i}]\n" + re.sub(r"[ \t]+", " ", re.sub(r"\n{2,}", "\n", t))[:3000]})
    out["raw"] = {"named": len(mine), "books": len(books), "opened": opened, "pages": len(out["pages"])}


def ask(b) -> dict:
    names = [str(n)[:80] for n in b.get("names") or [] if words([n])][:8]; short = [s for s in b.get("short") or [] if re.fullmatch(r"[A-Z]{2,6}", str(s))]
    out, notes, t0 = {"cards": [], "pages": [], "asked": {}}, [], time.time()
    if names:
        for f, a in ((lines, (names, short, out, notes)), (pages, (names, short, [str(x) for x in b.get("words") or []], b.get("kinds") or {}, out, notes))):
            try:
                f(*a)
            except Exception as e:  # noqa: BLE001  (one that breaks does not stop the other)
                notes.append(f"{f.__name__} of the raw store could not be read: {type(e).__name__}: {e}"[:250])
    return {**out, "notes": notes, "seconds": round(time.time() - t0, 1)}


if __name__ == "__main__":
    try:
        o = ask(json.load(sys.stdin))
    except Exception as e:  # noqa: BLE001
        o = {"error": f"{type(e).__name__}: {e}"[:400]}
    print("@@KH@@" + json.dumps(o, default=str))
