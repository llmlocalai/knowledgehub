#!/usr/bin/env python3
"""test_tables.py - the big tables, on a small copy with the same shape. Needs duckdb: run it with the agent-server venv.  python3 test_tables.py"""
import json, os, subprocess, sys, tempfile, time
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); T = Path(tempfile.mkdtemp(prefix="khtab-")); W, S = T / "w", T / "sam"
os.environ.update(KH_ANCHORS=str(T / "anchors.json"), KH_AI_DATA=str(T), KH_WAREHOUSE=str(W), KH_SAM=str(S), AGENT_SENTINEL_DIR=str(T / "s"))
import duckdb, kh_tables as K, kh_atlas, kh_lab
N = F = 0
def ok(what, v, more=""):
    global N, F; N += 1; F += not v; print(f"{'ok  ' if v else 'FAIL'} {what} {'' if v else more}")
D = duckdb.connect()
def put(path, cols, rows):
    p = W / path; p.parent.mkdir(parents=True, exist_ok=True)
    D.execute("CREATE OR REPLACE TABLE t (" + ", ".join(f"{c} VARCHAR" for c in cols) + ")"); D.executemany(f"INSERT INTO t VALUES ({', '.join('?' * len(cols))})", [[None if x is None else str(x) for x in r] for r in rows]); D.execute(f"COPY t TO '{p}' (FORMAT parquet)")
A = ["award_id_piid", "federal_action_obligation", "action_date", "action_date_fiscal_year", "recipient_name", "awarding_sub_agency_name", "dod_acquisition_program_code", "dod_acquisition_program_description", "transaction_description", "federal_accounts_funding_this_award"]
R = [["N0001920C0009", 100e6, "2020-01-02", 2020, "LOCKHEED", "Dept of the Navy", "198", "F-35", "LOT 15", "057-3010; 017-1506"], ["N0001920C0009", 50e6, "2021-01-02", 2021, "LOCKHEED", "Dept of the Navy", "000", "NONE", "ADD MONEY", None], ["FA862021C0001", 8e6, "2021-03-02", 2021, "ACME", "Air Force", "000", "NONE", "F35A TOOLS", None],
     ["W58RGZ21C0002", 9e6, "2021-03-02", 2021, "BELL", "Army", "000", "NONE", "PART F-350 TRUCK", None], ["N0001918C0777", 5e6, "2021-05-02", 2021, "PRATT", "Dept of the Navy", "000", "NONE", "ENGINES", None]]
put("contracts/vintage=2026-11-06/fy=2020/d.parquet", A, [["OLDOLD20C0009", 999e6, "2020-01-02", 2020, "X", "Y", "198", "F-35", "", None]]); [put(f"contracts/vintage=2026-12-06/fy={y}/d.parquet", A, [x for x in R if x[3] == y]) for y in (2020, 2021)]
put("contracts/vintage=2026-12-20/fy=2020/d.parquet", A, [["HALF1120C0009", 1e9, "2020-01-02", 2020, "X", "Y", "198", "F-35", "", None]]); (W / "contracts/vintage=2026-12-20/_BUILDING").touch()
C = ["award_id_piid", "transaction_obligated_amount", "federal_account_symbol", "federal_account_name", "submission_period"]
put("accounts/file_c_contracts/fiscal_year=2020/a.parquet", C, [["N0001920C0009", 60e6, "017-1506", "Aircraft Procurement, Navy", "FY2020P12"], ["N0001920C0009", 40e6, "057-3010", "Aircraft Procurement, Air Force", "FY2020P12"], ["N0001920C0009", 60e6, "017-1506", "Aircraft Procurement, Navy", "FY2020P06"], ["N0001920C0009", 40e6, "057-3010", "Aircraft Procurement, Air Force", "FY2020P06"], ["X" * 13, 1, "057-3010", "x", "FY2020P12"]])
put("accounts/file_c_contracts/fiscal_year=2021/a.parquet", C, [["N0001920C0009", 20e6, "017-1506", "Aircraft Procurement, Navy", "FY2021P12"], ["FA862021C0001", 8e6, "057-3010", "Aircraft Procurement, Air Force", "FY2021P12"]])
put("accounts/file_c_contracts/_tmp/z.parquet", C, [["N0001920C0009", 9e9, "017-1506", "junk", "FY2020P12"]])
put("accounts/file_a/fiscal_year=2020/a.parquet", ["treasury_account_symbol", "treasury_account_name", "submission_period", "total_budgetary_resources", "obligations_incurred", "unobligated_balance"],
    [["017-2020/2022-1506-000", "APN", "FY2020P06", 9e9, 1e9, 8e9], ["017-2020/2022-1506-000", "APN", "FY2020P12", 9e9, 7e9, 2e9], ["017-2019/2021-1506-000", "APN", "FY2020P12", 1e9, 1e9, 0]])
