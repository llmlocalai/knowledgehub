#!/usr/bin/env python3
"""test_line.py - a made-up Defense Department in which only the line of accounting joins the papers with the money files. Needs the agent-server venv.  python3 test_line.py"""
import json, os, subprocess, sys, tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); T = Path(tempfile.mkdtemp(prefix="khln-")); W, B = T / "w", T / "bank"
os.environ.update(KH_AI_DATA=str(T), KH_BANK=str(B), KH_WAREHOUSE=str(W), KH_EXTRA=str(T / "extra"), KH_TABLES_STATE=str(T / "st.json"), KH_ANCHORS=str(T / "an.json"), KH_SF133=str(T / "none"), KH_FOLLOW=str(T / "follow"), KH_LAB=str(T / "lab"), KH_LINE=str(T / "line"))
import duckdb, fitz, openpyxl, kh_line as X, kh_follow_view as V
N = F = 0
def ok(what, v, more=""):
    global N, F; N += 1; F += not v; print(f"{'ok  ' if v else 'FAIL'} {what} {'' if v else more}")
D = duckdb.connect()
def put(path, cols, rows):
    p = W / path; p.parent.mkdir(parents=True, exist_ok=True); D.execute("CREATE OR REPLACE TABLE t (" + ", ".join(f"{c} VARCHAR" for c in cols) + ")"); D.executemany(f"INSERT INTO t VALUES ({', '.join('?' * len(cols))})", [[None if x is None else str(x) for x in r] for r in rows]); D.execute(f"COPY t TO '{p}' (FORMAT parquet)")
def pdf(p, pages):
    p.parent.mkdir(parents=True, exist_ok=True); d = fitz.open()
    for ls in pages:
        g = d.new_page()
        for j, l in enumerate(ls):                            # every word is placed by itself, as in a real table
            x = 40
            for w in l.split(): g.insert_text((x, 40 + 14 * j), w, fontsize=9); x += 6 * len(w) + 8
    d.save(p)
SAR = B / "_raw/10-Congressional-Direction/Mandated-Reports/Selected-Acquisition-Reports"
pdf(SAR / "FY_2019_SARS/F-35_SAR_Dec_2019_2026-12-19.pdf", [["Cover"], ["Track to Budget", "RDT&E", "Appn BA PE", "Navy 1319 07 0604840N", "Project Name", "2936 F-35 C2D2", "11111 Appn M infais", "Procurement", "Navy 1506 01 0204146N", "Line Item Name", "0147 Joint Strike Fighter CV", "Navy 1804 01 0204146N", "1B1B Ship Operations (Shared)", "5346 F-35 Squadrons, Air Force"], ["Air Force 3010 01 0207142F .-", "ATA000 F-35"]])
pdf(SAR / "FY_2019_SARS/CVN_78_SAR_Dec_2019_2026-12-19.pdf", [["Track to Budget", "Navy 1611 02 0204112N", "2001 Carrier Replacement Program (Shared)", "2004 CVN 81", "Navy 1319 04 0604112N", "3179 CVN 79 Total Ship Integration", "3108 CVN 80 Total Ship Integration"]])
pdf(B / "11-Budget-Justification/SCN_2027.pdf", [["FY 2013 CVN 79 VARIOUS C/FFP", "FY 2018 CVN 80 VARIOUS C/FFP"], ["FY 2013 CVN 79 HII C/FPI", "CVN 79 FY 2018 note"]])
def p1(pb, rows):
    w = openpyxl.Workbook(); s = w.active; s.append(["Account", "Account Title", "Organization", "Budget Activity", "Budget Activity Title", "Line Number", "Budget Line Item", "Budget Line Item (BLI) Title", "Cost Type Title", "Add/Non-Add", f"FY {pb} Request Quantity", f"FY {pb} Request Amount"])
    for r in rows: s.append(r)
    p = B / f"11-Budget-Justification/FY{pb}/p1_display.xlsx"; p.parent.mkdir(parents=True, exist_ok=True); w.save(p)
row = lambda a, ba, bt, li, t, v, k="Weapon System Cost", add="Add": [a, "x", a[-1], ba, bt, "1", li, t, k, add, 1, v]
for pb in (2013, 2024, 2025, 2026):
    p1(pb, [row("1506N", "01", "Combat aircraft", "0147", "Joint Strike Fighter CV", 6000), row("1506N", "01", "Combat aircraft", "0147", "Joint Strike Fighter CV", 999, "C (FY 2025 for FY 2026) (M)", "Non-Add"), row("1506N", "01", "Combat aircraft", "0145", "F/A-18", 4000), row("1506N", "05", "Modification", "0500", "F/A-18 mods", 9000), row("3010F", "01", "Combat aircraft", "ATA000", "F-35", 5000), row("3010F", "01", "Combat aircraft", "F15E", "F-15", 5000),
            row("1611N", "02", "Other warships", "2001", "Carrier Replacement Program", 700, "Full Funding" if pb == 2013 else "Completion PY Shipbuild for FY 2013"), row("1611N", "02", "Other warships", "2001", "Carrier Replacement Program", 800, "Subsequent Full Funding for FY 2018"), row("1611N", "02", "Other warships", "2122", "DDG-51", 3000), row("1804N", "01", "Operating forces", "1B1B", "Ship Operations", 90000)])
