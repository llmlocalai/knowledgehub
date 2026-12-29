#!/usr/bin/env python3
"""test_follow.py - a made-up Defense Department with hidden answers: contracts of three programs, most of them without a program on record. The tracer has to find them,
and must not take the traps. Needs the agent-server venv.  python3 test_follow.py"""
import json, os, random, subprocess, sys, tempfile, time
import os; os.environ["KH_FACTS"] = "ask"      # a person judges here. What code and a second AI judge alone is in test_review.py
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); T = Path(tempfile.mkdtemp(prefix="khtr-")); W, B, H = T / "w", T / "bank", T / "home"
os.environ.update(KH_AI_DATA=str(T), KH_BANK=str(B), KH_WAREHOUSE=str(W), KH_EXTRA=str(T / "extra"), KH_TABLES_STATE=str(T / "st.json"), KH_ANCHORS=str(T / "an.json"), KH_SF133=str(T / "none"), KH_FOLLOW=str(H), KH_FOLLOW_READ="60", AGENT_SENTINEL_DIR=str(T / "s"))
import duckdb, fitz, kh_atlas, kh_lab, kh_follow as X
N = F = 0
def ok(what, v, more=""):
    global N, F; N += 1; F += not v; print(f"{'ok  ' if v else 'FAIL'} {what} {'' if v else more}")
D = duckdb.connect()
def put(path, cols, rows):
    p = W / path; p.parent.mkdir(parents=True, exist_ok=True); D.execute("CREATE OR REPLACE TABLE t (" + ", ".join(f"{c} VARCHAR" for c in cols) + ")"); D.executemany(f"INSERT INTO t VALUES ({', '.join('?' * len(cols))})", [[None if x is None else str(x) for x in r] for r in rows]); D.execute(f"COPY t TO '{p}' (FORMAT parquet)")
A = ["award_id_piid", "parent_award_id_piid", "federal_action_obligation", "action_date", "recipient_name", "recipient_uei", "awarding_sub_agency_name", "awarding_office_name", "product_or_service_code", "naics_code", "dod_acquisition_program_code", "dod_acquisition_program_description", "transaction_description", "federal_accounts_funding_this_award"]
random.seed(7); R, truth = [], {}
def con(p, prog, code, office, who, psc, text, fas, y=2023, usd=10e6, parent=None, desc=None, n=1):
    truth[p if len(p) == 13 else f"{parent}/{p}"] = prog
    for i in range(n): R.append([p, parent, usd, f"{y + i}-02-0{1 + i}", who, who[:4] + "UEI", "Dept of the Navy", office, psc, "336411", code, desc or {"198": "F-35", "555": "F/A-18", "555x": "", "000": "NONE", "777": "CVN 78"}[code], text, fas])
