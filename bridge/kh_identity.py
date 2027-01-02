#!/usr/bin/env python3
"""kh_identity.py - what a paper is, for everybody in this house who reads papers. Plain code, no model.

The cards come from _collector/identity.py: it reads the first pages of every paper and holds the name against them (data/reference/identity.sqlite).
  tail(ref)      the line behind a passage: "House committee report ... Its amounts are not enacted"
  refuse(fact)   why a fact may not stand: it says enacted and its paper is no law, or its paper is not what its name says
  view()         the page Papers: how many are proven, which are wrong, what is on hold, what was renamed
  measure()      the numbers for the loops and the risks
usage: kh_identity.py ripple           every accepted fact of every mission, held against the cards
       kh_identity.py view | snapshot"""
from __future__ import annotations

import json, os, re, sqlite3, sys, time
from pathlib import Path

AI = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA")); COLL = AI / "knowledge-bank/DOD-FM-Knowledge-Bank/_collector"
if str(COLL) not in sys.path: sys.path.append(str(COLL))
try: import identity as I
except Exception: I = None      # noqa: BLE001  (without the cards the house works as before)

NOLAW = ("bill", "resolution", "committee report", "committee print", "rule report")
SAYS = re.compile(r"\benacted\b|\bbecame law\b|\bsigned into law\b|\bby law\b|\bpublic law\b|\b(?:the )?act (?:provides|provided|appropriates|appropriated)\b|\bappropriated\b", re.I)
OPEN = re.compile(r"\b(?:house|senate|committee|bill|recommend\w*|propos\w*|would|request\w*|conference|conferees|pending|not enacted|not law)\b", re.I)      # the fact itself tells that it is a step and not the law


def card(ref) -> dict:
    p = str(ref or "").split("::")[0]
    if I is None or not p: return {}
    o = I.look(p)
    if not o and not p.startswith("_raw/"): o = I.look("_raw/" + p)
    return o


def tail(ref) -> str:
    o = card(ref)
    if not o or o["label"] in ("", "Paper"): return ""
    return f" | this paper: {o['label']}" + (f". CAREFUL: {o['why'] or 'its name is wrong'}" if o["verdict"] == "wrong" else ". Its identity is not proven" if o["verdict"] == "unread" else "")


def told(d: dict) -> dict:
    """The list of documents with what each one is."""
    for r in d.get("rows") or []:
        t = tail(r.get("path")); r["what"] = t.split(": ", 1)[-1] if t else ""; r["verdict"] = card(r.get("path")).get("verdict", "")
    return d


def law_of(o: dict) -> str:
    m = re.search(r"Public Law \d+-\d+", o.get("label") or ""); return m[0] if m else ""


def refuse(f: dict) -> str:
    """Empty when the fact may stand."""
    o = card(f.get("ref"))
    if not o: return ""
    why = I.gate(o["path"])
    if why: return f"Its paper can not prove anything: {why}."
    if o["law"] or o["kind"] not in NOLAW or "BECAME-LAW" in (o["standing"] or "") or "OF-LAW" in (o["standing"] or ""): return ""
    t = str(f.get("fact", "")); m = SAYS.search(t)
    if not m or OPEN.search(t) or re.search(r"Public Law \d+-\d+|\bP\.? ?L\.? \d+-\d+", t): return ""      # it tells that it is a step, or it names the law it speaks of
    near = lambda x: min(abs(x.start() - m.end()), abs(x.end() - m.start())); Y = sorted((near(x), int(x[1]) if len(x[1]) == 4 else 2000 + int(x[1])) for x in re.finditer(r"(?:fiscal years?|FY)\s*'?((?:19|20)\d\d|\d\d)\b", f"{t} {f.get('period', '')}", re.I))
    if o["fy"] and Y and Y[0][1] < int(o["fy"]): return ""                                       # a report also prints what was enacted the year before
    l = law_of(o); return f"It says {m[0].lower()}, and its paper is no law: {o['label'].split('. ')[0]}." + (f" The law is {l}." if l else "")


def _flows():
    for p in sorted((AI / "logs/hub-flows").glob("*.json")):
        try: s = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError): continue
        if isinstance(s, dict): yield p, s


def ripple() -> dict:
    """Every accepted fact of every mission, held against the card of its paper. Changes nothing."""
    n = {"missions": 0, "facts": 0, "on a bill, report or print": 0, "refused": 0, "on a paper without a card": 0}; bad = []
    for p, s in _flows():
        L = [f for f in (s.get("ctx") or {}).get("ledger") or [] if isinstance(f, dict) and f.get("ok")]; n["missions"] += bool(L)
        for f in L:
            n["facts"] += 1; o = card(f.get("ref"))
            if not o: n["on a paper without a card"] += str(f.get("ref", "")).endswith(".pdf") or ".pdf::" in str(f.get("ref", "")); continue
            n["on a bill, report or print"] += o["kind"] in NOLAW; w = refuse(f)
            if w: n["refused"] += 1; bad.append({"mission": p.stem, "title": str(s.get("title", ""))[:80], "id": f.get("id"), "fact": str(f.get("fact"))[:260], "ref": f.get("ref"), "why": w})
    return {**n, "bad": bad}


