#!/usr/bin/env python3
"""Tests of kh_mind.py, and of the new measure in kh_case.py and kh_self.py. A small made-up department with planted truths and traps. Run with the agent-server venv."""
import csv, io, json, os, random, sqlite3, sys, tempfile, time, zipfile
from pathlib import Path

W = Path(tempfile.mkdtemp()); os.environ.update(KH_AI_DATA=str(W), KH_LAB=str(W / "lab"), KH_TABLES_STATE=str(W / "lab/t.json"), KH_FOLLOW=str(W / "lab/follow")); [os.environ.pop(k, None) for k in ("KH_WAREHOUSE", "KH_EXTRA", "KH_MIND", "KH_GOLD", "KH_HELD", "KH_SF133", "KH_BANK")]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import duckdb
import numpy as np

import kh_case, kh_mind as K, kh_self, kh_tables

R = random.Random(7); ok = bad = 0


def t(what, x):
    global ok, bad
    ok, bad = ok + bool(x), bad + (not x); print(("ok   " if x else "FAIL ") + what)


# ---- a warehouse that begins in 2021, and an older year that lies on the disk as a zip
COLS = [("award_id_piid", "VARCHAR"), ("parent_award_id_piid", "VARCHAR"), ("federal_action_obligation", "DOUBLE"), ("action_date", "DATE"), ("recipient_name", "VARCHAR"), ("awarding_sub_agency_name", "VARCHAR"), ("product_or_service_code_description", "VARCHAR"), ("transaction_description", "VARCHAR"), ("prime_award_base_transaction_description", "VARCHAR"), ("federal_accounts_funding_this_award", "VARCHAR")]
row = lambda p, u, y, w, x, b="", psc="SHIPS": (p, None, u, f"{y}-01-05", w, "DEPARTMENT OF THE NAVY", psc, x, b, None)
SHIPS = {f"XYZ {n}": (1000e6 + 100e6 * i) for i, n in enumerate(range(10, 20))}; acts = {2020: [], 2021: [], 2022: []}
for i, (n, base) in enumerate(SHIPS.items()):                 # the builder is paid for hull and plans. Two years, half and half
    for y in (2020, 2021): acts[y].append(row(f"B{i:03d}", base * 1.1 / 2 * R.uniform(.97, 1.03), y, "GOOD YARD INC", f"{n} CONSTRUCTION, \"PHASE\" {y}", f"DESIGN OF {n}"))
acts[2021] += [row("E1", 1500e6, 2021, "REACTOR WORKS LLC", "KERNEL PARTS", "", "REACTORS"), row("E2", 1500e6, 2022, "REACTOR WORKS LLC", "KERNEL PARTS", "", "REACTORS"), row("Z9", 9e9, 2021, "ENGINE HOUSE", "XKERNELX PARTS", "", "ENGINES")]; acts[2020].append(row("E0", 1500e6, 2020, "REACTOR WORKS LLC", "KERNEL PARTS", "", "REACTORS"))
db = duckdb.connect()
for y in (2021, 2022):
    d = W / f"data/usaspending/warehouse/contracts/vintage=2026-12-06/fy={y}"; d.mkdir(parents=True); db.execute(f"CREATE OR REPLACE TABLE x ({', '.join(f'{c} {k}' for c, k in COLS)})"); db.executemany(f"INSERT INTO x VALUES ({', '.join('?' * len(COLS))})", acts[y] or [row("N", 1, y, "NOBODY", "")]); db.execute(f"COPY x TO '{d}/part-0001.parquet' (FORMAT parquet)")
z = W / "knowledge-bank/DOD-FM-Knowledge-Bank/_raw/04-Reference-Data/USAspending/Award-Data-Archive/Contracts"; z.mkdir(parents=True); s = io.StringIO(); c = csv.writer(s, quoting=csv.QUOTE_ALL); c.writerow(["a column nobody needs"] + [k for k, _ in COLS]); [c.writerow(["-"] + ["" if v is None else v for v in r]) for r in acts[2020]]
with zipfile.ZipFile(z / "FY2020_097_Contracts_Full_20261206.zip", "w") as f: f.writestr("FY2020_097_Contracts_Full_20261210_1.csv", s.getvalue())

L = K.lying(); t("a year that lies on the disk unread is seen", len(L) == 1 and L[0][2] == "2020")
n = K.absorb(L[0][0], L[0][1], L[0][3]); t("it is loaded whole, quotes and all", n == len(acts[2020]) and not K.lying())
T = kh_tables.Tables(); v = T.view("a", ("contracts",), kh_tables.AWARD, ("piid", "usd")); t("the tables read the old year beside the warehouse", [r[0] for r in T.rows("SELECT DISTINCT CAST(fy AS INT) FROM a ORDER BY 1")] == [2020, 2021, 2022]); T.db.close()