APN, APF = "017-1506", "057-3010"
for i in range(60): con(f"N0001923C{i:04d}", "F-35", "198", "NAVAIR JSF", "LOCKHEED" if i % 2 else "PRATT", "1510" if i % 2 else "2840", "F135 ENGINE WORK" if not i % 2 else "LOT PRODUCTION", APN if i % 3 else None, n=2)
con("N0001923C0061", "F-35", "198", "NAVAIR JSF", "LOCKHEED", "1510", "LOT PRODUCTION", APN); con("N0001923C0061", "F-35", "198", "NAVAIR JSF", "LOCKHEED", "1510", "LOT PRODUCTION", None, usd=4e6)
for i in range(60): con(f"N0001923C{1000 + i}", "F/A-18", "555", "NAVAIR PMA265", "BOEING" if i % 2 else "LOCKHEED", "1510", "HORNET", APN if i % 4 else "017-1804")
for i in range(12): con(f"N0001923C{2000 + i}", "F-35", "000", "NAVAIR JSF", "LOCKHEED", "1510", "ENGINEERING CHANGE", None)      # hidden: only the pattern shows it
for i in range(6): con(f"N0001923C{3000 + i}", "F-35", "000", "DCMA", "PRATT", "2995", "F135 SPARE PARTS", None)                # hidden: only a learned word shows it
con("N0001923C4000", "F/A-18", "000", "NAVAIR JSF", "LOCKHEED", "1510", "SUPPORT OF F/A-18 WING", None, usd=70e6)                 # trap: right pattern, its text says another program
con("N0001923C4001", "F/A-18", "555", "NAVAIR PMA265", "LOCKHEED", "1510", "HORNET", APN, usd=80e6)                              # trap: a page about the F-35 prints it
con("N0001922D0005", "F-35", "198", "NAVAIR JSF", "LOCKHEED", "1510", "BASIC ORDER", APN); con("0001", "F-35", "000", "X", "LOCKHEED", "R425", "STUDY", None, parent="N0001922D0005", usd=3e6); con("0001", "other", "000", "X", "ACME", "S208", "LAWN", None, parent="N0001922D0999", usd=99e6)
con("FA862023C0001", "F-35", "000", "AFLCMC", "ACME", "4920", "F-35A TOOL", None); con("N0001923C5000", "F-35", "000", "DCMA", "SMALL CO", "5998", "CARDS", None, usd=2e6); con("W58RGZ23C0001", "truck", "000", "ARMY", "FORD", "2320", "F-350 TRUCK", None)
[con("N0002415C2114", "CVN 79", "777", "NAVSEA", "HII", "1905", "CVN 79 CONSTRUCTION", "017-1611", y=2021, usd=150e6) for _ in range(6)]; con("N0002416C2116", "CVN 80", "777", "NAVSEA", "HII", "1905", "CVN 80 PLANNING", "017-1611", y=2021); con("N0002418C2106", "CVN 79", "777", "NAVSEA", "HII", "1905", "CVN 79 OUTFITTING", "017-1611", y=2021); con("N0002418C2107", "CVN 79", "777", "NAVSEA", "HII", "1905", "CVN 79 COMBAT SYSTEM", None, y=2021)
for i in range(20): con(f"N0002419C{4000 + i}", "CVN 78", "777", "NAVSEA", "HII", "1905", "CVN 78 REPAIR PARTS", "017-1611", y=2022, usd=1e6)      # the class has many small contracts, so few of its contracts name the ship, though most of its actions do
con("N0001923C6000", "F-35", "198", "NAVAIR JSF", "LOCKHEED", "1510", "LOT 18", f"{APN};{APF}", y=2025, usd=5000e6); con("N0001923C6001", "F-35", "198", "NAVAIR JSF", "LOCKHEED", "1510", "PARTNER JETS", "011-8242", y=2025, usd=300e6)
YR = lambda r: int(r[3][:4]) + (int(r[3][5:7]) >= 10)
def awards(day, rows): [put(f"contracts/vintage={day}/fy={y}/d.parquet", A, [r for r in rows if YR(r) == y]) for y in sorted({YR(r) for r in rows})]
awards("2026-11-06", R)
C = ["award_id_piid", "parent_award_id_piid", "transaction_obligated_amount", "treasury_account_symbol", "federal_account_symbol", "federal_account_name", "submission_period", "program_activity_name", "object_class_name"]
put("accounts/file_c_contracts/fiscal_year=2023/c.parquet", C, [["N0001923C0001", None, 10e6, "017-2023/2025-1506-000", APN, "Aircraft Procurement, Navy", "FY2023P12", "Combat aircraft", "Equipment"], ["N0001923C0003", None, 10e6, "017-2018/2020-1506-000", APN, "Aircraft Procurement, Navy", "FY2023P12", "Combat aircraft", "Equipment"], ["0001", "N0001922D0999", 99e6, "017-2023/2025-1506-000", APN, "x", "FY2023P12", "x", "x"]])
put("accounts/file_a/fiscal_year=2023/a.parquet", ["treasury_account_symbol", "federal_account_symbol", "submission_period", "obligations_incurred"], [["017-2023/2025-1506-000", APN, "FY2023P12", 250e6], ["017-2023/2025-1506-000", APN, "FY2023P06", 9e9]])
AN = [{"what": "all FY2021", "of": "all", "fy": 2021, "billion": round(sum(r[2] for r in R if YR(r) == 2021) / 1e9, 3), "round": .001}]; (T / "an.json").write_text(json.dumps({"anchors": AN}))
def pdf(path, pages):
    p = B / path; p.parent.mkdir(parents=True, exist_ok=True); d = fitz.open()
    for t in pages: d.new_page().insert_textbox((40, 40, 560, 800), t, fontsize=9)
    d.save(p)