BC = ["federal_account_symbol", "treasury_account_symbol", "submission_period", "beginning_period_of_availability", "ending_period_of_availability", "program_activity_code", "program_activity_reporting_key", "program_activity_name", "object_class_code", "direct_or_reimbursable_funding_source", "obligations_incurred", "obligations_undelivered_orders_unpaid_total", "obligations_undelivered_orders_unpaid_total_FYB"]
def b(fa, y0, y1, fy, code, park, act, obl, und, opn): return [fa, f"{fa[:3]}-{y0}/{y1}-{fa[4:]}-000", f"FY{fy}P12", y0, y1, code, park, act, "31.0", "D", obl, und, opn]
put("accounts/file_b/fiscal_year=2025/a.parquet", BC, [b("017-1506", 2025, 2027, 2025, "0001", None, "COMBAT AIRCRAFT", 10e9, 5000001.25, 0), b("017-1506", 2025, 2027, 2025, "0005", None, "MODIFICATION", 9e9, 7000002.5, 0), b("057-3010", 2025, 2027, 2025, "0001", None, "COMBAT AIRCRAFT", 8e9, 3e6, 0), b("017-1804", 2025, 2025, 2025, "0001", None, "OPERATING FORCES", 80e9, 1e6, 0),
    b("017-1611", 2013, 2024, 2025, "0002", None, "OTHER WARSHIPS", 40e6, 2e6 + .5, 0), b("017-1611", 2024, 2028, 2025, "0002", None, "OTHER WARSHIPS", 3e9, 9e6, 0), b("017-1319", 2025, 2026, 2025, "0007", None, "OPERATIONAL SYSTEMS", 1e9, 1e6, 0)])