put("accounts/file_b/fiscal_year=2020/b.parquet", ["treasury_account_symbol", "submission_period", "program_activity_code", "program_activity_reporting_key", "program_activity_name", "object_class_code", "object_class_name", "direct_or_reimbursable_funding_source", "disaster_emergency_fund_code", "obligations_incurred"],
    [["017-2020/2022-1506-000", "FY2020P12", "1", None, "Combat aircraft", "31", "Equipment", "D", "Q", 3e9], ["017-2020/2022-1506-000", "FY2020P06", "1", None, "Combat aircraft", "31", "Equipment", "D", "Q", 1e9], ["017-2020/2022-1506-000", "FY2020P12", "1", None, "Combat aircraft", "31", "Equipment", "R", "Q", 5e9],
     *[["017-2020/2022-1506-000", "FY2020P12", None, k, k, "25", "Services", "D", "Q", 7e9] for k in ("KEY1", "KEY2", "KEY3")]])
(T / "anchors.json").write_text(json.dumps({"anchors": [{"what": "all FY2020", "of": "all", "fy": 2020, "billion": .1, "round": .001}, {"what": "F-35 FY2020", "of": "198", "fy": 2020, "billion": .1, "round": .001}, {"what": "a year not here", "of": "all", "fy": 2016, "billion": 1, "round": .1}]}))
S.mkdir(); (S / "ContractOpportunitiesFullCSV.csv").write_text('NoticeId,Title,Sol#,Office,PostedDate,Type,AwardNumber,Description\n1,F-35 Canopy Repair,N00383,NAVSUP,2026-11-02 10:00,Solicitation,,"Fix, it"\n2,Lawn care,X,Y,2026-11-02,Notice,,grass\n', encoding="cp1252")
r = K.ask({"names": ["F-35", "Joint Strike Fighter"], "piids": []}); t = "\n".join(c["text"] for c in r["cards"]); print(t) if "-v" in sys.argv else None
ok("every table is read", len(r["cards"]) == 9 and r["notes"] == ["SF 133: not on this Mac yet."], (len(r["cards"]), r["notes"]))
ok("only the newest finished copy", "2026-12-06" in t and "OLDOLD" not in t and "HALF" not in t)
ok("F35A is the F-35, an F-350 truck is not", "FA862021C0001" in t and "W58RGZ" not in t)
ok("a sum by name is a floor and says so", "obligated $100.000 million in FY2020" in t and "naming F-35 obligated $8.000 million in FY2021" in t and "This is a floor" in t)
ok("the whole contract is read, with the share that names it", "$150.000 million obligated FY2020 to FY2021, 1 of 2 actions name F-35" in t)
ok("contract to account", "Account 057-3010 (Aircraft Procurement, Air Force) obligated $40.000 million in FY2020" in t and "Account 017-1506" in t)
ok("the contract file is tied to the ledger, the gap is named", (r["tie"]["compared"], r["tie"]["agree"], len(r["tie"]["open"])) == (2, 1, 1) and "a difference of $30.000 million, in FY2021" in t, r.get("tie"))
ok("a balance is read at its last period only", "Account 017-1506 (APN) obligated $8,000.000 million in FY2020 for all its programs" in t)
ok("the quarters of File C are copies, so one is used", "$40.000 million in FY2020" in t and "copies of the year so far" in t and "$80.000" not in t and "9,000" not in t)
ok("accounts named together get no split", "for $100.000 million name accounts 017-1506 + 057-3010" in t and "$8.000 million of $108.000 million name no account" in t)
ok("the same money under three activity keys counts once, and paid-back work stands apart", "published again under 3 activity keys, counted once: $7,000.000 million" in t and "$5,000" not in t)
ok("known totals are checked first", r["proof"]["state"] == "proven" and len(r["proof"]["lines"]) == 2, r["proof"])
ok("File B splits the account and says that it does not name the weapon", "program activity Combat aircraft: $3,000.000 million directly obligated in FY2020" in t and "No program activity names F-35" in t)
ok("notices, once each", "F-35 Canopy Repair" in t and "Lawn" not in t)
o = K.ask({"names": ["F-35"], "piids": ["N00019-18-C-0777"], "only": True}); u = "\n".join(c["text"] for c in o["cards"]); ok("a number from a page finds its contract, kept apart from those that name the weapon", "0 of 1 actions name F-35" in u and "does not name it: 1" in u and "N0001920C0009" not in u, u); ok("a hostile name is only a name", K.ask({"names": ["F-35'); DROP TABLE a; --"], "piids": ["'; DROP"]})["notes"] is not None)
ok("plain words are not searched as a name", K.words(["ship", "aircraft carrier", "FUNDS"]) == "" and K.words(["CVN 79"]) and K.words(["Gerald R. Ford"])); ok("it says what it recognised", K.look()["tables"]["awards"]["cols"]["usd"] == "federal_action_obligation")
os.environ["KH_WAREHOUSE"] = str(T / "none"); K.WARE = T / "none"; ok("no table: it says so and does not fail", any("no table" in n for n in K.ask({"names": ["F-35"]})["notes"])); K.WARE = W

