#!/usr/bin/env python3
"""test_raw.py - papers that are downloaded and not searchable, the budget workbooks and the SF 133. Needs the agent-server venv.  python3 test_raw.py"""
import json, os, sys, tempfile, time, zipfile
from pathlib import Path
from xml.sax.saxutils import escape
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); T = Path(tempfile.mkdtemp(prefix="khraw-")); B = T / "bank"
os.environ.update(KH_AI_DATA=str(T), KH_BANK=str(B), KH_ANCHORS=str(T / "a.json"), KH_WAREHOUSE=str(T / "w"), KH_SF133=str(T / "sf/sf133_lines.parquet"), KH_TABLES_STATE=str(T / "st.json"), AGENT_SENTINEL_DIR=str(T / "s"))
import duckdb, fitz, kh_atlas, kh_lab, kh_raw as R, kh_tables as K
N = F = 0
def ok(what, v, more=""):
    global N, F; N += 1; F += not v; print(f"{'ok  ' if v else 'FAIL'} {what} {'' if v else more}")
def xlsx(p, rows):
    p.parent.mkdir(parents=True, exist_ok=True); c = lambda i, n, v: "" if v is None else f'<c r="{chr(65 + i)}{n}"><v>{v}</v></c>' if isinstance(v, (int, float)) else f'<c r="{chr(65 + i)}{n}" t="inlineStr"><is><t>{escape(v)}</t></is></c>'
    with zipfile.ZipFile(p, "w") as z: z.writestr("xl/worksheets/sheet1.xml", '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>' + "".join(f'<row r="{n}">{"".join(c(i, n, v) for i, v in enumerate(r))}</row>' for n, r in enumerate(rows, 1)) + "</sheetData></worksheet>")
def pdf(p, pages):
    p.parent.mkdir(parents=True, exist_ok=True); d = fitz.open()
    for t in pages: d.new_page().insert_textbox((40, 40, 560, 800), t, fontsize=9)
    d.save(p)
H = ["Account", "Budget Line Item", "Budget Line Item (BLI) Title", "Cost Type Title", "Add/ Non-Add", "FY 2026 Quantity Total", "FY 2026 Disc", "FY 2026 PL 119-21", "FY 2026 Total", "FY 2027 Quantity", "FY 2027 Request"]
Y = "11-Budget-Justification/_Archive/FY2027/_Year-Level"
xlsx(B / Y / "p1_display_2026-08-23.xlsx", [["Total of Displayed Rows", 1], H, ["1506N", "0147", "Joint Strike Fighter CV", "Weapon System Cost", "Add", 10, 900, 100, 1000, 20, 2000], ["1506N", "0147", "Joint Strike Fighter CV", "Less: Advance Procurement (PY)", "Add", 0, -50, 0, -50, 0, -100],
    ["1506N", "0147", "Joint Strike Fighter CV", "Advance Procurement (CY)", "Add", 0, 30, 0, 30, 0, 40], ["1506N", "0147", "Joint Strike Fighter CV", "C (FY 2027 for FY 2028) (M)", "Add", 0, 30, 0, 30, 0, 40], ["3010F", "ATA000", "F-35", "Weapon System Cost", "Add", 5, 500, 0, 500, 6, 700],
    ["3010F", "ATA000", "F-35", "Weapon System Cost (MEMO NON ADD)", "Add", 5, 500, 0, 500, 6, 700], ["3010F", "X", "Joint Strike Missile", "Weapon System Cost", "Add", 1, 9, 0, 9, 1, 9], ["3010F", "ATA000", "F-35", "x", "Non-Add", 1, 77, 0, 77, 1, 77]])