pdf("_raw/10-Congressional-Direction/SAR/F-35_SAR_2025.pdf", ["F-35 cost", "Contract Number: N00019-23-C-5000 for cards. Contract N00019-23-C-4001 with Lockheed. Contract N00O19-23-C-0007 lot. Contract N00019-02-C-3002 development."]); pdf("_raw/10-Congressional-Direction/SAR/B-52_SAR.pdf", ["Contract FA8628-23-C-1111 for B-52."]); pdf("_raw/08-CRS/x.pdf", ["N00019-23-C-0001"])

p = X.papers(["F-35"]); ok("the papers are read for contract numbers, only the kinds that carry them", p["read"] == 2 and p["numbers"] == 5, p); ok("a paper is read once", X.papers(["F-35"])["read"] == 0)
b = {"names": ["F-35", "Joint Strike Fighter"], "accounts": [APN, APF], "words": ["F135", "HORNET"]}
o = X.go(b); t = "\n".join(c["text"] for c in o.get("cards", [])); S = json.loads((H / "f-35.json").read_text()) if (H / "f-35.json").exists() else {}
print(json.dumps(o, indent=1)[:9000]) if "-v" in sys.argv else None
ok("one pass runs", "error" not in o, o.get("error"))
G = S["contracts"]; O = S["open"]; mine = lambda ks: {k for k in ks if truth.get(k) == "F-35"}
ok("the contracts that say it are found, by field and by text", "N0001923C0000" in G and "FA862023C0001" in G and G["FA862023C0001"]["grade"] == "said"); ok("nothing counted is wrong", all(truth[k] == "F-35" for k in G), [k for k in G if truth[k] != "F-35"]); ok("an F-350 truck is not an F-35", "W58RGZ23C0001" not in {*G, *O})
ok("a column pattern was found by the machine and passed its test", any(w["state"] == "used" and w["right"] >= 4 for w in o["ways"].values()), o["ways"]); ok("it finds all contracts that name no program at all", {f"N0001923C{2000 + i}" for i in range(12)} <= set(O), sorted(O))
ok("a proposed word that belongs to it is used, another is refused", [(w["word"], w["used"]) for w in o["words"] if w["by"] == "a model"] == [("F135", True), ("HORNET", False)], o["words"]); ok("and finds more", {f"N0001923C{3000 + i}" for i in range(6)} <= set(O))
ok("what no record says is never counted", not set(O) & set(G) and "are in no total" in t and "N0001923C2000" not in G); print(f"     hidden contracts found: {len(mine(O))} of {len(mine(truth)) - len(G)}, wrong ones among them: {len(set(O)) - len(mine(O))}")
ok("trap: right pattern, but its text names another program", "N0001923C4000" not in {*G, *O}, O.get("N0001923C4000")); ok("trap: printed on a page about the F-35, but on record for another", "N0001923C4001" not in {*G, *O} and any("N0001923C4001" in f["what"] and f["kind"] == "against" for f in o["finds"]), o["finds"][:5])
ok("an order is known by its contract, not by its number 0001", "N0001922D0005/0001" in O and not any("0999" in k for k in {*G, *O})); ok("a page number and the award file find each other, a letter O read as zero is mended", "paper" in G["N0001923C0007"]["ev"] and G["N0001923C0007"]["grade"] == "proven" and any("one sign was read wrong" in l for l in o["log"]), o["log"])
ok("a number that no table has becomes a question", any(f["kind"] == "not in the file" and "N0001902C3002" in f["what"] for f in o["finds"]))
y = {r["y"]: r for r in S["year"]}; ok("every dollar stands in one column", all(abs(r["all"] - r["one"] - r["many"] - r["guess"] - r["none"]) < 1 for r in S["year"]), S["year"]); ok("the sum is the sum of the hidden truth", abs(y[2023]["all"] - sum(r[2] for r in R if YR(r) == 2023 and (r[10] == "198" or "F-35A" in r[12]))) < 1, y[2023])
ok("two accounts together get no split", y[2025]["many"] == 5000e6 and "without a split" in t); ok("an unnamed account is guessed only by a tested way, and called an estimate", sum(r["guess"] for r in S["year"]) == 4e6 and "An estimate, not a record" in t and "N0001923C0061" in S["contracts"], o["guess"])
ok("audit: money used outside its years", any(f["kind"] == "period" and "N0001923C0003" in f["what"] for f in o["finds"])); ok("audit: more than the whole account can not be", any(f["kind"] == "too much" and APN in f["what"] for f in o["finds"]), [f for f in o["finds"] if f["kind"] != "no paper"]); ok("a new account is noticed, and foreign money is called that", any("011-8242" in f["what"] and "foreign" in f["what"] for f in o["finds"]))
ok("File C of another contract with the same order number stays out", (y[2023]["ledger"] or 0) == 20e6, y[2023]); ok("open questions become searches", len(o["asks"]) == 8 and all(o["asks"]), o["asks"])

