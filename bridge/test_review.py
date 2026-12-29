#!/usr/bin/env python3
"""test_review.py - code and a second AI judge facts. The second AI is a stand-in here: a careful one, a sleepy one that says yes to all, and one that says nothing.  python3 test_review.py"""
import json, os, re, sys, tempfile, time
from pathlib import Path
T = Path(tempfile.mkdtemp(prefix="khre-")); HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
os.environ.update(KH_AI_DATA=str(T), KH_BANK=str(T / "bank"), KH_LAB=str(T / "logs/hub-lab"), KH_REF=str(T / "data/reference"), KH_BREATH="0", AGENT_SENTINEL_DIR=str(T / "s"))
import kh_review as R, kh_owner as O, kh_lab
N = [0, 0]
def ok(what, v, more=""): N[0] += bool(v); N[1] += 1; print(("ok   " if v else "FAIL ") + what, "" if v else str(more)[:600])
PAGE = "Unliquidated balances in expired accounts must be reviewed before an account is closed. The review of FY13 found $3,350.5 million in 41 accounts, and in 2016 it found $2,120 million in five accounts. A transfer may be made only after approval."
f = lambda i, t, q="Unliquidated balances in expired accounts must be reviewed", ref="a-Vol03_2026-08-15.pdf::7", **k: {"id": i, "fact": t, "value": "", "quote": q, "ref": ref, "ok": True, **k}
c = lambda t, **k: R.code(f("F1", t, **k), PAGE, ["CVN 79"])
ok("a fact that stands there passes", c("In FY2013 the review found $3,350.5 million in 41 accounts.") == "" and c("The 2016 review found $2,120 million in 5 accounts.") == "")
ok("a number that is not on the page is named", "77" in c("The review found 77 accounts.") and "2019" in c("By 2019 the review was done."))
ok("billions and millions of one amount are one amount", c("In FY2013 the review found $3.3505 billion.") == "" and c("In FY2013 it was $3.36 billion.") != "")
ok("names and the title of the paper are no numbers", c("CVN 79 and the F-35 follow Volume 3: balances must be reviewed.") == "")
ok("words that are not on the page, or no subject", "copied words" in c("Balances are reviewed.", q="balances shall be examined every single year") and "about" in c("These must be reviewed."))
L = [R.false_copy(f("x", t), PAGE, n) for t in ("Unliquidated balances in expired accounts must be reviewed before an account is closed.", "In FY2013 the review found $3,350.5 million.") for n in (0, 1)]
ok("a false copy differs, and code can not see it", all(L[:2]) and all(R.code(f("x", t), PAGE) == "" for t in L[:2]) and "must" not in L[0], L)
TRUE = ["Unliquidated balances in expired accounts must be reviewed before an account is closed.", "In FY2013 the review found $3,350.5 million in 41 accounts.", "In 2016 the review found $2,120 million in five accounts.", "A transfer may be made only after approval."]
ALSO = {"In FY2016 the review found $2,120 million."}
asked = []
def careful(parts):
    asked.append(parts); out = []
    for p in parts:
        for i, t in re.findall(r"^(N\d+): (.*)$", p.split("Facts:")[1], re.M): out.append({"id": i, "ok": t in TRUE or t in ALSO, "why": "" if t in TRUE else "not so"})
    return [{"verdicts": out}]
sleepy = lambda parts: [{"verdicts": [{"id": i, "ok": True} for p in parts for i in re.findall(r"^(N\d+): ", p.split("Facts:")[1], re.M)]}]
def fix(parts):
    out = []
    for i, t in re.findall(r"^(N\d+): (.*)$", parts[0].split("Facts:")[1], re.M): out.append({"id": i, "fact": "In FY2016 the review found $2,120 million.", "value": "$2,120 million", "quote": "in 2016 it found $2,120 million"} if "2,120" in t else {"id": i, "drop": True})
    return [{"facts": out}]
