"""Answers from tables, for the questions of the readers (views-dod-fm.json). Plain code: every line is made from rows with a page. A question whose rows are missing stays open.
    python kh_answer.py "CVN 79"          python kh_answer.py "F-35"
Sources: data/reference/programs/*.json (kh_programs.py), jbook.sqlite, gold.sqlite, outside.sqlite."""
from __future__ import annotations
import json, os, re, sqlite3, sys
from functools import lru_cache
from pathlib import Path

AI = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA")); REF = AI / "data/reference"
m = lambda v: ("minus " if v < 0 else "") + (f"${abs(v):,.1f} million" if abs(v) < 1e5 else f"${abs(v) / 1e3:,.1f} billion")
pct = lambda v: f"{abs(v):.1f} percent {'over' if v >= 0 else 'under'}"


@lru_cache(None)
def T(n):
    f = Path(os.environ.get("WP_OUT") or REF / "programs") / f"{n}.json"
    return json.loads(f.read_text())["rows"] if f.exists() else []


def db(n):
    f = Path(os.environ.get({"jbook.sqlite": "KH_JBOOK"}.get(n, "-")) or REF / n)
    return sqlite3.connect(f"file:{f}?mode=ro", uri=True) if f.exists() else None


def find(names):
    """The program, and the hull or part when the name means one ship of a class."""
    P = [p for p in T("programs") if not p.get("auto")]; rx = [re.compile(r"\b" + re.sub(r"[ -]+", "[ -]?", re.escape(n).replace(r"\ ", " ").replace(r"\-", "-")) + r"\b", re.I) for n in names if len(n) > 2]
    for r in rx:                                              # in the order the owner wrote them: "CVN 79, Ford class" is about the ship
        q = [p for p in P if r.search(p["program"]) or r.search(p.get("dod_name") or "")]
        if q: return q[0], None
        q = {d["pid"] for d in T("deals") if r.search(d.get("title") or "")}
        if len(q) == 1:
            i = q.pop(); return next(p for p in P if p["pid"] == i), r
    return None, None