# three things the first real transactions taught (CVN 79, 2026-12-26)
for i in range(6): con("N0002421C7777", "CVN 90", "000", "NAVSEA", "HII", "1905", "CVN 90 BUILD", None, y=2023, usd=10e6)
con("N0002421C7777", "CVN 90", "000", "NAVSEA", "HII", "1905", "FUND CLIN 0001 AND 0003", None, y=2023, usd=620e6); con("N0002421C7777", "CVN 91", "000", "NAVSEA", "HII", "1905", "FUND CVN 91 PROPS", None, y=2023, usd=4e6); awards("2026-11-07", R)
put("accounts/file_c_contracts/fiscal_year=2023/d.parquet", C, [["N0002421C7777", None, 970e6, "017-2023/2025-1611-000", "017-1611", "Shipbuilding", "FY2023P12", "x", "x"]])
v9 = X.go({"names": ["CVN 90"]}); s9 = json.loads((H / "cvn-90.json").read_text()); y9 = {r["y"]: r for r in s9["year"]}[2023]
ok("an action that names nobody counts on a contract that is for the ship, and it is said", y9["all"] == 680e6 and "$620.000 million of it stands in actions that name nobody" in v9["cards"][0]["text"], y9); ok("money that names the sister ship is set apart", any(f["kind"] == "neighbour" and "$4.000 million" in f["what"] for f in v9["finds"]), v9["finds"]); ok("a ledger that runs ahead of the contract is seen", any(f["kind"] == "ledger ahead" and "$286.000 million has no action" in f["what"] for f in v9["finds"]), v9["finds"])
R[:] = [r for r in R if r[0] != "N0002421C7777"]; (W / "accounts/file_c_contracts/fiscal_year=2023/d.parquet").unlink(); awards("2026-11-08", R); (H / "cvn-90.json").unlink()

# again and again
o2 = X.go(b); ok("the second pass knows the first: nothing new, other questions", "(0 new" in o2["text"] and not set(o2["asks"]) & set(o["asks"]), (o2["text"], o2["asks"])); ok("and a pass without news is counted", o2["dry"] == 1)
R2 = [list(r) for r in R]
for r in R2:
    if r[0] in ("N0001923C2000", "N0001923C2001", "N0001923C2002"): r[10], r[11] = "198", "F-35"
    if r[0] == "N0001923C2003": r[10], r[11] = "555", "F/A-18"
