#!/usr/bin/env python3
"""kh_loop.py - the improvement loop. It runs by itself, a set number of times a day, until every goal is at 100 percent.

One loop: measure the goals (kh_ask.py), take the largest gap that was not yet tried in its present state, try every way that is known for such a gap, test what comes out, keep it or refuse it,
apply what was kept to the tables of all programs, measure again, and take it back when any goal got worse. Every loop is written down with date, time, what was tried, the proof and the reference.
Nothing is kept because it fits. It is kept when its chance to fit by luck is at most 5 percent, when no other set does the same, and when the papers name it.

Kinds of gap: a row of DoD's weapon book that differs, a program without a total cost, a source that is missing or old, a setting of the learner, and a row for which every known way failed (then the local model proposes and code tests).

    kh_loop.py run [n]          n loops now (default 1), then the tables are built again when something was kept
    kh_loop.py tick             what the bridge calls: one loop when its time has come
    kh_loop.py set '{"limit": 30}'   3, 10, 30 or 100 a day; {"paused": true}
    kh_loop.py view             everything that the page shows
Log: logs/hub-lab/loops.jsonl. State: logs/hub-lab/loop.json. What was kept: data/reference/programs/found.json, estimates.json, explained.json, settings.json, books.json"""
from __future__ import annotations
import glob, hashlib, json, os, re, sqlite3, subprocess, sys, time
from pathlib import Path
AI = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA")); LAB = Path(os.environ.get("KH_LAB", AI / "logs/hub-lab")); REF = AI / "data/reference"; HERE = Path(__file__).resolve().parent
OUT = Path(os.environ.get("WP_OUT") or REF / "programs"); WORK = Path(os.environ.get("WP_WORK") or AI / "data/programs-work")
HOME = OUT.parent if OUT.name == "programs" else REF
STATE, LOG = LAB / "loop.json", LAB / "loops.jsonl"; LIMITS = (3, 10, 30, 100); BY = os.environ.get("KH_BY", "the Mac, by itself")
KEPT = {"found": "found.json", "estimates": "estimates.json", "explained": "explained.json", "settings": "settings.json", "books": "books.json"}
SHARE = {"row": 4, "cost": 3, "source": 1, "setting": 1, "idea": 1}      # how ten loops are divided
WAYS = {"row": ["DoD's book against itself", "lists printed in the exhibit", "the rule of the ships", "each kind of money apart", "each kind of money apart, all accounts", "one step", "one group of the money alone", "another date"], "cost": ["GAO's pictures", "a sentence in an official paper", "all years in DoD's budget books", "the reason why there is none"],
        "source": ["look on the disk", "ask the publisher"], "setting": ["exam on four older books, then on two others"], "idea": ["the local model proposes, code tests"]}


def load(p, d):
    try: return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError): return d


def save(p, o):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True); t = p.with_suffix(".tmp"); t.write_text(json.dumps(o, ensure_ascii=False, indent=0), encoding="utf-8"); t.replace(p)


def log() -> list[dict]:
    try: L = [json.loads(x) for x in LOG.read_text(encoding="utf-8").splitlines() if x.strip()]
    except (OSError, ValueError): return []
    D = {}
    for x in L: D[x["id"]] = {**D.get(x["id"], {}), **x}       # a later line about the same loop adds to it: applied, taken back
    return list(D.values())


def write(r):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f: f.write(json.dumps(r, ensure_ascii=False) + "\n")


mark = lambda *a: hashlib.md5(json.dumps(a, default=str).encode()).hexdigest()[:10]
day = lambda t=None: time.strftime("%Y-%m-%d", time.localtime(t))
usd = lambda v: f"${v / 1000:,.1f} billion" if abs(v) >= 1000 else f"${v:,.1f} million"
own = lambda s: re.sub(r"\s+", " ", s).strip()


def table():
    """The loops as two tables beside the others, so that the asks can be measured on them."""
    L = log(); s = state(); now = time.time(); G = gaps(); tried = len({x["key"] for x in L if now - x["at"] < 30 * 86400}); born = min([x["at"] for x in L], default=now); ran = sum(now - x["at"] < 86400 for x in L)
    save(OUT / "loops.json", {"rows": [{"id": x["id"], "at": time.strftime("%Y-%m-%d %H:%M", time.localtime(x["at"])), "kind": x["kind"], "name": x["name"], "result": x.get("result"), "text": x.get("text", "")[:400], "refs": len(x.get("refs") or []), "proof": int(bool([w for w in x.get("ways") or [] if w["ok"]])), "seconds": x.get("seconds"), "by": x.get("by")} for x in L[-500:]]})
    save(OUT / "loop-day.json", {"rows": [{"lim": s["limit"], "ran": ran, "due": max(1, min(s["limit"], round(s["limit"] * min(1, (now - born) / 86400)), ran + len(G))), "tried": tried, "waiting": len(G), "paused": int(s["paused"])}]}); return G


def goals() -> list[dict]:
    import kh_ask
    table(); kh_ask.faults(); R = kh_ask.check(home=HOME); kh_ask.keep(R); return [{"ask": a["id"], "what": p["what"], "value": p["value"], "want": p["want"]} for a in R for p in a["parts"]]


# ---------------------------------------------------------------- the gaps
W_ = None
def ways():
    """programs/ways.py with its data, read once."""
    global W_
    if W_ is None:
        os.environ.update(WP_WORK=str(WORK), KH_AI_DATA=str(AI)); os.environ.setdefault("KH_JBOOK", str(REF / "jbook.sqlite")); sys.path.insert(0, str(HERE / "programs")); a, sys.argv = sys.argv, ["x"]
        import ways as w; sys.argv = a; W_ = w
    return W_