xlsx(B / "11-Budget-Justification/_Archive/FY2027/_Year-Level/r1_display.xlsx", [["Account", "PE / BLI", "Program Element / Budget Line Item (BLI) Title", "Include In TOA", "FY 2026 Total", "FY 2027 Total"], ["3600F", "0604840F", "F-35 C2D2", "Y", 300, 400], ["3600F", "0604840F", "F-35 C2D2", "N", 300, 400]])
A = [{"name": "F-35", "pb": 2027, "ex": "p1", "fy": 2027, "thousand": 2640}, {"name": "F-35", "pb": 2027, "ex": "r1", "fy": 2027, "thousand": 400}]; (T / "a.json").write_text(json.dumps({"anchors": [], "budget": A}))
SARF = B / "_raw/10-Congressional-Direction/Mandated-Reports/Selected-Acquisition-Reports"
body = "F-35 program unit cost report. " + "The F-35 average procurement unit cost is $80.5 million in base year 2012 dollars. " * 5
pdf(SARF / "F-35_MSAR_DEC_2023.pdf", ["Cover page with nothing to say. " * 12, body, "Distribution list " * 20]); pdf(SARF / "AIM-120_MSAR_DEC_2023.pdf", [body.replace("F-35", "AIM-120")]); pdf(B / "_raw/08-CRS/R48304_F-35_2025.pdf", [body]); pdf(B / "08-CRS/R48304_F-35_2025.pdf", [body])
pdf(B / "_raw/11-Budget-Justification/FY2027/04_Air-Force/30_Procurement/FY2027_PB_AF_PROC_Aircraft-Vol1.pdf", ["C-130 exhibit P-40 $5.1 million " * 12, "Exhibit P-40 F-35 total $5,469.884 million " * 8])
q = {"names": ["F-35", "Joint Strike Fighter"], "short": ["JSF"], "words": ["average procurement unit cost"], "kinds": {"jproc": "30_Procurement.*aircraft"}}; o = R.ask(q); t = "\n".join(c["text"] for c in o["cards"]); ref = [p["ref"] for p in o["pages"]]
ok("budget lines are added once: no memo, no subtotal beside its parts, no other weapon", "requests $2.640 million for FY2027, 26 units" in t and "Missile" not in t, t); ok("last year comes from its total column", "shows for the year before the request $1.480 million for FY2026" in t, t); ok("each line has its account", "account 017-1506" in t and "account 057-3010" in t); ok("development too, without the rows that are not in the total", "requests $0.400 million for FY2027" in t)
ok("known budget totals are checked", o["lines_proof"]["state"] == "proven", o["lines_proof"]); ok("raw papers named after the subject are opened, only the pages with amounts", any("F-35_MSAR" in r and r.endswith("page 2") for r in ref) and not any("page 1" in r and "MSAR" in r for r in ref) and not any("AIM-120" in r for r in ref), ref)
ok("a paper the library has already is left to the search", not any("R48304" in r for r in ref), ref); ok("in a budget book only the pages that name it", [r for r in ref if "Aircraft-Vol1" in r] and all(r.endswith("page 2") for r in ref if "Aircraft-Vol1" in r), ref)
(T / "a.json").write_text(json.dumps({"anchors": [], "budget": [{**A[0], "thousand": 9}]})); x = R.ask(q); ok("a wrong known total: no line is used, and it is said", not x["cards"] and not x["asked"] and any("known totals wrong" in n for n in x["notes"]), x["notes"]); (T / "a.json").write_text(json.dumps({"anchors": [], "budget": A}))
(SARF / "F-35_broken_2024.pdf").write_text("no pdf"); ok("a broken paper stops nothing", len(R.ask(q)["pages"]) == len(ref))

