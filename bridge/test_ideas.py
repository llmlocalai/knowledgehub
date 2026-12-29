#!/usr/bin/env python3
"""test_ideas.py - a made-up library with sources nobody named. The framework must find the useful ones by itself and leave the others. Needs the agent-server venv.  python3 test_ideas.py"""
import json, os, sqlite3, sys, tempfile, time, types
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); T = Path(tempfile.mkdtemp(prefix="khid-")); B = T / "bank"
os.environ.update(KH_AI_DATA=str(T), KH_BANK=str(B), KH_LAB=str(T / "lab"), KH_GOLD=str(T / "gold.sqlite"), KH_HELD=str(T / "held.sqlite"), KH_PAGES=str(T / "pages"), KH_LINE=str(T / "line"))
import openpyxl, pymupdf, kh_gold as G, kh_ideas as I
N = F = 0
def ok(what, v, more=""):
    global N, F; N += 1; F += not v; print(f"{'ok  ' if v else 'FAIL'} {what} {'' if v else str(more)[:900]}")
L = [(f"{2100 + 7 * i}", f"Gadget Mark {'ABCDEFGHIJKLMNOPQRST'[i]}", 1000000 * (i * i + 11) + 137000 * i + 1000) for i in range(20)]
c = G.connect()
with c:
    for i, (li, t, v) in enumerate(L): c.execute(f"INSERT INTO gold({', '.join(G.COLS)}) VALUES ({', '.join('?' * len(G.COLS))})", ["r", "books/p1.xlsx", "P-1", t, "", "budget line", "Procurement", "057-3010", "", li, 2021, "TY", "request", v, 0, "2020-02", 2021, "gold", ""])
    c.execute(f"INSERT INTO gold({', '.join(G.COLS)}) VALUES ({', '.join('?' * len(G.COLS))})", ["r", "books/p1.xlsx", "P-1", "Classified", "", "budget line", "Procurement", "097-0300", "", "9999", 2021, "TY", "request", 5e9, 0, "2020-02", 2021, "gold", ""])
    c.execute("INSERT INTO papers VALUES ('books/p1.xlsx','s','','',1,1,'[]',0)")
c.close()
def book(p, R):
    w = openpyxl.Workbook(); s = w.active
    for r in R: s.append(r)
    p = B / p; p.parent.mkdir(parents=True, exist_ok=True); w.save(p)
H = [["Some report"], ["", "", "", "Asked by the", "", "Voted by", "By", "Moved", "Left"], ["Years", "Item", "Name", "President", "President", "Congress", "Statute", "Later", "Now"]]
rows = lambda f=1: [["2021-2023", li, t, v, v, v - 500000, -20000 if i % 2 else 0, 300000 if i % 3 == 0 else 0, v - 500000 + (-20000 if i % 2 else 0) + (300000 if i % 3 == 0 else 0)] for i, (li, t, v) in enumerate(L)]
for q in ("2021-12-31", "2022-03-31", "2022-06-30"): book(f"_raw/77-Odd/Strange-Form/FY2022/{q}/x_FY_2021_2023_{q}.xlsx", H + rows() + [["2021-2023", "9999", "Classified", 7000000, 7000000, 7000000, 0, 0, 7000000], ["TOTAL", "", "TOTAL", 1, 1, 1, 0, 0, 1]])
book("_raw/77-Odd/Sister-Form/x_FY_2021.xlsx", H + [["2021", "", f"Pay group {a}", 5000 * i + 900000, 5000 * i + 900000, 880000, -100, 77, 879977] for i, a in enumerate("alpha beta gamma delta epsilon zeta eta theta".split())])
book("_raw/77-Odd/Weather/rain.xlsx", [["Town", "Mm"]] + [[f"Village {i}", 100 + 37 * i] for i in range(30)])
def pdf(p, pages):
    p = B / p; p.parent.mkdir(parents=True, exist_ok=True); d = pymupdf.open()
    for ls in pages:
        g = d.new_page()
        for j, cells in enumerate(ls):
            for x, w in cells: g.insert_text((x if x < 300 else x - pymupdf.get_text_length(w, fontsize=8), 40 + 14 * j), w, fontsize=8)
    d.save(p)