def gaps() -> list[dict]:
    """Every gap that is open now, with its size in dollars and a mark of its present state. The mark changes when the numbers, a paper or a way changes, and then the gap is tried again."""
    G = []; code = mark((HERE / "programs/ways.py").read_text(encoding="utf-8")); w = ways(); done = {(x["system"], x["row"]) for x in load(OUT / KEPT["explained"], [])}
    for r in w.rows5():
        if r["open"] and (r["system"], r["name"]) not in done:
            g = [round(float(x), 1) for x in (r["gap"] if r["gap"] is not None else r["gap3"])]; G.append({"kind": "row", "key": f"row {r['system']} {r['name']}", "name": f"{r['system']}, {r['name']}", "size": max(map(abs, g)), "state": mark(code, g), "row": r, "gap": g, "page": r["page"]})
    P = [p for p in (load(OUT / "programs.json", {}).get("rows") or []) if not p.get("auto")]; E = {}
    for e in load(OUT / KEPT["estimates"], []): E.setdefault(e["pid"], []).append(e)
    papers = mark(*[(os.path.basename(f), os.path.getsize(f)) for f in (str(REF / "outside.sqlite"), str(REF / "gao-assessment.json")) if os.path.exists(f)], code_of(cost_ways))
    for p in P:
        if p.get("total") is None and p.get("book_total") is None and not any(e.get("whole") for e in E.get(p["pid"], [])): G.append({"kind": "cost", "key": f"cost {p['pid']}", "name": f"{p['program']}: total cost", "size": p.get("fund") or 0, "state": papers, "program": p})
    for c in load(WORK / "clock.json", []):
        if c["state"] != "Newest one held":
            for n in (c["note"].split("; ") if c["source"] == "Missing books" else [c["source"]]): G.append({"kind": "source", "key": f"source {n}", "name": n, "size": 1, "state": mark(c["state"], c.get("due"), time.strftime("%G-%V"), code_of(source_ways)), "source": c})
    S = settings()
    knob: dict = {}
    for x in log():
        if x.get("kind") == "setting" and time.time() - x["at"] < 14 * 86400 and x.get("result") != "kept": knob.setdefault(x["key"].split()[1], set()).add(x["key"].split()[2])      # every new table had opened the same twenty tries again
    for k, V in {"FAR": (1.5, 2, 3, 3.5), "LAM": (.4, .5, .8, 1), "WT": (.6, .7, .9, 1), "SAY": (1, 3, 4), "LIST": (0, 1), "MOST": (5, 6, 10, 12)}.items():
        for v in V:
            if v != S[k] and f"{v:g}" not in knob.get(k, ()) and len(knob.get(k, ())) < 2: G.append({"kind": "setting", "key": f"setting {k} {v:g}", "name": f"learner: {NAMES[k]} {v:g} in place of {S[k]:g}", "size": 1, "state": mark(S, load(WORK / "years-mark.json", ""), code_of(None)), "set": (k, v)})
    tried = {(x["key"], x["state"]) for x in log()}
    for g in [g for g in G if g["kind"] == "row" and (g["key"], g["state"]) in tried]:      # every known way failed on it: now something new has to come
        G.append({**g, "kind": "idea", "key": "idea " + g["key"][4:], "state": mark(g["state"], time.strftime("%G-%V"))})
    return [g for g in G if (g["key"], g["state"]) not in tried]


def code_of(f) -> str:
    import inspect
    return mark(inspect.getsource(f) if f else (HERE / "programs/multi.py").read_text(encoding="utf-8"))


def pick(G) -> dict | None:
    """The kind whose turn it is by its share, and in it the largest gap."""
    n = {k: 0 for k in SHARE}; K = {g["kind"] for g in G}
    for x in log()[-20:]: n[x["kind"]] = n.get(x["kind"], 0) + 1
    k = min((k for k in SHARE if k in K), key=lambda k: n[k] / SHARE[k], default=None); return max((g for g in G if g["kind"] == k), key=lambda g: g["size"]) if k else None


# ---------------------------------------------------------------- the ways
def same(a, b): return {(u["do"], u["account"], u["line"], u["part"]) for u in a} == {(u["do"], u["account"], u["line"], u["part"]) for u in b}


def paper_of(u, page) -> dict:
    """Where the number of a unit is printed."""
    if u["kind"] == "listed":
        code, name = u["part"].split(" ", 1); L = [x for x in load(WORK / "listed.json", []) if x["code"] == code and x["pb"] == 2027 and x["account"] == u["account"] and x["line"] == u["line"]]; x = next((x for x in L if name.split()[0] in x["name"] + " " + x["section"]), L[0] if L else None)
        if x: return {"text": f"Spares exhibit P-18 of the FY2027 Navy book, page {x['page']}: {name}", "file": x["file"], "page": x["page"]}
    kind = {"line": "P-1 or R-1", "mandatory": "P-1 or R-1, mandatory money", "regular": "P-1 or R-1, regular money", "project": "justification book, project", "item": "justification book, item", "spares": "justification book, spares"}.get(u["kind"], u["kind"])
    return {"text": f"{kind}: {u['account']} line {u['line']}" + (f", {u['part']}" if u["part"] else "") + f", {u['name'][:80]}"}


