#!/usr/bin/env python3
"""test_gold.py - a made-up program whose papers, ledger, announcements and graph must meet at the same money. Needs the agent-server venv.  python3 test_gold.py"""
import json, os, sys, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); T = Path(tempfile.mkdtemp(prefix="khgo-")); W, B = T / "w", T / "bank"
os.environ.update(KH_AI_DATA=str(T), KH_BANK=str(B), KH_WAREHOUSE=str(W), KH_EXTRA=str(T / "extra"), KH_TABLES_STATE=str(T / "st.json"), KH_ANCHORS=str(T / "an.json"), KH_SF133=str(T / "none"), KH_LAB=str(T / "lab"), KH_FOLLOW=str(T / "lab/follow"), KH_LINE=str(T / "lab/line"), KH_PEEL=str(T / "lab/peel"), KH_GOLD=str(T / "gold.sqlite"), KH_NEWS=str(T / "news.sqlite"), KH_GRAPH=str(T / "graph.sqlite"), KH_REST="0")
import duckdb, fitz, openpyxl, kh_gold as G, kh_graph as H, kh_news as A, kh_peel as P, kh_scout as S, kh_follow_view as V
N = F = 0
def ok(what, v, more=""):
    global N, F; N += 1; F += not v; print(f"{'ok  ' if v else 'FAIL'} {what} {'' if v else str(more)[:900]}")
# ---- the sums that prove
R = {"RDT&E": [10.0, 5.0, 15.0], "Procurement": [100.0, 50.0, 150.0]}; tot = [110.0, 55.0, 165.0]
ok("a table that adds up along and down is gold", G.prove(R, tot)[0] == "gold")
st, r = G.prove({**R, "Procurement": [180.0, 50.0, 150.0]}, tot); ok("one misread cell breaks its row and its column, and is put right", st == "fixed" and r["Procurement"][0] == 100.0, (st, r))
ok("two broken cells are not guessed", G.prove({"RDT&E": [11.0, 5.0, 15.0], "Procurement": [180.0, 50.0, 150.0]}, tot)[0] == ""); ok("the line between two columns, read as a 1, is no number", G.cells("Procurement 8856.9 1 10231.9 --", "Procurement") == [8856.9, 10231.9, 0.0]); ok("a base year in a column of its own is no money", G.cells("RDT&E 2012 $59,677.3 $1.0", "RDT&E") == [59677.3, 1.0])
def pdf(p, pages):
    p.parent.mkdir(parents=True, exist_ok=True); d = fitz.open()
    for ls in pages:
        g = d.new_page()
        for j, l in enumerate(ls):
            x = 30
            for w in l.split(): g.insert_text((x, 30 + 13 * j), w, fontsize=8); x += 5 * len(w) + 7
    d.save(p)
SAR = B / "_raw/10-Congressional-Direction/Mandated-Reports/Selected-Acquisition-Reports"
def sar(y, proc18, part=("",), bad=False):
    head = f"XF-9 December {y} SAR"; pb = y + 2; pg = [[head, "Cover"]]
    tail = lambda n: f" - {n}" if n else ""
    for k, n in enumerate(part):
        v = proc18 / len(part)
        pg.append([head, f"Annual Funding{tail(n)}", "3010 | Procurement | Aircraft Procurement, Air Force", "TY $M", "Fiscal Year", f"2017 4 100.0 100.0", f"2018 6 {v:.1f} {v:.1f}", f"Subtotal 10 {100 + v + (7 if bad else 0):.1f} {100 + v + (7 if bad else 0):.1f}"])
        pg.append([head, f"Annual Funding{tail(n)}", "3010 | Procurement | Aircraft Procurement, Air Force", "11 111 BY 2012 $M", "2017 90.0", f"2018 {v - 20:.1f}", f"Subtotal {70 + v:.1f}"])
    z = 100 * len(part) + proc18; pg.append([head, "Funding Summary - Total Program", "Appropriation Summary", "Appropriation Prior", f"RDT&E 10.0 1.0 1.0 1.0 1.0 1.0 1.0 4.0 20.0", f"Procurement {z:.1f} 0.0 0.0 0.0 0.0 0.0 0.0 0.0 {z:.1f}", f"PB {pb} Total {z + 10:.1f} 1.0 1.0 1.0 1.0 1.0 1.0 4.0 {z + 20:.1f}"]); pdf(SAR / f"FY_{y}_SARS/XF-9_SAR_Dec_{y}.pdf", pg)
