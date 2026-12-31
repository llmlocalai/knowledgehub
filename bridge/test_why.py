#!/usr/bin/env python3
"""Tests of kh_why.py. A small made-up department with planted reasons, and traps that must stay open. Run with the agent-server venv."""
import json, os, sqlite3, sys, tempfile
from pathlib import Path

W = Path(tempfile.mkdtemp()); os.environ.update(KH_AI_DATA=str(W), KH_LAB=str(W / "lab")); [os.environ.pop(k, None) for k in ("KH_HELD", "KH_SF133", "KH_PERIODS")]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import duckdb

import kh_why as K

ok = bad = 0


def t(what, x, more=""):
    global ok, bad
    ok, bad = ok + bool(x), bad + (not x); print(("ok   " if x else "FAIL ") + what + ("" if x else f"  {str(more)[:600]}"))


# ---- two papers
(W / "data/reference").mkdir(parents=True); h = sqlite3.connect(W / "data/reference/held.sqlite"); h.execute("CREATE TABLE facts(source TEXT, paper TEXT, place TEXT, fy INT, asof TEXT, account TEXT, line TEXT, title TEXT, col INT, name TEXT, means TEXT, value REAL, state TEXT)"); n = 0
def f(asof, line, title, name, means, v, fy=2025, paper="p"):
    global n; n += 1; h.execute("INSERT INTO facts VALUES ('s',?,?,?,?,'017-1611',?,?,1,?,?,?,'')", (paper, f"r{n}", fy, asof, line, title, name, means, v * 1e6))
for d in ("2025-06-30", "2025-09-30"): f(d, "1", "Ship A", "Net", "sum", 8000 + (5400 if d > "2025-07" else 0))
f("2025-09-30", "1", "Ship A", "As of 2025-09-30 Suppls/Rescissions", "step", 5400); f("", "1", "Ship A", "FY 2025 Actuals Amount", "", 8000, 2027, "P-1"); [f("", "1", f"Completion PY for FY {y}", "FY 2025 Actuals Amount", "", v, 2027, "P-1") for y, v in ((2016, 100.5), (2017, 133.014))]; f("", "1", "Ship A", "FY 2025 Actuals Quantity", "", 3, 2027, "P-1")
f("2025-06-30", "2", "Boat", "Net", "sum", 9000); f("2025-06-30", "2", "Boat", "Suppls", "step", 5691); f("2025-09-30", "2", "Boat", "Net", "sum", 13600); f("2025-09-30", "2", "Boat", "Suppls", "step", 10291)
f("2025-09-30", "3", "Truck", "Net", "sum", 457); f("2025-09-30", "3", "Truck", "Appropriation", "step", 457); f("", "3", "Truck", "FY 2025 Actuals Amount", "", 917, 2027, "P-1")
f("2025-09-30", "4", "Radio", "Net", "sum", 500); f("2025-12-31", "4", "Radio", "Above Threshold Reprog", "step", 61); f("2025-12-31", "4", "Radio", "Net", "sum", 561)
f("2025-09-30", "5", "Tent", "Net", "sum", 300); f("2025-09-30", "5", "Tent", "Suppls", "step", 90)
h.commit(); s = lambda l, title, want, got: {"account": "017-1611", "line": l, "fy": 2025, "title": title, "want": want * 1e6, "got": got * 1e6, "size": (got - want) * 1e6, "way": "the net, report at the end of the same year", "why": ""}
P = {r["key"].split()[2]: r for r in K.papers([s("1", "Ship A", 13400, 8233.514), s("2", "Boat", 13600, 9000), s("3", "Truck", 457, 917), s("4", "Radio", 500, 561), s("5", "Tent", 300, 229)], h)}
t("two causes together give the amount to the dollar", P["1"]["state"] == "answered" and "5,400.000" in P["1"]["answer"] and "233.514" in P["1"]["answer"], P["1"]); t("rows of one kind are added up", "(2 rows)" in P["1"]["answer"], P["1"])
t("what was added between two reports counts, not the whole step", P["2"]["state"] == "answered" and "4,600.000" in P["2"]["answer"] and "added between" in P["2"]["answer"], P["2"]); t("the book's own number is no reason for itself", P["3"]["state"] == "open", P["3"])
t("a transfer booked after the report is found", P["4"]["state"] == "answered" and "booked after" in P["4"]["answer"], P["4"]); t("a part that gives only most of it is partly, and what is left is named", P["5"]["state"] == "partly" and abs(P["5"]["left"] - 19e6) < 1 and P["5"]["next"], P["5"])
t("wrong amounts are not explained", all(r["wrong"] <= .02 for r in P.values()), [r["wrong"] for r in P.values()])
real, K.fit = K.fit, lambda P, g, *a: P[:1] or None; Z = K.papers([s("1", "Ship A", 13400, 8233.514)], h); K.fit = real; t("a test that explains everything proves nothing", Z[0]["state"] == "open" and "wrong amounts" in Z[0]["next"], Z)