def judge_row(system, units) -> dict:
    """The system with the proposal in it: what stays open, and does its sum come nearer to DoD's?"""
    import multi
    w = ways(); x = next(k for k in multi.K27 if k["short"] == system); F = list(multi.FOUND); a = multi.tell(x)
    multi.FOUND[:] = F + [dict(id="try", system=system, units=units, day=day(), way="try", text="", sure="Medium")]; b = multi.tell(x); multi.FOUND[:] = F
    return {"open": [a["row_gap"][1], b["row_gap"][1]], "rows": [a["rows_equal"], b["rows_equal"], b["rows"]], "sum": [a["after"], b["after"]], "dod": a["dod"]}


def say(U) -> str:
    """The lines of a proposal in words: lists of spares together, everything else by its name."""
    out = []
    for q, w_ in (("+", "with"), ("-", "without")):
        L = [u for u in U if u.get("do", "+") == q]; s = [u["part"] for u in L if u["kind"] == "listed"]; o = [f"{u['name'][:70]}{' (' + u['part'] + ')' if u.get('part') and u['part'] not in u['name'] else ''}" for u in L if u["kind"] != "listed"]
        o = ([f"the spares printed by aircraft in the exhibit P-18 ({', '.join(s)})"] if s else []) + o
        if o: out.append(f"{w_} {'; '.join(o[:6])}")
    return own(", ".join(out))


def row_ways(g) -> dict:
    w = ways(); r = g["row"]; T = []; page = {"text": f"DoD weapon book FY2027, page {g['page']}: {g['name']}", "page": g["page"]}; note = w.D[r["s"]][2027]["note"]; best = None
    for way, f in zip(WAYS["row"], (w.itself, w.printed, w.ship, w.split, lambda r: w.split(r, True, 2), w.partly, w.alone, w.dates)):
        t0 = time.time()
        if way == WAYS["row"][1] and not note["spares"]: T.append({"way": way, "text": "DoD's page does not say that spares are in its figure.", "ok": False}); continue
        C = f(r)
        if way == WAYS["row"][0]:
            C += [{"text": b["text"]} for b in load(WORK / "book.json", []) if b["system"] == r["system"] and b["kind"] == "rows changed"]
            T.append({"way": way, "text": own(" ".join(c["text"] for c in C)) or "Its rows, its totals and its list do not explain it.", "ok": bool(C)})
            if C: best = {"explained": own(" ".join(c["text"] for c in C)), "way": way}; break
            continue
        if not C: T.append({"way": way, "text": "No set of lines does it.", "ok": False}); continue
        c = C[0]; U = c["units"]; rival = any(not same(U, d["units"]) for d in C[1:]) or c["rivals"] > len(C) - 1; what = say(U)
        if way == WAYS["row"][7]: T.append({"way": way, "text": f"{own('; '.join(u['what'] + ': ' + str(u['there']) + ', now ' + str(u['here']) + ', ' + u['name'][:50] for u in U[:3]))}. Chance to fit by luck {c['chance']:.0%}.", "ok": c["chance"] <= .05}); continue
        why = f"The chance to fit by luck is {c['chance']:.0%}." if c["chance"] > .05 else "Another set does the same." if rival else "" if c["named"] or c["chance"] < .02 else "No paper names the system there."
        if why: T.append({"way": way, "text": f"{what}. {why}", "ok": False}); continue
        j = judge_row(r["system"], U); good = j["open"][1] < j["open"][0] - .3 and (j["rows"][1] or 0) >= (j["rows"][0] or 0)
        T.append({"way": way, "text": f"{what}. Open before {j['open'][0]:,.1f}, after {j['open'][1]:,.1f} ($ million, three years). Chance to fit by luck {c['chance']:.0%}.", "ok": good})
        if good: best = {"units": U, "way": way, "chance": c["chance"], "test": j, "text": what + ("" if c["named"] else ". No paper names the system there: DoD counts it for a reason that it does not print"), "named": c["named"]}; break
    return {"ways": T, "best": best, "refs": [page] + ([paper_of(u, g["page"]) for u in best["units"][:6]] if best and best.get("units") else [])}


STOP = r"(?i)\bper (?:aircraft|unit|missile|year|flight)|\bunit cost|average|\beach\b|foreign military|possible sale|notified congress|life.extension|\bmore than the\b|requested \$|\bcontract\b|saved|savings|\bcut\b|increase of"
SAYS = re.compile(r"(?i)(?:total (?:program |acquisition |estimated |life.?cycle )?cost|acquisition costs?|life.?cycle cost|program cost|cost estimate|estimated (?:total )?cost|estimate for the cost|would cost|is estimated to cost|stated a cost|plans? to invest)")
AMOUNT = re.compile(r"\$\s?([\d,.]+\d)\s*(billion|million)", re.I)


def patterns(p) -> str:
    sys.path.insert(0, str(HERE / "programs")); from seed import seeds
    s = next((s for s in seeds() if s["name"] == p["program"]), {}); own_ = {"F-47 Next Generation Air Dominance": r"\bF-47\b|Next Generation Air Dominance", "SDA missile warning and transport layers": r"Space Development Agency|\bT\dTL\b|T\d TRK", "Unmanned surface vessels": r"\bMUSV\b|\bLUSV\b", "SSN(X) next attack submarine": r"SSN\(X\)", "Protected Tactical SATCOM": r"\bPTS-[GR]\b|Protected Tactical SATCOM", "Conventional Prompt Strike": r"Conventional Prompt Strike"}
    return own_.get(p["program"]) or "|".join(f"(?:{x})" for x in (s.get("text"), s.get("title")) if x) or re.escape(p["program"].split(" (")[0])