# ---- budget lines: the truth is the net of the report at the end of the same year. The newest report and the request are traps
gold = W / "data/reference/gold.sqlite"; gold.parent.mkdir(parents=True); g = sqlite3.connect(gold); g.execute("CREATE TABLE gold(ref TEXT, paper TEXT, kind TEXT, program TEXT, part TEXT, measure TEXT, appn TEXT, account TEXT, ba TEXT, line TEXT, fy INT, dollars TEXT, stage TEXT, value REAL, qty REAL, asof TEXT, pb INT, state TEXT, proof TEXT)")
held = W / "data/reference/held.sqlite"; h = sqlite3.connect(held); h.execute("CREATE TABLE facts(source TEXT, paper TEXT, place TEXT, fy INT, asof TEXT, account TEXT, line TEXT, title TEXT, col INT, name TEXT, means TEXT, value REAL, state TEXT)")
G = lambda **k: g.execute("INSERT INTO gold VALUES (:ref,'p',:kind,:program,'',:measure,'P',:account,'',:line,:fy,'TY',:stage,:value,1,'2026',:pb,'gold','')", {"ref": "r", "kind": "P-1", "measure": "budget line", "stage": "actual", "pb": 0, **k}); true = {}
for a in ("017-1810", "057-3010", "021-2035"):
    for l in range(120):
        for y in range(2012, 2024):
            q0 = R.uniform(20e6, 900e6); en = q0 * R.choice([1, 1, .9, 1.1]); net = en + R.choice([0, 0, -3e6, 6e6, -9e6]); late = net * R.choice([1, .97, .95]); k = (a, f"L{l:03d}", y); true[k] = net; u = 1000 if (a, y) == ("021-2035", 2016) else 1
            if k == ("017-1810", "L005", 2020): k5 = net; net_ = net + 400e6
            else: net_ = net
            G(program=f"Thing {l}", account=a, line=k[1], fy=y, stage="request", value=q0, pb=y); G(program=f"Thing {l}", account=a, line=k[1], fy=y, stage="enacted or estimate", value=en, pb=y + 1)
            if y < 2023: G(program=f"Thing {l}", account=a, line=k[1], fy=y, value=net_, pb=y + 2)
            for day, x in ((f"{y}-09-30", net), (f"{y + 2}-09-30", late)): h.execute("INSERT INTO facts VALUES ('dd','p','s',?,?,?,?,?,1,?,'sum',?,'')", (y, day, a, k[1], f"Thing {l}", f"As of {day} Net", x / u))
s1, s2 = ("057-3010", "L007", 2019), ("057-3010", "L008", 2019)      # two lines that the budget book swapped
for x, y in ((s1, s2), (s2, s1)): g.execute("UPDATE gold SET value = ? WHERE account = ? AND line = ? AND fy = ? AND stage = 'actual'", (true[y] , *x))
for i, (n, base) in enumerate(SHIPS.items()):
    for m, v in {"ship cost: Hull": base, "ship cost: Plans": base * .1, "ship cost: Reactor": 450e6, "ship cost: Paint": base * .02, "ship cost: Total Ship Estimate": base * 1.12 + 450e6, "ship cost: Less Full Funding FY 2020": (base * 1.12 + 450e6) / 2, "ship cost: Less Full Funding FY 2021": (base * 1.12 + 450e6) / 2}.items(): G(kind="J-book P-5c", program=n, account="017-1611", line="1", fy=2020, stage="estimate", measure=m, value=v, pb=2024)
