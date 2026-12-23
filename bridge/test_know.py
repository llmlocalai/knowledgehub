#!/usr/bin/env python3
"""Tests for kh_tie.py, kh_books.py, kh_ocr.py and kh_words.py. No model, no database, nothing outside a temporary folder.   python3 test_know.py"""
import json, os, sys, tempfile
from pathlib import Path
T = Path(tempfile.mkdtemp(prefix="kh-know-")); os.environ["KH_AI_DATA"] = str(T); sys.path.insert(0, str(Path(__file__).resolve().parent))
import kh_books as B, kh_ocr as O, kh_tie as K, kh_words as W  # noqa: E402
N = [0, 0]
def ok(what, good, more=""):
    N[0] += bool(good); N[1] += 1; print("ok  " if good else "FAIL", what, "" if good else more)
F = lambda i, fact, value, ref="a.pdf::1", **k: {"id": i, "fact": fact, "subject": k.pop("subject", ""), "period": k.pop("period", ""), "value": value, "quote": fact, "ref": ref, "round": 1, "ok": True, **k}

# ---- comparing facts
ok("dollars and millions are one amount", K.same(K.amounts("$11,398,000,000")[0], K.amounts("$11,398.0 million")[0]) and not K.same(K.amounts("$11,398 million")[0], K.amounts("$11,498 million")[0]))
ok("a rounded amount agrees with the exact one, a different one does not", K.same(K.amounts("$13.2 billion")[0], K.amounts("$13,195.970 million")[0]) and not K.same(K.amounts("$13.2 billion")[0], K.amounts("$13,409.970 million")[0]))
ok("a number without a unit is not guessed", K.amounts("$150") == [])
led = [F("F1", "The FY2018 NDAA set the cost cap of CVN 79 at $11,398,000,000.", "$11,398,000,000", "law.pdf::1"), F("F2", "The FY2018 NDAA put a cost limitation of $11,398.0 million on CVN-79.", "$11,398.0 million", "crs.pdf::9"),
       F("F3", "The FY2014 NDAA revised the cost cap of CVN 79 to $11,498.0 million.", "$11,498.0 million", "crs.pdf::8"), F("F4", "The FY2018 NDAA set a cost cap for CVN 79 of $12,000.0 million.", "$12,000.0 million", "blog.pdf::1"),
       F("F5", "CVN 79 grew from $11,498.0 million to $13,196.0 million.", "$11,498.0 million to $13,196.0 million"), F("F6", "CVN 80 has a cost cap of $11,398.0 million in the FY2018 NDAA.", "$11,398.0 million")]
t = K.tie(led)
ok("two labels in other words are still compared", t["compared"] == 3 and t["agree"] == 1 and led[0]["also"] == ["crs.pdf::9"], t)
ok("a real contradiction is found", len(t["breaks"]) == 1 and "CVN 79 cost cap" in t["breaks"][0]["subject"] and t["breaks"][0]["period"] == "law 2018", t["breaks"])
ok("the repeat goes, the first stays", [f["id"] for f in led if id(f) in t["repeats"]] == ["F2"])
ok("a later law is a history, not a contradiction", any(h["what"] == "CVN 79 cost cap" and [s[0] for s in h["steps"]] == ["law 2014", "law 2018"] for h in t["history"]), t["history"])
ok("two amounts in one fact are not compared", K.slot(led[4]) is None and K.slot(led[5])[0] == "CVN 80")

# ---- a cost sheet drawn here, read back by the place of its words
import pymupdf  # noqa: E402
def book(fy, wrong=0.0):
    f = B.RAW / f"FY{fy}/03_Navy-MarineCorps/30_Procurement/FY{fy}_PB_NAVY_PROC_Shipbuilding-and-Conversion-Navy.pdf"; f.parent.mkdir(parents=True, exist_ok=True)
    d = pymupdf.open(); p = d.new_page(width=800); y = 40
    for l in ("LI 2001 - Carrier Program", "Exhibit P-27, Ship Production Schedule: PB", "Delivery Date", "CVN 79", "Some Yard", "2013", "Jun 2015", "CVN 80 (1)", "Some Yard", "2018", "Jan 2019"): p.insert_text((40, y), l); y += 14
    p = d.new_page(width=800); p.insert_text((40, 40), "LI 2001 - Carrier Program"); p.insert_text((40, 60), "Exhibit P-5c, Ship Cost Analysis: PB"); p.insert_text((300, 90), "FY 2013"); p.insert_text((500, 90), "FY 2018"); y = 120
    for a, b, c in (("Plan Costs", "898.865", "433.200"), ("A line nobody expected", "10.000", "1.000"), ("Total Ship Estimate", "908.865", f"{434.2 + wrong:.3f}"), ("Less Advance Procurement FY 2007", "52.750", "-"), ("Net P-1 Funding", "856.115", "434.200")):
        p.insert_text((40, y), a); p.insert_text((310, y), b); p.insert_text((510, y), c); y += 16
    d.save(f); return f