# ---- the SF 133, month by month: tafs, line, type, section, values November to September
R = []; Y = range(2020, 2027); up = lambda a, b: [a + (b - a) * i / 10 for i in range(11)]
def row(y, tafs, l, v, desc="x", lt="D", sn="1", seen="2026-10-21", cat=None): a, m = tafs.split(" ")[0].split("-"); R.append([y, tafs, a, m[:4], None, "Fund " + m, l, desc, sn, lt, "NON-FINANCING ACCOUNTS", cat, None, seen, None, *[x * 1e9 for x in v]])
def acc(y, tafs, res, obl, rec=None, more=()):
    rec = rec or [0] * 11; row(y, tafs, 1000, [res] * 11, "Unob Bal: Brought forward"); row(y, tafs, 1021, rec, "Unob Bal: Recov of prior year unpaid obligations"); ex = [sum(m[1][i] for m in more) for i in range(11)]
    for l, v in more: row(y, tafs, l, v, f"line {l}")
    row(y, tafs, 1910, [res + rec[i] + ex[i] for i in range(11)], "Total budgetary resources", "S"); row(y, tafs, 2190, [obl[i] + rec[i] for i in range(11)], "New obligations (total)", "S", "2")
z = [0] * 10
for y in Y:
    acc(y, "57-3400 /X - Air", 80, up(5, 70), [0, 50, *[0] * 9] if y == 2025 else None); acc(y, "57-3080 24/26 - Other", 40, up(3, 33), [*z, 48] if y == 2026 else None); acc(y, "97-8097 /X - Retirement", 300, up(10, 83), None, [(1235, [*z, -217])]); acc(y, "97-0100 /X - Central", 90, up(5, 60), None, [(1020, [0, 0, 0, 0, *[-44] * 7])] if y == 2026 else ())
    for k, v in (("97-3007", 30), ("97-0400", 14)): acc(y, f"{k} /X - Fund", 60, up(3, 50), None, [(1020, [0, 0, 0, 0, *[v] * 7])] if y == 2026 else ())
    q0 = up(4, 60); acc(y, "21-2020 /19 - Army", 70, [0 if (y, i) == (2023, 5) else x for i, x in enumerate(q0)]); acc(y, "17-1611 /X - Ships", 60, [x + (15 if y == 2026 and i >= 8 else 0) for i, x in enumerate(up(3, 30))])
for r in R:                                                   # Army filed nothing in April 2023
    if r[0] == 2023 and r[1].startswith("21-2020"): r[15 + 5] = 0
for y in Y:                                                   # pay of the Army: one closed account got 10.5 in June and lost it in September, and all closed accounts have no figures in May. The same for the Navy, where nothing went back
    acc(y, "21-2010 /26 - Pay", 60, up(5, 55)); acc(y, "17-1453 /26 - Pay", 60, up(5, 55))
    for a, l, v in (("97-0390", 1010, -7), ("21-2034", 1011, 4.8), ("57-3020", 1011, 2.1)): acc(y, f"{a} /X - Fund", 60, up(3, 40), None, [(l, [0, 0, 0, *[v] * 8])] if y == 2026 else ())      # one gives on line 1010, two receive on line 1011
for a, last in (("21-2010", .6), ("17-1453", 10.9)):
    n0 = len(R); acc(2026, f"{a} /23 - Pay", .1, [0] * 11, [.1, .1, .2, .2, .3, .4, 0, 10.9, 10.9, 10.9, last]); acc(2026, f"{a} /25 - Pay", .1, [0] * 11, [.5, 1, 1.3, 1.5, 1.8, 2, 0, 2.4, 2.5, 2.6, 2.7])
    for r in R[n0:]: r[15 + 6] = 0
