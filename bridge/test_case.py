#!/usr/bin/env python3
"""test_case.py - the case on real pages: the Navy shipbuilding book for FY2027 and two acquisition reports, cut to what is needed (case-sample.json).
The answers were worked out by hand first.  python3 test_case.py"""
import json, os, sys, tempfile, time
import os; os.environ["KH_FACTS"] = "ask"      # a person judges here. What code and a second AI judge alone is in test_review.py
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); T = Path(tempfile.mkdtemp(prefix="khcase-")); os.environ.update(KH_AI_DATA=str(T), AGENT_SENTINEL_DIR=str(T / "s"))
import os; os.environ["WP_OUT"] = "/nonexistent"      # the cases of this test are invented: no real tables may answer them
import kh_case as C, kh_atlas, kh_lab
N = F = 0
def ok(what, v, more=""):
    global N, F; N += 1; F += not v; print(f"{'ok  ' if v else 'FAIL'} {what} {'' if v else more}")
S = json.loads((HERE / "case-sample.json").read_text(encoding="utf-8")); P = S["pages"]; st = lambda *n, p=P: C.study({"names": list(n), "pages": p})
o = st("CVN 79", "John F. Kennedy"); f = o["finds"][0] if o["finds"] else {}
ok("the share that was only printed for the class: $405.880 million, from two other exhibits", len(o["finds"]) == 1 and f["value"] == 405.88 and [x["value"] for x in f["parts"]] == [289.13, 116.75] and f["outside"] and f["n"] == 3, o["finds"]); ok("each year keeps its name", f["parts"][1]["by"]["FY 2027"] == 75.944)
ok("the same for the next ship, with nothing changed", [x["value"] for x in st("CVN 80")["finds"]] == [519.79]); ok("one column that fits is no proof, so CVN 81 gets nothing", not st("CVN 81")["finds"])
import fitz  # noqa: E402
from kh_raw import printed  # noqa: E402
d = fitz.open(); g = d.new_page(width=842)
for j, l in enumerate(["Exhibit P-29, Outfitting", "CVN 79 1.000 2.000 3.000", "CVN 80 4.000 5.000 9.000"]):
    if j == 0: g.insert_text((40, 40), l, fontsize=9)
    else: [g.insert_text((40 + 120 * i, 40 + 20 * j), c, fontsize=9) for i, c in enumerate([l[:6], *l[7:].split()])]
ok("a table in a PDF: cells that come one by one are one row again", [r["v"] for r in C.rows("x", printed(g))] == [[1, 2, 3], [4, 5, 9]] and not C.rows("x", g.get_text()), printed(g))
bad = json.loads(json.dumps(P)); i = next(i for i, p in enumerate(bad) if "page 448" in p["ref"]); bad[i]["text"] = bad[i]["text"].replace("57.436 31.600 8.600", "57.436 37.600 8.600"); ok("one digit read wrong and the block no longer adds up: no split", not any(x["kind"] == "split" for x in st("CVN 79", p=bad)["finds"]), st("CVN 79", p=bad)["finds"])
ok("one limit printed for two ships is a doubt", len(o["doubts"]) == 1 and o["doubts"][0]["value"] == 13529 and o["doubts"][0]["other"] == "CVN 80", o["doubts"]); ok("a plain word finds nothing", not st("ship")["finds"])
K = C.Case(T / "case", "weapon-cost-cvn79", ["CVN 79", "John F. Kennedy"], "x"); (T / "follow").mkdir(); (T / "follow/cvn-79.json").write_text(json.dumps({"contracts": {"N0002415C2114": {"usd": 4578.603e6}, "N0002409C2116": {"usd": 4519.300e6}}, "year": [{"y": 2025, "all": 9088.5e6, "one": 0}], "finds": [{"kind": "ledger ahead", "what": "x"}]}))
a = K.round([], None, "r1"); ok("with nothing known every question is open, and it knows what to look for", a["share"] < .15 and len(a["asks"]) == 4, (a["share"], a["asks"]))
b = K.round(S["facts"], o, "r1"); Z = {x["id"]: x for x in b["answers"]}; L = lambda i: " ".join(Z[i]["lines"]); print("\n".join(f"{x['id']}: {x['state']} {x['why']}\n   " + "\n   ".join(x["lines"]) for x in b["answers"])) if "-v" in sys.argv else None
ok("limit: under the new one, over the old ones, and the new one is in doubt", "$119.030 million under" in L("limit") and "$473.970 million over" in L("limit") and "$2,011.970 million over" in L("limit") and Z["limit"]["state"] == "partly", L("limit")); ok("growth from the first estimate", "+45.9 percent in 19 years" in L("growth") and "$2,205.700 million, between 2008 and 2021" in L("growth"), L("growth"))
ok("the cost beyond the quoted number, with its proof", "$13,815.850 million" in L("outside") and "in 3 years, to the last digit" in L("outside"), L("outside")); ok("who pays: little room under the ceiling, and a contract without one", "$34.300 million is left" in L("exposure") and "No ceiling was found" in L("exposure"), L("exposure")); ok("what is left to obligate", "$104.797 million to go" in L("togo") and "$265.500 million to go" in L("togo") and "Together $370.297 million" in L("togo"), L("togo"))
ok("performance is not a number for the wrong ship", "-$895.1 million" in L("performance")); ok("what nobody answered stays open", {x["id"] for x in b["answers"] if x["state"] == "open"} == {"independent", "support", "asset", "weakness"}, {x["id"]: x["state"] for x in b["answers"]}); ok("progress is measured", b["share"] > .55 and "limit" in b["better"], (b["share"], b["better"])); ok("the questions are not asked twice", not set(a["asks"]) & set(b["asks"]), b["asks"])
R = K.report({"congress": "The estimate is $119.030 million under the newest limit."}); ok("every reader gets a part, with what is still open", all(r["name"] in R for r in C.VIEWS["roles"]) and "Still open:" in R)
x = [l for y in b["answers"] for l in y["lines"]]; ok("a model may word it", C.fair("It is $119.030 million under, that is about 45.9 percent more than at first.", x)); ok("a model can not bring a number", not C.fair("It will cost $14.2 billion.", x) and not C.fair("", x))
E = C.Case(T / "like", "weapon-cost-f35", ["F-35"]); fa = lambda t, y, **k: {"fact": t, "subject": "total acquisition cost", "period": str(y), "value": "", "ref": f"{y}.pdf::1", **k}
E.learn([fa("The F-35 total acquisition cost is $331,855.2 million in then-year dollars.", 2011), fa("The total F-35 Engine acquisition cost is $35,229.5 million in BY2012 dollars.", 2011), fa("The F-35 total acquisition cost is about $442 billion.", 2024), fa("The F-35 total acquisition cost is $321,400.0 million in constant FY2012 dollars.", 2019),
         fa("The F-35 unit cost is $162.4 million, total acquisition cost divided by 2,470.", 2023), *[fa(f"The F-35 fleet flew {i} hours.", 2020 + i) for i in range(5)]])