r = B.read(book(2027)); s = {x["year"]: x for x in r["ships"]}
ok("each number goes to the ship of its column", dict(s[2013]["rows"])["Plan Costs"] == "898.865" and dict(s[2018]["rows"])["Plan Costs"] == "433.200", r)
ok("the ship's name comes from the schedule of the same book", s[2013]["hulls"] == ["CVN 79"] and s[2018]["hulls"] == ["CVN 80"])
ok("a line nobody named still counts in the sum", s[2013]["net"] and "A line nobody expected" in dict(s[2013]["rows"]))
r2 = B.read(book(2026, wrong=5)); ok("a column whose parts do not add up is left out and named", [x["year"] for x in r2["ships"]] == [2013] and "the parts give" in r2["bad"][0], r2["bad"])
B.build(True, say=lambda *_: None); c = (B.OUT / "FY2027_PB_NAVY_PROC_Shipbuilding-and-Conversion-Navy.cards.md"); ok("the book and its cards lie in the library", c.exists() and c.with_name(c.name.replace(".cards.md", ".pdf")).exists())
P = [{"id": "P1", "ref": "x/FY2027.cards.md::3", "text": c.read_text()}, {"id": "P2", "ref": "x/other.pdf::1", "text": c.read_text()}]
g = K.table_facts(P, ["CVN 79", "Ford class"]); ok("only the ship of the brief is taken, and only from tables", len(g) == 5 and all("CVN 79" in x["fact"] and x["passage"] == "P1" for x in g), [x["fact"] for x in g])
J = [{"id": "P1", "ref": "x/FY2027.cards.md::3", "text": c.read_text().replace("\n- ", " - ")}]; j = K.table_facts(J, ["CVN 79"])
ok("the library joins the lines of a card, and each number is still a fact of its own", [x["value"] for x in j] == [x["value"] for x in g] and all(x["fact"].count("$") == 1 for x in j), [x["fact"][:200] for x in j])
ok("a table fact has its place", K.slot({**g[2], "ref": "x"}) == ("CVN 79", "total estimate", "", "budget 2027") and K.slot({**g[3], "ref": "x"})[1:3] == ("advance procurement", "2007"), [K.slot({**x, "ref": "x"}) for x in g])

# ---- scans
O.LIST.mkdir(parents=True, exist_ok=True); shots = []
for n in ("a", "b"): d = pymupdf.open(); d.new_page().insert_text((40, 40), n); (O.RAW / "11-X").mkdir(parents=True, exist_ok=True); d.save(O.RAW / f"11-X/{n}.pdf")
(O.LIST / "needs-ocr-2026-12-22.csv").write_text("\ufefffile\n11-X/a.pdf\n11-X/b.pdf\n11-X/gone.pdf\n", encoding="utf-8")
def eye(png): shots.append(1); return [(.1, .1, "DD 1415 reprogramming action", .9), (.101, .6, "1,250", .9), (.3, .1, "faint words here and there", .9 if len(shots) == 1 else .1)] if len(shots) == 1 else [(.1, .1, "??", .2)]
O.run(5, eye); st = json.loads((O.OUT / "state.json").read_text()); ix = O.index()
ok("each scan is read once and counted", st["scans"] == 2 and st["read"] == 2 and len(shots) == 2, st); ok("an unsure reading is named", st["unsure"] == ["11-X/b.pdf"])
O.run(5, eye); ok("a second run reads nothing again", len(shots) == 2)
h = ix["11-X/a.pdf"]["sha"]; ok("one height is one row", json.loads((O.OUT / h[:2] / f"{h}.json").read_text())["text"][0].splitlines()[0] == "DD 1415 reprogramming action  1,250")

# ---- the word trial's verdict
row = lambda hit, sec=1.0: {"same10": hit, "rank": int(hit), "seconds": sec}
ok("luck does not switch it on", not W.judge([row(0)] * 3 + [row(1)] * 7, [row(1)] * 3 + [row(1)] * 7)["keep"]); ok("a clear win does", W.judge([row(0)] * 9 + [row(1)] * 9, [row(1)] * 8 + [row(0)] + [row(1)] * 9)["keep"])
ok("not when it is twice as slow", not W.judge([row(0)] * 9, [row(1, 2.2)] * 9)["keep"]); ok("not when it loses", not W.judge([row(1)] * 9, [row(0)] * 9)["keep"])
print(f"{N[0]} of {N[1]} pass"); sys.exit(N[0] != N[1])
