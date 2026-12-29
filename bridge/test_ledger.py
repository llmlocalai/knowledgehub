#!/usr/bin/env python3
"""test_ledger.py - Files A, B and C on a small copy with the real shape and the real faults. Needs the agent-server venv.  python3 test_ledger.py"""
import csv, io, json, os, sys, tempfile, time, zipfile
import os; os.environ["KH_FACTS"] = "ask"      # a person judges here. What code and a second AI judge alone is in test_review.py
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); T = Path(tempfile.mkdtemp(prefix="khled-")); W, B = T / "w", T / "bank"
os.environ.update(KH_AI_DATA=str(T), KH_BANK=str(B), KH_WAREHOUSE=str(W), KH_EXTRA=str(T / "extra"), KH_TABLES_STATE=str(T / "st.json"), KH_ANCHORS=str(T / "a.json"), KH_SF133=str(T / "none"), AGENT_SENTINEL_DIR=str(T / "s"))
import duckdb, kh_atlas, kh_lab, kh_ledger as G, kh_tables as K
N = F = 0
def ok(what, v, more=""):
    global N, F; N += 1; F += not v; print(f"{'ok  ' if v else 'FAIL'} {what} {'' if v else more}")
D = duckdb.connect()
def put(p, cols, rows):
    p.parent.mkdir(parents=True, exist_ok=True); D.execute("CREATE OR REPLACE TABLE t (" + ", ".join(f'"{c}" VARCHAR' for c in cols) + ")"); D.executemany(f"INSERT INTO t VALUES ({', '.join('?' * len(cols))})", [[None if x is None else str(x) for x in r] for r in rows]); D.execute(f"COPY t TO '{p}' (FORMAT parquet)")
POA = ["beginning_period_of_availability", "ending_period_of_availability", "availability_type_code"]
AC = ["submission_period", "treasury_account_symbol", "federal_account_symbol", "federal_account_name", *POA, "total_budgetary_resources", "obligations_incurred", "unobligated_balance", "gross_outlay_amount"]
BC = ["submission_period", "treasury_account_symbol", "federal_account_symbol", "federal_account_name", *POA, "object_class_code", "object_class_name", "program_activity_code", "program_activity_reporting_key", "program_activity_name", "direct_or_reimbursable_funding_source", "disaster_emergency_fund_code", "obligations_incurred", "obligations_undelivered_orders_unpaid_total", "gross_outlay_amount_FYB_to_period_end"]
CC = ["submission_period", "treasury_account_symbol", "federal_account_symbol", "federal_account_name", "award_id_piid", "recipient_name", "object_class_name", "transaction_obligated_amount"]
def tas(f, b, e): return f"{f[:3]}-{b}/{e}-{f[4:]}-000" if b else f"{f[:3]}-X-{f[4:]}-000"
def a(p, f, b, e, res, obl): return [p, tas(f, b, e), f, "Aircraft Procurement, Navy" if f == "017-1506" else "Other", b, e, None if b else "X", res * 1e6, obl * 1e6, (res - obl) * 1e6, obl * 5e5]
def bb(p, f, b, e, oc, act, dr, obl, code="1", park=None, und=0): return [p, tas(f, b, e), f, "APN", b, e, None if b else "X", oc, {"31.0": "Equipment", "25.1": "Advisory services"}[oc], code, park, act, dr, "Q", obl * 1e6, und * 1e6, 0]
P = "017-1506"
YA = {2024: [a("FY2024P06", P, 2024, 2026, 100, 10), a("FY2024P12", P, 2024, 2026, 100, 60), a("FY2024P12", P, 2022, 2024, 50, 30), a("FY2024P12", "011-8242", None, None, 500, 400), a("FY2024P12", "021-2020", 2024, 2024, 200, 199)],
      2025: [a("FY2025P12", P, 2025, 2027, 200, 150), a("FY2025P12", P, 2024, 2026, 45, 40), a("FY2025P12", "021-2020", 2025, 2025, 210, 200)], 2026: [a("FY2026P11", P, 2026, 2028, 300, 100), a("FY2026P11", P, 2024, 2026, 20, 5)]}