law = [[(40, "SEC. 4101. PROCUREMENT")], [(400, "Request"), (500, "Authorized")]] + [[(40, f"{i + 1:03d}"), (70, t.upper()), (400, f"{v // 1000:,}"), (500, f"{(v + (9000000 if i == 4 else 0)) // 1000:,}")] for i, (_, t, v) in enumerate(L)]
pdf("_raw/88-Law/Acts/act-one_2026-12-19.pdf", [[[(40, "An act about AR 25-400 and contract N00024-15-C-2114. It gives $5 million to F-99.")]], law]); pdf("_raw/88-Law/Acts/act-two.pdf", [[[(40, "Words, and AR 25-400 again.")]]])
pdf("_raw/99-Pic/Scans/scan_2021.pdf", [[[(40, "RUNNING HEAD")]]]); d = pymupdf.open(B / "_raw/99-Pic/Scans/scan_2021.pdf")
S = I.stock(); k = [x for x in S if "Strange" in x]; ok("a folder that is only a year or a day makes no new kind", len(k) == 1 and S[k[0]]["files"] == 3 and not S[k[0]]["used"], S.keys())
K = I.Known(); o, z = I.take(B / S[k[0]]["paths"][0], S[k[0]]["paths"][0], k[0], K, None)
ok("one column is recognised by its dollars: year, unit and stage follow", z["fy"] == 2021 and z["unit"] == 1 and [c["means"] for c in z["cols"].values()] == ["request"], z)
ok("a number printed twice under one heading is taken once", sum(x[10] == "request" and x[6] == "2100" for x in o) == 1, [x for x in o if x[6] == "2100"])
ok("the columns that add up are found, with the last one as their sum", z["chain"] and z["chain"]["to"].endswith("Now") and len(z["chain"]["parts"]) == 3, z["chain"])
ok("a total is no line", not any("TOTAL" in x[7] for x in o)); ok("a catch-all code does not pull a row into another account", all(x[5] == "057-3010" for x in o), {x[5] for x in o})
ok("the day of a paper is its folder or its name, never the day it was fetched", I.when("a/2022-03-31/x.xlsx", None) == "2022-03-31" and I.when("a/act_2026-12-19.pdf", None) == "" and I.year_in("a/act_2026-12-19.pdf") is None)
ok("wrong dollars are not taken for the same thing", I.meaning([{"cols": [1], "heads": {}, "rows": [({0: t}, {1: v * 1.3 + 7}, 1) for _, t, v in L]}], K) is None)
r = I.run(120); Z = I.load(I.LAB / "ideas.json", {}); X = Z["ideas"]; st = lambda w: next((x["state"] for i, x in X.items() if w in i), None)
ok("it finds the useful sheet and the act by itself", st("Strange") == "kept" and st("Acts") == "kept", X); ok("the sister form has no partner in gold and is understood by its headings", st("Sister") == "kept" and "headings" in next(x["got"] for i, x in X.items() if "Sister" in i), [x for i, x in X.items() if "Sister" in i])
ok("rain is dropped, with the reason", st("Weather") == "dropped", X); c = I.connect()
a = c.execute("SELECT value, name FROM facts WHERE source LIKE '%Acts%' AND title LIKE '%MARK E' ORDER BY col").fetchall(); ok("what the act gives stands beside what was asked", len(a) == 2 and a[1][0] - a[0][0] == 9e6 and "Authorized" in a[1][1], [tuple(x) for x in a])
ok("a contract, an account and a program are written down with their page", c.execute("SELECT page FROM speaks WHERE thing = 'N0002415C2114'").fetchone()[0] == 1); c.close()
ok("a book that two papers cite and nobody holds is named", any("25-400" in m["book"] for m in Z["missing"]), Z["missing"]); ok("it writes down what it expected and what came", X["join " + k[0]]["expect"] and "facts" in X["join " + k[0]]["got"])
ok("the money after all steps is ready for the onion", I.funded(["057-3010"])[("057-3010", 2021)]["2100"] == L[0][2] - 200000, I.funded(["057-3010"]))
n = I.connect().execute("SELECT count(*) FROM cells").fetchone()[0]; r2 = I.run(60); ok("a second round reads nothing twice", I.connect().execute("SELECT count(*) FROM cells").fetchone()[0] == n and not any(x["kind"] == "join" and x["state"] == "dropped" for x in r2["did"]), r2)
W = [[x0 / 612, y0 / 792, x1 / 612, y1 / 792, w] for x0, y0, x1, y1, w, *_ in pymupdf.open(B / "_raw/88-Law/Acts/act-one_2026-12-19.pdf")[1].get_text("words")]
sys.modules["kh_ocr"] = types.SimpleNamespace(read_boxes=lambda png: [tuple(w) for w in W]); rel = "_raw/99-Pic/Scans/scan_2021.pdf"; I.look(rel, time.time() + 20); o, z = I.take(B / rel, rel, "s", K, None, True); ok("a page that is a picture is read by the eye and then understood like any other", z["fy"] == 2021 and z["unit"] == 1000 and z["rows"] == 20, z)
v = I.view(); ok("the page gets it short", v["ideas"][0]["state"] == "kept" and v["cover"] and "tables" in str(v["cover"]), v)
a = I.ask({"names": ["Gadget Mark E"]}); ok("a mission gets one card for each source, with the day", a["cards"] and "057-3010" in a["cards"][0]["text"], a)
# mistakes of reading are put right where the facts are kept
c = I.connect(); T = {}
def term(t):
    c.execute("INSERT OR IGNORE INTO terms(t) VALUES (?)", (t,)); return c.execute("SELECT id FROM terms WHERE t = ?", (t,)).fetchone()[0]
