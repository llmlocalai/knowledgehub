#!/usr/bin/env python3
"""kh_tie.py - plain code that compares facts. No model.

Two values disagree only when they answer the same question: the same thing measured, for the same ship or program and year, as told by the same
budget or law. The old check compared the free words of two labels, and on December 22, 2026 all 21 labels of a run were different, so it
reported "0 disagree" without one comparison. Here each fact is put in a slot first:
  what      cost cap, total estimate, advance procurement, full funding, cost to complete, contract, one part of the cost, or its own words
  year      the year the money is for, when the fact names one
  told by   the budget year, law or report the number comes from
Same slot and same amount: one fact with one more source. Same slot and another amount: they disagree, and a person or a model looks.
Same thing told by a later source: a history. The last one is what holds now, and the earlier ones stay with their year."""
from __future__ import annotations

import re

LINE = re.compile(r"- (?P<who>[^:$\n]{2,60}?), FY(?P<book>\d{4}) President's Budget: (?P<what>[^$\n]+?) \$(?P<val>-?[\d,]+\.\d+) million\.")   # the library joins the lines of a card into one, so a line is known by its words, not by its end
KINDS = (("cost cap", r"cost (?:cap|limitation)|limitation baseline|may not exceed|ship end cost of no more"), ("cost growth", r"(?:grew|growth|increased? (?:by|of)|percent|savings?)"), ("cost to complete", r"cost[ -]to[ -]complete|\bctc\b"),
         ("advance procurement", r"advance procurement"), ("full funding", r"full funding"), ("contract", r"\bcontract\b|\bawarded\b"), ("plans", r"\bplan costs?\b"), ("basic construction", r"basic construction"), ("change orders", r"change orders?"),
         ("electronics", r"\belectronics\b"), ("propulsion", r"propulsion equipment"), ("hull, mechanical and electrical", r"hm&e|hull, mechanical"), ("ordnance", r"\bordnance\b"), ("other cost", r"\bother costs?\b"), ("net funding", r"\bnet p-1\b"),
         ("research and development", r"rdt&e|research, development"), ("total estimate", r"total ship estimate|end cost|total (?:ship |estimated |procurement |acquisition )*costs?|procurement cost|total estimate|estimated cost|projected cost"))
MONTH = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
UNIT = {"b": 1000.0, "m": 1.0, "t": .001, "k": .001}


def amounts(t: str) -> list[tuple[float, float]]:
    """Dollar amounts of a text in millions, each with half a unit of its last printed digit. $11,398,000,000 and $11,398.0 million are one amount."""
    out = []
    for m in re.finditer(r"\$\s?(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?\s?-?(billion|million|thousand|B|M|K)?\b", str(t)):
        n, dec, u = m[1].replace(",", ""), m[2] or "", UNIT.get((m[3] or " ")[0].lower())
        if u is None:
            if len(n) < 7:
                continue                                     # no unit and too small to be plain dollars: nobody can tell what it means
            u = 1e-6
        out.append((float(n + dec) * u, .5 * u * 10 ** -(max(0, len(dec) - 1))))
    return out


def same(a: tuple, b: tuple) -> bool:
    return abs(a[0] - b[0]) <= max(a[1], b[1], .0005) * 1.02


def slot(f: dict) -> tuple | None:
    """(who, what, year, told by), or None when the fact holds no single amount."""
    if str(f.get("ref", "")).startswith(("USAspending/", "SAM-gov/", "SF-133/")) or ".xlsx::" in str(f.get("ref", "")):
        return None                                          # a sum over a table and a price on a page are two things: neither repeats nor contradicts the other
    t = f"{f.get('subject', '')} . {f.get('fact', '')}"
    am = amounts(f.get("value") or "") or amounts(f.get("fact", ""))
    if not am or any(not same(am[0], x) for x in am[1:]):
        return None
    low = t.lower()
    what = next((k for k, rx in KINDS if re.search(rx, low)), "")
    if not what:
        return None
    who = re.search(r"\b(CVN|DDG|SSN|SSBN|LHA|LPD|FFG|LCS|T-?AO|F)[ \-\u2011\u2013]?(\d{1,4}[A-C]?)\b(?! class)", t)
    law = re.search(r"FY ?(20\d\d) (?:NDAA|National Defense|appropriation)", t) or re.search(r"PLAW-(\d{3}publ\d+)", str(f.get("ref", "")))
    pb = re.search(r"(?:FY ?)?(20\d\d) (?:proposed |requested |submitted )?(?:President'?s Budget|budget|PB)|(?:President'?s Budget|PB|budget)(?: for| of)? ?(?:FY ?)?(20\d\d)", t, re.I)
    day = re.search(r"\b(January|February|March|April|May|June|July|August|September|October|November|December) (?:\d{1,2}, )?(20\d\d)", t)
    code = re.search(r"\b(20\d\d) (?:United States Code|U\.?S\.? ?C)|USCODE-(20\d\d)", t + " " + str(f.get("ref", "")))
    told = f"law {law[1]}" if law else f"budget {pb[1] or pb[2]}" if pb else f"code {code[1] or code[2]}" if code else f"notice {day[2]}-{MONTH.index(day[1]) + 1:02d}" if day else ""
    told = told or (f"period {' '.join(str(f['period']).lower().split())}" if f.get("period") else "")
    if not told:
        return None                                          # without its teller a number can neither agree nor disagree
    rest = t.replace(pb[0], " ") if pb else t
    y = re.search(r"(?:procurement|funding|complete)[^.]{0,30}?FY ?(20\d\d)", rest, re.I)
    return (f"{who[1]} {who[2]}".upper() if who else "", what, y[1] if y else "", told)


