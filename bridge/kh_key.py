#!/usr/bin/env python3
"""kh_key.py - the answer key: 30 CVN 79 values that no model wrote, so a mission is scored against something it cannot have invented.

  prepare        plain code finds each value in the shipbuilding books and proves it with the sheet's own sums: the parts add up to the printed
                 total, and the total less every "Less" line gives the printed net. A value without a proof stays open for a person
  page <slot>    draws the page with the line marked, for the site
put() takes what a person read from the page, a second reading of the same value. score() holds a finished run against the key.
Everything lies in evals/keys, a folder that generated code cannot read and that no mission is told about.
"""
from __future__ import annotations

import base64, json, os, re, sys, time
from pathlib import Path

AI = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA"))
BOOKS = AI / "knowledge-bank/DOD-FM-Knowledge-Bank/_raw/11-Budget-Justification"
KEYS = AI / "evals/keys"
SLOTS, KEY, SCORE = KEYS / "cvn79-slots.json", KEYS / "cvn79.json", KEYS / "cvn79-score.json"
SOLUTION, NEED = "weapon-cost-cvn79", 30
SHIP = "2013"                                                 # CVN 79 stands in the column of its year of full funding
TOTAL = r"^Total Ship Estimate"
PARTS = [("Plans", r"^Plan Costs", r"\bplans?\b(?! to)"), ("Basic construction", r"^Basic Construction", r"basic const"), ("Change orders", r"^Change Orders", r"change orders?"), ("Electronics", r"^Electronics", r"electronics"),
         ("Propulsion equipment", r"^Propulsion Equipment", r"propulsion"), ("Hull, mechanical and electrical", r"^Hull, Mechanical", r"hm&e|hull,? mechanical"), ("Ordnance", r"^Ordnance", r"ordnance"), ("Other cost", r"^Other Cost", r"other costs?")]
SAYS = {"total": r"total ship estimate|end cost|total (?:ship )?cost|total estimate", "ap": r"advance procurement", "ff": r"subsequent.{0,12}full funding|full funding"}


def _read(p: Path, d):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return d


def _write(p: Path, o) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    t = p.with_suffix(".tmp")
    t.write_text(json.dumps(o, indent=1), encoding="utf-8")
    t.replace(p)


# ---- where the values stand
def _lines(page) -> list[list]:
    """The words of a page as printed lines, left to right."""
    out: list = []
    for w in sorted(page.get_text("words"), key=lambda w: ((w[1] + w[3]) / 2, w[0])):
        y = (w[1] + w[3]) / 2
        if out and abs(out[-1][0] - y) < 2.6:
            out[-1][1].append(w)
        else:
            out.append([y, [w]])
    return [sorted(ws, key=lambda w: w[0]) for _, ws in out]


def _sheet(doc):
    """The ship cost analysis of the carrier line. It has CVN 79 in one of its columns."""
    for i, p in enumerate(doc):
        t = p.get_text()
        if "Ship Cost Analysis" in t and "Carrier Replacement" in t and "Plan Costs" in t and re.search(rf"FY {SHIP}\b", t):
            return i
    return None


def _values(page) -> dict:
    """Printed label -> (value, box of the line, box of the number), from the column of CVN 79."""
    ls = _lines(page)
    head = next((l for l in ls if len(re.findall(r"FY (\d{4})", " ".join(w[4] for w in l))) in (1, 2, 3) and any(w[4] == SHIP for w in l) and not any(w[4].startswith(("Less", "PB")) for w in l)), None)
    if not head:
        return {}
    cols = [(w[4], (w[0] + w[2]) / 2) for w in head if re.fullmatch(r"\d{4}", w[4])]
    me = next(x for y, x in cols if y == SHIP)
    out = {}
    for l in ls:
        num = [w for w in l if re.fullmatch(r"[\d,]*\d\.\d{3}", w[4])]
        text = " ".join(w[4] for w in l if not re.fullmatch(r"[\d,.\-]+|\(†\)", w[4]) or re.fullmatch(r"\d{4}", w[4]))
        mine = [w for w in num if min(cols, key=lambda c: abs(c[1] - (w[0] + w[2]) / 2))[0] == SHIP]
        if text and len(mine) == 1:
            w = mine[0]
            out.setdefault(text, (w[4], [min(x[0] for x in l), min(x[1] for x in l), w[2], max(x[3] for x in l)], list(w[:4])))
    return out if me else {}