def cost_ways(g, second=None) -> dict:
    """A total from an official paper, with its date, its scope and its kind of dollars. The second reader sees the sentence and says whether it is the cost of this program."""
    p = g["program"]; rx = re.compile(patterns(p)); T = []; K = load(REF / "gao-assessment.json", {}).get("reports") or []; best = None; none = []; refs = []
    if K:
        k = K[0]; R = [r for r in k["rows"] if rx.search(r["name"]) or rx.search(r["about"][:170])]; ok = [r for r in R if r.get("total") and r.get("checks")]; none = [r for r in R if r.get("none")]; doc = f"GAO weapon systems assessment, {k['published']}"
        for r in R: refs.append({"text": f"{doc}, page {r['page']}: {r['name']}", "file": k["file"], "page": r["page"]})
        if ok:
            v = sum(r["total"] for r in ok); early = [r for r in ok if r["type"].startswith("Future")]; scope = "; ".join(f"{r['name']} {r['total']:,.0f}" for r in ok); kind = ("development only" if all(0 in (r["parts"] or [1]) for r in early) else "what is planned so far, the quantity is still open") if early and len(early) == len(ok) else "the efforts of the middle tier only, not the whole program" if all(r["type"].startswith("MTA") for r in ok) else "the program as planned today"
            T.append({"way": WAYS["cost"][0], "text": f"{usd(v)} in {ok[0]['money']}: {scope}. Proof: {'; '.join(dict.fromkeys(c for r in ok for c in r['checks']))}. It covers {kind}.", "ok": True})
            if none: scope += "; " + "; ".join(f"{r['name']}: {r['none'][0].lower() + r['none'][1:].rstrip('.')}" for r in none)
            best = {"amount": round(v, 1), "money": ok[0]["money"], "scope": f"{scope}. Covers {kind}.", "by": "GAO", "doc": doc, "file": k["file"], "page": ok[0]["page"], "as_of": ok[0]["at"], "published": k["published"], "way": WAYS["cost"][0], "sure": "Medium", "whole": kind == "the program as planned today"}
        else: T.append({"way": WAYS["cost"][0], "text": "; ".join(f"{r['name']}: {r.get('none') or 'the picture could not be proved'}" for r in R) or "GAO does not assess this program.", "ok": False})
    if not best:
        S = []; c = sqlite3.connect(f"file:{REF / 'outside.sqlite'}?mode=ro", uri=True); D = dict(c.execute("select name, day from file")); words = list(dict.fromkeys(re.findall(r"[A-Z][\w/-]{2,}", re.sub(r"\\b|\(\?:|\(\?i\)|\\", "", patterns(p)))))[:14]
        for f, n, t in c.execute(f"select file, no, text from page where {' or '.join(['instr(text, ?)>0'] * len(words)) or '0'}", words):
            for q in re.split(r"(?<=[.;])\s+(?=[A-Z])", own(re.sub(r"\xad\s*", "", t))):
                m = AMOUNT.findall(q)
                if m and len(q) < 600 and rx.search(q) and SAYS.search(q) and not re.search(STOP, q): S.append((D.get(f) or "", f, n, q, (lambda z: float(z[1].replace(",", "")) * (1000 if z[2].lower() == "billion" else 1))(AMOUNT.search(q, SAYS.search(q).start()) or AMOUNT.search(q))))
        S.sort(reverse=True); S = [s for s in S if s[0] >= "2000"][:6]; said = []
        for d, f, n, q, v in S:
            y = second(p["program"], q) if second else None
            said.append(f"{Path(f).stem[:48]}, page {n}, {d}: {'accepted' if y else 'refused by the second reader' if y is not None else 'waits for the second reader'}")
            whole = True
            if isinstance(y, dict): q = f"{y['note']} The sentence: {q}"; whole = y.get("whole", True); y = y["amount"]
            if y: best = {"amount": round(y if not isinstance(y, bool) and y > 1 else v, 1), "money": "as printed", "scope": q[:500], "by": "CBO" if "/CBO/" in f else "CRS" if "CRS" in f else "GAO" if "gao" in f.lower() else "official paper", "doc": Path(f).stem.replace("_", " ")[:110], "file": f, "page": n, "as_of": d, "published": d, "way": WAYS["cost"][1], "sure": "Low", "whole": whole}; refs.append({"text": f"{best['doc']}, page {n}", "file": f, "page": n}); break
        T.append({"way": WAYS["cost"][1], "text": "; ".join(said) or f"No sentence in {len(D):,} outside papers gives a total.", "ok": bool(best)})
    F, n = p.get("book_floor"), p.get("book_lines") or ""; prior = f" ({n} lines print the years before FY2025)" if n else ""
    if F and (not best or not best["whole"] and F > best["amount"]):
        old = best; T.append({"way": WAYS["cost"][2], "text": f"{usd(F)} from the first year to FY2031, as the FY2027 budget books, the P-1 and the R-1 print it for its lines{prior}. What comes after FY2031 is not printed.", "ok": True})
        best = {"amount": F, "money": "then-year dollars", "scope": f"A floor, not the end: all years before FY2025, FY2025 to FY2027 and the plan to FY2031, added up from the budget books{prior}. After FY2031 nothing is printed." + (f" {old['by']}, {old['as_of']}: {usd(old['amount'])} for {old['scope']}" if old else "") + (f" GAO: {none[0]['name']}, {none[0]['none'][0].lower() + none[0]['none'][1:]}" if none and not old else ""), "by": "DoD budget books", "doc": "FY2027 justification books, exhibits P-40 and R-2", "file": "data/reference/jbook.sqlite", "page": "each line", "as_of": "2026-04", "published": "April 2026", "way": WAYS["cost"][2], "sure": "Medium" if n and n.split(" of ")[0] == n.split(" of ")[1] else "Low", "whole": False}
        refs.append({"text": "FY2027 justification books: 'Prior Years', FY2025 to FY2031 of its lines (data/reference/jbook.sqlite)"})
    elif not best: T.append({"way": WAYS["cost"][2], "text": "Its lines print no years before FY2025 and no plan.", "ok": False})
    if not best and none:
        T.append({"way": WAYS["cost"][3], "text": f"{none[0]['name']}: {none[0]['none']}", "ok": True}); best = {"amount": None, "none": none[0]["none"], "by": "GAO", "doc": f"GAO weapon systems assessment, {K[0]['published']}", "file": K[0]["file"], "page": none[0]["page"], "as_of": none[0]["at"], "published": K[0]["published"], "way": WAYS["cost"][3], "sure": "High", "whole": False, "scope": none[0]["name"], "money": ""}
    elif not best: T.append({"way": WAYS["cost"][3], "text": "No paper says why. It stays open.", "ok": False})
    return {"ways": T, "best": best, "refs": refs[:6]}


