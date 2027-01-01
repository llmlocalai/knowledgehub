#!/usr/bin/env python3
"""kh_ask.py - is the ask met? Decided by code, never by the one who did the work. Stdlib only.

An ask of the owner is kept in his own words and split into parts. Each part has a number that code can measure, the value that would be enough, the biggest pieces that are missing,
and angles: ways to close it, each with its own proof of whether it was used. A part that is short while an angle is untried is NOT DONE, and nobody may report it as done.
Kinds of source that lie in the library and that no table was ever read from are added as angles by themselves: an unopened source is the first suspect.

    kh_ask.py                 all asks: met, not done, open
    kh_ask.py next            the one piece of work that closes the most, for the next run of any agent
    kh_ask.py gate ID         exit code 0 = may be reported as done, 1 = open and every angle was tried (say so), 2 = not done, go on
Asks: asks.json beside this file. State: logs/hub-lab/asks-state.json, with the history of every measure, so progress is seen and not promised."""
from __future__ import annotations
import json, os, re, sqlite3, sys, time
from pathlib import Path
AI = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA")); REF = AI / "data/reference"; HERE = Path(__file__).resolve().parent
STATE = Path(os.environ.get("KH_LAB", AI / "logs/hub-lab")) / "asks-state.json"; ASKS = Path(os.environ.get("KH_ASKS", HERE / "asks.json"))


def tables(names, home=None):
    """JSON tables and sqlite files become one database that is read with plain SQL."""
    c = sqlite3.connect(":memory:")
    for n in names:
        p = AI / n if n.startswith("logs/") else (home or REF) / n
        if n.endswith(".sqlite"):
            if p.exists():
                c.execute(f"attach database ? as {Path(n).stem}", (f"file:{p}?mode=ro",) if False else (str(p),))
            continue
        try:
            R = json.loads(p.read_text(encoding="utf-8")); R = next((R[k] for k in ("rows", "answers") if k in R), R) if isinstance(R, dict) else R
        except (OSError, ValueError):
            continue
        K = list(dict.fromkeys(k for r in R for k in r)) or ["nothing"]; t = re.sub(r"\W", "_", p.stem)
        c.execute(f"create table {t}({', '.join(chr(34) + k + chr(34) for k in K)})"); c.executemany(f"insert into {t} values({','.join('?' * len(K))})", [[json.dumps(r[k]) if isinstance(r.get(k), (list, dict)) else r.get(k) for k in K] for r in R])
    return c


def one(c, sql):
    try:
        r = c.execute(sql).fetchone(); return None if not r or r[0] is None else float(r[0])
    except sqlite3.Error as e:
        return f"cannot be measured: {e}"


def words_of(c, sql) -> str:
    try: r = c.execute(sql).fetchone(); return str(r[0]) if r and r[0] is not None else ""
    except sqlite3.Error: return ""


def faults():
    """The numbers of the faults that audits found are counted before the asks are measured (kh_faults.py)."""
    try: import kh_faults; kh_faults.write()
    except Exception as e: print(f"faults not counted: {type(e).__name__}: {e}"[:200], file=sys.stderr)  # noqa: BLE001


def unopened(words, home=None):
    """Kinds of source that are held, speak of the same thing, and feed no table yet."""
    try:
        c = sqlite3.connect(f"file:{(home or REF) / 'catalog.sqlite'}?mode=ro", uri=True); V = json.loads(c.execute("select v from view").fetchone()[0])
    except (sqlite3.Error, OSError, ValueError, TypeError):
        return []
    out = []
    for k in V.get("kinds", []):
        if k.get("status") in ("idle", "search") and k.get("files"):
            t = json.dumps(k, ensure_ascii=False).lower(); n = sum(bool(re.search(r"\b" + re.escape(w.lower()), t)) for w in words)
            if n >= 2:
                out.append((n * (k.get("value") or 1), k["name"], k["files"]))
    return [{"name": f"{n} ({f} files, never read into a table)", "used": False, "own": True} for _, n, f in sorted(out, reverse=True)[:3]]


def check(asks=None, home=None, now=None):
    A = asks or json.loads(ASKS.read_text(encoding="utf-8")); out = []
    for a in A:
        c = tables(a["tables"], home); P = []
        for p in a["parts"]:
            v = one(c, p["measure"]); good = isinstance(v, float) and v >= p["want"]; an = [{"name": x["name"], "used": bool(isinstance(one(c, x["used"]), float) and one(c, x["used"]) > 0)} for x in p.get("angles", [])]
            left = [x["name"] for x in an if not x["used"]]; own = [] if good or left else unopened(p.get("words", []), home); left += [x["name"] for x in own]; gap = []
            if not good and p.get("missing"):
                try:
                    gap = [" ".join(str(z) for z in r) for r in c.execute(p["missing"]).fetchmany(5)]
                except sqlite3.Error:
                    pass
            P.append({"what": p["what"], "value": round(v, 4) if isinstance(v, float) else v, "want": p["want"], "state": "met" if good else "not done" if left else "open", "tried": [x["name"] for x in an if x["used"]], "untried": left, "missing": gap, "weight": p.get("weight", 1), "step": p.get("step"), "limit": p.get("limit", ""), **({"say": words_of(c, p["say"])} if p.get("say") else {})})
        st = "met" if all(p["state"] == "met" for p in P) else "not done" if any(p["state"] == "not done" for p in P) else "open"
        out.append({"id": a["id"], "asked": a["asked"], "words": a["words"], "state": st, "parts": P})
    return out