E.drop([fa("The F-35 total acquisition cost is $65,212.6M in constant 2012 dollars.", 2027, scope="F-35 Engine Subprogram")]); gr = E.answer(next(q for q in E.V["questions"] if q["id"] == "growth"))
ok("growth compares like with like: no part, no unit, one kind of dollars", "+33.2 percent" in gr["lines"][0] and E.parts() == ["engine"], (gr, E.parts()))
K.finish(); ok("a step forward: it goes on", K.s["dry"] == 0); [(K.round([], None, r), K.finish()) for r in ("r2", "r3")]; ok("two runs without a step: it rests", K.s["dry"] == 2)
ok("the page has its data", C.view(T / "case")[0]["roles"][0]["answers"])
# a mission
said = []
def model(role, m, effort=None):
    s = m[0]["content"]; said.append(s); r = json.dumps({"congress": "The estimate is $119.030 million under the newest limit, and that limit is in doubt.", "budget": "It will cost $99 billion.", "wonder": ["What did the 2024 weld faults cost on CVN 79?"]}) if "every reader" in s else json.dumps({"facts": [{"fact": x["fact"], "subject": x["subject"], "period": x["period"], "value": x["value"], "quote": x["fact"], "passage": "P1"} for x in S["facts"]]}) if '"passage"' in s and "facts" in s else '{"queries": []}' if "lead a search" in s else '{"more": [], "facts": [], "disputed": [], "objections": []}' if "JSON" in s else "Done [P1]."
    return {"model": role, "seconds": 1, "text": r}
Q = []
def search(b): Q.append(b["query"]); return {"claims": []} if b["mode"] == "claims" else {"results": [{"source": "a.pdf", "chunk": 1, "text": " ".join(x["fact"] for x in S["facts"][:9])}, {"source": "b.pdf", "chunk": 2, "text": " ".join(x["fact"] for x in S["facts"][9:])}]}
if hasattr(kh_lab.Lab, "_case"):
    L2 = kh_lab.Lab(T / "f", T / "ws", T / "r", None, None, None, search, model, lambda: [], lambda: {"raw": [], "live": []}, home=T / "lab", builtin=HERE / "solutions.json"); L2.names_fn = lambda: ["a.pdf"]; L2.atlas = kh_atlas.Atlas(T / "lab"); L2.study_fn = lambda b: C.study({**b, "pages": P})
    def go():
        s = L2.mem[L2.start({"mission": "solve", "rounds": 3, "params": {"solution": "weapon-cost-cvn79"}})["id"]]
        for _ in range(1200):
            if s["status"] not in ("running", "queued"): break
            time.sleep(.05)
        return s
    s = go(); c = s["ctx"].get("case") or {}; ok("a mission works on the case by itself", s["status"] in ("done", "waiting") and c.get("share", 0) > .3, (s["status"], s["why"], c, [e["text"] for e in s["events"]][-8:])); ok("open questions are searched", sum(q in {v["find"].format(s="CVN 79") for v in C.VIEWS["questions"]} for q in Q) >= 4, Q); w = c.get("words") or {}
    ok("words with a number that is not in the lines are thrown away", "congress" in w and "budget" not in w, (w, [e["text"] for e in s["events"]][-6:])); k2 = json.loads((T / "lab/case/weapon-cost-cvn79.json").read_text()); ok("what a reader would also ask is kept as a question of the case", any("weld" in x["find"] for x in k2["wonder"]), k2["wonder"]); n = len(said)
    s2 = go(); ok("the next run starts from the case, not from zero", len(json.loads((T / "lab/case/weapon-cost-cvn79.json").read_text())["runs"]) == 2)
    L2.study_fn = lambda b: 1 / 0; s3 = go(); ok("a study that breaks does not break the mission", s3["status"] in ("done", "waiting"), s3["why"])
print(f"{N - F} of {N} pass"); sys.exit(bool(F))