YB = {2024: [bb("FY2024P12", P, 2024, 2026, "31.0", "Combat aircraft", "D", 50), bb("FY2024P12", P, 2024, 2026, "25.1", "Support", "R", 10), bb("FY2024P12", P, 2022, 2024, "31.0", "Combat aircraft", "D", 30), bb("FY2024P12", "021-2020", 2024, 2024, "25.1", "Ops", "D", 199)],
      2025: [bb("FY2025P12", P, 2025, 2027, "31.0", "Combat aircraft", "D", 150), bb("FY2025P12", P, 2024, 2026, "31.0", "Combat aircraft", "D", 40), bb("FY2025P12", P, 2018, 2020, "31.0", "Combat aircraft", "D", 0, und=25), bb("FY2025P12", "021-2020", 2025, 2025, "25.1", "Ops", "D", 200)],
      2026: [*[bb("FY2026P11", P, 2026, 2028, "31.0", None, "D", 100, None, k) for k in ("K1", "K2", "K3")], bb("FY2026P11", P, 2024, 2026, "31.0", None, "D", 5, None, "K1"), bb("FY2026P11", P, 2018, 2020, "31.0", None, "D", 0, None, "K1", und=25)]}
for y in YA: put(W / f"accounts/file_a/fiscal_year={y}/a.parquet", AC, YA[y]); put(W / f"accounts/file_b/fiscal_year={y}/b.parquet", BC, YB[y])
put(W / "accounts/file_c_contracts/fiscal_year=2025/c.parquet", CC, [[p, tas(P, 2025, 2027), P, "APN", "N0001923C0003", "LOCKHEED", "Equipment", 20e6] for p in ("FY2025P09", "FY2025P12")])
# single downloads: 2019 whole, 2025 is in the warehouse already, 2018 has only its first line
R = B / "_raw/04-Reference-Data/USAspending"; R.mkdir(parents=True)
def z(name, files):
    with zipfile.ZipFile(R / name, "w") as h:
        for n, cols, rows in files:
            s = io.StringIO(); w = csv.writer(s); w.writerow(cols); w.writerows(rows); h.writestr(n, s.getvalue())
    os.utime(R / name, (time.time() - 9999,) * 2)
odd = a("FY2019P12", P, 2019, 2021, 80, 70); odd[3] = 'Aircraft, "Navy"\nline two'
z("FY2019P01-P12_All_TAS_AccountBalances.zip", [("x_1.csv", AC, [odd]), ("x_2.csv", AC, [a("FY2019P12", "021-2020", 2019, 2019, 9, 8)])]); z("FY2019P01-P12_All_FA_AccountBalances.zip", [("f.csv", [c for c in AC if c != "treasury_account_symbol"], [[x for i, x in enumerate(odd) if i != 1]])])
z("FY2025_again.zip", [("a.csv", AC, YA[2025])]); z("FY2018_empty.zip", [("a.csv", AC, [])]); z("FY2019C.zip", [("c.csv", CC, [["FY2019P12", tas(P, 2019, 2021), P, "APN", "N0001918C0001", "PRATT", "Equipment", 5e6]])]); (R / "broken.zip").write_text("no zip"); os.utime(R / "broken.zip", (time.time() - 9999,) * 2)
KN = [{"what": "A 2025", "file": "a", "fy": 2025, "billion": .39}, {"what": "B 2024 reimbursable", "file": "b", "fy": 2024, "dr": "R", "billion": .01}]; (T / "a.json").write_text(json.dumps({"anchors": [], "ledger": KN}))