def tie(led: list[dict]) -> dict:
    """Marks repeats in place (f['also']) and returns what agrees, what disagrees and what changed over time."""
    slots: dict = {}
    for f in led:
        k = slot(f)
        if k:
            slots.setdefault(k, []).append((f, (amounts(f.get("value") or "") or amounts(f["fact"]))[0]))
    breaks, agree, drop = [], 0, set()
    for k, fs in slots.items():
        groups: list = []
        for f, a in fs:
            g = next((g for g in groups if same(g[0][1], a)), None)
            g.append((f, a)) if g else groups.append([(f, a)])
        for g in groups:
            keep = next((f for f, _ in g if f.get("by") == "table" or f.get("round") == 0), g[0][0])
            for f, _ in g:
                if f is not keep:
                    if f["ref"].split("::")[0] != keep["ref"].split("::")[0] and f["ref"] not in keep.setdefault("also", []):
                        keep["also"].append(f["ref"]); agree += 1
                    if f.get("round"):
                        drop.add(id(f))
        if len(groups) > 1:
            breaks.append({"subject": " ".join(x for x in (k[0], k[1], k[2] and f"FY{k[2]}") if x), "period": k[3], "values": {f"${g[0][1][0]:,.3f} million": [f["id"] for f, _ in g] for g in groups}})
    hist: dict = {}
    for (who, what, y, told), fs in slots.items():
        hist.setdefault((who, what, y), {})[told] = fs[0][1][0]
    line = [{"what": " ".join(x for x in (w, k, y and f"FY{y}") if x), "steps": sorted(([t, v] for t, v in d.items()), key=lambda z: (z[0].split(" ")[1], z[0]))} for (w, k, y), d in hist.items() if len(d) > 1]
    return {"compared": sum(len(v) for v in slots.values() if len(v) > 1), "placed": sum(map(len, slots.values())), "breaks": breaks, "agree": agree, "repeats": drop, "history": sorted(line, key=lambda x: -len(x["steps"]))[:30]}


def table_facts(passages: list[dict], names: list[str]) -> list[dict]:
    """Facts from passages that plain code wrote from a proven table (kh_books.py). No model reads them again: a copy can only lose something."""
    low, out = [n.lower() for n in names if re.search(r"\d", n)], []
    for p in passages:
        if ".cards.md::" not in p["ref"]:
            continue
        for m in LINE.finditer(p["text"]):
            if low and m["who"].lower() not in low and not any(re.search(rf"\b{re.escape(n)}\b", m["who"].lower()) for n in low):
                continue
            pg = re.search(r"page (\d+)\)", p["text"])
            out.append({"passage": p["id"], "fact": m[0][2:], "subject": f"{m['who']} {m['what']}", "period": f"FY{m['book']} President's Budget", "value": f"${m['val']} million", "quote": m[0][2:], "by": "table", "page": int(pg[1]) if pg else None})
    return out


def holes(led: list[dict]) -> list[str]:
    """A total has to be covered by the money behind it: advance procurement, full funding, cost to complete and the net request of the same budget.
    When it is not, a page is missing. Where the gap is just what another budget shows for one of them, that one is named. Rows of proven tables only."""
    by: dict = {}
    for f in led:
        m = re.match(r"(.+?) (Total Ship Estimate|Net P-1 Funding|Less (Advance Procurement|Subsequent Full Funding|Cost to Complete) FY (\d{4}))$", str(f.get("subject", "")))
        pb, a = re.search(r"FY(\d{4}) President", str(f.get("period", ""))), amounts(f.get("value") or "")
        if f.get("by") == "table" and m and pb and a:
            by.setdefault((m[1], pb[1]), {}).setdefault(m[3] or m[2], {})[m[4] or ""] = a[0][0]
    out = []
    for (who, pb), d in sorted(by.items()):
        if "Total Ship Estimate" not in d:
            continue
        total, have = d["Total Ship Estimate"][""], {k: sum(v.values()) for k, v in d.items() if k != "Total Ship Estimate"}
        gap = round(total - sum(have.values()), 3)
        if abs(gap) <= .01:
            continue
        like = next((k for (w, b), e in sorted(by.items(), reverse=True) if w == who and b != pb for k, v in e.items() if k not in have and k != "Total Ship Estimate" and abs(sum(v.values()) - gap) <= .01), "")
        out.append(f"{who}, budget of FY {pb}: the money found covers ${total - gap:,.3f} of ${total:,.3f} million. " + (f"The missing ${gap:,.3f} million is just its {like.lower()} in another budget, so that page was not read" if like else f"${gap:,.3f} million has no source yet"))
    return out