sar(2017, 500.0); sar(2018, 600.0, ("Air", "Engine")); sar(2016, 480.0, bad=True)
def p1(pb, own, other):
    w = openpyxl.Workbook(); s = w.active; s.append(["Account", "Account Title", "Organization", "Budget Activity", "Budget Activity Title", "Line Number", "Budget Line Item", "Budget Line Item (BLI) Title", "Cost Type Title", "Add/Non-Add", f"FY {pb - 2} Actuals Amount", f"FY {pb - 1} Enacted Amount", f"FY {pb} Request Amount"])
    for li, t, v in (("A9", "XF-9", own), ("B1", "Tanker", other)): s.append(["3010F", "x", "F", "01", "Combat aircraft", "1", li, t, "Weapon System Cost", "Add", v, v, v])
    p = B / f"11-Budget-Justification/FY{pb}/p1_display.xlsx"; p.parent.mkdir(parents=True, exist_ok=True); w.save(p)
p1(2020, 590000, 400000); p1(2021, 300000, 700000)
g = G.build(); c = G.connect(); q = lambda s: c.execute(s).fetchall()
ok("papers, ship sheets and workbooks go into one table, and new ones only once", g["new"] == 5 and G.build()["new"] == 0, g); ok("a table that does not add up is read, not gold", {r[0] for r in q("SELECT state FROM gold WHERE asof = '2016-12' AND measure = 'annual funding' AND dollars = 'TY' AND fy = 2018")} == {"read"} and any("does not" in r[0] or "prints" in r[0] for r in q("SELECT bad FROM papers")))
ok("then-year and base-year money are never one", {r[0] for r in q("SELECT DISTINCT dollars FROM gold WHERE measure = 'annual funding'")} == {"TY", "BY2012"}); ok("every value has its page", not q("SELECT 1 FROM gold WHERE kind = 'SAR' AND ref NOT LIKE '%::page %'"))
g = G.Gold(["XF-9"]); t = g.target(); k = ("057-3010", 2018, False); ok("one paper with all its parts, not the parts of every paper together", t[k]["value"] == 600e6 and t[k]["by"] == "SAR", t); ok("years after the paper come from the budget lines", t[("057-3010", 2019, False)]["by"].startswith("budget lines") and t[("057-3010", 2019, False)]["value"] == 300e6, t)
x = g.conflicts(); ok("an estimate that moved is a finding with its cause", any(z["kind"] == "moved" and "Procurement" in z["cause"] for z in x), x); ok("a year that is over and still changed would be seen", all(z["kind"] != "past" for z in x)); a = G.ask({"names": ["XF-9"]}); ok("a mission gets cards whose facts quote themselves", a["cards"] and all(f["quote"] in k["text"] for k in a["cards"] for f in k["facts"]), a)
# ---- the ledger: the program has 590 of 990 in its activity
D = duckdb.connect()
def put(path, cols, rows):
    p = W / path; p.parent.mkdir(parents=True, exist_ok=True); D.execute("CREATE OR REPLACE TABLE t (" + ", ".join(f"{c} VARCHAR" for c in cols) + ")"); D.executemany(f"INSERT INTO t VALUES ({', '.join('?' * len(cols))})", [[None if x is None else str(x) for x in r] for r in rows]); D.execute(f"COPY t TO '{p}' (FORMAT parquet)")