put("accounts/file_b/fiscal_year=2026/a.parquet", BC, [b("017-1506", 2025, 2027, 2026, None, "KEYA", None, 6e9, 1, 5000001.25), b("017-1506", 2025, 2027, 2026, None, "KEYB", None, 9e9, 1, 7000002.5), b("017-1506", 2026, 2028, 2026, None, "KEYA", None, 5e9, 1, 0), b("017-1506", 2026, 2028, 2026, None, "KEYZ", None, 2e9, 1, 777e6), b("017-1611", 2013, 2024, 2026, None, "KEYW", None, 10e6, 1, 2e6 + .5)])
AC = ["award_id_piid", "federal_action_obligation", "dod_acquisition_program_code", "dod_acquisition_program_description", "treasury_accounts_funding_this_award", "program_activities_funding_this_award", "solicitation_identifier", "awarding_office_code"]
A = [[f"N0001923C{i:04d}", 10e6, "198", "F-35", "017-2025/2027-1506-000", "0001: COMBAT AIRCRAFT", f"N0001922R{i:04d}", "N00019"] for i in range(20)] + [[f"N0001923C{1000 + i}", 10e6, "555", "F/A-18", "017-2025/2027-1506-000", "0001: COMBAT AIRCRAFT" if i < 10 else "0005: MODIFICATION", None, "N68335"] for i in range(20)]
A += [["N0001923C2000", 50e6, "198", "F-35", "017-2025/2025-1804-000", "0001: OPERATING FORCES", "N0001922R2000", "N00019"], ["N0001923C2001", 5e6, "198", "F-35", None, None, None, "N00019"]]
put("contracts/vintage=2026-12-06/fy=2025/a.parquet", AC, A)
(T / "follow").mkdir(); (T / "follow/f-35.json").write_text(json.dumps({"names": ["F-35"], "part_of": {}, "contracts": {a[0]: {} for a in A if a[3] == "F-35"}})); (T / "follow/cvn-79.json").write_text(json.dumps({"names": ["CVN 79"], "part_of": {"223": "CVN 78"}, "contracts": {}}))
S = B / "_raw/04-Reference-Data/SAM-gov/Contract-Opportunities/ContractOpportunitiesFullCSV_2026-12-19.csv"; S.parent.mkdir(parents=True)
S.write_text('NoticeId,Title,Sol#,Type,AwardNumber,PostedDate\n1,"Fifth generation tooling",N00019-22-R-0003,Solicitation,,2022-05-01\n2,"Lawn care",N00019-22-R-9999,Solicitation,,2022-05-01\n3,"F-35 day",N00019-22-R-0004,Notice,,2022-05-01\n')
r = X.Line({"names": ["F-35"]}).run(); s = json.loads((T / "line/f-35.json").read_text()); t = "\n".join(c["text"] for c in r["cards"]); el = {(e["dept"], e["main"], e["ba"], e["li"]) for e in s["elements"]}; f = {(x["account"], x["activity"]): x["wide"] for x in s["filters"]}
ok("the elements come out of the SAR, line by line, also with noise behind a heading", {("017", "1319", "07", "2936"), ("017", "1506", "01", "0147"), ("057", "3010", "01", "ATA000")} <= el, el)
ok("a scan error and an item under a lost heading are not elements", not any(e[3] in ("11111", "5346") for e in el), el)
ok("the paper teaches the other name: the line Joint Strike Fighter is the F-35", any("$6.000 million of $10.000 million" in l for l in t.splitlines()), t[:2500]); ok("Non-Add rows are not added", "$6.999" not in t)
ok("an account that lets everything through is no filter", f[("017-1506", "01")] is False and f.get(("017-1804", "01"), True) is True and "Operating" not in "".join(l for l in t.splitlines() if l.startswith("- File B")), f)
ok("File B is cut to the activity", "$10,000.000 million obligated in FY2025, 53 percent of the whole account" in t, [l for l in t.splitlines() if "File B" in l])
ok("a new activity key is read back into its number by the opening balance", s["keys"].get("017-1506|KEYA", [0])[0] == "0001" and "$11,000.000 million obligated in FY2026" in t, s["keys"]); ok("a key that fits nothing stays unread, and is said", "017-1506|KEYZ" not in s["keys"] and any("could not be read back" in x["what"] for x in s["finds"]), s["finds"])
z = s["score"]; ok("each filter is judged by contracts on record", round(z["account"]["right"] / 1e6) == 200 and round(z["account"]["wrong"] / 1e6) == 200 and round(z["account and budget activity"]["wrong"] / 1e6) == 100, z)
o = z["account, budget activity and buying office"]; ok("with the buying office nothing wrong is left, judged on the half it did not learn from", o["wrong"] == 0 and 0 < o["right"] < 200e6 and "buying office" in s["best"], (o, s["best"]))
ok("money outside the line of accounting is a question", any("N0001923C2000" in x["what"] and "017-1804" in x["what"] for x in s["finds"]) and r["asks"]); ok("the blind part is said", "names an account for 98 percent" in t, t[-900:])
ok("a notice that does not name the program is found by its solicitation number", "Fifth generation tooling" in t and "Lawn" not in t and "F-35 day" not in t)
c = X.Line({"names": ["CVN 79"]}); X_ = r; import kh_case
kh_case.shelf = lambda names: [B / "11-Budget-Justification/SCN_2027.pdf"]; r = c.run(); s = json.loads((T / "line/cvn-79.json").read_text()); t = "\n".join(x["text"] for x in r["cards"]); el = {e["li"] for e in s["elements"]}
ok("one ship of a class: its own items and those of the class, not those of a sister", {"2001", "3179"} <= el and not el & {"2004", "3108"}, el); ok("its program year is read out of the budget book", s["py"] == 2013, s["py"])
ok("only the money of its year is left", "money of FY2013): $40.000 million obligated in FY2025" in t and "$10.000 million obligated in FY2026" in t and "3,000.000 million obligated" not in t, [l for l in t.splitlines() if "File B" in l]); ok("the neighbours are named, so nobody takes the ceiling for a cost", "DDG-51 $3.000 million" in t and "ceiling" in t)
ok("the part of a line for another year is not its money", "$0.700 million of $4.500 million" in t, [l for l in t.splitlines() if "P-1" in l])
W_ = json.loads((T / "line/filters.json").read_text()); ok("the score is kept for all programs", "f-35" in W_["account"], W_)
r = X.Line({"names": ["XYZ 9"]}).run(); ok("a program without papers: no filter, but a search for them", not r["cards"] and any("track to budget" in a for a in r["asks"]) and r["text"].startswith("XYZ 9: 0"), r)
subs = {"subjects": [{"names": ["F-35"]}, {"names": ["CVN 79"]}, {"names": ["XYZ 9"]}]}; ok("nothing new: it rests", X.patrol(subs).get("rest"))
pdf(SAR / "FY_2020_SARS/F-35_SAR_Dec_2020_2026-12-28.pdf", [["Track to Budget", "Navy 1506 05 0204146N", "0593 F-35 CV Series"]]); p = X.patrol(subs); ok("a new paper wakes it, and brings a new element", p.get("id") == "f-35" and "0593" in {e["li"] for e in json.loads((T / "line/f-35.json").read_text())["elements"]}, p.get("text"))
v = V.lines(T / "line"); ok("the page gets it without a database", {x["name"] for x in v} == {"F-35", "CVN 79", "XYZ 9"} and any("money of FY2013" in y for x in v for y in x["filters"]), v)
q = subprocess.run([sys.executable, str(HERE / "kh_line.py"), "card", "F-35"], capture_output=True, text=True, env=os.environ); ok("any agent can read the card", "Track to Budget" in q.stdout and "Not in public papers: cost center" in q.stdout, q.stderr[-300:])
src = (HERE / "kh_line.py").read_text(); ok("no program stands in the code", not __import__("re").search(r"\b(198|223|0147|ATA000|2013)\b", src))
print(f"{N - F} of {N} pass"); sys.exit(bool(F))