awards("2026-12-06", R2); o3 = X.go(b); ok("new files: what was suspected is now on record, and the way gets the credit, also for its mistake", "3 were only suspected before" in o3["text"] and any(w.get("later", 0) >= 4 and w["wrong"] >= 1 for w in o3["ways"].values()), (o3["text"], o3["ways"]))
ws = json.loads((H / "ways.json").read_text()); n0 = {k: v["right"] for k, v in ws.items()}; X.go(b); ok("the same proof is not counted twice", all(json.loads((H / "ways.json").read_text())[k]["right"] <= v for k, v in n0.items()))
k = next(iter(o3["ways"])); ws[k]["by"]["others"] = [5, 60]; ws[k].update(right=5, wrong=60); (H / "ways.json").write_text(json.dumps(ws)); o4 = X.go(b); ok("a way that is wrong on other programs rests here", o4["ways"].get(k, {}).get("state", "").startswith("resting"), o4["ways"].get(k)); (H / "ways.json").unlink()
awards("2026-12-08", [r for r in R2 if r[0] != "N0001923C6000"]); o5 = X.go(b); ok("a finished year that shrinks is seen", any(f["kind"] == "less" and "FY2025" in f["what"] for f in o5["finds"]))
c = X.go({"names": ["CVN 79"]}); s = json.loads((H / "cvn-79.json").read_text()); ok("a ship inside a wider program: only its own contracts, and the wider program is named", set(s["contracts"]) == {"N0002415C2114", "N0002418C2106", "N0002418C2107"} and list(s["part_of"].values()) == ["CVN 78"], (list(s["contracts"]), s["part_of"])); ok("too little to learn from is said", any("too few to learn" in l for l in c["log"]), c["log"])
pt = [X.patrol({"subjects": [{"names": ["F-35"]}]}) for _ in range(4)]; ok("the patrol takes the programs of the award file by itself", {"f-a-18", "cvn-78"} <= {x.get("id") for x in pt}, pt); L = [X.patrol({"subjects": [{"names": ["F-35"]}]}) for _ in range(12)]; ok("and rests when nothing is new", L[-1].get("rest"), L[-1]); v = X.view(H); ok("the page has its data", v["n"] >= 4 and v["ways"] and v["programs"][0]["usd"] > 0)
(T / "an.json").write_text(json.dumps({"anchors": [{**AN[0], "billion": 9}]})); e = subprocess.run([sys.executable, str(HERE / "kh_follow.py")], input=json.dumps(b), capture_output=True, text=True, env=os.environ).stdout; ok("wrong known totals: no pass, the old state stays", "known totals wrong" in e and (H / "f-35.json").exists(), e[:200]); (T / "an.json").write_text(json.dumps({"anchors": AN}))
ok("any agent can read the card", "FY2023" in subprocess.run([sys.executable, str(HERE / "kh_follow.py"), "card", "F-35"], capture_output=True, text=True, env=os.environ).stdout); ok("a plain word is refused", "proper name" in X.go({"names": ["ship"]})["error"])
if hasattr(kh_lab.Lab, "_follow"):
    said = []
    def model(role, m, effort=None):
        s = m[0]["content"]; said.append(s); return {"model": role, "seconds": 1, "text": '{"words": ["F135", "HORNET"]}' if "words that stand in the texts" in s else '{"queries": []}' if "lead a search" in s else '{"more": [], "facts": [], "disputed": [], "objections": []}' if "JSON" in s else "Done [P1]."}
    Q = []
    def search(b): Q.append(b["query"]); return {"claims": []} if b["mode"] == "claims" else {"results": [{"source": "08-CRS/a.pdf", "chunk": 1, "text": "The F-35 contract N00019-23-C-5000 cost $1.5 billion."}]}
    L = kh_lab.Lab(T / "f", T / "ws", T / "r", None, None, None, search, model, lambda: [], lambda: {"raw": [], "live": []}, home=T / "lab", builtin=HERE / "solutions.json"); L.names_fn = lambda: ["08-CRS/a.pdf"]; L.atlas = kh_atlas.Atlas(T / "lab"); L.follow_fn = X.go
    s = L.mem[L.start({"mission": "solve", "rounds": 3, "params": {"solution": "weapon-cost-f35"}})["id"]]
    for _ in range(1200):
        if s["status"] not in ("running", "queued"): break
        time.sleep(.05)
    ok("a mission traces by itself, with the words of its lead", s["status"] in ("done", "waiting") and any("trace of F-35" in p["ref"] for p in s["ctx"]["passages"]) and any(w["word"] == "F135" for w in json.loads((H / "f-35.json").read_text())["words"]), (s["status"], s["why"], [e["text"] for e in s["events"]][-10:]))
    ok("its open questions are searched in the papers", any(re_ in q for q in Q for re_ in ("N00019-23-C", "account")), Q); ok("traced sums are facts of the ledger, estimates are not", any("One account is named for" in f["fact"] for f in s["ctx"]["ledger"]) and not any("estimate" in f["fact"].lower() for f in s["ctx"]["ledger"])); ok("no false contradiction", not s["ctx"]["breaks"], s["ctx"]["breaks"])
    L.follow_fn = lambda b: {"error": "no engine"}; s = L.mem[L.start({"mission": "solve", "rounds": 1, "params": {"solution": "weapon-cost-f35"}})["id"]]
    while s["status"] in ("running", "queued"): time.sleep(.05)
    ok("without the tracer a mission still ends, and says it", s["status"] in ("done", "waiting") and any("no engine" in h for h in s["ctx"]["holes"]))
print(f"{N - F} of {N} pass"); sys.exit(bool(F))