BC = ["federal_account_symbol", "treasury_account_symbol", "submission_period", "beginning_period_of_availability", "ending_period_of_availability", "program_activity_code", "program_activity_reporting_key", "program_activity_name", "object_class_code", "direct_or_reimbursable_funding_source", "obligations_incurred", "obligations_undelivered_orders_unpaid_total", "obligations_undelivered_orders_unpaid_total_fyb", "gross_outlay_amount_fyb_to_period_end", "obligations_delivered_orders_unpaid_total"]
b = lambda y, py, code, act, dr, v, u, o, out: ["057-3010", f"057-{py}/{py + 2}-3010-000", f"FY{y}P12", py, py + 2, code, None, act, "31.0", dr, v, u, o, out, 0]
put("accounts/file_b/fiscal_year=2018/a.parquet", BC, [b(2018, 2018, "0001", "COMBAT AIRCRAFT", "D", 900e6, 800e6, 0, 100e6), b(2018, 2018, "0005", "MODIFICATION", "D", 300e6, 300e6, 0, 0), b(2018, 2018, "0001", "COMBAT AIRCRAFT", "R", 50e6, 50e6, 0, 0)])
put("accounts/file_b/fiscal_year=2019/a.parquet", BC, [b(2019, 2018, "0001", "COMBAT AIRCRAFT", "D", 90e6, 700e6, 1, 190e6), b(2019, 2018, "0005", "MODIFICATION", "D", 0, 100e6, 1, 100e6), b(2019, 2018, "0009", "UNDISTRIBUTED", "D", 200e6, 200e6, 0, 0), b(2019, 2018, "0001", "COMBAT AIRCRAFT", "R", 0, 50e6, 0, 0)])
AC = ["federal_account_symbol", "treasury_account_symbol", "submission_period", "beginning_period_of_availability", "ending_period_of_availability", "obligations_incurred", "total_budgetary_resources", "budget_authority_appropriated_amount", "unobligated_balance"]
put("accounts/file_a/fiscal_year=2018/a.parquet", AC, [["057-3010", "057-2018/2020-3010-000", "FY2018P12", 2018, 2020, 1250e6, 1600e6, 1500e6, 350e6]]); put("accounts/file_a/fiscal_year=2019/a.parquet", AC, [["057-3010", "057-2018/2020-3010-000", "FY2019P12", 2018, 2020, 290e6, 400e6, 0, 110e6]])
K = "FA861118C0001"; put("contracts/vintage=2026-12-06/fy=2018/a.parquet", ["award_id_piid", "federal_action_obligation", "dod_acquisition_program_code", "dod_acquisition_program_description", "treasury_accounts_funding_this_award", "program_activities_funding_this_award", "solicitation_identifier", "awarding_office_code", "action_date", "modification_number"], [[K, 200e6, "777", "XF-9", "057-2018/2020-3010-000", "0001: COMBAT AIRCRAFT", None, "FA8611", "2018-03-01", "P1"], [K, 30e6, "777", "XF-9", "057-2018/2020-3010-000", None, None, "FA8611", "2018-04-01", "P2"], [K, -30e6, "777", "XF-9", "057-2018/2020-3010-000", None, None, "FA8611", "2018-05-01", "P3"]])
(T / "lab/follow").mkdir(parents=True); (T / "lab/follow/xf-9.json").write_text(json.dumps({"names": ["XF-9"], "part_of": {"2ZZZ": None}, "contracts": {K: {"who": "ACME CORP", "usd": 200e6, "grade": "proven", "ev": ["code"]}}}))
o = P.Peel({"names": ["XF-9"]}); r = o.run(); e = next(e for e in o.cells if e["year"] == 2018 and e["account"] == "057-3010"); s = {(z["check"], z["explained"]) for z in o.sights}
ok("the onion: account, direct, activity, the program's share", (round(e["whole"] / 1e6), round(e["direct"] / 1e6), round(e["activity"] / 1e6), round(e["split"] / 1e6)) == (1540, 1490, 990, 590), e); ok("gold lies between floor and roof, and the grade says high", e["fits"] and e["floor"] == 200e6 and e["grade"] == "high", e)
ok("the ways of cutting are measured against gold, and the last cut is the nearest", o.best == "share" and o.W["share"][0] < .05 < o.W["account"][0], o.W); ok("a line too general to use is seen", ("generic", False) in s, s); ok("booked and taken back is seen and explained", ("reversal", True) in s, s); ok("balances that roll forward are not a sight, broken ones are", any(z["check"] == "chain" for z in o.sights) , s)
e2 = {**e, "gold": 5000e6, "own": False}; n0 = len(o.sights); o.judge(e2, None); ok("gold that does not fit under the roof is refused, whoever is wrong", not e2["fits"] and e2["grade"] == "low" and {z["check"] for z in o.sights[n0:]} >= {"outside", "over"}); e3 = {**e, "own": True}; o.judge(e3, None); ok("a budget line held against its own share is no second source", e3["grade"] == "middle")
x = P.patrol({"subjects": [{"names": ["XF-9"]}]}); (T / "lab/gold/xf-9.json").exists() or P.patrol({"subjects": []}); ok("nobody has to ask, and it rests when nothing is new", P.patrol({"subjects": [{"names": ["XF-9"]}]}).get("rest") is True, x)
# ---- the announcements, from a site of our own
one = f"Acme Corp., Dayton, Ohio, is awarded a $90,000,000 firm-fixed-price modification (P00004) to a previously issued delivery order (FA861118F0007) under a basic ordering agreement ({K}) for the XF-9 fighter. Work is expected to be completed in June 2020. Fiscal 2018 aircraft procurement (Air Force) funds in the amount of $40,000,000; and fiscal 2019 research, development, test and evaluation (Navy) funds in the amount of $20,000,000 will be obligated at the time of award. Air Force Life Cycle Management Center, Dayton, Ohio, is the contracting activity. (Awarded March 1, 2018)"
two = "Bolt LLC,* Reno, Nevada (N0018918D0008); and Nut Inc.,* Troy, New York (N0018918D0009), are awarded an estimated $23,490,000 indefinite-delivery/indefinite-quantity, multiple-award contract for tools. The total estimated value will have a ceiling value of $26,100,000 if the option is exercised. No funds will be obligated at the time of award. Naval Supply, Norfolk, Virginia, is the contracting activity."
no = {"on": False, "robots": "User-agent: *\nDisallow: /*/ContentType*\n"}; seen = []
class Site(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        seen.append((self.path, self.headers["User-Agent"])); b = ""
        if self.path == "/robots.txt": b = no["robots"]
        elif no["on"]: self.send_response(403); self.end_headers(); return
        elif "Page=" in self.path:
            n = int(self.path.split("Page=")[1]); b = "".join(f'<x article-id="{i}" article-title="Contracts For March {i}, 2018" z="1" article-url="http://127.0.0.1:{port}/News/Contracts/Contract/Article/{i}/contracts-for-march-{i}-2018/">' for i in ({1: (5, 4), 2: (3, 2)}.get(n, ())))
        else: b = f'<div class="body"><p><strong>AIR FORCE</strong></p><p>{one}</p><p>NAVY</p><p>{two}</p></div>'
        self.send_response(200); self.end_headers(); self.wfile.write(b.encode())
srv = HTTPServer(("127.0.0.1", 0), Site); port = srv.server_port; A.SITE = f"http://127.0.0.1:{port}"; threading.Thread(target=srv.serve_forever, daemon=True).start()
v = A.run("back", 3); v2 = A.run("back", 9); v3 = A.run("new"); ok("older days come a few at a time, to the first day the site holds", v["got"] == 3 and v2["got"] == 1 and v2["days"] == 4 and A.run("back", 9)["complete"] and v3["got"] == 0, (v, v2, v3)); ok("it says who it is", all("knowledge-collector" in u for _, u in seen))
c = A.connect(); r = dict(c.execute("SELECT * FROM awards WHERE company LIKE 'Acme%'").fetchone()); m = [tuple(z) for z in c.execute("SELECT fy0, account, amount FROM money WHERE award = ? ORDER BY fy0", (r["id"],))]
ok("value and what is obligated are two numbers, each money line has year and account", r["value"] == 90e6 and r["obligated"] == 60e6 and m == [(2018, "057-3010", 40e6), (2019, "017-1319", 20e6)], (r, m)); ok("short names of appropriations and agreements without a letter are read", A.funds("Fiscal 2027 APN-5 funds in the amount of $1,420,000 will be obligated", "NAVY")[0]["account"] == "017-1506" and A.PIID.search("(W91238-27-9-A001)"));  ok("the order is the contract, the agreement its parent", (r["piid"], r["parents"], r["mod"]) == ("FA861118F0007", K, "P00004"), r); ok("day of the award, day of the announcement, day of our copy", r["awarded"] == "2018-03-01" and r["announced"].startswith("2018-03-") and c.execute("SELECT first_seen FROM days").fetchone()[0][:2] == "20", r)
z = [dict(q) for q in c.execute("SELECT * FROM awards WHERE company LIKE 'Bolt%' OR company LIKE 'Nut%' LIMIT 2")]; ok("several winners share one ceiling, and the value is counted once", [q["ceiling"] for q in z] == [26.1e6] * 2 and [q["value"] for q in z] == [23.49e6, None] and all(q["shared"] and q["none_now"] for q in z), z)
no["on"] = True; n0 = len(seen); v = A.run("new"); n1 = len(seen); v2 = A.run("new"); ok("a site that says no is left alone for the day", "said no" in v["text"] and len(seen) == n1 and v2["refused"], (v["text"], v2["text"])); no["on"] = False
with c: c.execute("DELETE FROM state WHERE k = 'refused'")
no["robots"] = "User-agent: *\nDisallow: /News/Contracts/\n"; ok("robots.txt is asked first and obeyed", "robots.txt closes" in A.run("new")["text"])
# ---- the graph
h = H.build(); t = H.trace("XF-9"); w = next(r for r in t["rows"] if r["account"] == "057-3010" and r["fy"] == 2018); ok("three ways to the same money: papers, ledger, announced orders under a known contract", w["gold"] == 600e6 and round(w["ledger"] / 1e6) == 590 and w["announced"] == 160e6, (w, h["text"]))
ok("an order that the tracer does not know becomes a lead", list(H.leads(["XF-9"])) == ["FA861118F0007"], H.leads(["XF-9"])); ok("what hangs on one contract can be walked", {"order under", "paid from", "won by"} <= {r["rel"] for r in H.near(K)}, H.near(K)); k = H.cards("XF-9"); ok("a mission gets the announcements and the three ways", len(k) == 2 and "FY2018 aircraft procurement (account 057-3010) $40.0 million" in k[0]["text"] and "never added" in k[1]["text"], k)
# ---- the scout
q0 = []; S.time.sleep = lambda s: None; S.page = lambda q: q0.append(q) or ([] if len(q.split()) > 2 else [{"title": q}]); ok("a question with many words is asked again with two at a time", len(S.catalog("contract funding by appropriation")) == 3 and q0[0] == "contract funding by appropriation" and q0[1] == "contract funding", q0)
S.catalog = lambda q: [{"title": "DoD contract obligations by appropriation", "about": "Army contract obligations and appropriation accounts", "who": "DoD", "changed": "", "files": [{"url": "https://data.army.mil/x.csv", "kind": "text/csv"}], "from": "Data.gov"}, {"title": "Bird counts", "about": "birds", "who": "x", "changed": "", "files": [{"url": "https://a.com/b.html", "kind": "html"}], "from": "Data.gov"}]; S.register = lambda q: []; S.time.sleep = lambda s: None
S.get = lambda u, head=None, most=0: b"" if "robots" in u else b"piid,account\nFA861118C0001,057-2018/2020-3010-000\n"; r = S.run(2); f = json.loads((T / "lab/scout.json").read_text())["finds"]; ok("the scout asks for what is missing, keeps what joins, drops the rest", list(f) == ["DoD contract obligations by appropriation"] and "contract number" in f["DoD contract obligations by appropriation"]["joins"], f)
v = V.truth(T / "lab", T); ok("the page gets all five parts", set(v) == {"gold", "peel", "news", "graph", "scout"} and v["peel"]["ways"][0]["way"].startswith("Share"), v)
src = "".join((HERE / f).read_text() for f in ("kh_gold.py", "kh_peel.py", "kh_graph.py")); ok("no program stands in the code", not __import__("re").search(r"== ?\"(?:F-35|CVN 79)\"", src)); print(f"\n{N - F} of {N} pass"); sys.exit(bool(F))
