#!/usr/bin/env python3
"""kh_brain.py - the linked view of what the library can prove. Plain code, no model.

  things   ship class, ship, the sheet of one ship in one budget, the lines on it, laws and notices that speak about it
  links    belongs to, told by, part of, pays for, comes after, limits, read by a mission
  checks   the parts add up to the total. The money behind it adds up to the same total
  dates    every sheet belongs to a budget year, every law and notice to its own year. So the page can show what was known then

A link is drawn only when a printed table or a quoted sentence holds it. Links that a model guessed are left out on purpose: on October 7, 2026 a list
of concepts that a model had written held 126,696 "trusted" names, and people's names and half sentences were among them.

  kh_brain.py build     writes public/foundry-app/brain.json and data/reference/brain.json
  kh_brain.py show      the counts and what the links found"""
from __future__ import annotations

import json, os, re, sys, time
from pathlib import Path

import kh_tie

AI = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA"))
CARDS = AI / "knowledge-bank/DOD-FM-Knowledge-Bank/11-Budget-Justification/02_Procurement/Navy-Shipbuilding-SCN"
LEDGERS, REF, SITE = AI / "logs/hub-lab/ledgers", AI / "data/reference/brain.json", AI / "git/knowledgehub/public/foundry-app/brain.json"
LINE = re.compile(r"- (?P<who>[^:$\n]{2,120}?), FY(?P<pb>\d{4}) President's Budget: (?P<what>[^$\n]+?) \$(?P<v>-?[\d,]+\.\d+) million\.")
HEAD = re.compile(r"^(?P<who>.+?) \((?P<klass>[^()]+(?:\([^()]*\)[^()]*)*), funded in FY(?P<fy>\d{4})\)\. Source: .*?line (?P<line>\w+), page (?P<page>\d+)\)", re.M)
PARTS = {"Plan Costs", "Basic Construction/Conversion", "Basic Construction", "Change Orders", "Electronics", "Propulsion Equipment", "Hull, Mechanical, and Electrical (HM&E)", "(HM&E)", "Ordnance", "Other Cost",
         "Technology Insertion", "Design", "Plans/Conversion", "GFE"}
NEAR = .05                                                    # half a unit of the last printed digit, for a sum of many lines


def money(what: str) -> tuple[str, str, bool]:
    """(kind of money, year, was the printed label cut?). A long label runs over two lines in the book, and the reader kept only the end of it."""
    y = re.search(r"(\d{4})\s*$", what)
    k = re.sub(r"^Less\s+", "", re.sub(r"\s*(?:FY)?\s*\d{4}\s*$", "", what)).strip()
    if what.startswith("Net"):
        return "Net request of its own year", "", False
    return (k, y[1] if y else "", False) if what.startswith("Less") and k and k != "FY" else ("Label cut in the book", y[1] if y else "", True)


def sheets() -> dict:
    out: dict = {}
    for f in sorted(CARDS.glob("FY*.cards.md")):
        t = f.read_text(encoding="utf-8")
        for m in HEAD.finditer(t):
            pb = f.name[2:6]
            out.setdefault((m["who"], pb), {"parts": {}, "money": [], "cut": 0}).update(klass=m["klass"], fund=m["fy"], line=m["line"], page=int(m["page"]))
        for m in LINE.finditer(t):
            s = out.setdefault((m["who"], m["pb"]), {"parts": {}, "money": [], "cut": 0})
            w, v = m["what"].strip(), float(m["v"].replace(",", ""))
            if w == "Total Ship Estimate":
                s["total"] = v
            elif w in PARTS:
                s["parts"][w.replace("Hull, Mechanical, and Electrical (HM&E)", "Hull and machinery").replace("(HM&E)", "Hull and machinery").replace("Basic Construction/Conversion", "Basic construction").replace("Basic Construction", "Basic construction")] = v
            else:
                k, y, cut = money(w)
                s["money"].append([k, y, v]); s["cut"] += cut
    return {k: s for k, s in out.items() if "total" in s}