F = [f(f"F{i}", t) for i, t in enumerate(TRUE)] + [f("F8", "By 2019 the review found $2,120 million."), f("F9", "The accounts were closed without a review.")]
b = R.review(F, {F[0]["ref"]: PAGE}, careful, fix); y = {x["id"]: x for x in F}
ok("true facts pass, each with who judged it", all(y[f"F{i}"]["ok"] and y[f"F{i}"]["review"] for i in range(4)), F)
ok("a wrong year is mended from the page, and the old words are kept", y["F8"]["ok"] and "2019" not in y["F8"]["fact"] and "2019" in y["F8"]["review"]["was"], y["F8"])
ok("what the page does not say is left out with a reason", not y["F9"]["ok"] and y["F9"]["why"]); ok("the counts add up", b["yes"] == 5 and b["no"] == 1 and b["again"] == 1 and b["false"] and b["false"] == b["caught"], b)
ok("nobody tells the second AI that a copy is false", not any("false copy" in p.lower() for g in asked for p in g))
F = [f(f"F{i}", t) for i, t in enumerate(TRUE)]; b = R.review(F, {F[0]["ref"]: PAGE}, sleepy, lambda p: []); ok("a second AI that says yes to all is found out, and its yes counts for nothing", not any(x["ok"] for x in F) and b["caught"] < b["false"], b)
F = [f("F1", TRUE[0])]; b = R.review(F, {F[0]["ref"]: PAGE}, lambda p: [], lambda p: []); ok("no answer is a no", F[0]["ok"] is False)
F = [f("F1", TRUE[1])]; R.review(F, {F[0]["ref"]: PAGE}, careful, lambda p: [], clash={"F1"}); ok("a proven table wins", F[0]["ok"] is False and "table" in F[0]["why"])
ok("before enough false copies it is on trial, below the bar it is out", R.trusted({"false": 5, "caught": 0}) and R.trusted({"false": 40, "caught": 38}) and not R.trusted({"false": 40, "caught": 30}))
# ---- a whole mission that asks nobody
SEEN = []
def mk(second):
    def model(role, m, effort=None):
        s, u = m[0]["content"], m[1]["content"]; SEEN.append((role, s[:60])); a = {"model": role, "seconds": 1}
        if s.startswith("You check facts against the page"): return {**a, "text": json.dumps(second(u.split("\n\nPage ")and [u])[0])}
        if s.startswith("You repair facts"): return {**a, "text": json.dumps(fix([u])[0])}
        if "lead a search" in s: return {**a, "text": '{"queries": ["expired accounts"]}'}
        if "pull out" in s: return {**a, "text": json.dumps({"facts": [{"passage": "P1", "fact": t, "subject": f"s{i}", "period": "FY", "value": "", "quote": q} for i, (t, q) in enumerate(zip(TRUE + ["The accounts were closed without a review."], ["Unliquidated balances in expired accounts must be reviewed before", "The review of FY13 found $3,350.5 million in 41 accounts", "in 2016 it found $2,120 million in five accounts", "A transfer may be made only after approval", "accounts must be reviewed before an account is closed"]))]})}
        if "check facts" in s: return {**a, "text": '{"disputed": []}'}
        return {**a, "text": "{}"}
    return model
def lab(name, second):
    os.environ["KH_LAB"] = str(T / name); R.LAB = T / name
    return kh_lab.Lab(T / name / "flows", T / "ws", T / "r.jsonl", None, None, None, lambda b: {"results": [{"source": "a.pdf", "chunk": 1, "text": PAGE}]} if b["mode"] == "kb" else {"claims": []}, mk(second), lambda: [], lambda: {"raw": [], "live": []}, home=T / name, builtin=HERE / "solutions.json")
def run(L):
    i = L.start({"mission": "solve", "rounds": 1, "params": {"solution": "weapon-cost-cvn79", "ask": ""}})["id"]
    for _ in range(300):
        if L.view(i)["status"] not in ("running", "queued"): break
        time.sleep(.05)
    return L.mem[i]
A = lab("a", careful); s = run(A); led = json.loads((T / "a/ledgers/weapon-cost-cvn79.json").read_text()) if (T / "a/ledgers/weapon-cost-cvn79.json").exists() else []
ok("the mission ends without a person", s["status"] == "done" and s["gate"] is None, (s["status"], s["at"], s["why"], s["events"][-4:])); ok("only what passed joins the ledger", len(led) == 4 and all(x["fact"] in TRUE for x in led), led)
ok("nothing of it waits on the desk", not O.waiting(A) and not O.finished(A)); ok("the record names what was left out", any("without a review" in x["fact"] for x in R.view()["runs"][0]["out"]) and R.view()["yes"] == 4, R.view())
ok("the models are free again", A.lease_by == "" and A.lease.acquire(timeout=1)); 
Z = lab("z", sleepy); R.keep({"n": 30, "yes": 30, "no": 0, "again": 0, "false": 30, "caught": 10, "code": 0}, "old", "x", [], "w"); s = run(Z); ok("when the second AI fails its test, the facts come to the owner again", s["status"] == "waiting" and "too many false copies" in json.dumps(s["events"]), (s["status"], s["why"]))
Z.signal(s["id"], {"signal": "stop"}); PT = "|P-35 Category||FY 2013||\n|||QTY|COST||\n|Major Hardware|||1; 61,163|||\n|FY 13|CVN 79|MAR-20||1|61,163|"
F = lambda t, v="": {"id": "u", "fact": t, "value": v, "quote": "Major Hardware|||1; 61,163", "ref": "a.pdf::1"}
ok("a guessed unit is refused: whole number with a comma said as million, no unit on the page", "in millions" in R.unit(F("CVN 79 major hardware cost $61,163 million in FY 2013."), PT))
ok("a table in thousands makes million wrong, and thousand right", "counts in thousands" in R.unit(F("Major hardware cost $61,163 million."), "(Dollars in Thousands)\n" + PT) and not R.unit(F("Major hardware cost $61,163 thousand."), "(Dollars in Thousands)\n" + PT))
ok("the unit beside the number, a scaled number, a name and a volume are left alone", not any((R.unit(F("Asked for $93.7 million."), "services ($93.7M)"), R.unit(F("Asked for $61.163 million."), PT), R.unit(F("The F-35B cost is in Volume 2B."), "35 and 2 in millions"), R.unit(F("$3,272.9M was asked."), "Total AP|3272.9|"))))
print(f"{N[0]} of {N[1]} pass"); os._exit(N[0] != N[1])