row(2026, "17-1804 /X - Navy", 2002, [.8] * 11, "Cat B project one", "D", "2", cat="012"); row(2026, "17-1804 /X - Navy", 2002, [.8] * 11, "Cat B project two", "D", "2", cat="012"); row(2020, "21-2091 12/13 - Old", 1070, [-.007] * 11, "Exp Unob Bal: Transferred to other accounts"); [row(y, "17-1804 /X - Navy", 1070, [1] * 11, "Unobligated balance (total)", "S") for y in Y]
for l, v in ((2490, .100), (3050, .5), (3090, 0), (3200, .5)): row(2024, "97-0100 /18 - Closed", l, [v] * 11, f"line {l}")
for l, v in ((1000, .113), (3000, .487), (3060, 0), (3100, .487)): row(2025, "97-0100 /18 - Closed", l, [v] * 11, f"line {l}")
c = duckdb.connect(); (W / "data/sf133").mkdir(parents=True); C = "fiscal_year INT, tafs VARCHAR, agency_code VARCHAR, account_code VARCHAR, allocation_code VARCHAR, omb_account VARCHAR, line_no BIGINT, line_desc VARCHAR, section_no VARCHAR, line_type VARCHAR, financing VARCHAR, cat_b VARCHAR, program_category VARCHAR, source_updated VARCHAR, oct DOUBLE, " + ", ".join(f'"{m}" DOUBLE' for m in K.MON); c.execute(f"CREATE TABLE x ({C})"); c.executemany(f"INSERT INTO x VALUES ({', '.join('?' * 26)})", R); c.execute(f"COPY x TO '{W}/data/sf133/sf133_lines.parquet'")
for y, p, i in ((2025, 12, 10), (2026, 11, 9), (2026, 12, 10)):      # File A: the same money, without the entry of September 2026
    d = W / f"data/usaspending/warehouse/account_periods/file_a/fiscal_year={y}/period={p}"; d.mkdir(parents=True); A = {}
    for r in R:
        if r[0] == y and r[6] in (1910, 2190) and " /18" not in r[1]: k = (r[2].zfill(3), r[3], r[1]); A.setdefault(k, [0, 0])[r[6] == 2190] += r[15 + i] - (48e9 if (y, i) == (2026, 10) and r[3] == "3080" else 0)
    c.execute("CREATE OR REPLACE TABLE a (agency_identifier_code VARCHAR, main_account_code VARCHAR, federal_account_name VARCHAR, treasury_account_symbol VARCHAR, total_budgetary_resources DOUBLE, obligations_incurred DOUBLE)"); c.executemany("INSERT INTO a VALUES (?,?,?,?,?,?)", [(k[0], k[1], "Fund " + k[1], K.tas(k[2]) + "-000", *v) for k, v in A.items()]); c.execute(f"COPY a TO '{d}/data_0.parquet'")

b = lambda a, y, l, name, frm, got, want: {"account": a, "fy": y, "line": l, "name": name, "from": frm, "got": got, "want": want, "size": got - want, "why": ""}
M = {"surprises": [], "broken": [b("17-1804 /X - Navy", 2026, 2002, "Direct", "+ 2004", 1.6e9, .8e9), b("21-2091 12/13 - Old", 2020, 1070, "Unobligated balance (total)", "+ 1910", -7e6, 3e8), b("97-0100 /18 - Closed", 2025, 1000, "Brought forward", "+ last year's 2490", 113e6, 100e6), b("97-0100 /18 - Closed", 2025, 3100, "Obligated", "+ last year's 3200", 487e6, 500e6), b("57-3400 /X - Air", 2025, 1000, "Brought forward", "+ last year's 2490", 5e9, 4e9)],
     "questions": [{"key": "hole SHIP 1 Hull", "kind": "hole", "about": "SHIP 1", "usd": 3e9, "ask": "Who paid?", "search": "ship 1"}]}