g.commit(); h.commit(); g.close(); h.close()
w = K.lines_world(); r = K.learn_lines(w, None); w["ways"] = r["ways"]
t("it finds by itself which report tells the truth", r["ways"][0].startswith("the net, report at the end of the same year")); t("on cases it had never seen it is right", r["right"] > .98 and r["judged"] > 800); t("the newest report, chosen by hand, is worse", r["by_hand"]["the net of the newest report"][1] < .6)
t("its own mistake, a report read in the wrong unit, is found and mended", any(m["account"] == "021-2035" and m["fy"] == 2016 and m["factor"] == 1000 for m in r["mended"]) and all(m["fy"] == 2016 for m in r["mended"]))
t("a range says how often it held", .75 <= r["held"] <= 1); t("the same school with fewer years is on record", len(r["curve"]) >= 3)
S = K.surprises(w); t("two lines that swapped places are explained", any("swap" in x["why"] for x in S if x["line"] == "L007")); t("400 million that nothing explains becomes a question", any(x["line"] == "L005" and not x["why"] and abs(x["size"] - 4e8) < 1e6 for x in S)); t("nothing else is called a surprise", len(S) <= 4)
fiscal0 = K.fiscal; K.fiscal = lambda t=None: 2024
f = K.forecasts(w); c = K.read(K.DB); n1 = c.execute("SELECT count(*) FROM forecasts").fetchone()[0]; c.close(); t("a number that no paper prints yet is written down", f["open"] == n1 == 360)
g = sqlite3.connect(gold); [g.execute("INSERT INTO gold VALUES ('r','p','P-1',?,'','budget line','P',?,'',?,2023,'TY','actual',?,1,'2026',2025,'gold','')", (f"Thing {l}", a, f"L{l:03d}", true[(a, f"L{l:03d}", 2023)])) for a in ("017-1810", "057-3010", "021-2035") for l in range(120)]; g.commit(); g.close()
w = K.lines_world(); r = K.learn_lines(w, None); w["ways"] = r["ways"]; f = K.forecasts(w); t("and judged when the paper comes, unchanged", f["judged"] == 360 and f["right"] >= 350 and f["made"] == n1)

# ---- rules: learned in other departments, held against Defense
rows = []; big = None
for a, dep in [(f"{x:02d}-{y:04d}", "Department of Health") for x in range(1, 21) for y in range(100, 120)] + [(f"97-{y:04d}", "Department of Defense--Military Programs") for y in range(100, 160)]:
    end = R.uniform(1e6, 9e8)
    for y in range(2019, 2023):
        o = end; new = R.uniform(1e6, 5e8); ob = R.uniform(1e5, new); op = o
        if (a, y) == ("97-0105", 2021): op = o - 50e6; big = a
        end = op + new - ob
        X = {1000: op, 1900: new, 1910: op + new, 2190: ob, 2490: op + new - ob}
        if y >= 2021: X[2500] = op + new                      # a line that did not exist before 2021
        rows += [("H", dep, a, "", "X", "U", l, f"{ {1000: 'Unob Bal: Brought forward, Oct 1'}.get(l, 'Line ' + str(l)) }", v, y) for l, v in X.items()]
p = W / "data/sf133"; p.mkdir(parents=True); db.execute("CREATE TABLE s(bureau VARCHAR, agency VARCHAR, tafs VARCHAR, allocation_code VARCHAR, availability VARCHAR, financing VARCHAR, line_no BIGINT, line_desc VARCHAR, sep DOUBLE, fiscal_year BIGINT)"); db.executemany("INSERT INTO s VALUES (?,?,?,?,?,?,?,?,?,?)", rows); db.execute(f"COPY s TO '{p}/sf133_lines.parquet' (FORMAT parquet)")
A = K.accounts_world(); r, odd = K.learn_rules(A); by = {(x["line"], x["last"]): x for x in r["rules"]}
t("a sum is found from the numbers alone", by.get((1910, False), {}).get("defense", [0, 0])[1] == 1); t("so is the rule that a year opens as the last one closed", by.get((1000, True), {}).get("from") == "+ last year's 2490")
o = [x for x in odd if x["rule"]["last"] and x["account"] == big]; t("the one Defense account that breaks it is named, with the amount", len(o) == 1 and abs(o[0]["size"] + 50e6) < 2); t("a line that did not exist yet breaks no rule", all(x["fy"] >= 2021 for x in odd if x["rule"]["line"] == 2500 or "2500" in x["rule"]["from"]) and len(odd) <= 6)

# ---- ships: the whole, the builder, the hole, a guess
S = K.sheets(); H = K.holders(S); B = K.learn_builder(S, H); t("it learns for which parts the builder is paid", set(B["parts"]) == {"Hull", "Plans"} and B["within10"] == 1)
C = {n: K.closed(n, S, H, B) for n in S}; c = C["XYZ 12"]; t("the account names what is traced and what is a hole", c["rows"][0]["grade"] == "traced" and any(x["part"] == "Reactor" and x["grade"] == "hole" for x in c["rows"])); t("the share is the traced money and nothing else", abs(c["share"] - c["traced"] / c["due"]) < .001 and c["share"] < .85)
said = []


def fake(m):
    said.append(m); return {"guesses": [{"part": "Reactor", "why": "They make reactors.", "text": ["KERNEL"], "company": ["REACTOR WORKS"], "product": []}, {"part": "Reactor", "why": "too wide", "text": [], "company": [], "product": ["ENGINES"]}, {"part": "Nothing like that", "text": ["X"]}, {"part": "Reactor", "text": [], "company": [], "product": []}]}