def prepare(say=print) -> int:
    import pymupdf
    got = {}
    for f in sorted(BOOKS.glob("FY20*/03_Navy-MarineCorps/30_Procurement/FY*_PB_NAVY_PROC_Shipbuilding-and-Conversion-Navy.pdf")):
        fy = int(f.name[2:6])
        with pymupdf.open(f) as d:
            i = _sheet(d)
            if i is None:
                say(f"FY{fy}: no cost sheet of this form"); continue
            v = _values(d[i])
            more = _values(d[i + 1]) if i + 1 < len(d) and "Ship Cost Analysis" in d[i + 1].get_text() else {}      # a long sheet goes on
            ok = proofs(v, more)
            got[fy] = (str(f.relative_to(AI)), i + 1, v, ok)
            say(f"FY{fy}: page {i + 1}, {len(v)} values for CVN 79. The parts {'add up to the total' if ok['parts'] else 'do NOT add up'}, the net {'fits' if ok['net'] else 'could not be shown'}")
    if not got:
        say("ERROR no shipbuilding book was found"); return 1
    new, slots = max(got), []

    def add(kind, label, fy, rx, **kw):
        f, pg, v, ok = got[fy]
        hit = [(k, x) for k, x in v.items() if re.search(rx, k)]
        if len(hit) == 1:
            k, (val, line, box) = hit[0]
            slots.append({"id": f"{kind}-{fy}" + (f"-{kw['n']}" if "n" in kw else ""), "kind": kind, "label": label, "printed": k, "book": fy, "file": f, "page": pg, "line": line, "box": box, "read": val, "proof": ok["parts"] if kind in ("total", "part") else ok["net"], **kw})
        else:
            say(f"  not found once: {label}, FY{fy}")
    for fy in sorted(got, reverse=True)[:11]:
        add("total", "Total ship estimate", fy, TOTAL)
    for n, (label, rx, _) in enumerate(PARTS):
        add("part", label, new, rx, n=n)
    for y in range(2007, 2013):
        add("ap", f"Advance procurement of FY {y}", new, rf"^Less Advance Procurement FY {y}$", n=y)
    for y in range(2014, 2019):
        add("ff", f"Later full funding of FY {y}", new, rf"^Less Subsequent Full Funding FY {y}$", n=y)
    slots = slots[:NEED]
    _write(SLOTS, {"at": time.time(), "ship": "CVN 79", "slots": slots})
    k = _read(KEY, {"ship": "CVN 79", "unit": "$ in millions", "rows": []})
    mine = {r["id"]: r for r in k["rows"] if r.get("by") == "owner"}                   # what a person read stays
    k["rows"] = [mine.get(s["id"]) or _row(s, s["read"], "code", True) for s in slots if s["id"] in mine or s["proof"]]
    _write(KEY, k)
    say(f"DONE {len(k['rows'])} of {NEED} values are in the key, each proven by a sum or read by you")
    return 0 if len(k["rows"]) >= NEED else 1


def proofs(v: dict, more: dict) -> dict:
    """What the sheet itself proves. Empty text when a sum does not come out."""
    n = lambda x: number(x[0])
    total = next((n(x) for k, x in v.items() if re.search(TOTAL, k)), None)
    parts = [n(x) for _, rx, _ in PARTS for k, x in v.items() if re.search(rx, k)]
    less = [n(x) for d in (v, more) for k, x in d.items() if k.startswith("Less ")]
    net = next((n(x) for d in (v, more) for k, x in d.items() if k.startswith("Net P-1")), 0.0 if less else None)     # a finished ship prints a dash
    return {"parts": f"The {len(parts)} parts add up to the printed total." if total and len(parts) == len(PARTS) and abs(sum(parts) - total) < .0025 else "",
            "net": "The total less all the lines under it gives the printed net." if total and net is not None and less and abs(total - sum(less) - net) < .0065 else ""}