NAMES = {"FAR": "price of a line that nobody names", "LAM": "least gain that counts", "WT": "weight of an older book", "SAY": "how often a text must name the system", "LIST": "lists in the exhibits as free parts", "MOST": "steps for one system"}
def settings() -> dict: return {"FAR": 2.5, "LAM": .6, "WT": .8, "SAY": 2, "LIST": 0, "MOST": 8, **load(OUT / KEPT["settings"], {})}


def exam(years, S) -> dict:
    env = {**os.environ, "WP_WORK": str(WORK), "KH_AI_DATA": str(AI), "KH_JBOOK": os.environ.get("KH_JBOOK") or str(REF / "jbook.sqlite"), **{f"WP_{k}": f"{v:g}" for k, v in S.items()}}
    P = [(y, subprocess.Popen([sys.executable, str(HERE / "programs/multi.py"), str(y)], cwd=HERE, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)) for y in years]; out = {}
    for y, p in P:
        o, e = p.communicate(timeout=900); m = re.search(r"\{.*\}", o); r = eval(m[0], {"__builtins__": {}}) if m else {}; out[y] = [r.get("all other books"), r.get("older books only")]
    return out


def setting_ways(g) -> dict:
    """Settings are chosen on four older books and confirmed on two others. The newest book is never asked."""
    k, v = g["set"]; S = settings(); f = WORK / "exam-now.json"; K = load(f, {}); m = mark(S, code_of(None))
    if K.get("mark") != m: K = {"mark": m, "old": exam((2020, 2021, 2022, 2023), S), "two": exam((2024, 2025), S)}; save(f, K)
    mean = lambda E: sum(a or 0 for x in E.values() for a in x) / max(1, sum(len(x) for x in E.values())); a = mean(K["old"]); N = exam((2020, 2021, 2022, 2023), {**S, k: v}); b = mean(N); t = f"Figures right in books it had not seen, FY2020 to FY2023: {a:.1%} before, {b:.1%} with it."; best = None
    if b >= a + .003:
        two = exam((2024, 2025), {**S, k: v}); c, d = mean(K["two"]), mean(two); t += f" FY2024 and FY2025: {c:.1%} before, {d:.1%} with it."
        if d >= c - .001: best = {"set": {k: v}, "way": WAYS["setting"][0]}; f.unlink(missing_ok=True)
    return {"ways": [{"way": WAYS["setting"][0], "text": t, "ok": bool(best)}], "best": best, "refs": [{"text": "DoD weapon books FY2020 to FY2025, each hidden from the learner that was asked about it"}]}