G_ = K.guess(S, H, C, [], fake); t("a filter that brings the dollars in the right years fits", [x["state"] for x in G_][:1] == ["fits"] and abs(G_[0]["usd"] - 4.5e9) < 1); t("one that brings too much does not, and a whole word is a whole word", G_[1]["state"] == "too much" and G_[0]["contracts"] == 3); t("nonsense of the model is dropped", len({(x["part"], str(x["filter"])) for x in G_}) == 2)
c = K.closed("XYZ 12", S, H, B, G_); t("a guess is shown and never counted", any(x["grade"] == "guess" for x in c["rows"]) and c["traced"] == C["XYZ 12"]["traced"]); t("no answer of the model stops nothing", K.guess(S, H, C, [], lambda m: {}) == [])
o = K.round_(900, True); M = json.loads((W / "lab/mind/mind.json").read_text()); t("a whole round runs without a model", not o.get("error") and M["questions"] and M["log"]); t("the questions stand with the most dollars first and can be told apart", len({q["key"] for q in M["questions"]}) == len(M["questions"])); t("a mission gets cards about its subject", "Reactor" in json.dumps(K.cards(["XYZ 12"])["cards"])); t("the page gets its record", K.view(W / "lab")["closed"] and len(K.tell(M)) >= 5); K.fiscal = fiscal0

# ---- the measure: an answer has to answer the question
h = W / "lab/case"; (h / "plans").mkdir(parents=True); P = {"own": True, "roles": [{"id": "a", "name": "A", "decides": "x"}], "quantities": {}, "questions": []}
class C_(kh_case.Case):
    said = {}
    def answer(self, q): return {"id": q["id"], "ask": q["ask"], "for": ["a"], "state": "answered", "lines": self.said[q["id"]], "refs": ["x"], "why": ""}
def case():
    x = C_(h, "p1", ["Fund"], "goal", {**P, "questions": [{"id": "q1", "ask": "How did the review window in days change from 2019 to 2024", "find": "", "do": "growth", "of": [], "for": ["a"]}, {"id": "q2", "ask": "Which statute closes an expired appropriation account", "find": "", "do": "words", "of": [], "for": ["a"]}, {"id": "q3", "ask": "Which office approves a transfer between appropriation accounts", "find": "", "do": "words", "of": [], "for": ["a"]}]}); x.said = {"q1": ["From $124.100 million (2005) to $16,628.047 million (2022): +13298.9 percent in 17 years."], "q2": ["Under 31 U.S.C. 1552 an expired appropriation account is closed after five years."], "q3": ["The appropriation for aircraft was approved, and the accounts are listed in a table."]}; return x
x = case(); r = x.round([], None, "r1", go=False); A = {a["id"]: a for a in x.s["answers"]}; t("days are not answered with dollars", A["q1"]["state"] == "open" and "days" in A["q1"]["why"]); t("a fitting answer stays until it is read", A["q2"]["state"] == "answered")
x.s["wonder"] = [{"find": "Does the closing of expired accounts apply to revolving funds"}]; x.s["facts"] = [{"fact": "Revolving funds have no expired accounts, so the closing does not apply to them.", "ref": "p.4"}]; r2 = x.round([], None, "r1", go=False); o = next(a for a in x.s["answers"] if a.get("own")); t("an own question is part of the goal", r2["share"] < r["share"] + .2 and o["state"] == "partly")
P_, keys = x.pairs(); t("wrong pairs hide between the answers", sum(v is None for v in keys.values()) >= 2); no = {k: "yes" for k in keys}; t("a reader that says yes to everything is not believed", not x.verdict(no, keys)["used"] and not x.s["fit"])
k3 = A["q3"]["key"]; v = x.verdict({k: "yes" if v and v != k3 else "no" for k, v in keys.items()}, keys); x.round([], None, "r1", go=False); A = {a["id"]: a for a in x.s["answers"]}; t("what the second AI refuses opens again", v["used"] and A["q3"]["state"] == "open" and "second AI" in A["q3"]["why"]); t("an own question closes when it is found and read", next(a for a in x.s["answers"] if a.get("own"))["state"] == "answered"); t("what was newly answered is the gain, also when the goal grew", x.s["runs"][-1]["gain"] > 0)
x.s.pop("measure"); x.s["share"] = 1.0; x.keep(); json.dump({**P, "id": "p1"}, open(h / "plans/p1.json", "w")); t("a case of the old measure is measured again, once", len(kh_case.recount(h)) == 1 and not kh_case.recount(h))