O = K.round_(M); Q = {r["key"]: r for r in O["rows"]}; g = lambda k: Q.get(k) or {"state": "missing", "answer": "", "next": "", "way": ""}
t("no part of the round failed", not O["bad"], O["bad"]); t("the fall of September is an entry of the year end, seen in every year", g("september 2026")["state"] == "answered" and "trust fund" in g("september 2026")["answer"] and "7 of 7" in g("september 2026")["answer"], g("september 2026"))
r = g("move 057-3400 2025 dec"); t("recoveries and obligations that rise together are no new money, and the month of the reversal is named", r["state"] == "answered" and "balance did not change" in r["answer"] and "January" in r["answer"], r); t("an entry and its reversal are one question", "move 057-3400 2025 jan" not in Q)
r = g("source 057-3080 2026 sep"); t("two sources: the one Treasury account is named, and which source to use", r["state"] == "partly" and "057-2024/2026-3080" in r["answer"] and "Use File A" in r["answer"] and "later version" in r["next"], r); t("it is asked once, not again as a month that moved", "move 057-3080 2026 sep" not in Q)
r = g("move 097-0100 2026 mar"); t("money that went to other accounts is followed", r["state"] == "answered" and "097-3007" in r["answer"] and "097-0400" in r["answer"], r); t("the receivers are not asked again", "move 097-3007 2026 mar" not in Q)
H = [r for r in O["rows"] if r["way"] == "a hole in the report"]; t("a month without a report is a hole and no move", len(H) == 1 and H[0]["account"] == "021-2020" and "No money moved" in H[0]["answer"], H); r = g("move 021-2010 2026 jun"); t("a hole in the report does not hide what came back after it", r["state"] == "answered" and "21-2010 /23" in r["answer"] and "June" in r["ask"] and "September" in r["answer"] and "balance did not change" in r["answer"], r); t("its way out is not asked again", "move 021-2010 2026 sep" not in Q); r = g("move 017-1453 2026 jun"); t("an entry that never went back is not called taken back, and no hole either", r["state"] == "partly" and "not taken back" in r["answer"], r); t("when File A has the entry too, it is said that the report is not wrong", "stands in the ledgers" in r["answer"] and "documents" in r["next"], r)
r = g("move 097-0390 2026 feb"); t("a transfer is followed to the line that receives it", r["state"] == "answered" and "021-2034" in r["answer"] and "057-3020" in r["answer"] and "line 1011" in r["answer"], r)
r = g("move 017-1611 2026 jul"); t("a real jump stays open and names its next test", r["state"] == "open" and "contracts" in r["next"], r)
t("one amount printed in two rows", "two rows" in g("rule 17-1804 /X - Navy 2026 2002")["answer"], g("rule 17-1804 /X - Navy 2026 2002")); t("a line that meant something else in that year", "another meaning" in g("rule 21-2091 12/13 - Old 2020 1070")["answer"], g("rule 21-2091 12/13 - Old 2020 1070"))
t("a close that was corrected at the opening, asked once for all its lines", "cancel out" in g("rule 97-0100 /18 - Closed 2025 1000")["answer"] and "rule 97-0100 /18 - Closed 2025 3100" not in Q and g("rule 97-0100 /18 - Closed 2025 1000")["twins"] == ["rule 97-0100 /18 - Closed 2025 3100"], g("rule 97-0100 /18 - Closed 2025 1000")); t("a gap that nothing explains stays open", g("rule 57-3400 /X - Air 2025 1000")["state"] == "open")
t("a kind of question without a way stays on the list as open", g("hole SHIP 1 Hull")["state"] == "open"); t("every question that is not answered names its next test", all(r["next"] for r in O["rows"] if r["state"] != "answered"), [r["key"] for r in O["rows"] if r["state"] != "answered" and not r["next"]])
t("all accounts of all months are compared", O["tied"]["rows"] >= 24, O["tied"]["rows"]); t("one gap is seen among them", len(O["tied"]["open"]) == 1 and abs(O["tied"]["open"][0]["gap"] - 48e9) < 1e3, O["tied"]["open"]); t("a mission is warned about the number", K.doubts({"057-3080"}) and not K.doubts({"017-1611"}))
one = json.loads((W / "lab/why.json").read_text()); O2 = K.round_(M); t("the day a question was answered is kept", {r["key"]: r["done"] for r in one["rows"]} == {r["key"]: r["done"] for r in O2["rows"]})
t("names of Treasury accounts are the same in both files", [K.tas(x) for x in ("57-3080 24/26 - A", "97-8097 /X - B", "21-2020 /19 - C", "97-493005 /X - D")] == ["057-2024/2026-3080", "097-X-8097", "021-2019/2019-2020", "097-X-4930"])
# ---- the contracts of that month, from the announcements
w = sqlite3.connect(W / "data/reference/news.sqlite"); w.execute("CREATE TABLE awards(id TEXT, announced TEXT, company TEXT, piid TEXT)"); w.execute("CREATE TABLE money(award TEXT, account TEXT, amount REAL)")
for k, (d, v) in enumerate([(f"2026-{m:02d}-10", .3e9) for m in range(1, 13) if m != 7] + [("2026-07-29", 11e9), ("2026-07-13", 6e9)]): w.execute("INSERT INTO awards VALUES (?,?,?,?)", (f"a{k}", d, f"Yard {k}", f"N{k}")); w.execute("INSERT INTO money VALUES (?,'017-1611',?)", (f"a{k}", v))
w.commit(); w.close(); r = {r["key"]: r for r in K.round_(M)["rows"]}["move 017-1611 2026 jul"]; t("contracts announced in that month explain a jump of obligations, the largest by name", r["state"] == "answered" and "17,000.000" in r["answer"] and "2026-07-29" in r["answer"], r)
print(f"{ok} of {ok + bad} right"); sys.exit(bool(bad))