D = duckdb.connect(); M = ["oct", "nov", "dec", "jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep"]; (T / "sf").mkdir()
S = lambda y, a, l, v, alloc=None, fin="NON-FINANCING ACCOUNTS", upto=12: [y, a[:3].lstrip("0"), a[4:], alloc, l, a, fin] + [v * i / upto if i <= upto and i > 1 else None for i in range(1, 13)]
D.execute("CREATE TABLE s (fiscal_year INT, agency_code VARCHAR, account_code VARCHAR, allocation_code VARCHAR, line_no VARCHAR, tafs VARCHAR, financing VARCHAR, " + ", ".join(f"{m} DOUBLE" for m in M) + ")")
rows = [S(2024, "017-1506", "2190", 6e9), S(2024, "017-1506", "2190", 1e9), S(2024, "017-1506", "2500", 9e9), S(2024, "017-1506", "2490", 2e9), S(2025, "017-1506", "2190", 5e9, upto=6), S(2024, "017-1506", "2190", 3e9, alloc="097"), S(2024, "017-1506", "2190", 3e9, fin="FINANCING ACCOUNTS"), S(2024, "021-2020", "2190", 1e9)]
D.executemany(f"INSERT INTO s VALUES ({', '.join('?' * 19)})", rows); D.execute(f"COPY s TO '{K.SF133}' (FORMAT parquet)")
def put(p, sql): (T / "w" / p).parent.mkdir(parents=True, exist_ok=True); D.execute(f"COPY ({sql}) TO '{T / 'w' / p}' (FORMAT parquet)")
put("contracts/vintage=2026-12-06/fy=2024/a.parquet", "SELECT 'N0001923C0003' award_id_piid, 5e6 federal_action_obligation, 2024 action_date_fiscal_year, 'LM' recipient_name, '198' dod_acquisition_program_code, 'F-35' dod_acquisition_program_description, 'X' transaction_description, '017-1506' federal_accounts_funding_this_award")
put("accounts/file_a/fiscal_year=2024/a.parquet", "SELECT '017-1506' federal_account_symbol, 'FY2024P12' submission_period, 7.5e9 obligations_incurred, 9e9 total_budgetary_resources")
o = K.ask({"names": ["F-35"], "accounts": ["017-1506"]}); t = "\n".join(c["text"] for c in o["cards"])
ok("SF 133: lines of one account are added, others stay out", "SF 133, account 017-1506, FY2024 through Sep: new obligations (line 2190) $7,000.000 million" in t and "021-2020" not in t, t); ok("an open year says how far it goes", "FY2025 through Mar: new obligations (line 2190) $5,000.000 million" in t, t)
ok("SF 133 and File A stand side by side, the gap is named", o["sf_tie"]["compared"] == 1 and "a difference of $-500.000 million" in t.replace("-$500", "$-500"), (o.get("sf_tie"), t[-600:])); ok("it says that it is a public copy", "public copy" in t)

L = kh_lab.Lab(T / "f", T / "ws", T / "r", None, None, None, lambda b: {"claims": []} if b["mode"] == "claims" else {"results": [{"source": "08-CRS/a.pdf", "chunk": 1, "text": "The F-35 cost $1.5 billion."}]}, None, lambda: [], lambda: {"raw": [], "live": []}, home=T / "lab", builtin=HERE / "solutions.json")
seen = []
def model(role, m, effort=None):
    s = m[0]["content"]; u = m[1]["content"]; seen.append(u)
    if "lead a search" in s: return {"model": role, "seconds": 1, "text": '{"queries": []}'}
    fs = [{"passage": u.split("] _raw/10")[0].rsplit("[", 1)[1], "fact": "The F-35 average procurement unit cost is $80.5 million in base year 2012 dollars.", "subject": "F-35 APUC", "period": "2023", "value": "$80.5 million", "quote": "average procurement unit cost is $80.5 million in base year 2012 dollars"}] if "] _raw/10" in u and "You read passages" in s else []
    return {"model": role, "seconds": 1, "text": json.dumps({"more": [], "facts": fs, "disputed": []})}
L.model = L.model_fn = model; L.names_fn = lambda: ["08-CRS/a.pdf"]; L.atlas = kh_atlas.Atlas(T / "lab"); L.tables_fn = K.ask; L.raw_fn = R.ask
s = L.mem[L.start({"mission": "solve", "rounds": 2, "params": {"solution": "weapon-cost-f35"}})["id"]]
for _ in range(600):
    if s["status"] != "running": break
    time.sleep(.05)
led = [f for f in s["ctx"]["ledger"] if f.get("round")]; has = {k: sum(k in f["ref"] for f in led) for k in ("p1_display", "r1_display", "SF-133", "contracts_full", "MSAR")}
ok("one mission ends with facts from the budget, the SAR, the SF 133 and the contracts", s["status"] in ("done", "waiting") and all(has.values()), (s["status"], s["why"], has, [e["text"] for e in s["events"]][-6:])); ok("no false contradiction between them", not s["ctx"]["breaks"], s["ctx"]["breaks"])
ok("the SAR counts as downloaded, no longer as missing", next(r["state"] for r in s["ctx"]["aware"]["records"] if r["id"] == "sar") == "raw", s["ctx"]["aware"]["records"])
b = next((b for b in ("report",) if hasattr(L, "_report")), None); L._report(s); ok("the report puts the years side by side", "From budget to contract to ledger" in s["result"] and "SF 133 against File A" in s["result"] and "| FY2024 | none found | none found | $5.0 million |" in s["result"], s["result"][-2500:])
ok("it reads once a mission", len([e for e in s["events"] if "budget workbooks added" in e["text"]]) == 1)
print(f"{N - F} of {N} pass"); sys.exit(bool(F))