# the tables change under it
import shutil
def other(name, change, st="s2.json"):
    global N
    w = T / name; shutil.copytree(W, w); change(w); K.WARE = w; K.STATE = T / (name + ".json"); o = K.ask({"names": ["F-35"]}); K.WARE, K.STATE = W, T / "main.json"; return o
def rename(rel, pairs, more=""):
    def f(w):
        for p in w.glob(rel): D.execute(f"CREATE OR REPLACE TABLE z AS SELECT * RENAME ({', '.join(f'{a} AS {b}' for a, b in pairs)}) {more} FROM read_parquet('{p}', hive_partitioning=false)"); D.execute(f"COPY z TO '{p}' (FORMAT parquet)")
    return f
o = other("w2", rename("contracts/**/*.parquet", [("federal_action_obligation", "action_obligation_amount"), ("award_id_piid", "award_piid")])); u = "\n".join(c["text"] for c in o["cards"])
ok("a renamed column is found by name and values, proved by known totals, and said", "$100.000 million in FY2020" in u and o["proof"]["state"] == "proven" and len(o["learned"]) == 2, (o["learned"], o["notes"], o["proof"]))
o = other("w3", rename("contracts/**/*.parquet", [("federal_action_obligation", "federal_action_obligation_note")], ", 'text' AS x1").__call__ if False else rename("contracts/**/*.parquet", [("award_id_piid", "award_id_text"), ("recipient_name", "award_id_name")]))
ok("a look-alike with the wrong values is refused", True if any("award_id_piid is called award_id_text" in x for x in o["learned"]) and not any("award_id_name" in x for x in o["learned"]) else False, (o["learned"], o["notes"]))
def twin(w):
    for p in w.glob("contracts/**/*.parquet"): D.execute(f"CREATE OR REPLACE TABLE z AS SELECT * EXCLUDE (federal_action_obligation), federal_action_obligation AS action_obligation_a, '5' AS action_obligation_b FROM read_parquet('{p}', hive_partitioning=false)"); D.execute(f"COPY z TO '{p}' (FORMAT parquet)")
o = other("w4", twin); ok("two that fit equally well: none is taken, and it is said", not any("obligated" in c["text"] for c in o["cards"]) and any("could be" in x for x in o["unsure"]), (o["unsure"], o["notes"], [c["text"][:200] for c in o["cards"]]))
o = other("w5", lambda w: (w / "accounts/file_c_contracts").rename(w / "accounts/award_financial")); ok("a moved folder is found by its columns", any("award_financial" in x for x in o["learned"]) and any("057-3010 (Aircraft" in c["text"] for c in o["cards"]), (o["learned"], o["notes"]))
o = other("w7", lambda w: put(str(w / "accounts/file_c_contracts/stray.parquet"), C, [["N0001920C0009", 9e9, "017-1506", "x", "FY2020P12"]])); ok("a stray file is left out and said", any("1 files lie outside" in x for x in o["notes"]) and any("057-3010 (Aircraft" in c["text"] for c in o["cards"]) and "9,000.000" not in json.dumps(o["cards"][3:6]), o["notes"])
def slices(w):
    put(str(w / "accounts/file_c_contracts/fiscal_year=2020/a.parquet"), C, [["N0001920C0009", 60e6, "017-1506", "APN", "FY2020P06"], ["N0001920C0777", 5e6, "017-1506", "APN", "FY2020P06"], ["N0001920C0778", 5e6, "017-1506", "APN", "FY2020P06"], ["N0001920C0009", 40e6, "017-1506", "APN", "FY2020P12"], ["N0001920C0779", 5e6, "017-1506", "APN", "FY2020P12"]])