ok("only years that no table holds are waiting", sorted(G.waiting()) == [("file_a", 2019), ("file_c_contracts", 2019)], sorted(G.waiting())); o = G.absorb(); ok("single downloads become tables, parts joined, odd names kept", o["ok"] and len(o["done"]) == 2 and "2 rows" in o["done"][0], o); ok("nothing is left waiting, and nothing is taken twice", not G.waiting() and not G.absorb()["done"]); ok("the warehouse itself is not touched", not (W / "accounts/file_a/fiscal_year=2019").exists())
k = G.learn(); t = k["brief"]; print(t) if "-v" in sys.argv else None
ok("the downloaded year stands beside the others", k["years"]["a"] == [2019, 2024, 2025, 2026], k["years"]); ok("it sees that years are missing", "File A has no rows for FY2020, FY2021, FY2022, FY2023" in t)
ok("it finds what one row is, and that A adds up in itself", "one Treasury account in one year" in t and "equal the unobligated balance on" in t, t); ok("it sees that the source changed its shape", "program_activity_code is empty on 0% of the rows in FY2025 and on 100% in FY2026" in t, t)
ok("it finds the copies in File B", "FY2026: File B as published adds up to $305.000 million" in t and "Counted once it is $105.000 million" in t, t); ok("A and B agree once the copies are out", "FY2026: File A says $105.000 million obligated, File B $105.000 million, 0.00% apart" in t, t); ok("it knows which accounts are not Defense", "011 (Executive Office" in t or "Executive Office" not in t); ok("it knows how much C explains", "FY2025: File C explains 5.1% of the obligations" in t, t)
ok("known totals are checked", k["proof"]["state"] == "proven", k["proof"]); ok("it is kept until the files change", G.learn()["at"] == k["at"])
q1 = lambda f: G.ask({"ask": [f]}); tx = lambda o: "\n".join(c["text"] for c in o["cards"]) or json.dumps(o["answers"])
x = tx(q1({"measure": "obligations", "by": ["program_year"], "where": {"account": [P]}, "years": [2025]})); ok("obligations by program year", "program year 2025, for account 017-1506: $150.000 million" in x and "program year 2024, for account 017-1506: $40.000 million" in x, x)
x = tx(q1({"measure": "unobligated", "where": {"account": [P]}})); ok("a balance is never added over the years, only the last period counts", "FY2024: not obligated at the end of the period, for account 017-1506: $60.000 million" in x and "FY2026 through period 11" in x and "Years are not added" in x, x)
x = tx(q1({"measure": "obligations", "by": ["service"], "years": [2024]})); ok("a Defense total leaves the other agency out, and says so", "Executive" not in x and "Army: $199.000 million" in x and "Defense accounts only" in x, x)
x = tx(q1({"measure": "obligations", "by": ["object_class"], "where": {"account": [P]}, "years": [2024, 2026]})); ok("by object class it goes to File B: direct only, copies once", "Equipment, for account 017-1506: $80.000 million" in x and "Advisory" not in x and "$105.000 million" in x and "Direct obligations only" in x, x)
x = tx(q1({"measure": "obligations", "by": ["funding"], "years": [2024]})); ok("direct and reimbursable side by side when asked", "direct: $279.000 million" in x and "reimbursable: $10.000 million" in x, x); x = tx(q1({"measure": "award_obligations", "by": ["company"], "years": [2025]})); ok("File C: one copy of the year, and it is called a part", "LOCKHEED: $20.000 million" in x and "never the total" in x, x)
x = tx(q1({"measure": "rate", "by": ["program_year"], "where": {"account": [P], "program_year": [2025]}, "years": [2025]})); ok("a rate is a share of its own resources", "75.0 percent" in x, x); x = tx(q1({"measure": "obligations", "where": {"service": ["Air Force"]}, "years": [2025]})); ok("no rows is not zero dollars, and Air Force is not Navy", "not the same as zero" in x, x); x = tx(q1({"measure": "obligations", "by": ["service"], "where": {"service": ["Marine Corps", "Department of the Army"]}, "years": [2025]})); ok("services by their usual names", "Navy and Marine Corps, " in x and "Army, " in x, x)
for f, w in (({"measure": "profit"}, "no measure"), ({"measure": "obligations", "by": ["weapon"]}, "have no 'weapon'"), ({"measure": "unobligated", "by": ["object_class"]}, "No file gives"), ({"measure": "obligations", "years": [1999]}, "holds FY2019 to FY2026"), ({"measure": "obligations", "where": {"account": ["x'); DROP TABLE a; --"]}}, "None of the values")): ok(f"a wrong form is sent back: {w}", w in tx(q1(f)), tx(q1(f)))
o = G.ask({"accounts": [P]}); x = tx(o); ok("it notices money in its last year, a jump, old orders", "money of program year 2024: $15.000 million was not obligated at period 11 of FY2026" in x and "+111%" in x and "$25.000 million ordered with money that expired" in x, x); ok("each sight is a question and leads to a search", "Each line is a question" in x and len(o["asks"]) >= 3); ok("an open year is not compared with closed ones", "in FY2026, -" not in x, x)
(T / "a.json").write_text(json.dumps({"anchors": [], "ledger": [{**KN[0], "billion": 9}]})); o = q1({"measure": "obligations"}); ok("a wrong known total: no sum leaves", not o["cards"] and "known totals wrong" in o["notes"][-1], o); (T / "a.json").write_text(json.dumps({"anchors": [], "ledger": KN})); os.utime(T / "a.json", (1, 1)); ok("what is new since the last files is said", G.learn()["proof"]["state"] == "proven")
import subprocess; c = subprocess.run([sys.executable, str(HERE / "kh_ledger.py"), "card"], capture_output=True, text=True, env=os.environ).stdout; ok("any agent of the fleet can read the card", "never give the cost of one weapon" in c and "measures:" in c, c[:300])