def paper(name, fy, day, rows): p = c.execute("INSERT INTO papers(paper, source, sig, fy, asof, rows, note, at) VALUES (?, 'made', 's', ?, ?, ?, '', 0)", (name, fy, day, len(rows))).lastrowid; c.executemany("INSERT INTO cells VALUES (?,?,?,?,?,?,?,?,?,?)", [(p, term(pl), a, l, term(t), 1, term("Net"), term("sum"), v, term("read")) for pl, a, l, t, v in rows]); c.commit(); return p
g = sqlite3.connect(I.GOLD); cols = [r[1] for r in g.execute("PRAGMA table_info(gold)")]; base = dict(zip(cols, g.execute("SELECT * FROM gold LIMIT 1").fetchone()))
new = [(f"{7000 + i}", f"Machine {chr(65 + i)}{chr(65 + i)}{chr(65 + i)}", 3e7 + 1.7e6 * i * i) for i in range(20)]
for l, t, v in new:
    for y, k in ((2031, 1), (2030, 1.37)): r = {**base, "account": "099-9999", "line": l, "fy": y, "pb": y, "stage": "request", "program": t, "value": v * k}; r.pop("id", None); g.execute(f"INSERT INTO gold({', '.join(r)}) VALUES ({', '.join('?' * len(r))})", list(r.values()))
g.commit(); g.close(); one = lambda k=1, pl="All": [(pl, "099-9999", l, t, v * k) for l, t, v in new]
got = lambda p: dict(I.connect().execute("SELECT line, sum(value) FROM cells WHERE p = ? GROUP BY line", (p,)).fetchall()); want = {l: v for l, _, v in new}; same = lambda a, b: a.keys() == b.keys() and all(abs(a[k] / b[k] - 1) < 1e-6 for k in b)
two = paper("m/two-sheets.xlsx", 2031, "2031-09-30", one() + one(pl="Part")[:15]); unit = paper("m/unit.xlsx", 2031, "2031-06-30", one(.001)); both = paper("m/two-years.xlsx", 2031, "2031-03-31", one(1.37) + one())
fine = paper("m/fine.xlsx", 2031, "2030-12-31", one()); parts = paper("m/parts.xlsx", 2031, "2030-11-30", one(.6, "Base") + one(.4, "Added")); ahead = paper("m/ahead.xlsx", 2031, "2030-10-31", one() + [("All", "099-9999", "", new[3][1] + " Advance Procurement (CY)", 5e6)])
a = paper("m/a.xlsx", 2031, "2031-01-31", one()); b = paper("m/copy/of/a.xlsx", 2031, "2031-01-31", one()); c.close(); r = I.mend()
ok("rows listed on two sheets are counted once", same(got(two), want), got(two)); ok("a wrong unit is put right", same(got(unit), want), got(unit)); ok("two sheets that share the money of a line stay two", same(got(parts), want), got(parts))
c = I.connect(); q = c.execute("SELECT id, fy FROM papers WHERE paper LIKE 'm/two-years.xlsx (its part%'").fetchone(); ok("two years on one sheet are taken apart", same(got(both), want) and q and q[1] == 2030 and same(got(q[0]), {l: v * 1.37 for l, v in want.items()}), (got(both), q and tuple(q)))
ok("what is bought ahead goes to its line", got(ahead)[new[3][0]] == new[3][2] + 5e6 and "" not in got(ahead)); ok("the same paper in two folders counts once", same(got(a), want) and not got(b)); ok("a right paper is not touched", same(got(fine), want) and c.execute("SELECT mended FROM papers WHERE id = ?", (fine,)).fetchone()[0] == "")
ok("nothing is mended twice", I.mend() == {}, r); c.close()
print(f"{N - F} of {N} checks pass"); sys.exit(bool(F))