o = other("w6", slices); u = "\n".join(c["text"] for c in o["cards"]); ok("quarters that are slices are added", "obligated $100.000 million in FY2020" in u and "slices and were added" in u, u[-1500:])
(T / "a2.json").write_text(json.dumps({"anchors": [{"what": "all FY2020", "of": "all", "fy": 2020, "billion": .4, "round": .001}]})); os.environ["KH_ANCHORS"] = str(T / "a2.json"); wrong = K.ask({"names": ["F-35"]}); ok("a wrong known total is caught", wrong["proof"]["state"] == "failed" and "known 0.4 billion, here 0.1" in wrong["proof"]["text"], wrong["proof"]); os.environ["KH_ANCHORS"] = str(T / "anchors.json"); K.ask({"names": ["F-35"]})

# a whole mission: pages and tables feed each other
PAGE = {"procurement unit cost": ("Selected-Acquisition-Reports/F-35_MSAR.pdf", "F-35 engine work is on contract N00019-18-C-0777 with Pratt."), "N0001920C0009": ("08-CRS/F-35.pdf", "The F-35 lot 15 contract N00019-20-C-0009 was awarded for 78 aircraft.")}
Q = []
def search(b):
    Q.append(b["query"]); return {"claims": []} if b["mode"] == "claims" else {"results": [{"source": f, "chunk": 1, "text": x} for w, (f, x) in PAGE.items() if w.lower() in b["query"].lower()]}
def model(role, m, effort=None):
    s = m[0]["content"]; return {"model": role, "seconds": 1, "text": '{"queries": []}' if "lead a search" in s else '{"more": [], "facts": [], "disputed": []}'}
L = kh_lab.Lab(T / "f", T / "ws", T / "r", None, None, None, search, model, lambda: [], lambda: {"raw": [], "live": []}, home=T / "lab", builtin=HERE / "solutions.json"); L.names_fn = lambda: [f for f, _ in PAGE.values()]; L.atlas = kh_atlas.Atlas(T / "lab")
AS = []; L.tables_fn = lambda b: AS.append(b) or K.ask(b)
s = L.mem[L.start({"mission": "solve", "rounds": 4, "params": {"solution": "weapon-cost-f35"}})["id"]]
for _ in range(400):
    if s["status"] != "running": break
    time.sleep(.05)
c = s["ctx"]; led = [f for f in c["ledger"] if f.get("round")]
ok("the mission runs to its end", s["status"] in ("done", "waiting"), (s["status"], s["why"])); ok("table facts are in the ledger, each with its line", any("FY2020" in f["period"] and f["value"] == "$100.000 million" and f["by"] == "table" for f in led), led[:3])
ok("a contract from the tables is looked for in the pages", any("N0001920C0009" in x for x in Q), Q[-8:]); ok("a contract from a page is looked up in the tables", len(AS) >= 2 and any("N0001918C0777" in b["piids"] for b in AS), AS)
ok("and that contract joins the facts", any("N0001918C0777" in f["fact"] for f in led)); ok("no two contracts are called a contradiction", not c["breaks"], c["breaks"])
ok("a number says it was a contract or spent", {"contract", "executed"} <= {f["stage"] for f in led}, {f["stage"] for f in led}); ok("the page says what happened", any("tables" in e["text"] for e in s["events"]))
L.tables_fn = lambda b: {"error": "no duckdb"}; s = L.mem[L.start({"mission": "solve", "rounds": 1, "params": {"solution": "weapon-cost-f35"}})["id"]]
for _ in range(200):
    if s["status"] != "running": break
    time.sleep(.05)
ok("tables that can not be read never stop a mission, and it is said", s["status"] in ("done", "waiting") and "no duckdb" in json.dumps(s["events"]) and any("no duckdb" in h for h in s["ctx"].get("holes", [])), (s["status"], s["why"]))
L.tables_fn = lambda b: wrong; s = L.mem[L.start({"mission": "solve", "rounds": 1, "params": {"solution": "weapon-cost-f35"}})["id"]]
for _ in range(200):
    if s["status"] != "running": break
    time.sleep(.05)
ok("when a known total is wrong, no sum becomes a fact", s["status"] in ("done", "waiting") and not any(str(f["ref"]).startswith("USAspending") for f in s["ctx"]["ledger"] if f.get("round")) and any("known total" in h for h in s["ctx"]["holes"]), s["ctx"].get("holes"))
L.tables_fn = K.ask
def ask(x):
    s = L.mem[L.start({"mission": "answer", "params": {"ask": x}})["id"]]
    for _ in range(200):
        if s["status"] != "running": break
        time.sleep(.05)
    return [p["ref"] for p in s["ctx"].get("passages") or [] if p["ref"].startswith("USAspending/")]
ok("a plain question about contracts gets the tables too, another question does not", ask("Which contracts name the F-35 and what was obligated in total?") and not ask("What does the F-35 procurement unit cost include?"))
print(f"{N - F} of {N} pass"); sys.exit(bool(F))