def said(led: list[dict]) -> list[dict]:
    """Laws, notices and statements that hold one amount, with the year they were known. Facts without a date are kept and say so."""
    out = []
    for f in led:
        if f.get("by") == "table" or not f.get("ok", True):
            continue
        k, am = kh_tie.slot(f), kh_tie.amounts(f.get("value") or "") or kh_tie.amounts(f.get("fact", ""))
        # the year it was known, not the year it speaks of. A report of 2026 that tells about 2013 was not known in 2013. Only a law or a dated notice has a year of its own here
        law = "limit" if re.search(r"cost (?:cap|limitation)|end cost of no more", f"{f.get('subject', '')} {f['fact']}", re.I) else ""
        y = (re.search(r"FY ?(20\d\d) NDAA", f"{f.get('period', '')} {f['fact']}") or re.search(r"(?:January|February|March|April|May|June|July|August|September|October|November|December) (20\d\d)", f["fact"])) if law else None
        if law and len(am) == 2 and re.search(r"\bfrom\b.*\bto\b", f["fact"] + f["quote"], re.I):
            am = [max(am)]                                    # raised from one amount to another: the new one holds
        out.append({"id": f["id"], "what": law or (k[1] if k else "") or "statement", "fact": f["fact"], "quote": f["quote"][:420], "ref": f["ref"].split("/")[-1], "y": int(y[1]) if y else None, "kb": (int(y[1]) + (1 if "NDAA" in y[0] else 2)) if y else None,          # the first budget that came out after it: the law of FY 2018 is of December 2017, the budget of FY 2019 of early 2018
                     "v": round(am[0][0], 3) if len(am) == 1 else None})
    return out


def read_by(led: list[dict]) -> dict:
    """{budget year: kinds of page a mission really read}. From the ledger, so it cannot claim more than it holds."""
    out: dict = {}
    for f in led:
        pb = re.search(r"FY(\d{4}) President", str(f.get("period", "")))
        if f.get("by") == "table" and pb:
            s = str(f["subject"])
            out.setdefault(pb[1], set()).add("advance" if "Advance Procurement" in s else "money" if re.search(r"Less |Net P-1", s) else "parts")
    return {k: sorted(v) for k, v in out.items()}


def build() -> dict:
    S, ships, lines, both, cut = sheets(), {}, 0, 0, 0
    for (who, pb), s in S.items():
        a, b = sum(s["parts"].values()) - s["total"], sum(m[2] for m in s["money"]) - s["total"]
        ok = [abs(a) <= NEAR, abs(b) <= NEAR]
        lines += len(s["parts"]) + len(s["money"]) + 1; both += all(ok); cut += s["cut"]
        x = ships.setdefault(who, {"id": who, "klass": s.get("klass", ""), "fund": s.get("fund", ""), "sheets": {}})
        x["klass"], x["fund"] = s.get("klass") or x["klass"], s.get("fund") or x["fund"]
        x["sheets"][pb] = {"t": s["total"], "parts": list(s["parts"].items()), "money": s["money"], "page": s.get("page"), "line": s.get("line"), "ok": ok, "cut": s["cut"]}
    facts = 0
    for f in sorted(LEDGERS.glob("*.json")):
        led = json.loads(f.read_text(encoding="utf-8"))
        facts += len(led)
        for who in {m[1] for x in led if x.get("by") == "table" and (m := re.match(r"(.+?) (?:Total Ship Estimate|Net P-1)", str(x.get("subject", ""))))}:
            if who in ships:
                ships[who].update(said=said(led), read=read_by(led), solution=f.stem, holes=kh_tie.holes(led))
    n = {"books": len({pb for _, pb in S}), "values": lines, "classes": len({x["klass"] for x in ships.values()}), "ships": len(ships), "sheets": len(S), "checks": 2 * len(S), "closed": both, "cut": cut, "mission_facts": facts,
         "said": sum(len(x.get("said") or []) for x in ships.values())}
    # one link for each: line to sheet, sheet to ship, sheet to budget, sheet to the one before, ship to class, law or notice to ship
    n["links"] = (lines - len(S)) + 2 * len(S) + sum(len(x["sheets"]) - 1 for x in ships.values()) + len(ships) + n["said"]
    return {"at": time.strftime("%Y-%m-%d %H:%M"), "unit": "then-year dollars in millions", "n": n, "ships": sorted(ships.values(), key=lambda x: (x["klass"], x["id"]))}


def main() -> int:
    d = build()
    if (sys.argv[1:] or ["show"])[0] == "build":
        for p in (REF, SITE):
            if p.parent.is_dir():
                t = p.with_suffix(".tmp"); t.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"); t.replace(p)
    n = d["n"]
    print(f"{n['ships']} ships and groups, {n['sheets']} sheets from {n['books']} books, {n['values']} values, {n['links']} links. {n['closed']} of {n['sheets']} sheets close on both sides. {n['cut']} labels are cut.")
    print(f"DONE {n['links']} links, each held by a printed table or a quote")
    return 0


if __name__ == "__main__":
    sys.exit(main())