def answers(names) -> dict:
    p, one = find(names); O: dict = {}
    if not p: return O
    def say(q, t, ref, full=True): x = O.setdefault(q, {"lines": [], "refs": [], "full": True}); x["lines"].append(t); x["refs"].append(ref); x["full"] = x["full"] and full
    n, i = p["program"], p["pid"]; me = lambda t: [x for x in T(t) if x["pid"] == i]; D = [d for d in me("deals") if not one or one.search(d.get("title") or "")]; src = lambda x: f"{x.get('paper') or x.get('report')}, page {x['page']}" if x.get("page") else x.get("paper") or x.get("report") or "programs.json"
    # inside its limit: the unit cost law
    U = me("units"); parts = {}
    for u in U:
        if u["measure"] == "PAUC": parts.setdefault(u.get("part") or "", {})[u["base"]] = u
    for k, b in parts.items():
        if "current" in b:
            c, o = b["current"], b.get("original"); say("limit", f"{n}{', ' + k if k else ''}: the program unit cost is {pct(c['pct'])} the current baseline of {c['date']}" + (f" and {pct(o['pct'])} the original baseline of {o['date']}" if o else "") + f". The law (10 U.S.C. 4371) calls 25 percent over the current or 50 percent over the original baseline critical. State: {'critical' if 'critical' in (c['law'], o and o['law']) else 'significant' if 'significant' in (c['law'], o and o['law']) else 'inside'}.", c["report"])
    # how the estimate moved: every program report since 2010
    g = db("gold.sqlite"); H = {}; Q_ = {}
    if g:
        keys = [x for x in {re.sub(r"[^A-Z0-9]", "", w.upper()) for w in [*names, n, p.get("dod") or ""]} if re.search(r"\d", x) and len(x) >= 3] if not one else [re.sub(r"[^A-Z0-9]", "", (p.get("dod") or "").upper())]
        for paper, part, v, qt in g.execute("select paper,part,sum(value),max(qty) from gold where measure='acquisition cost' and dollars='TY' and stage='current estimate' and appn='Total' and kind in('SAR','MSAR') group by 1,2"):
            f = re.sub(r"^\d\d-F-\d+_(?:DOC_\d+_)?(?:DOD_|Navy_|Army_|AF_)?", "", paper.split("/")[-1]); 
            if any(re.sub(r"[^A-Z0-9]", "", f.upper()).startswith(k) for k in keys):
                y = re.search(r"/(?:PB_|FY_)(\d{4})_(MSAR|SAR)", paper)
                if y: H.setdefault((int(y[1]) - (1 if "PB_" in paper else 0), paper), {})[part or ""] = v / 1e6; Q_[paper] = max(qt or 0, Q_.get(paper, 0))
    H = {y: (sum(v for k, v in q.items() if k) if len([k for k in q if k]) > 1 else max(q.values()), paper) for (y, paper), q in sorted(H.items()) if len(q) > 1 or "" in q}
    now = p.get("total")
    if now and p.get("report") == "2026-04": H[2026] = (now, next((c["paper"] for c in me("costs") if c["date"] == "2026-04"), "MSAR, April 2026"))
    H = {y: v for y, v in H.items() if not now or .25 * now < v[0] < 4 * now}
    if len(H) > 1:
        a, b = min(H), max(H); say("growth", f"{n}, total acquisition cost in then-year dollars: {m(H[a][0])} in the report for {a}, {m(H[b][0])} in the report of {b}. That is {100 * (H[b][0] / H[a][0] - 1):+.1f} percent.", H[a][1]); q = sorted(H); j = max(zip(q, q[1:]), key=lambda z: abs(H[z[1]][0] - H[z[0]][0]))
        say("growth", f"The largest step was {m(H[j[1]][0] - H[j[0]][0])}, between the reports of {j[0]} and {j[1]}. " + "Each report: " + ", ".join(f"{y} {m(H[y][0])}" for y in q) + ".", H[j[1]][1])
        c = next(iter(me("costs")), {}); 
        if p.get("required"): say("growth", f"The quantity counts too: the newest report plans {p['required']:,.0f} units" + (f", the first one here planned {Q_[H[a][1]]:,.0f}" if Q_.get(H[a][1]) else "") + ".", src(c))
    # beyond the quoted number
    if p.get("operate") and now: say("outside", f"{n}: {m(now)} is the acquisition cost only. Operating and support is another {m(p['operate'])} in then-year dollars, {p['operate'] / now:.1f} times as much. Together {m(now + p['operate'])}.", p.get("operate_ref") or "")
    X = [x for x in me("parts") if x["counts"] == "yes" and x["sure"] != "Low" and x["kind"] in ("spares by weapon", "item in a mixed line", "mandatory part of a mixed line", "project in a program element")]
    if X and not one: say("outside", f"In FY2027 {m(sum(x.get('y27') or 0 for x in X))} stands in lines that carry another title, for example " + "; ".join(f"{x['account']} line {x['line']} ({x['name'][:50]}) {m(x.get('y27') or 0)}" for x in sorted(X, key=lambda x: -(x.get("y27") or 0))[:3]) + ". DoD's own weapon book counts them.", f"parts.json; DoD weapon book FY2027, page {p.get('dod_page')}")
    if one and O.get("outside"): O["outside"]["full"] = False      # the class, not the ship
    # who pays, and how the work goes
    V = [d for d in D if d.get("cv") is not None]; big = {id(d) for d in sorted(V, key=lambda d: -abs(d["cv"]))[:6]}
    if len(V) > 6: say("performance", f"{len(V)} contracts report their performance. Together the cost variance is {m(sum(d['cv'] for d in V))} and the schedule variance {m(sum(d.get('sv') or 0 for d in V))}. {sum(d['cv'] < 0 for d in V)} of them cost more than the work done was planned to cost. The largest follow.", src(V[0]))
    for d in sorted(D, key=lambda d: -(d.get("est") or d.get("target") or 0)):
        t = f"{d['contract']} ({d['title']}, {(d.get('type') or 'type not printed').lower()})"
        if d.get("ceiling") and d.get("est") and d.get("pays") == "Contractor above the ceiling":
            say("exposure", f"{t}: price at completion {m(d['est'])}, ceiling {m(d['ceiling'])}. " + (f"{m(d['left'])} is left. Above the ceiling the contractor pays, unless the Government changes the work." if d["left"] >= 0 else f"The estimate is {m(-d['left'])} over the ceiling. The contractor bears that part, unless the Government changes the work."), src(d))
        elif d.get("pays") and d.get("est") and len(O.get("exposure", {}).get("lines", [])) < 6:
            say("exposure", f"{t}: price at completion {m(d['est'])} against a target of {m(d['target'])}. " + {"Government": "A cost contract: the Government pays allowable cost above the target, and the fee shrinks.", "Contractor": "A firm price: the contractor pays.", "Differs by line item": "The contract mixes types: who pays differs by line item."}.get(d["pays"], ""), src(d))
        if id(d) in big:
            say("performance", f"{t}: {d.get('done')} percent done. Cost variance {m(d['cv'])}" + (f", schedule variance {m(d['sv'])}" if d.get("sv") is not None else "") + f" as of {d.get('asof')}." + (f" In December 2023 they stood at {m(d['cv23'])}" + (f" and {m(d['sv23'])}" if d.get("sv23") is not None else "") + "." if d.get("cv23") is not None else ""), src(d))
            if d.get("why") and d["cv"] < -100: say("performance", f"The report gives this reason for {d['contract']}: {d['why'].split('. ')[0].rstrip('.')}.", src(d))
    # still to be obligated
    K = {k["contract"]: k for k in me("contracts")}; s = 0
    for d in D:
        k = K.get(d["contract"]); same = [x for x in me("deals") if x["contract"] == d["contract"]]; e = sum(x.get("est") or 0 for x in same)
        if k and e and d is same[0]: s += e - k["all"]; say("togo", f"Contract {d['contract']}: {m(k['all'])} obligated of {m(e)} at completion" + (f" ({len(same)} parts of the contract together)" if len(same) > 1 else "") + (f", {m(e - k['all'])} to go." if e > k["all"] else f". The award file is {m(k['all'] - e)} higher: it also holds work outside this program's estimate, such as money of partners or later orders."), f"{src(d)}; USAspending contract actions, {d['contract']}")
    # what is asked for next
    if p.get("all27"):
        say("request", f"{n}, FY2027 request: {m(p['req27'] or 0)} in the regular budget and {m(p.get('mand27') or 0)} mandatory. DoD's weapon book counts {m(p.get('dod27') or 0)} for the program." if p.get("dod27") else f"{n}, FY2027 request: {m(p['req27'] or 0)} in the regular budget and {m(p.get('mand27') or 0)} mandatory.", f"P-1 and R-1, FY2027; DoD weapon book, page {p.get('dod_page')}")
        L = sorted((x for x in me("lines") if (x.get("req27") or 0) + (x.get("mand27") or 0) > 0), key=lambda x: -((x.get("req27") or 0) + (x.get("mand27") or 0)))[:6]
        if L: say("request", "By line: " + "; ".join(f"{x['a1']}-{x['a3']} {x['b4']} {x['title'][:38]} {m((x.get('req27') or 0) + (x.get('mand27') or 0))}" for x in L) + ".", "P-1 and R-1, FY2027")
    j = db("jbook.sqlite")
    if j and not one:
        for x in me("lines"):
            a = {"017": "", "057": "", "021": ""}.get(x["a1"]); q = {y: v for y, v in j.execute("select coalesce(fy,col),max(value) from item join money on item=id where pb=2027 and appn like ? and line=? and project='' and measure='Quantity' group by 1", (f"%{x['a3']}%", x["b4"]))} if a is not None else {}
            if q.get(2027) and q.get("total") and (q.get("prior") or 0) + q["total"] > 5:
                say("delivery", f"{x['title']} ({x['a1']}-{x['a3']} {x['b4']}): the budget buys {q.get(2025, 0):.0f} in FY2025, {q.get(2026, 0):.0f} in FY2026, {q[2027]:.0f} in FY2027 and {sum(q.get(y, 0) for y in range(2028, 2032)):.0f} from FY2028 to FY2031. {q.get('prior', 0):,.0f} were bought before, {q['total']:,.0f} are planned in all.", "FY2027 justification book, exhibit P-40")
    # delivered
    c = next(iter(me("costs")), {})
    if p.get("delivered") is not None and p.get("required"): (O.setdefault("delivery", {"lines": [], "refs": [], "full": True})["lines"].insert(0, f"{n}: {p['delivered']:,.0f} of {p['required']:,.0f} units are delivered ({p['report']})."), O["delivery"]["refs"].insert(0, src(c)))
    for d in D:
        if (d.get("qty") or 0) > 1 and d.get("delivered") is not None: say("delivery", f"{d['title']} ({d['contract']}): {d['delivered']:,.0f} of {d['qty']:,.0f} delivered.", src(d))
    # what it costs to operate
    if p.get("operate"): say("support", f"{n}: operating and support cost is {m(p['operate'])} in then-year dollars, for the whole program over its life (report of {p['operate_at']})." + (" This is the class. No report splits it by ship." if one else ""), p.get("operate_ref") or "")
    # outside words
    try:
        import kh_outside as KO
        w = "|".join(re.escape(x).replace(r"\ ", "[- ]?").replace(r"\-", "[- ]?") for x in names if len(x) > 2)
        for x in KO.said(w, 5, 2024, r"cost|estimate|delay|deliver|\$|late"): say("independent", x["text"], f"{x['file'].split('/')[-1]}, page {x['page']}")
        A = [x for x in KO.said(w, 12, 2025, r"weakness|property|record|account|financial statement|balance sheet") if "07-Financial" in x["file"] or "gao" in x["file"]]; A.sort(key=lambda x: "07-Financial" not in x["file"])
        for x in A[:4]: say("weakness", x["text"], f"{x['file'].split('/')[-1]}, page {x['page']}")
        if not A:
            for x in KO.said(r"General (?:PP&E|Property, Plant,? and Equipment)", 6, 2026, r"Navy|\$[\d,.]+ billion|inaccurate, unsupported" if p["service"].startswith("Navy") else r"\$[\d,.]+ billion|inaccurate, unsupported"):
                if "07-Financial" in x["file"]: say("weakness", x["text"], f"{x['file'].split('/')[-1]}, page {x['page']}")
        B = [x for x in KO.said(w, 12, 2025, r"(?:did|does) not report|not .{0,20}(?:report|record).{0,60}(?:property|assets)|understated|assets on its") ]
        for x in B[:2]: say("asset", x["text"], f"{x['file'].split('/')[-1]}, page {x['page']}")
    except (ImportError, sqlite3.Error): pass
    # when it becomes an asset
    if p.get("spent") and not one: say("asset", f"{n}: {m(p['spent'])} is spent so far and {p.get('delivered') or 0:,.0f} of {p.get('required') or 0:,.0f} units are delivered. Spending on units that are not delivered is construction in progress; a unit becomes general equipment at delivery, at full historical cost (SFFAS 6). No public paper gives the split of the spent money between the two.", src(c), bool(O.get("asset")))
    if one:
        for d in D:
            if "design" in (d.get("title") or "").lower() and d.get("done"): say("asset", f"{d['title']}: {d['done']} percent done and not delivered, so its cost is still construction in progress. It becomes general equipment when the Navy accepts the ship, at full historical cost (SFFAS 6). No public paper gives the booked amount.", src(d), False)
    return O


if __name__ == "__main__":
    for q, x in answers(sys.argv[1:] or ["F-35"]).items():
        print(f"\n[{q}] {'answered' if x['full'] else 'partly'}"); [print(f"- {t}  <{r[:90]}>") for t, r in zip(x["lines"], x["refs"])]