# ---- the choice: its own questions become work
Z = kh_self.Self(W / "lab"); q = [{"key": "hole XYZ 12 Reactor", "text": "XYZ 12: the cost sheet shows a reactor and no contract.", "about": "XYZ 12", "search": "reactor"}]; made = []; sol = lambda i: {"id": i, "name": i, "family": "f", "entities": []}
y = Z.choose([sol("given")], {}, 0, make=made.append, ledgers={"own questions": q}, holdings=[]); t("a question of its own becomes a problem", len(made) == 1 and made[0]["family"] == "Asked by itself" and made[0]["entities"] == ["XYZ 12"]); t("and gets its turn before the given ones when none had one", y["id"] == made[0]["id"])
t("the same question is not opened twice", Z.discover([sol("given"), made[0]], {"own questions": q}, []) is None)

# ---- the regulation: hide the citation and find it again
R2 = random.Random(3); ROOT = ["".join(R2.choice("bcdfglmnprst") + R2.choice("aeiou") for _ in range(3)) for _ in range(80)]; LAWS = {f"{31 + i % 6} U.S.C. {1500 + 7 * i}": R2.sample(ROOT, 6) for i in range(30)}; COMMON = ["officer", "payment", "account", "office", "record", "approval", "amount", "document"]
f = sqlite3.connect(W / "data/reference/fmr.sqlite"); f.execute("CREATE TABLE paras(id INTEGER PRIMARY KEY, edition TEXT, vol TEXT, ch TEXT, num TEXT, title TEXT, text TEXT, page INT, file TEXT)"); own = {}
for i in range(1200):
    l = R2.choice(list(LAWS)); tx = " ".join(R2.choice(LAWS[l]) for _ in range(9)) + " " + " ".join(R2.choice(COMMON) for _ in range(9)); silent = i % 3 == 0; own[f"{i}.1.1"] = l if silent else None
    f.execute("INSERT INTO paras(edition, vol, ch, num, title, text, page, file) VALUES ('current', ?, ?, ?, '', ?, 1, 'x')", (str(i % 5), str(i % 40), f"{i}.1.1", f"The {tx}." + ("" if silent else f" See {l}(a).")))
f.commit(); f.close(); a = K.learn_authority(); t("a hidden citation is found from what the paragraph says", a["right"] > .8 and a["kinds"] == 30); t("better than the one most cited in the chapter", a["by_hand"] < .4); t("the hidden text holds no trace of the law", K.cites("Pay it under 31 U.S.C. 1552(a) and OMB Circular No. A-11.") == ({"31 U.S.C. 1552", "OMB Circular A-11"}, K.cites("Pay it under 31 U.S.C. 1552(a) and OMB Circular No. A-11.")[1]) and "1552" not in K.cites("Pay it under 31 U.S.C. 1552(a).")[1])
t("silent paragraphs get a likely authority, and it is said how often that is right", a["silent"] == 400 and a["likely"] and sum(own[x["ref"].split("para. ")[1]] == x["authority"] for x in a["found"]) / len(a["found"]) > .8 and 0 < a["sure"][3] <= 1)

# ---- the risk watch
import kh_risk
D = 86400; now = time.time(); Rk = type("R", (), {"ai": W, "now": staticmethod(lambda: now)}); lg = lambda d, r, c=.6, n=100: {"at": now - d * D, "right": r, "closed": c, "rules": n, "guesses": 0}
put = lambda L, l=0: (W / "lab/mind/mind.json").write_text(json.dumps({"log": L, "loaded": {"lying": l, "years": ["2007", "2026"]}})); (W / "logs").mkdir(exist_ok=True); (W / "logs/hub-lab").exists() or os.symlink(W / "lab", W / "logs/hub-lab")
put([lg(2, .8), lg(1, .85), lg(.1, .85)]); t("a school that goes up is no risk", kh_risk.learns(Rk)[0] is True); put([lg(2, .9), lg(.1, .7)]); t("one that lost what it could do is", kh_risk.learns(Rk)[0] is False); put([lg(9, .8), lg(8, .8), lg(.1, .8)]); t("so is one that stands still", kh_risk.learns(Rk)[0] is False); t("files that wait to be loaded are named", kh_risk.lying(Rk)[0] is True and (put([], 3), kh_risk.lying(Rk)[0])[1] is False)
t("a catch-all number or title is no question", K.catch_all("9999999999") and K.catch_all("12", "Classified Programs") and not K.catch_all("2001", "Carrier Replacement Program"))
print(f"{ok} of {ok + bad} right"); sys.exit(bool(bad))