def source_ways(g) -> dict:
    """Is it on the disk under another name? Does the publisher have it at the address that its neighbours of other years have? A file is taken when it opens as a PDF and its first pages name the book and the year."""
    n = g["name"]; y = re.search(r"FY(20\d\d)", n); T = []; best = None; refs = []
    if g["source"]["source"] != "Missing books" or not y: return {"ways": [{"way": WAYS["source"][0], "text": f"{g['source']['note']} Expected {g['source'].get('due') or 'at an unknown day'}. The collector asks for it every night.", "ok": False}], "best": None, "refs": []}
    y = int(y[1]); words = ("aircraft", "ba[-_ ]?6|ba[-_ ]?5|book ?4|apn") if "aircraft" in n else ("ship", "scn|shipbuilding"); H = [f for f in glob.glob(str(AI / "knowledge-bank/**/*.pdf"), recursive=True) if re.search(rf"FY{y}|/{y % 100}pres|{y}", f) and re.search(words[1], os.path.basename(f), re.I) and re.search("navy|scn|apn|ship", f, re.I)]
    J = AI / "knowledge-bank/DOD-FM-Knowledge-Bank/_raw/11-Budget-Justification"
    for f in sorted(H, key=lambda f: not re.search(r"(?i)aircraft|shipbuilding", os.path.basename(f))):      # a book in the wrong folder is opened: do its first pages name what is wanted?
        if J not in Path(f).parents: continue
        try:
            import pymupdf; D = pymupdf.open(f); t = own(" ".join(D[i].get_text() for i in range(min(8, len(D)))))
        except Exception: continue  # noqa: BLE001
        if str(y) in t and re.search(r"(?i)aircraft procurement,? navy.{0,400}budget activit\w+ 0?6" if "aircraft" in n else r"(?i)shipbuilding and conversion,? navy", t):
            best = {"file": f, "way": WAYS["source"][0], "book": {"want": n.split(", FY")[0], "year": y, "path": str(Path(f).relative_to(J))}}; refs.append({"text": f"{len(D)} pages, title page names it", "file": best["book"]["path"]}); break
    T.append({"way": WAYS["source"][0], "text": f"It is here, in another folder: {best['book']['path']}" if best else f"{len(H)} files with such a name, none is the book: {', '.join(os.path.basename(f)[:60] for f in H[:3])}" if H else "Not on the disk under any name.", "ok": bool(best)})
    if best: return {"ways": T, "best": best, "refs": refs}
    M = {}
    try:
        for l in open(AI / "knowledge-bank/DOD-FM-Knowledge-Bank/_collector/manifest.jsonl", encoding="utf-8", errors="replace"):
            if re.search(words[1], l, re.I) and re.search(r"secnav|navy", l):
                try: x = json.loads(l); u = x.get("url") or ""; z = re.search(r"/(\d\d)pres/", u); M.setdefault(int(z[1]) + 2000, set()).add(u) if z else None
                except ValueError: continue
    except OSError: pass
    U = {re.sub(r"/\d\dpres/", f"/{y % 100}pres/", u) for k, S in M.items() if abs(k - y) <= 2 for u in S}; said = []
    if os.environ.get("KH_NET") != "off":
        import kh_scout
        page = f"https://www.secnav.navy.mil/fmc/fmb/Pages/Fiscal-Year-{y}.aspx"      # the Navy's own list of the books of that year
        try:
            for a in re.findall(r'href="([^"]+\.pdf[^"]*)"', kh_scout.get(page, most=3_000_000).decode("utf-8", "replace"), re.I):
                if re.search(words[1], a.split("/")[-1], re.I): U.add(a if a.startswith("http") else "https://www.secnav.navy.mil" + a)
        except (OSError, ValueError) as e: said.append(f"the Navy's page for FY{y}: {getattr(e, 'code', type(e).__name__)}")
        if "aircraft" in n: U.add(f"https://www.secnav.navy.mil/fmc/fmb/Documents/{y % 100}pres/APN_BA6-7_Book.pdf")
        for u in sorted(U)[:6]:
            try: b = kh_scout.get(u, most=200_000_000)
            except (OSError, ValueError) as e: said.append(f"{u.split('/')[-1]}: {getattr(e, 'code', type(e).__name__)}"); time.sleep(2); continue
            if b[:4] == b"%PDF":
                import pymupdf; D = pymupdf.open(stream=b, filetype="pdf"); t = " ".join(D[i].get_text() for i in range(min(4, len(D))))
                if str(y) in t and re.search(words[0], t, re.I):
                    f = AI / f"knowledge-bank/DOD-FM-Knowledge-Bank/_raw/11-Budget-Justification/FY{y}/03_Navy-MarineCorps/30_Procurement/FY{y}_PB_NAVY_PROC_{Path(u).stem}.pdf"; f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(b); said.append(f"{f.name}: taken, {len(D)} pages"); best = {"file": str(f), "way": WAYS["source"][1]}; refs.append({"text": u}); break
            said.append(f"{u.split('/')[-1]}: not the book"); time.sleep(2)
    T.append({"way": WAYS["source"][1], "text": "; ".join(said) or ("No neighbour's address is known." if not U else f"{len(U)} addresses to ask, no network here."), "ok": bool(best)})
    return {"ways": T, "best": best, "refs": refs}


THINK = """You find which budget lines DoD counted for a weapon system. You get the open amount of one row of DoD's weapon book in five kinds of money and a list of candidates with their amounts in the same five kinds.
Propose sets of candidates whose sum is the open amount, or that take most of it away for a reason that you can name. Think of what the page says is in its figure: spares, modifications, support equipment, simulators, reactor or launcher work, a sister program.
Answer with JSON only: {"sets": [{"ids": [3, 17], "why": "one sentence"}]}. At most 6 sets. Code adds them up. Use only ids of the list."""


def idea_ways(g, ask=None) -> dict:
    """Every known way failed. The local model reads the page and the candidates and proposes, code adds up and tests the luck."""
    w = ways(); r = g["row"]
    if r["gap"] is None or ask is None: return {"ways": [{"way": WAYS["idea"][0], "text": "No model answers here." if ask is None else "The page does not print the kinds of money for this row.", "ok": False}], "best": None, "refs": []}
    import numpy as np
    U = w.pool(r, True); U = sorted([u for u in U if u[0] < 0 or w.speaks(r["s"], u[1])], key=lambda u: float((np.abs(r["gap"] - u[2]) / (1 + np.abs(r["gap"]))).sum()))[:45] or sorted(U, key=lambda u: float(np.abs(r["gap"] - u[2]).sum()))[:60]; x = " ".join(w.SAID.get(r["s"], [""])[-1:])[:2500]
    o = ask([{"role": "system", "content": THINK}, {"role": "user", "content": json.dumps({"system": r["system"], "row": r["name"], "page_says": x, "kinds": ["FY2025", "FY2026 regular", "FY2026 mandatory", "FY2027 regular", "FY2027 mandatory"], "open": g["gap"], "candidates": [{"id": i, "do": "add" if q > 0 else "take out", "name": w.label(k)[:90], "line": f"{k[1]} {k[2]}", "amounts": [round(float(z), 1) for z in v]} for i, (q, k, v) in enumerate(U)]}, ensure_ascii=False)}]) or {}
    T = []; best = None; now = float(np.abs(r["gap"]).sum()); tol = max(.16, .00025 * float(np.abs(r["dod"]).max()))
    for s in (o.get("sets") or [])[:6]:
        I = [i for i in dict.fromkeys(s.get("ids") or []) if isinstance(i, int) and 0 <= i < len(U)]
        if not I: continue
        left = r["gap"] - sum(U[i][2] for i in I); a = float(np.abs(left).sum()); X = np.array([u[2] for u in U]); exact = bool((np.abs(left) <= max(1.2, tol)).all()); luck = w.luck(X, r["gap"], max(1.2, tol), len(I)) if exact and len(I) <= 3 else 1.0; ok = exact and luck <= .05
        T.append({"way": WAYS["idea"][0], "text": f"{'; '.join(('with ' if U[i][0] > 0 else 'without ') + w.label(U[i][1])[:50] for i in I)}: open {now:,.1f} before, {a:,.1f} after. {own(str(s.get('why', '')))[:160]}" + ("" if not exact else f" Chance to fit by luck {luck:.0%}."), "ok": ok})
        if ok and not best: best = {"units": [w.fact(*U[i][:2]) for i in I], "way": WAYS["idea"][0], "chance": luck, "text": own(str(s.get("why", "")))[:200], "test": judge_row(r["system"], [w.fact(*U[i][:2]) for i in I])}
    return {"ways": T or [{"way": WAYS["idea"][0], "text": "The model gave no proposal that can be added up." if o else "The model gave no answer in time.", "ok": False}], "best": best, "refs": [{"text": f"DoD weapon book FY2027, page {g['page']}", "page": g["page"]}]}