def keep(R):
    try:
        S = json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        S = {"history": {}}
    for a in R:
        for p in a["parts"]:
            h = S["history"].setdefault(f"{a['id']}: {p['what']}", []); 
            if not h or h[-1][1] != p["value"]:
                h.append([int(time.time()), p["value"]]); del h[:-60]
    S.update(at=time.time(), asks=R); STATE.parent.mkdir(parents=True, exist_ok=True); t = STATE.with_suffix(".tmp"); t.write_text(json.dumps(S, indent=1, ensure_ascii=False), encoding="utf-8"); t.replace(STATE)


def work(R):
    """What to do next: the part that is furthest from enough and still has an untried angle."""
    W = [(p["weight"] * (p["want"] - (p["value"] if isinstance(p["value"], float) else 0)) / max(p["want"], .01), a, p) for a in R for p in a["parts"] if p["state"] == "not done"]
    if not W:
        return None
    _, a, p = max(W, key=lambda x: x[0]); return {"ask": a["id"], "part": p["what"], "now": p["value"], "want": p["want"], "try": p["untried"][0], "missing": p["missing"]}


def say(R):
    pc = lambda v: f"{int(1000 * v + 1e-6) / 10:g}%" if isinstance(v, float) else str(v)      # cut, not rounded: 89.6 is not 90
    for a in R:
        print(f"\n{a['state'].upper()}: {a['id']} (asked {a['asked']})")
        for p in a["parts"]:
            print(f"  {p['state']:8} {pc(p['value']):>5} of {pc(p['want']):>4}  {p['what']}" + (f" | untried: {'; '.join(p['untried'][:3])}" if p["state"] == "not done" else f" | {p['limit']}" if p["state"] == "open" and p["limit"] else ""))
            if p["state"] != "met" and p["missing"]:
                print("           missing first: " + "; ".join(x[:70] for x in p["missing"][:4]))


def night():
    """Once a day, without anybody asking: read what is new, build the tables again, hold every ask against them. The bridge starts it."""
    import subprocess
    S = {}
    for t, args, wait in (("kh_outside.py", [], 900), ("kh_programs.py", [], 2400)):
        try:
            r = subprocess.run([sys.executable, str(HERE / t), *args], cwd=HERE, capture_output=True, text=True, timeout=wait, env={**os.environ, "KH_AI_DATA": str(AI)}); S[t] = "ok" if r.returncode == 0 and "FAILED" not in r.stdout else (r.stdout + r.stderr)[-300:]
        except subprocess.TimeoutExpired:
            S[t] = f"no end after {wait // 60} minutes"
    try:                                                      # the cases of the readers take the new rows
        import kh_case
        for f in sorted((STATE.parent / "case").glob("weapon-cost-*.json")):
            k = kh_case.Case(STATE.parent / "case", f.stem, []); S[f.stem] = k.round(go=False)["text"]
    except Exception as e:  # noqa: BLE001
        S["cases"] = f"{type(e).__name__}: {e}"[:300]
    faults(); R = check(); keep(R); n = work(R); x = json.loads(STATE.read_text(encoding="utf-8")); x["steps"] = S; STATE.write_text(json.dumps(x, indent=1, ensure_ascii=False), encoding="utf-8")
    return {"text": f"{sum(a['state'] == 'met' for a in R)} of {len(R)} asks of the owner are met. " + (f"Next: {n['part']}, {n['now']} of {n['want']}. To try: {n['try']}." if n else "") + " " + "; ".join(f"{k}: {v}" for k, v in S.items()), "asks": owed(R)}


def owed(R, most=6) -> list[dict]:
    """What the framework can work on by itself: the pieces that are missing, each a question with its own search."""
    out = []
    for a in R:
        for p in a["parts"]:
            if p["state"] == "not done" or p["state"] == "open":
                for m in p["missing"][:2]:
                    out.append((p["weight"] * (p["want"] - (p["value"] if isinstance(p["value"], float) else 0)) / max(p["want"], .01), {"key": f"{a['id']}: {p['what'][:50]}: {m[:80]}", "text": f"The owner asked for this on {a['asked']} and it is not done: {p['what']}. Missing: {m}. Not tried yet: {'; '.join(p['untried'][:2]) or 'nothing is left on the list, find a new source'}.", "about": m.split(" DoD ")[0].split(" between ")[0][:80], "search": m[:120]}))
    return [x for _, x in sorted(out, key=lambda z: -z[0])[:most]]


def main(a):
    if a[:1] == ["night"]:
        print("@@KH@@" + json.dumps(night(), ensure_ascii=False)); return 0
    faults(); R = check(); keep(R)
    if a[:1] == ["next"]:
        print(json.dumps(work(R), indent=1, ensure_ascii=False)); return 0
    if a[:1] == ["gate"]:
        r = next((x for x in R if x["id"] == a[1]), None); say([r] if r else []); return {"met": 0, "open": 1}.get(r["state"], 2) if r else 2
    say(R); n = work(R); print("\nNext piece of work:", f"{n['part']} (now {n['now']}, wanted {n['want']}): {n['try']}" if n else "none, everything that can be tried was tried"); return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