def _row(s: dict, typed: str, by: str, same: bool) -> dict:
    return {**{x: s.get(x) for x in ("id", "kind", "label", "book", "page", "file", "n", "proof")}, "typed": str(typed).strip()[:24], "value": number(typed), "by": by, "agrees": same, "at": time.strftime("%Y-%m-%d %H:%M")}


def page(slot: str) -> dict:
    """The table with one line marked. The number itself is what the owner reads."""
    import pymupdf
    s = next((x for x in _read(SLOTS, {}).get("slots", []) if x["id"] == slot), None)
    if not s:
        return {"error": "there is no such value"}
    with pymupdf.open(AI / s["file"]) as d:
        p = d[s["page"] - 1]
        x0, y0, x1, y1 = s["line"]
        ls = [l for l in _lines(p) if any(re.fullmatch(r"[\d,]*\d\.\d{3}", w[4]) for w in l)]
        top = next((min(w[1] for w in l) for l in _lines(p) if any(w[4] == SHIP for w in l) and any(w[4] == "FY" for w in l) and not any(w[4].startswith(("PB", "Less")) for w in l)), y0 - 90)
        first, last = min(w[1] for l in ls for w in l) - 2, max(w[3] for l in ls for w in l) + 3
        p.draw_rect(pymupdf.Rect(x0 - 3, y0 - 1.5, x1 + 4, y1 + 1.5), color=None, fill=(1, .86, .36), overlay=False)
        bx = pymupdf.Rect(s["box"]); p.draw_rect(pymupdf.Rect(bx.x0 - 5, bx.y0 - 1, bx.x1 + 4, bx.y1 + 1), color=(.79, .18, .08), width=1.6)
        left, right = max(0, min(w[0] for l in ls for w in l) - 6), min(p.rect.width, max((w[2] for l in ls for w in l if w[0] <= s["box"][2]), default=x1) + 8)
        # the heads of the columns, then the line with four lines on each side
        a, b = max(first, min((min(w[1] for w in l) - 2 for l in ls if y0 - 50 <= min(w[1] for w in l) <= y0), default=y0)), min(last, y1 + 50)
        cuts = [(max(0, top - 4), b)] if a <= first + 14 else [(max(0, top - 4), first), (a, b)]
        with pymupdf.open() as o:
            q = o.new_page(width=right - left, height=sum(z - y for y, z in cuts) + 7 * (len(cuts) - 1))
            y = 0
            for c0, c1 in cuts:
                q.show_pdf_page(pymupdf.Rect(0, y, right - left, y + c1 - c0), d, s["page"] - 1, clip=pymupdf.Rect(left, c0, right, c1))
                y += c1 - c0 + 7
            px = q.get_pixmap(matrix=pymupdf.Matrix(2.4, 2.4), alpha=False)
        return {"id": slot, "png": base64.b64encode(px.tobytes("png")).decode(), "w": px.width, "h": px.height}


# ---- what the owner typed
def number(t: str) -> float | None:
    t = re.sub(r"[\s$,]|USD|million|M$", "", str(t), flags=re.I)
    return float(t) if re.fullmatch(r"\d{1,9}(\.\d{1,6})?", t) else None


def state() -> dict:
    sl, k, sc = _read(SLOTS, {}), _read(KEY, {}), _read(SCORE, None)
    have = {r["id"]: r for r in k.get("rows", [])}
    return {"ship": "CVN 79", "need": NEED, "at": sl.get("at"), "n": len(have), "score": sc and {x: sc.get(x) for x in ("right", "wrong_accepted", "missing", "n", "at")},
            "slots": [{**{x: s[x] for x in ("id", "kind", "label", "book", "page")}, **{y: have.get(s["id"], {}).get(y) for y in ("agrees", "by", "proof")}, "value": have.get(s["id"], {}).get("typed") if have.get(s["id"], {}).get("by") == "owner" else None} for s in sl.get("slots", [])]}