# missions
said = []
def model(role, m, effort=None):
    s = m[0]["content"]; said.append(s); r = '{"ask": [{"measure": "undelivered", "by": ["program_year"], "where": {"account": ["017-1506"]}, "years": [2025]}, {"measure": "profit"}]}' if "ask the accounting files" in s else '{"queries": []}' if "lead a search" in s else '{"more": [], "facts": [], "disputed": [], "objections": []}' if "JSON" in s else "$25.0 million was not delivered [P2]."
    return {"model": role, "seconds": 1, "text": r}
L = kh_lab.Lab(T / "f", T / "ws", T / "r", None, None, None, lambda b: {"claims": []} if b["mode"] == "claims" else {"results": [{"source": "08-CRS/a.pdf", "chunk": 1, "text": "The F-35 cost $1.5 billion."}]}, model, lambda: [], lambda: {"raw": [], "live": []}, home=T / "lab", builtin=HERE / "solutions.json"); L.names_fn = lambda: ["08-CRS/a.pdf"]; L.atlas = kh_atlas.Atlas(T / "lab"); L.ledger_fn = lambda b: G.learn() if b.get("learn") else G.ask(b)
def run(b):
    s = L.mem[L.start(b)["id"]]
    for _ in range(600):
        if s["status"] not in ("running", "queued"): break
        time.sleep(.05)
    return s
s = run({"mission": "solve", "rounds": 2, "params": {"solution": "weapon-cost-f35"}}); led = [f for f in s["ctx"]["ledger"] if f.get("round")]; ok("a mission asks the files by itself and keeps the answers as facts", s["status"] in ("done", "waiting") and any("delivered yet" in f["fact"] and f["value"] == "$25.000 million" for f in led), (s["status"], s["why"], [e["text"] for e in s["events"]][-8:]))
ok("what stood out is in the ledger, and its questions become searches", any("last year in which it can be obligated" in f["fact"] for f in led) and any("expiring" in q for q in s["ctx"]["asked"]), s["ctx"]["asked"]); ok("a wrong form is sent back and said", any("sent back" in e["text"] for e in s["events"])); ok("the lead sees the rules", any("never give the cost of one weapon" in x for x in said)); ok("no false contradiction", not s["ctx"]["breaks"], s["ctx"]["breaks"])
n = len(said); s = run({"mission": "answer", "params": {"ask": "How much was ordered and not delivered in account 017-1506 in FY2025?"}}); ok("a plain question gets it too, with no weapon in it", any("File B" in p["ref"] for p in s["ctx"]["passages"]), [p["ref"] for p in s["ctx"]["passages"]]); s = run({"mission": "answer", "params": {"ask": "Who signs a determination and findings?"}}); ok("another question does not", not any("File" in p["ref"] for p in s["ctx"]["passages"]))
L.ledger_fn = lambda b: {"error": "no engine"}; s = run({"mission": "solve", "rounds": 1, "params": {"solution": "weapon-cost-f35"}}); ok("without the files a mission still ends, and says it", s["status"] in ("done", "waiting") and any("no engine" in h for h in s["ctx"]["holes"]), s["why"])
print(f"{N - F} of {N} pass"); sys.exit(bool(F))