# ---------------------------------------------------------------- one loop
def keep(kind, x):
    p = OUT / KEPT[kind]; L = load(p, []); L.append(x); save(p, L)


def short(T) -> str:
    """One sentence for a loop that kept nothing: what came nearest and why it was refused."""
    near = [x for x in T if re.search(r"Chance|chance|Another set|No paper names|refused|before,|taken", x["text"])]
    return ((f"Nearest: {near[0]['text']}" if near and len(T) > 1 else f"{len(T)} ways tried, none fits." if len(T) > 1 else (T[0]["text"] if T else "")))[:500]


def once(ask=None, second=None, only=None) -> dict | None:
    t = time.time(); G = gaps(); G = [g for g in G if not only or g["kind"] in only]; g = pick(G)
    if not g: return None
    n = len(log()) + 1; i = f"L{n:04d}"; r = {"id": i, "at": t, "kind": g["kind"], "key": g["key"], "state": g["state"], "name": g["name"], "by": BY, "left_to_try": len(G) - 1}
    try: z = {"row": lambda: row_ways(g), "cost": lambda: cost_ways(g, second), "setting": lambda: setting_ways(g), "source": lambda: source_ways(g), "idea": lambda: idea_ways(g, ask)}[g["kind"]]()
    except Exception as e: z = {"ways": [{"way": "", "text": f"The loop broke: {type(e).__name__}: {e}"[:300], "ok": False}], "best": None, "refs": []}  # noqa: BLE001
    b = z["best"]; r.update(ways=z["ways"], refs=z["refs"], gap=g.get("gap") or ([round(g["size"], 1)] if g["kind"] == "cost" else None))
    if b and b.get("units"):
        j = b["test"]; keep("found", {"id": i, "day": day(t), "system": g["row"]["system"], "page": g["page"], "way": b["way"], "units": b["units"], "chance": b["chance"], "sure": "High" if b["chance"] <= .02 and b.get("named", True) else "Medium", "text": b["text"][:300], "refs": z["refs"]})
        r.update(result="kept", open=j["open"], text=f"{b['text'][0].upper() + b['text'][1:]}. The open amount falls from {j['open'][0]:,.1f} to {j['open'][1]:,.1f} ($ million, all rows and three years).", rebuild="multi")
    elif b and b.get("explained"): keep("explained", {"id": i, "day": day(t), "system": g["row"]["system"], "row": g["row"]["name"], "page": g["page"], "text": b["explained"]}); r.update(result="explained", text=b["explained"], rebuild="export")
    elif b and g["kind"] == "cost" and any(x["pid"] == g["program"]["pid"] and x.get("amount") == b["amount"] and x["by"] == b["by"] for x in load(OUT / KEPT["estimates"], [])): r.update(result="nothing found", text="The new papers say nothing more than what is held: " + short(z["ways"]))
    elif b and g["kind"] == "cost": save(OUT / KEPT["estimates"], [x for x in load(OUT / KEPT["estimates"], []) if x["pid"] != g["program"]["pid"]]); keep("estimates", {"id": i, "day": day(t), "pid": g["program"]["pid"], "program": g["program"]["program"], **b}); r.update(result="kept" if b["amount"] else "explained", text=(f"{'At least ' if b['by'] == 'DoD budget books' else ''}{usd(b['amount'])}, {b['by']}, as of {b['as_of']}. {b['scope']}" if b["amount"] else f"No public figure. {b['none']}")[:500], rebuild="export")
    elif b and b.get("set"): S = settings(); save(OUT / KEPT["settings"], {**S, **b["set"]}); r.update(result="kept", text=z["ways"][0]["text"], rebuild="multi", was=S)
    elif b and b.get("book"): keep("books", {"id": i, "day": day(t), **b["book"]}); r.update(result="kept", text=f"The book was here all the time, in another folder: {b['book']['path']}. It is read from there now.", rebuild="listed")
    elif b and b.get("file"): r.update(result="kept", text=f"A missing book is here now: {Path(b['file']).name}.", rebuild="all")
    else: r.update(result="refused" if any("%" in x["text"] or "refused" in x["text"] or "Another set" in x["text"] for x in z["ways"]) else "nothing found", text=short(z["ways"]))
    r["seconds"] = round(time.time() - t, 1); write(r); return r