def put(slot: str, typed: str, sure: bool = False) -> dict:
    s = next((x for x in _read(SLOTS, {}).get("slots", []) if x["id"] == slot), None)
    v = number(typed)
    if not s:
        raise ValueError("there is no such value")
    if v is None:
        raise ValueError("type only the number, for example 12,699.970")
    same = abs(v - number(s["read"])) < 0.0005
    if not same and not sure:
        return {"id": slot, "state": "differs"}
    k = _read(KEY, {"ship": "CVN 79", "unit": "$ in millions", "rows": []})
    k["rows"] = [r for r in k["rows"] if r["id"] != slot] + [_row(s, typed, "owner", same)]
    _write(KEY, k)
    return {"id": slot, "state": "kept" if same else "kept, differs", "n": len(k["rows"])}


def drop(slot: str) -> dict:
    """Take back what a person typed. The value that the sums prove comes back in its place."""
    s = next((x for x in _read(SLOTS, {}).get("slots", []) if x["id"] == slot), None)
    k = _read(KEY, {"rows": []})
    k["rows"] = [r for r in k["rows"] if r["id"] != slot] + ([_row(s, s["read"], "code", True)] if s and s.get("proof") else [])
    _write(KEY, k)
    return {"id": slot, "state": "open", "n": len(k["rows"])}


# ---- a run against the key
def amounts(t: str) -> list[tuple[float, float]]:
    """Dollar amounts in a text, in millions, each with half a unit of its last printed digit."""
    out = []
    for m in re.finditer(r"\$?\s?(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?\s?(billion|million|thousand|B|M|K)?\b", t):
        u = {"b": 1000.0, "m": 1.0, "t": .001, "k": .001}.get((m[3] or " ")[0].lower())
        if u is None:
            u = 1e-6 if "," in m[1] and len(m[1]) > 9 else 1.0 if m[2] and len(m[2]) == 4 else None
        if u:
            out.append((float(m[1].replace(",", "") + (m[2] or "")) * u, .5 * u * 10 ** -(len(m[2]) - 1 if m[2] else 0)))
    return out


def score(facts: list[dict], flow: str = "") -> dict | None:
    rows = _read(KEY, {}).get("rows", [])
    if not rows:
        return None
    res = []
    for r in rows:
        rx = {"part": PARTS[r["n"]][2] if r["kind"] == "part" else ""}.get(r["kind"]) or SAYS[r["kind"]]
        cand = []
        for f in facts:
            t = f"{f.get('fact', '')} {f.get('subject', '')} {f.get('period', '')}"
            here = f"FY{r['book']}_PB_NAVY_PROC_Shipbuilding" in str(f.get("ref", "")) or re.search(rf"(?:PB|President'?s Budget|budget)\s*(?:for |of )?(?:FY\s?)?{r['book']}|FY\s?{r['book']} (?:President|PB|budget)", t, re.I)
            if here and re.search(rx, t, re.I) and (r["kind"] not in ("ap", "ff") or str(r["n"]) in t) and (r["kind"] == "total" or not re.search(SAYS["total"].split("|")[0], t, re.I)):
                cand.append(f)
        hit = [f for f in cand if any(abs(a - r["value"]) <= max(h, .0005) and h <= r["value"] * .005 for a, h in amounts(f"{f.get('value') or ''} {f.get('fact', '')}"))]
        res.append({"id": r["id"], "is": "right" if hit else "wrong" if cand else "missing", "facts": [f.get("id") for f in (hit or cand)[:4]]})
    n = lambda k: sum(x["is"] == k for x in res)
    out = {"at": time.time(), "flow": flow, "n": len(rows), "right": n("right"), "wrong_accepted": n("wrong"), "missing": n("missing"), "rows": res}
    _write(SCORE, out)
    return out


if __name__ == "__main__":
    if sys.argv[1:2] == ["prepare"]:
        sys.exit(prepare())
    if len(sys.argv) == 3 and sys.argv[1] == "page":
        try:
            v = page(sys.argv[2])
        except Exception as e:  # noqa: BLE001
            v = {"error": f"the page could not be drawn: {type(e).__name__}: {e}"[:300]}
        print("@@KH@@" + json.dumps(v)); sys.exit(0)
    sys.exit(__doc__)