def stamped() -> tuple[int, int]:
    """(accepted facts that rest on a bill, a report or a print and are stamped enacted without reason, all accepted facts on such papers)"""
    import kh_atlas
    w = json.loads((Path(kh_atlas.HERE) / "world-dod-fm.json").read_text(encoding="utf-8")); A = kh_atlas.Atlas.__new__(kh_atlas.Atlas); A.card = card; bad = n = 0
    for _, s in _flows():
        for f in (s.get("ctx") or {}).get("ledger") or []:
            if not isinstance(f, dict) or not f.get("ok") or not re.search(r"CRPT|CPRT|BILLS-", str(f.get("ref", ""))): continue
            r = A.kind(w, f["ref"])
            if r and r["stage"] == "proposed": n += 1; bad += f.get("stage") == "enacted" and A.stage(f, r) != "enacted"
    return bad, n


def measure() -> dict:
    """The numbers of today. {} when there are no cards yet."""
    if I is None or not I.DB.exists(): return {}
    c = I.db(ro=True)
    try:
        q = lambda s: c.execute(s).fetchone()[0]; n = I.count(c)
        return {**n, "hold": q(f"SELECT count(*) FROM cards WHERE path LIKE '{I.HOLD}/%'"), "raw_wrong": q(f"SELECT count(*) FROM cards WHERE verdict = 'wrong' AND path LIKE '\\_raw/%' ESCAPE '\\' AND path NOT LIKE '{I.HOLD}/%'"), "raw_mislead": q("SELECT count(*) FROM cards WHERE faults LIKE '%says Act%' AND path LIKE '\\_raw/%' ESCAPE '\\'"),
                "live_wrong": q("SELECT count(*) FROM cards WHERE verdict = 'wrong' AND path NOT LIKE '\\_raw/%' ESCAPE '\\'"), "renamed": q("SELECT count(DISTINCT new) FROM renamed WHERE at IS NOT NULL"), "nolaw": q("SELECT count(*) FROM cards WHERE law = 0 AND kind IN ('bill','resolution')"), "laws": q("SELECT count(*) FROM cards WHERE kind = 'public law'"), "at": I.DB.stat().st_mtime}
    finally: c.close()


def view(q="", most=60) -> dict:
    """For the page. Every row tells the name, what the paper is, and why."""
    m = measure()
    if not m: return {"error": "no cards yet"}
    c = I.db(ro=True); row = lambda r: {"path": r["path"], "label": r["label"], "verdict": r["verdict"], "why": r["why"], "faults": json.loads(r["faults"] or "[]"), "name": r["name"], "kind": r["kind"], "fy": r["fy"], "day": r["day"]}
    try:
        out = {"n": m, "kinds": [dict(k=r[0], n=r[1], proven=r[2], wrong=r[3], unread=r[4]) for r in c.execute("SELECT kind, count(*), sum(verdict = 'proven'), sum(verdict = 'wrong'), sum(verdict = 'unread') FROM cards GROUP BY kind ORDER BY 2 DESC")],
               "hold": [row(r) for r in c.execute(f"SELECT * FROM cards WHERE path LIKE '{I.HOLD}/%' LIMIT ?", (most,))], "wrong": [row(r) for r in c.execute("SELECT * FROM cards WHERE verdict = 'wrong' ORDER BY path LIKE '\\_raw/%' ESCAPE '\\' DESC, path LIMIT ?", (most,))],
               "renamed": [{"old": r["old"], "new": r["new"], "why": r["why"], "at": r["at"]} for r in c.execute("SELECT * FROM renamed WHERE at IS NOT NULL ORDER BY why LIKE 'its standing%', at DESC, rowid LIMIT ?", (most,))]}
        if q:
            w = [x for x in re.findall(r"[\w.-]+", q.lower()) if x]; s = " AND ".join("lower(path || ' ' || label || ' ' || coalesce(name, '')) LIKE ?" for _ in w); out["found"] = [row(r) for r in c.execute(f"SELECT * FROM cards WHERE {s} ORDER BY law DESC, path LIMIT ?", (*[f"%{x}%" for x in w], most))]
        return out
    finally: c.close()


if __name__ == "__main__":
    a = sys.argv[1:] or ["view"]
    if a[0] == "ripple":
        r = ripple(); out = AI / "data/reference/identity-ripple.json"; out.write_text(json.dumps({**r, "at": time.time()}, indent=1, ensure_ascii=False), encoding="utf-8"); print(json.dumps({k: v for k, v in r.items() if k != "bad"}))
        for b in r["bad"][:40]: print(f"{b['mission']} {b['id']}: {b['fact'][:150]}\n    {b['why']}")
    elif a[0] == "snapshot":                                     # what the site shows when this Mac is not connected
        v = view(); p = AI / "git/knowledgehub/lib/identity.json"; p.write_text(json.dumps(v, ensure_ascii=False) + "\n", encoding="utf-8"); print(json.dumps(v.get("n")))
    else: print(json.dumps(view(" ".join(a[1:])), ensure_ascii=False))