def apply(R, before) -> dict:
    """What was kept goes into the tables of all programs. Then every goal is measured again, and what made one of them worse is taken back."""
    K = [r for r in R if r.get("rebuild")]
    if not K: return {}
    first = "sar" if any(r["rebuild"] == "all" for r in K) else "listed" if any(r["rebuild"] == "listed" for r in K) else "multi" if any(r["rebuild"] == "multi" for r in K) else "export"; build(first); after = goals(); at = {(g["ask"], g["what"]): g["value"] for g in before}
    worse = [g for g in after if isinstance(g["value"], float) and isinstance(at.get((g["ask"], g["what"])), float) and g["value"] < at[g["ask"], g["what"]] - .0005]
    better = [{"what": g["what"], "before": at.get((g["ask"], g["what"])), "after": g["value"]} for g in after if isinstance(g["value"], float) and isinstance(at.get((g["ask"], g["what"])), float) and g["value"] > at[g["ask"], g["what"]] + .0005]
    if worse and len(K) > 1:                                   # together they did harm: one at a time, so that the good ones stay
        back(K); build(first); return {"worse": [g["what"] for g in worse], "taken_back": [r["id"] for r in K]}
    if worse: back(K); build(first)
    for r in K: write({"id": r["id"], "applied": time.time(), "goals": better, **({"result": "taken back", "why": "A goal got worse: " + "; ".join(g["what"][:90] for g in worse)} if worse else {})})
    return {"better": better, "worse": [g["what"] for g in worse]}


def back(K):
    I = {r["id"] for r in K}
    for k in ("found", "estimates", "explained", "books"): save(OUT / KEPT[k], [x for x in load(OUT / KEPT[k], []) if x["id"] not in I])
    for r in K:
        if r.get("was"): save(OUT / KEPT["settings"], r["was"])


def build(first):
    env = {**os.environ, "KH_AI_DATA": str(AI), "WP_WORK": str(WORK), "WP_OUT": str(OUT)}; r = subprocess.run([sys.executable, str(HERE / "kh_programs.py"), *([] if first == "sar" else [first])], cwd=HERE, env=env, capture_output=True, text=True, timeout=3000)
    if r.returncode: raise RuntimeError((r.stdout + r.stderr)[-400:])


def run(n=1, ask=None, second=None, only=None) -> list[dict]:
    before = goals(); R = []
    for _ in range(n):
        r = once(ask, second, only)
        if not r: break
        R.append(r)
    a = apply(R, before); s = load(STATE, {}); s.pop("extra", None); s.update(at=time.time(), last=R[-1]["id"] if R else s.get("last"), said=f"{len(R)} loop{'s' if len(R) != 1 else ''}: {sum(r['result'] == 'kept' for r in R)} kept, {sum(r['result'] == 'explained' for r in R)} explained, {sum(r['result'] == 'refused' for r in R)} refused, {sum(r['result'] == 'nothing found' for r in R)} without a find." + (f" Better: {'; '.join(b['what'][:60] for b in a.get('better', []))}." if a.get("better") else "") if R else "Nothing new to try. It looks again when a paper, a number or a way changes.", empty=not R)
    save(STATE, s); return R


# ---------------------------------------------------------------- the clock and the page
def state() -> dict:
    s = {"limit": 10, "paused": False, **load(STATE, {})}; d = day(); s["today"] = sum(day(x["at"]) == d for x in log()); s["every"] = round(86400 / s["limit"]); return s


def due(s=None) -> bool:
    s = s or state(); return bool(s.get("extra")) or not s["paused"] and s["today"] < s["limit"] and time.time() - (s.get("at") or 0) >= min(s["every"], 43200) - 60


def model(msgs):
    import kh_mind
    return kh_mind.model(msgs, "medium")


def reader(program, sentence):
    """The second reader for a sentence about cost: another model than the one that searched, with one plain question."""
    o = model([{"role": "system", "content": 'You check one sentence of an official paper. Question: does it state the total cost of the named weapon program (development and procurement, or the whole life), and not the cost of one unit, one year, one contract, one sale, or another program? Answer with JSON only: {"yes": true or false, "amount_in_millions": number, "why": "short"}'}, {"role": "user", "content": json.dumps({"program": program, "sentence": sentence})}]) or {}
    return (float(o.get("amount_in_millions") or 0) or True) if o.get("yes") is True else False


def change(b) -> dict:
    s = load(STATE, {})
    if b.get("limit") in LIMITS: s["limit"] = b["limit"]
    if isinstance(b.get("paused"), bool): s["paused"] = b["paused"]
    if b.get("now"): s["extra"] = 1                              # one more than the day allows, because the owner asked for it
    s["set_at"] = time.time(); save(STATE, s); return state()


def view() -> dict:
    import kh_loop_view
    return kh_loop_view.view(sys.modules[__name__])


def main(a):
    if a[:1] == ["set"]: o = change(json.loads(a[1]))
    elif a[:1] == ["view"]: o = view()
    elif a[:1] == ["run"]: R = run(int(a[1]) if len(a) > 1 else 1, model, reader); o = {"text": load(STATE, {}).get("said"), "loops": [r["id"] for r in R]}
    elif a[:1] == ["tick"]: o = {"text": load(STATE, {}).get("said"), "loops": [r["id"] for r in run(1, model, reader)]} if due() else {"text": "not due"}
    else: print(__doc__); return 0
    print("@@KH@@" + json.dumps(o, ensure_ascii=False)); return 0


if __name__ == "__main__":
    sys.modules.setdefault("kh_loop", sys.modules[__name__]); sys.exit(main(sys.argv[1:]))
