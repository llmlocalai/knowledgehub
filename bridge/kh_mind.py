#!/usr/bin/env python3
"""kh_mind.py - the part that learns. It gives itself lessons out of what is held, keeps what it learned as a skill with a measured error, uses the skill where no paper prints the answer,
and turns what it did not expect into the next question. Run with the agent-server venv.

usage: kh_mind.py round [seconds] [quiet]    one round: gaps, lessons, what broke the pattern, the whole of each program, guesses, forecasts, score. quiet: no model is asked. light: the model answers without long thinking, because a mission needs it too
       kh_mind.py card CVN 79                the closed account of a program, as text for any agent
       kh_mind.py say                        what it can do now, how well, and what it wants to know next
       {"names": [...]} on stdin             the same for a mission: cards and questions

Why it exists.  Until 2026-12-28 every part of the framework was paid for collecting: a question counted as answered when a source spoke to it. Nothing measured whether it understood more than the day before,
nothing said what a finished answer looks like, so no hole could be seen. 14 years of contract actions lay on the disk, and CVN 79 was closed at 16 percent without anybody missing them.

The four things a learner needs, and where they are here.
  a whole      an answer is an account that has to add up. What is traced, what is inferred, what is not due yet, and what nobody can explain. The last one is the hole, and the hole is the next question
  a teacher    hide a number that is proven, work it out from other papers, look at the truth. Every proven number is a lesson, so there is no end of lessons and no person is needed
  a skill      a way that was right on cases it had never seen. It is kept with its error, used for every program, and lost again when it gets worse
  curiosity    where a good skill is suddenly wrong, there is something to find out. Where the most dollars hang on the widest range, there it looks next
Rules.  Learned on one half, judged on the other. A guess is never counted as a fact. A range is printed only with the share of cases in which it held. It reads, it loads years that lie on the disk, it changes no code and deletes nothing."""
from __future__ import annotations

import csv, hashlib, itertools, json, os, re, sqlite3, statistics, subprocess, sys, time, zipfile
from collections import Counter, defaultdict
from pathlib import Path

try:
    import numpy as np
except ImportError:                                       # the bridge reads the record without it. Only a round needs it
    np = None

from kh_tables import AI, EXTRA, SF133, TMP, WARE, Tables, card, q, usd, words

LAB = Path(os.environ.get("KH_LAB", AI / "logs/hub-lab")); HOME = LAB / "mind"
GOLD = Path(os.environ.get("KH_GOLD", AI / "data/reference/gold.sqlite")); HELD = Path(os.environ.get("KH_HELD", AI / "data/reference/held.sqlite")); DB = Path(os.environ.get("KH_MIND", AI / "data/reference/mind.sqlite"))
BANK = Path(os.environ.get("KH_BANK", AI / "knowledge-bank/DOD-FM-Knowledge-Bank")); ZIPS = BANK / "_raw/04-Reference-Data/USAspending/Award-Data-Archive/Contracts"
EDITS = BANK / "_raw/01-Regulations/Treasury-USSGL-TFM/USSGL-Supplement/Part-1"
NEAR = .01                                                    # a number is right when it is within one percent
half = lambda t: int(hashlib.md5(str(t).encode()).hexdigest(), 16) % 2      # which half a case belongs to never changes
pct = lambda x: f"{100 * x:.0f}"


def load(p, d):
    try: return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError): return d


def save(p, o):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True); t = p.with_suffix(".tmp"); t.write_text(json.dumps(o, indent=1, ensure_ascii=False, default=float), encoding="utf-8"); t.replace(p)


def read(p):
    c = sqlite3.connect(f"file:{p}?mode=ro", uri=True); c.row_factory = sqlite3.Row; return c


def fiscal(t=None) -> int:
    d = time.localtime(t); return d.tm_year + (d.tm_mon >= 10)


# ---------------------------------------------------------------- 1. what is held and not loaded
def shape():
    import duckdb
    f = max((WARE / "contracts").glob("vintage=*/fy=*/*.parquet"), key=lambda p: p.parts[-3]); return [(r[0], r[1]) for r in duckdb.connect().execute(f"DESCRIBE SELECT * FROM read_parquet('{f}', hive_partitioning=false)").fetchall()]


def lying() -> list[tuple]:
    """Files of contract actions on the disk whose year no table has."""
    held = {p.name[3:] for p in (WARE / "contracts").glob("vintage=*/fy=*")}; out = []
    for z in sorted(ZIPS.glob("FY*_Contracts_Full_*.zip"), reverse=True):
        fy, day = re.match(r"FY(\d{4}).*_(\d{8})\.zip", z.name).groups()
        if fy in held: continue
        for m in sorted(zipfile.ZipFile(z).namelist()):
            n = re.search(r"_(\d+)[.]csv$", m)
            if n:
                f = EXTRA / "contracts" / f"vintage={day[:4]}-{day[4:6]}-{day[6:]}" / f"fy={fy}" / f"part-{int(n[1]):04d}.parquet"
                if not f.exists(): out.append((z, m, fy, f))
    return out


def absorb(z, m, f) -> int:
    """One file of a zip, read as a stream, into the shape of the warehouse. It is there whole or not at all."""
    import duckdb
    f.parent.mkdir(parents=True, exist_ok=True); tmp = f.with_name(f".{f.name}.{os.getpid()}"); have = next(csv.reader([subprocess.run(f"unzip -p '{z}' '{m}' 2>/dev/null | head -1", shell=True, capture_output=True, text=True).stdout]))
    p = subprocess.Popen(["unzip", "-p", str(z), m], stdout=subprocess.PIPE); db = duckdb.connect(); db.execute(f"SET memory_limit='2GB'; SET threads=3; SET preserve_insertion_order=false" + (f"; SET temp_directory='{TMP}'" if TMP else ""))
    sel = ", ".join(f'TRY_CAST(nullif("{c}", \'\') AS {t}) AS "{c}"' if c in have else f'CAST(NULL AS {t}) AS "{c}"' for c, t in shape()); cols = "{" + ", ".join(f"{q(h)}: 'VARCHAR'" for h in have) + "}"
    db.execute(f"""COPY (SELECT {sel} FROM read_csv('/dev/fd/{p.stdout.fileno()}', header=true, auto_detect=false, delim=',', quote='"', escape='"', columns={cols}, max_line_size=4000000, strict_mode=false, null_padding=true, parallel=false)) TO '{tmp}' (FORMAT parquet, COMPRESSION zstd, ROW_GROUP_SIZE 40000)""")
    p.stdout.close(); p.wait(); n = db.execute(f"SELECT count(*) FROM read_parquet('{tmp}')").fetchone()[0]; os.rename(tmp, f); return n


# ---------------------------------------------------------------- 2. lessons and skills
def right(p, T, m):
    """(share that got an answer, share of the answers within one percent, dollars off for each dollar)"""
    ok = m & ~np.isnan(p); n = int(ok.sum())
    return (n / max(1, int(m.sum())), float((np.abs(p - T)[ok] <= NEAR * np.abs(T)[ok]).mean()) if n else 0., float(np.minimum(np.abs(p - T), np.abs(T))[ok].sum() / max(1, np.abs(T)[ok].sum())) if n else 1.)


def formulas(X, T, names, tr, steps, least=40, most=8):
    """Ways to get from what is held to the hidden number: one paper, two papers together, one paper times a usual ratio. Tried on the lessons only. The result is an order: the best way first, and the next one where the first has no paper."""
    C, Z = {}, np.nan_to_num(X); solid = [i for i in range(len(names)) if not steps[i]]
    for i in solid:
        C[names[i]] = X[:, i]; ok = tr & ~np.isnan(X[:, i]) & (X[:, i] != 0)
        if ok.sum() >= least:
            r = float(np.median(T[ok] / X[ok, i]))
            if abs(r - 1) > .002: C[f"{names[i]} x {r:.3f}"] = X[:, i] * r
        for j in range(len(names)):
            if steps[j]:
                for s, w in ((1, "plus"), (-1, "less")): C[f"{names[i]} {w} {names[j]}"] = X[:, i] + s * Z[:, j]
    chain, left = [], tr.copy()
    while len(chain) < most and left.sum() >= least:
        best = None
        for n, p in C.items():
            c, h, d = right(p, T, left)
            if c * left.sum() < least: continue
            v = (h - .5 * d) * min(1, c + .5) - .004 * (" plus " in n or " less " in n or " x " in n)       # right first, then few dollars off, then many cases. The simpler way wins a draw
            if best is None or v > best[0]: best = (v, n)
        if not best: break
        chain.append(best[1]); left &= np.isnan(C.pop(best[1]))
    return chain


def apply(chain, X, names):
    """The answer of the first way that has a paper, which way it was, and how many other papers say the same."""
    ix = {n: i for i, n in enumerate(names)}; p, by = np.full(len(X), np.nan), np.full(len(X), -1)
    for k, n in enumerate(chain):
        m = re.match(r"^(.*?)(?: (plus|less) (.*)| x ([\d.]+))?$", n) if n not in ix else None
        y = X[:, ix[n]] if m is None else X[:, ix[m[1]]] * float(m[4]) if m[4] else X[:, ix[m[1]]] + (1 if m[2] == "plus" else -1) * np.nan_to_num(X[:, ix[m[3]]])
        w = np.isnan(p) & ~np.isnan(y); p[w], by[w] = y[w], k
    with np.errstate(all="ignore"): same = np.nansum(np.abs(X - p[:, None]) <= NEAR * np.abs(p[:, None]), axis=1)
    return p, by, np.minimum(same, 4)


def ranges(p, by, same, T, tr):
    """How far off a way usually is, for each way and each number of papers that agree. From the lessons."""
    out = {}
    for k in sorted(set(by[by >= 0])):
        for s in range(5):
            m = tr & (by == k) & (same == s) & (p != 0); m &= ~np.isnan(p)
            if m.sum() < 30: m = tr & (by == k) & (p != 0) & ~np.isnan(p)
            if m.sum() >= 20: r = T[m] / p[m]; out[f"{k}|{s}"] = [float(np.quantile(r, .1)), float(np.quantile(r, .9)), float((np.abs(r - 1) <= NEAR).mean()), int(m.sum())]
    return out


def catch_all(line, title="") -> bool:
    """A number like 9999999999, or a title that means everything that has no name of its own. Many things share it, and no public paper takes it apart. It is no lesson and no question."""
    return bool(re.fullmatch(r"(\d)\1{3,}", str(line))) or bool(re.search(r"(?i)^\s*classified|undistributed|^unknown|^various$", title or ""))


def tidy(n) -> str:
    return re.sub(" +", " ", re.sub(r"[^a-z ]+", " ", re.sub(r"as of [\d-]+|/ ?\d+|\(.*?\)", "", n.lower()))).strip()[:48]


def lines_world() -> dict:
    """Every budget line and year whose money the budget book printed two years later. What else is held about the same line and year: the request, what Congress gave, each quarterly report, the year before."""
    g = read(GOLD); D, H, title = defaultdict(dict), defaultdict(dict), {}
    for a, l, y, s, t, v in g.execute("SELECT account, line, fy, stage, max(program), sum(value) FROM gold WHERE kind IN ('P-1', 'R-1') GROUP BY account, line, fy, stage, pb ORDER BY pb"): D[(a, str(l), y)][s] = v; title[(a, str(l))] = t
    g.close(); label = {}
    if HELD.exists():
        h = read(HELD)
        for src, y, day, a, l, n, m, v, t in h.execute("SELECT source, fy, asof, account, line, name, means, sum(value), max(title) FROM facts WHERE means IN ('request', 'enacted or estimate', 'sum', 'step') AND line <> '' AND asof GLOB '????-??*' AND length(name) < 70 GROUP BY source, fy, asof, account, line, name, means"):
            H[(a, str(l), y)].setdefault(day, Counter())[(m, tidy(n))] += v; title.setdefault((a, str(l)), t)
        h.close()
    rows = defaultdict(dict)
    if HELD.exists():
        h = read(HELD)
        for y, day, a, l, t, v in h.execute("SELECT fy, asof, account, line, title, sum(value) FROM facts WHERE means = 'sum' AND line <> '' AND asof GLOB '????-??*' GROUP BY fy, asof, account, line, title"): rows[(a, str(l), y)].setdefault(day, {})[t] = v
        h.close()
    out, step, parts = [], set(), {}
    for k in set(D) | {k for k in H if k[2] >= fiscal() - 2}:
        if catch_all(k[1], title.get(k[:2], "")): continue
        d = D.get(k, {}); s = {"the request in the book": d.get("request"), "enacted, next book": d.get("enacted or estimate"), "the money of the year before": D.get((k[0], k[1], k[2] - 1), {}).get("actual")}; by = {}
        for day in sorted(H.get(k, {})): by[min(3, max(0, int(day[:4]) + (int(day[5:7]) >= 10) - k[2]))] = H[k][day]      # the last report of each year after the money was given
        for y, c in by.items():
            r = rows.get(k) or {}; ds = [d_ for d_ in sorted(r) if min(3, max(0, int(d_[:4]) + (int(d_[5:7]) >= 10) - k[2])) == y]
            if ds:
                late = {t_: v_ for d_ in sorted(r) if d_ > ds[-1] for t_, v_ in r[d_].items() if t_ not in r[ds[-1]] and v_}
                if late: s[f"the net with the rows it leaves out, report at the end of {('the same year', 'the next year', 'the second year', 'the third year')[y]}"] = sum(r[ds[-1]].values()) + sum(late.values()); parts.setdefault(k, {}).update(late)
            for (m, n), v in c.items():
                w = {"sum": "the net", "request": "the request", "enacted or estimate": "enacted"}.get(m) or n; w = f"{w}, report at the end of {('the same year', 'the next year', 'the second year', 'the third year')[y]}"
                if m == "step": step.add(w); s[w] = s.get(w, 0) + v
                else: s[w] = v
        out.append((k, d.get("actual"), s))
    n = Counter(w for _, t, s in out if t for w, v in s.items() if v is not None); names = [w for w, c in n.items() if c >= (100 if "leaves out" in w else 300)]
    X = np.array([[np.nan if s.get(w) is None else s[w] for w in names] for _, _, s in out], float); T = np.array([np.nan if t is None else t for _, t, _ in out], float)
    return {"id": "lines", "what": "What a budget line really got", "keys": [k for k, _, _ in out], "title": title, "X": X, "T": T, "names": names, "steps": [w in step for w in names], "parts": parts, "grp": np.array([half(k[0] + k[1]) for k, _, _ in out])}


def mend(W, tr) -> list[dict]:
    """Its own mistakes: a report whose unit was read wrong is off by a thousand on nearly every line. Seen on the lessons, put right for all lines of that report, and said."""
    X, T, out, by = W["X"], W["T"], [], defaultdict(list)
    for i, k in enumerate(W["keys"]): by[(k[0], k[2])].append(i)
    for (a, y), ix in by.items():
        ix = np.array(ix)
        for j, n in enumerate(W["names"]):
            m = ix[tr[ix] & ~np.isnan(X[ix, j]) & (X[ix, j] != 0)]
            if len(m) < 4 or W["steps"][j]: continue
            r = T[m] / X[m, j]
            for f in (1000., .001):
                if (np.abs(r / f - 1) <= .05).mean() >= .6:
                    X[ix, j] *= f; out.append({"account": a, "fy": y, "paper": n, "factor": f, "lines": int(len(ix))})
                    for s, w in enumerate(W["names"]):
                        if W["steps"][s] and w.split(", ")[-1] == n.split(", ")[-1]: X[ix, s] *= f
    return out


def learn_lines(W, old) -> dict:
    X, T, known = W["X"], W["T"], ~np.isnan(W["T"]) & (np.abs(np.nan_to_num(W["T"])) >= 1e6); tr, te = known & (W["grp"] == 0), known & (W["grp"] == 1); own = mend(W, tr); chain = formulas(X, T, W["names"], tr, W["steps"])
    p, by, same = apply(chain, X, W["names"]); R = ranges(p, by, same, T, tr); lo, hi = np.full(len(p), np.nan), np.full(len(p), np.nan); sure = np.full(len(p), np.nan)
    for i in range(len(p)):
        r = R.get(f"{by[i]}|{same[i]}")
        if r and p[i] == p[i]: lo[i], hi[i], sure[i] = sorted((p[i] * r[0], p[i] * r[1])) + [r[2]]
    s = right(p, T, te); inside = te & ~np.isnan(lo); held = float(((T >= lo - 1) & (T <= hi + 1))[inside].mean()) if inside.any() else 0.
    hand = {n: right(X[:, i], T, te) for i, n in enumerate(W["names"]) if n in ("the request in the book", "enacted, next book")}; newest = np.full(len(p), np.nan)      # the way that was written by hand on 12-28: the net of the newest report
    for y in ("the third year", "the second year", "the next year", "the same year"):
        n = f"the net, report at the end of {y}"
        if n in W["names"]: v = X[:, W["names"].index(n)]; w = np.isnan(newest); newest[w] = v[w]
    hand["the net of the newest report"] = right(newest, T, te); curve = []
    ys = np.array([k[2] for k in W["keys"]])                  # the same school, with only the years that were known then: does it get better with every year it has seen?
    for y in range(int(ys[known].min()) + 2, int(ys[known].max()) + 1):
        a, b = known & (ys < y), known & (ys == y)
        if a.sum() >= 1500 and b.sum() >= 200: c = formulas(X, T, W["names"], a, W["steps"], most=5); v = right(apply(c, X, W["names"])[0], T, b); curve.append({"year": y, "lessons": int(a.sum()), "right": round(v[1], 3), "off": round(v[2], 4), "first": c[0]})
    W.update(p=p, lo=lo, hi=hi, sure=sure, by=by, same=same)
    return {"id": "lines", "what": W["what"], "ways": chain, "lessons": int(tr.sum()), "judged": int(te.sum()), "answered": round(s[0], 3), "right": round(s[1], 3), "off": round(s[2], 4), "ranges": R, "held": round(held, 3), "by_hand": {k: [round(x, 4) for x in v] for k, v in hand.items()}, "curve": curve, "mended": own}


# ---- rules: lines of a report that follow from other lines. Learned where Defense is not, then held against Defense
def accounts_world() -> dict:
    import duckdb
    s = f"read_parquet({q(SF133)})"; r = duckdb.connect().execute(f"""SELECT fiscal_year y, tafs || '|' || coalesce(allocation_code, '') || '|' || coalesce(availability, '') || '|' || coalesce(financing, '') k, line_no l, sum(coalesce(sep, 0)) v, any_value(agency) a FROM {s} WHERE line_no IS NOT NULL GROUP BY 1, 2, 3 HAVING sum(coalesce(sep, 0)) <> 0""").fetchnumpy()
    K, ag, ix = {}, [], np.empty(len(r["y"]), int)
    for i, (y, k, a) in enumerate(zip(r["y"], r["k"], r["a"])):
        x = (int(y), str(k))
        if x not in K: K[x] = len(K); ag.append(str(a))
        ix[i] = K[x]
    L, c = np.unique(r["l"], return_inverse=True); X = np.zeros((len(K), len(L))); X[ix, c] = r["v"]; keys = list(K); prev = np.array([K.get((y - 1, k), -1) for y, k in keys])
    desc = dict(duckdb.connect().execute(f"SELECT line_no, mode(line_desc) FROM {s} GROUP BY 1").fetchall())
    return {"X": X, "L": [int(x) for x in L], "keys": keys, "mine": np.array(["Department of Defense" in a for a in ag]), "prev": prev, "desc": {int(k): str(v) for k, v in desc.items()}}


def rule(t, tr, X, most=8, rows=4000):
    """The fewest lines that, added and taken away, give line t in nearly every row."""
    m = tr & (X[:, t] != 0)
    if m.sum() < 200: return None
    ix = np.random.default_rng(0).permutation(np.flatnonzero(m))[:rows]; y = X[ix, t]; A = X[ix].copy(); A[:, t] = 0; w = 1 / np.maximum(np.abs(y), 1); res, S, co, best = y.copy(), [], [], None
    for _ in range(most):
        R = res * w; lead = np.array([np.minimum(np.abs(R[:, None] - s * A * w[:, None]), 1).mean(0) for s in (1, -1)]); lead[:, S] = 9; i = np.unravel_index(lead.argmin(), lead.shape)
        if lead[i] >= np.minimum(np.abs(R), 1).mean() - 1e-4: break
        S.append(int(i[1])); co.append((1, -1)[i[0]]); res = res - co[-1] * A[:, i[1]]; hit = float((np.abs(res) <= 1.5).mean())
        if best is None or hit > best[0] + .002: best = (hit, list(S), list(co))
        if hit > .999: break
    return best


def learn_rules(A) -> tuple[dict, list]:
    X, L, mine, prev, desc = A["X"], A["L"], A["mine"], A["prev"], A["desc"]; out, odd = [], []; say = lambda S, co, last=False: " ".join(("+ " if c > 0 else "- ") + ("last year's " if last else "") + str(L[i]) for i, c in zip(S, co))
    def judge(t, b, P, seen, last):
        p = sum(c * P[:, i] for i, c in zip(b[1], b[2])); y = X[:, t]; m = seen & (y != 0); ok = np.abs(p - y) <= 1.5; f = lambda M: (int((M & m).sum()), float(ok[M & m].mean()) if (M & m).any() else 0.)
        yr = np.array([k[0] for k in A["keys"]]); there = np.ones(len(y), bool)
        for i in b[1]:                                        # a line that no department reported in that year did not exist yet
            for u in set(yr):
                w = yr == u
                if not (P[w, i] != 0).any(): there[w] = False
        m = m & there; f = lambda M: (int((M & m).sum()), float(ok[M & m].mean()) if (M & m).any() else 0.); o, d = f(~mine), f(mine)
        if o[1] < .985 or d[0] < 20: return
        r = {"wide": d[1] < .97, "line": L[t], "name": desc[L[t]], "from": say(b[1], b[2], last), "elsewhere": [o[0], round(o[1], 4)], "defense": [d[0], round(d[1], 4)], "last": last}; out.append(r)
        if r["wide"]: r["worst"] = max(((abs(float(y[i] - p[i])), A["keys"][i][1].split("|")[0], A["keys"][i][0]) for i in np.flatnonzero(m & mine & ~ok)), default=None); return      # broken in many Defense reports: not one odd report but another practice. One question, not a hundred
        for i in np.flatnonzero(m & mine & ~ok): odd.append({"rule": r, "row": int(i), "t": t, "size": float(y[i] - p[i]), "got": float(y[i]), "want": float(p[i])})
    for t in range(len(L)):
        b = rule(t, ~mine, X)
        if b: judge(t, b, X, np.ones(len(X), bool), False)
    ok = prev >= 0; P = np.zeros_like(X); P[ok] = X[prev[ok]]                    # the same line against last year's report
    for t in range(len(L)):
        if not re.search(r"(?i)brought (fwd|forward)|start of year|SOY", desc[L[t]]): continue
        Q = np.hstack([P, X[:, [t]]]); b = rule(len(L), ok & ~mine, Q, most=2)
        if b and all(i < len(L) for i in b[1]): judge(t, b, P, ok, True)
    explain_rows(A, odd); return {"rules": out}, odd


def explain_rows(A, odd):
    """A broken rule is not yet a finding. First the plain reasons: another line of the same report has the same amount, or another account broke the same rule by the same amount the other way."""
    X, L, by = A["X"], A["L"], defaultdict(list)
    for o in odd: by[(o["t"], A["keys"][o["row"]][0])].append(o)
    for o in odd:
        d, r = o["size"], X[o["row"]]; near = lambda a, b: abs(a - b) <= max(1.5, .001 * abs(b)); y, k = A["keys"][o["row"]]; o.update(fy=y, account=k.split("|")[0]); o["why"] = ""
        same = [L[i] for i in np.flatnonzero(np.abs(np.abs(r) - abs(d)) <= 1.5) if i != o["t"]]; back = [x for x in by[(o["t"], y)] if x is not o and near(x["size"], -d)]
        if same: o["why"] = f"line {same[0]} of the same report ({A['desc'][same[0]]}) shows the same amount"
        elif back and abs(d) > 1e5: o["why"] = f"{A['keys'][back[0]['row']][1].split('|')[0]} breaks it by the same amount the other way: money that moved between the two"
        elif abs(d) < 5e4: o["why"] = "rounding or a small late entry"


def written(A) -> list[dict]:
    """Rules that stand in a book, turned into a test and held against the data: Treasury's edits for the reports it takes in. Only sentences that name the lines and the comparison are taken."""
    try:
        import openpyxl
        f = max(EDITS.glob("*sec7-edits-*.xlsx")); ws = openpyxl.load_workbook(f, read_only=True, data_only=True)["Summary"]; rows = [[" ".join(str(c or "").split()) for c in r[:4]] for r in ws.iter_rows(values_only=True)]
    except Exception:  # noqa: BLE001  (the book is not there or has another shape)
        return []
    X, L, out = A["X"], {l: i for i, l in enumerate(A["L"])}, []; col = lambda ls: sum(X[:, L[l]] for l in ls if l in L)
    for r in rows:
        if len(r) < 4 or not r[0].isdigit(): continue
        t = f"{r[1]}. {r[2]}"; ls = [int(x) for x in re.findall(r"\b(\d{4})\b", " ".join(re.findall(r"(?i)lines? [\d and,]+", t)))]; ls = list(dict.fromkeys(x for x in ls if x in L)); m = re.search(r"(?i)must be (greater|less) than or equal to zero", t); n = re.search(r"(?i)should not exceed", r[2])
        if m and len(ls) >= 1: bad = [np.flatnonzero((X[:, L[l]] < -1.5) if m[1].lower() == "greater" else (X[:, L[l]] > 1.5)) for l in ls]; b = np.unique(np.concatenate(bad)); size = lambda i, ls=ls: float(max((X[i, L[l]] for l in ls), key=abs))
        elif n and len(ls) >= 2:
            a, z = [int(x) for x in re.findall(r"\b(\d{4})\b", r[2][:n.start()]) if int(x) in L], [int(x) for x in re.findall(r"\b(\d{4})\b", r[2][n.start():]) if int(x) in L]
            if not a or not z or re.search(r"(?i)as noted|including adjust", r[2]): continue
            d = col(a) - col(z); b = np.flatnonzero(d > 1.5); size = lambda i, d=d: float(d[i])
        else: continue
        own = [int(i) for i in b if A["mine"][i]]; own.sort(key=lambda i: -abs(size(i))); n_ = int((A["mine"] & (np.abs(col(ls)) > 0)).sum())
        out.append({"edit": r[0], "says": r[2] if len(r[2]) > 40 and "this line" not in r[2] else t, "level": r[3][:40], "rows": n_, "broken": len(own), "ref": f"_raw/{f.relative_to(BANK / '_raw')} :: edit {r[0]}", "worst": [{"fy": A["keys"][i][0], "account": A["keys"][i][1].split("|")[0], "size": size(i)} for i in own[:4]]})
    return out


# ---- the regulation: hide the law that a paragraph cites, and find it again from what the paragraph says
FMR = Path(os.environ.get("KH_REF", AI / "data/reference/fmr.sqlite"))
CITES = ((r"\b(\d{1,2})\s*U\.?\s?S\.?\s?C\.?\s*(?:§+|[Ss]ections?|[Ss]ec\.)?\s*(\d{1,5}[a-z]?)(?:-\d+[a-z]?)?(?:\([a-z0-9]+\))*", "{0} U.S.C. {1}"), (r"OMB\s+(?:Circular|Cir\.)\s*(?:No\.?\s*)?A\s*-\s*(\d+)", "OMB Circular A-{0}"), (r"\b(?:TFM|Treasury Financial Manual)[^.;]{0,40}?\b(?:Part|Chapter|\d-)\s?\d+", "Treasury Financial Manual"),
         (r"\b(?:DoDI|DoDD|DoDM|DoD Instruction|DoD Directive|DoD Manual)\s+(\d{4}\.\d+)", "DoD issuance {0}"), (r"\bSFFAS\s*(?:No\.?\s*)?(\d+)", "SFFAS {0}"), (r"\b(\d+)\s*C\.?F\.?R\.?\s*(?:Part|§)?\s*(\d+)", "{0} CFR {1}"), (r"\b(?:Public Law|P\.L\.|Pub\. L\.)\s*(\d+-\d+)", "Public Law {0}"))


def cites(t) -> tuple[set, str]:
    """The authorities a paragraph names, and the paragraph without them."""
    out = set()
    for rx, f in CITES:
        out |= {f.format(*m.groups()) for m in re.finditer(rx, t)}; t = re.sub(rx, " ", t)
    return out, t


def learn_authority() -> dict | None:
    if not FMR.exists(): return None
    c = read(FMR); R = c.execute("SELECT vol, ch, num, coalesce(title, '') title, coalesce(text, '') text, page, file FROM paras WHERE edition = 'current' AND length(text) >= 80").fetchall(); c.close(); D, seen, H = [], set(), 8192
    for r in R:
        k, t = cites(f"{r['title']}. {r['text']}"); h = re.sub(r"\W+", "", t.lower())
        if h not in seen: seen.add(h); D.append((r, k, t))
    stop = set("shall must that this with from which will have been into their such other under when then than there these those upon each between including section chapter volume paragraph refer".split()); df, toks = Counter(), []
    for _, _, t in D: w = [x[:7] for x in re.findall(r"[a-z]{4,}", t.lower()) if x not in stop]; w += [f"{a}_{b}" for a, b in zip(w, w[1:])]; toks.append(Counter(w)); df.update(set(w))
    N, C = len(D), [i for i, d in enumerate(D) if d[1]]; idf = {w: float(np.log(N / k)) for w, k in df.items() if 2 <= k <= .2 * N}
    if len(C) < 200: return None
    def vec(ix):
        M = np.zeros((len(ix), H), np.float32)
        for r, i in enumerate(ix):
            for w, k in toks[i].items():
                if w in idf: j = int(hashlib.md5(w.encode()).hexdigest()[:8], 16); M[r, j % H] += (1 if (j >> 20) & 1 else -1) * (1 + np.log(k)) * idf[w]
        return M / np.maximum(np.linalg.norm(M, axis=1, keepdims=True), 1e-6)
    MC = vec(C); G = MC @ MC.T; np.fill_diagonal(G, -1); place = lambda i: (D[i][0]["vol"], D[i][0]["ch"]); near = lambda i: (*place(i), ".".join(str(D[i][0]["num"]).split(".")[:2])); P, Q = [place(i) for i in C], [near(i) for i in C]; hf = np.array([half(p) for p in P])      # a whole chapter is on one side: its paragraphs share words
    def tell_(g, p, q, way):
        n, same, sec, pw = way; s = Counter()
        for j in np.argsort(-g)[:n]:
            for a in D[C[j]][1]: s[a] += (1 + same * (P[j] == p) + sec * (Q[j] == q)) * max(float(g[j]), 0) ** pw
        return s.most_common(3)
    def run(way, m):
        o = [(tell_(G[r], P[r], Q[r], way), D[C[r]][1], float(G[r].max())) for r in np.flatnonzero(m)]; return [(bool(s) and s[0][0] in t, any(a in t for a, _ in s), g) for s, t, g in o]
    mean = lambda L, i: sum(x[i] for x in L) / max(1, len(L)); ways = list(itertools.product((3, 8, 20), (0, .5, 2), (0, 2), (1, 2, 4))); way = max(ways, key=lambda w: mean(run(w, hf == 0), 0)); L = run(way, hf == 1)
    chap = [Counter(a for j in range(len(C)) if j != r and P[j] == P[r] for a in D[C[j]][1]).most_common(1) for r in np.flatnonzero(hf == 1)]; hand = sum(bool(x) and x[0][0] in D[C[r]][1] for x, r in zip(chap, np.flatnonzero(hf == 1))) / max(1, len(chap))
    cut = [float(np.quantile([x[2] for x in L], z)) for z in (.25, .5, .75)]; bins = [[x for x in L if sum(x[2] >= c_ for c_ in cut) == b] for b in range(4)]; hit = [round(mean(b, 0), 3) for b in bins]; U = [i for i, d in enumerate(D) if not d[1]]; found, none, count = [], Counter(), Counter()
    for a in range(0, len(U), 1500):                          # the paragraphs that name no authority: what do they look like?
        ix = U[a:a + 1500]; g = vec(ix) @ MC.T
        for r, i in enumerate(ix):
            top = float(g[r].max()); b = sum(top >= c_ for c_ in cut); count[b] += 1
            if b == 3: s = tell_(g[r], place(i), near(i), way); found.append((top, i, s[0][0]))
            if b == 0: none[f"Volume {D[i][0]['vol']}"] += 1
    found.sort(key=lambda x: -x[0]); ref = lambda i: f"DoD FMR Vol. {D[i][0]['vol']}, Ch. {D[i][0]['ch']}, para. {D[i][0]['num']}"
    return {"id": "authority", "what": "Which law or guidance a paragraph of the FMR rests on", "judged": len(L), "kinds": len({a for i in C for a in D[i][1]}), "right": round(mean(L, 0), 3), "in3": round(mean(L, 1), 3), "by_hand": round(hand, 3), "way": way, "sure": hit, "silent": len(U), "likely": count[3], "nothing": count[0], "where": none.most_common(5),
            "found": [{"ref": ref(i), "page": D[i][0]["page"], "says": " ".join(D[i][0]["text"].split())[:220], "authority": a, "near": round(g, 2)} for g, i, a in found[:400]]}


# ---------------------------------------------------------------- 3. what broke the pattern
def surprises(W, most=240) -> list[dict]:
    """A way that is nearly always right was wrong here. Each reason that code can test is tested before a question is asked."""
    T, p, keys = W["T"], W["p"], W["keys"]; ok = ~np.isnan(T) & ~np.isnan(p) & (np.nan_to_num(W["sure"]) >= .85); d = np.where(ok, T - p, 0); big = np.flatnonzero(ok & (np.abs(d) > np.maximum(2e7, .05 * np.abs(T)))); pos = {k: i for i, k in enumerate(keys)}; out = []; h = read(HELD) if HELD.exists() else None
    fam = defaultdict(list)
    for i in np.flatnonzero(ok & (np.abs(d) > 1e6)): fam[(keys[i][0], keys[i][2])].append(i)
    for i in sorted(big, key=lambda i: -abs(d[i])):
        a, l, y = keys[i]; why = ""; near = lambda u, v: abs(u - v) <= max(1e5, .01 * abs(v))
        for j in fam[(a, y)]:
            if j != i and near(T[j], p[i]) and near(T[i], p[j]): why = f"the two papers swap this line with {keys[j][1]} ({W['title'].get(keys[j][:2], '')})"; break
            if j != i and near(d[j], -d[i]): why = f"the same amount is missing or too much on line {keys[j][1]} ({W['title'].get(keys[j][:2], '')}): money moved between the two lines"; break
        for t_, v in (W.get("parts") or {}).get(keys[i], {}).items():
            if not why and near(abs(v), abs(d[i])): why = f"the report of that year leaves out a row of the same line, which later reports print: {t_}"
        if not why:
            for n, v in zip(W["names"], W["X"][i]):
                if v == v and v and (near(v, d[i]) or near(-v, d[i])) and abs(v) > 1e6 and not near(v, p[i]): why = f"it is the amount of \"{n}\": one paper counts it and the other does not"; break
        if not why and h:
            x = h.execute("SELECT title, line, name, max(asof), value FROM facts WHERE account = ? AND fy = ? AND abs(abs(value) - ?) <= ? AND means <> 'actual' GROUP BY title, line, name ORDER BY line = ?, abs(abs(value) - ?) LIMIT 1", (a, y, abs(d[i]), max(6e4, 6e-4 * abs(d[i])), l, abs(d[i]))).fetchone()
            if x: why = f"the same amount stands in the same account and year under \"{x[0]}\"" + (f", line {x[1]}" if x[1] and str(x[1]) != l else "") + (f", report of {x[3]}" if x[3] else "") + ": the book counts it here, the report counts it there"
        if not why and T[i] and .9 < abs(p[i] / T[i]) / 1000 < 1.1 or p[i] and .9 < abs(T[i] / p[i]) / 1000 < 1.1: why = "a factor of a thousand: one paper has another unit"
        out.append({"account": a, "line": l, "fy": y, "title": W["title"].get((a, l), ""), "want": float(p[i]), "got": float(T[i]), "size": float(d[i]), "sure": round(float(W["sure"][i]), 3), "way": W["ways"][W["by"][i]], "why": why})
        if len(out) >= most: break
    if h: h.close()
    return out


# ---------------------------------------------------------------- 4. the whole of a program
PART = re.compile(r"^ship cost: (?!Less|Plus|Net|Total)")


def hull(n) -> tuple | None:
    m = re.match(r"^([A-Z][A-Z-]*)[ -]*0*(\d{1,4})$", str(n).upper().strip()); return (m[1], m[2]) if m else None


def sheets() -> dict:
    """{ship: {part: dollars, "": whole}} from the newest cost sheet of each."""
    g = read(GOLD); S = defaultdict(dict)
    for r in g.execute("SELECT program, pb, measure, value, ref, fy FROM gold WHERE kind = 'J-book P-5c' AND state = 'gold'"): S[r["program"]].setdefault(r["pb"], []).append(r)
    g.close(); out = {}
    for n, b in S.items():
        if hull(n):
            R = b[max(b)]; P = {r["measure"][11:]: r["value"] for r in R if PART.match(r["measure"])}; w = next((r["value"] for r in R if r["measure"].endswith("Total Ship Estimate")), 0)
            if w > 3e8 and P: out[n] = {"whole": w, "parts": P, "pb": max(b), "ref": R[0]["ref"], "years": {}}
            for r in R:
                m = re.search(r"^ship cost: Less (.*?)(?:FY ?)?(20\d\d)$", r["measure"])
                if n in out and m: out[n]["years"][int(m[2])] = out[n]["years"].get(int(m[2]), 0) + r["value"]
                elif n in out and r["measure"].startswith("ship cost: Net P-1"): out[n]["years"][r["fy"]] = out[n]["years"].get(r["fy"], 0) + r["value"]
    return out


def holders(S) -> dict:
    """{ship: {company: dollars}} from the text of the contract actions. An action that names another ship of the same letters is that ship's."""
    T = Tables(); v = T.view("a", ("contracts",), {"piid": ("award_id_piid",), "usd": ("federal_action_obligation",), "who": ("recipient_name",), "text": ("transaction_description",), "base": ("prime_award_base_transaction_description",), "fy": ("fy",)}, ("piid", "usd"))
    if not v: return {}
    pre = "|".join(sorted({re.escape(hull(n)[0]) for n in S})); T.db.execute(f"CREATE TEMP TABLE t AS SELECT piid, who, usd, fy, upper(coalesce(text, '')) x, upper(coalesce(base, '')) b FROM a WHERE regexp_matches(upper(coalesce(text, '') || ' ' || coalesce(base, '')), '({pre})[ -]*[0-9]')"); out = {}
    for n in S:
        a, k = hull(n); rx = f"{a}[ -]*0*{k}([^0-9]|$)"; by = Counter(); ks = defaultdict(Counter)
        for p, w, u in T.rows(f"SELECT piid, any_value(who), sum(usd) FROM t WHERE regexp_matches(x, {q(rx)}) OR (regexp_matches(b, {q(rx)}) AND NOT regexp_matches(x, {q(a + '[ -]*[0-9]')})) GROUP BY 1"):
            c = " ".join(re.sub(r"[^A-Z ]", "", (w or "?").upper()).split()[:2]); by[c] += u or 0; ks[c][p] += u or 0
        out[n] = {"by": by, "ks": ks}
    fy = T.rows("SELECT min(CAST(fy AS INT)), max(CAST(fy AS INT)) FROM a"); T.db.close(); return {"ships": out, "years": [int(x) for x in fy[0]]}


def learn_builder(S, H) -> dict | None:
    """What does the money of the largest contractor of a ship stand for? Every set of parts of the cost sheet is tried. The set whose dollars come out nearest for ship after ship is the answer, and how near they come is the error."""
    if not H: return None
    U = {n: max(h["by"].values()) for n, h in H["ships"].items() if h["by"] and .25 * S[n]["whole"] < max(h["by"].values()) < 1.3 * S[n]["whole"] and min(S[n]["years"] or {0: 0}) >= H["years"][0] and sum(v for y, v in S[n]["years"].items() if y <= fiscal() - 3) >= .9 * S[n]["whole"]}      # a ship whose years are all in the table, whose money was given three years ago or more, and whose text names it
    parts = Counter(p for n in U for p in S[n]["parts"]); P = [p for p, c in parts.most_common(8)]
    if len(U) < 6: return None
    sets = [c for k in range(1, 5) for c in itertools.combinations(P, k)]; ratio = lambda n, c: U[n] / max(1, sum(S[n]["parts"].get(p, 0) for p in c)); near = lambda c, ns: (sum(abs(ratio(n, c) - 1) <= .1 for n in ns) / len(ns), -statistics.median(abs(float(np.log(max(.01, min(100, ratio(n, c)))))) for n in ns) - .005 * len(c))
    A = sorted(U); best = max(sets, key=lambda c: near(c, A)); miss = [(n, ratio(n, max(sets, key=lambda c: near(c, [m for m in A if m != n])))) for n in A]      # each ship once left out, the set chosen from the others
    return {"id": "builder", "what": "What the money of a ship's largest contractor stands for", "parts": list(best), "ships": len(A), "ratio": {n: round(x, 3) for n, x in miss}, "middle": round(statistics.median(x for _, x in miss), 3), "within10": round(sum(abs(x - 1) <= .1 for _, x in miss) / len(miss), 3)}


def learn_second(S, H) -> dict:
    """The other companies of a class of ships: which part of the sheet comes near their money, for every ship of the class that has them? One ship alone proves nothing."""
    out, fam = {}, defaultdict(list)
    for n, h in (H or {}).get("ships", {}).items(): fam[hull(n)[0]].append(n)
    for f, ns in fam.items():
        for c in {c for n in ns for c, v in H["ships"][n]["by"].items() if v > .03 * S[n]["whole"] and c != max(H["ships"][n]["by"], key=H["ships"][n]["by"].get)}:
            U = [n for n in ns if H["ships"][n]["by"].get(c, 0) > .03 * S[n]["whole"]]
            if len(U) < 2: continue
            fit = {p: [H["ships"][n]["by"][c] / S[n]["parts"][p] for n in U] for p in {p for n in U for p in S[n]["parts"]} if all(S[n]["parts"].get(p) for n in U)}; e = sorted((max(abs(float(np.log(max(1e-6, x)))) for x in r), p) for p, r in fit.items())
            if e and e[0][0] <= .3 and (len(e) < 2 or e[1][0] > e[0][0] + .2): out[f"{f}|{c}"] = {"part": e[0][1], "ratio": {n: round(x, 3) for n, x in zip(U, fit[e[0][1]])}}
    return out


def closed(n, S, H, B, guesses=(), second=None) -> dict:
    """The account of one program: the whole, what is not due yet, what contracts show, what a tested way infers, and the hole."""
    s, h = S[n], (H or {}).get("ships", {}).get(n, {"by": {}, "ks": {}}); fy = fiscal(); late = sum(v for y, v in s["years"].items() if y >= fy); due = s["whole"] - late; traced = sum(h["by"].values()); rows, left = [], dict(s["parts"]); top = max(h["by"], key=h["by"].get) if h["by"] else ""
    if B and top and h["by"][top] > .1 * s["whole"]:
        w = sum(left.pop(p, 0) for p in B["parts"]); rows.append({"part": " + ".join(B["parts"]), "whole": w, "traced": h["by"][top], "who": top, "grade": "traced", "note": f"The same set of parts comes within 10 percent for {pct(B['within10'])} percent of {B['ships']} ships, each judged by the others."})
    rest = {k: v for k, v in h["by"].items() if k != top or not rows}
    for c in [c for c in rest if f"{hull(n)[0]}|{c}" in (second or {}) and rest[c] > .03 * s["whole"]]:
        z = second[f"{hull(n)[0]}|{c}"]
        if z["part"] in left: rows.append({"part": z["part"], "whole": left.pop(z["part"]), "traced": rest.pop(c), "who": c, "grade": "likely", "note": f"The money of {c.title()} comes near this part on {len(z['ratio'])} ships of the class: {', '.join(f'{a} {b:.2f}' for a, b in z['ratio'].items())}."})
    for p, w in sorted(left.items(), key=lambda x: -x[1]):
        g = [x for x in guesses if x["part"] == p and x["state"] == "fits"]; rows.append({"part": p, "whole": w, "traced": 0.0, "who": "", "grade": "guess" if g else "hole", "note": g[0]["text"] if g else "No contract action that names this ship was tied to this part."})
    return {"name": n, "at": time.time(), "ref": s["ref"], "whole": s["whole"], "not_due": late, "due": due, "traced": traced, "share": round(traced / due, 3) if due else 0, "rows": rows, "others": [[k, v] for k, v in sorted(rest.items(), key=lambda x: -x[1])[:5]], "hole": max(0, due - traced), "years": (H or {}).get("years"), "guesses": [g for g in guesses]}


# ---------------------------------------------------------------- 5. a guess of the local model, and its test
ASK = """You are an analyst of public Defense spending records. You look for the contracts that paid for a part of a ship which no contract text names.
You propose filters. Code runs them over 60 million contract actions and tells you what came out. A filter may use: words that stand in the contract text, words of the company name, and words of the product name.
Answer with JSON only: {"guesses": [{"part": "...", "ships": ["..."], "why": "one sentence", "text": ["WORD"], "company": ["WORD"], "product": ["WORD"]}]}. At most 6 guesses. In "ships" name only those of the list that this filter can be about: new ships and overhauled ones do not share equipment. Leave a list empty when you do not use it. Use words that such records really hold.
Entries of one list are alternatives: ["RADAR", "SONAR"] finds either. A name or a phrase is one entry: ["GENERAL ATOMICS"], never ["GENERAL", "ATOMICS"]. The lists are joined by AND, so each list you add makes the filter narrower.
The contracts you look for do not name the ship. A ship's letters or number in "text" find nothing. Think of what the thing is called: the maker, the type of reactor, the name of the radar or the launcher."""


def model(msgs, how="medium"):
    try:
        r = subprocess.run([sys.executable, str(Path(__file__).resolve().parent / "kh_model.py"), "worker", how], input=json.dumps(msgs), capture_output=True, text=True, timeout=900); t = r.stdout; i = t.find("@@KH@@"); o = json.loads(t[i + 6:]) if i >= 0 else {}
        m = re.search(r"\{.*\}", o.get("text") or "", re.S); return json.loads(m[0]) if m else {}
    except Exception:  # noqa: BLE001  (without a model the round goes on)
        return {}


def guess(S, H, L, old, ask=model, turns=3) -> list[dict]:
    """The holes of a class of ships, looked at together: a filter that explains a part must give the right order of dollars for every ship of the class, not for one."""
    fam = defaultdict(list)
    for n in S:
        if n in L: fam[hull(n)[0]].append(n)
    out = []
    for f, ns in sorted(fam.items(), key=lambda x: -sum(S[n]["whole"] for n in x[1]))[:3]:
        need = Counter()
        for n in ns:
            for r in L[n]["rows"]:
                if r["grade"] == "hole" and r["whole"] > 1e8: need[r["part"]] += r["whole"]
        if not need: continue
        ys = sorted({y for n in ns for y in S[n]["years"]}); T = Tables(); v = T.view("a", ("contracts",), {"piid": ("award_id_piid",), "usd": ("federal_action_obligation",), "who": ("recipient_name",), "text": ("transaction_description",), "base": ("prime_award_base_transaction_description",), "psc": ("product_or_service_code_description",), "agency": ("awarding_sub_agency_name",), "fy": ("fy",), "fas": ("federal_accounts_funding_this_award",)}, ("piid", "usd"))
        if not v: return out
        where = f"CAST(fy AS INT) BETWEEN {max(ys[0], (H or {}).get('years', [2007])[0])} AND {min(ys[-1], fiscal())} AND upper(agency) LIKE '%NAVY%'"
        T.db.execute(f"CREATE TEMP TABLE n AS SELECT piid, usd, CAST(fy AS INT) y, upper(coalesce(who, '')) w, upper(coalesce(text, '') || ' ' || coalesce(base, '')) x, upper(coalesce(psc, '')) p FROM a WHERE {where} AND abs(usd) > 100000")
        tops = T.rows("SELECT w, p, sum(usd) s FROM n GROUP BY 1, 2 ORDER BY s DESC LIMIT 60"); msgs = [{"role": "system", "content": ASK}, {"role": "user", "content": json.dumps({"ships": ns, "parts_without_a_contract": {k: usd(x) for k, x in need.items()}, "years": [ys[0], min(ys[-1], fiscal())], "contracts_that_name_a_ship_and_have_no_part_yet": [f"{n}: {k}, {usd(v_)}" for n in ns for k, v_ in L[n]["others"][:2] if v_ > 5e7], "largest_sellers_to_the_Navy_in_these_years": [f"{w} | {p} | {usd(s)}" for w, p, s in tops], "already_tried": [f"{g['part']}: {g['filter']} gave {usd(g['usd'])}" for g in old if g.get("class") == f][-12:]}, ensure_ascii=False)}]
        for _ in range(turns):
            o = ask(msgs).get("guesses") or []; back = []; o = [g for g in o if isinstance(g, dict)]
            for g in o:                                       # a name that the model took apart is put together again when a seller bears it
                w_ = [str(x).upper() for x in g.get("company") or []]
                for a in range(len(w_) - 1):
                    if a < len(w_) - 1 and any(f"{w_[a]} {w_[a + 1]}" in str(t_[0]) for t_ in tops): w_[a:a + 2] = [f"{w_[a]} {w_[a + 1]}"]
                g["company"] = w_
            for g in o[:6]:
                w = lambda k: [re.sub(r"[^A-Z0-9 .-]", "", str(x).upper())[:40] for x in g.get(k) or [] if len(str(x)) >= 3][:5]; c = [f"({' OR '.join('regexp_matches(' + col + ', ' + q('(^|[^A-Z0-9])' + re.escape(x) + '([^A-Z0-9]|$)') + ')' for x in w(k))})" for k, col in (("text", "x"), ("company", "w"), ("product", "p")) if w(k)]; part = next((p for p in need if p.lower() == str(g.get("part", "")).lower()), "")
                if not c or not part: continue
                n, k, s = T.rows(f"SELECT count(*), count(DISTINCT piid), coalesce(sum(usd), 0) FROM n WHERE {' AND '.join(c)}")[0]; own = [m_ for m_ in ns if m_ in [str(z) for z in g.get("ships") or []]] or ns; tot = sum(r["whole"] for m_ in own for r in L[m_]["rows"] if r["grade"] == "hole" and r["part"] == part)
                if not tot: back.append(f"{part} of {', '.join(own)}: already tied to contracts, no guess is needed"); continue
                fit = s / tot; got = dict(T.rows(f"SELECT y, sum(usd) FROM n WHERE {' AND '.join(c)} GROUP BY 1")); plan = Counter()
                for m_ in own:
                    for y, v_ in S[m_]["years"].items(): plan[y] += v_
                a_, b_ = sum(max(0, v_) for v_ in got.values()) or 1, sum(v_ for y, v_ in plan.items() if y <= fiscal()) or 1; when = sum(min(max(0, got.get(y, 0)) / a_, v_ / b_) for y, v_ in plan.items() if y <= fiscal()); st = "fits" if .7 <= fit <= 1.4 and k <= 60 and when >= .6 else "too much" if fit > 1.4 else "too little" if fit < .7 else "too many contracts to be one thing" if k > 60 else "wrong years"
                x = {"class": f, "ships": own, "part": part, "why": str(g.get("why", ""))[:240], "filter": {k_: w(k_) for k_ in ("text", "company", "product") if w(k_)}, "contracts": k, "usd": float(s), "need": float(tot), "fit": round(fit, 2), "when": round(when, 2), "state": st, "at": time.time()}
                x["text"] = f"Guess, not counted: {k} contracts with {usd(s)} for {', '.join(own)} together, where their cost sheets show {usd(tot)}. {x['why']}"; out.append(x); back.append(f"{part} {x['filter']}: {k} contracts, {usd(s)}, needed {usd(tot)}, {100 * when:.0f} percent in the right years: {st}")
                if st != "fits" and n:                        # what is really in there. Without a look at the records the next filter is as blind as the first
                    back += [f"   in it: {w_[:30]} | {b_[:80]} | FY{y0} to FY{y1} | {usd(s_)}" for w_, b_, y0, y1, s_ in T.rows(f"SELECT any_value(w), mode(x), min(y), max(y), sum(usd) z FROM n WHERE {' AND '.join(c)} GROUP BY piid ORDER BY z DESC LIMIT 5")]
            if not back or all(x["state"] == "fits" for x in out if x["class"] == f): break
            ex = [f"{p_}: {w_} | {t_[:90]} | {usd(s_)}" for p_, w_, t_, s_ in T.rows(f"SELECT piid, any_value(w), any_value(x), sum(usd) s FROM n WHERE {' OR '.join('p LIKE ' + q('%' + y + '%') for g in o[:6] for y in [re.sub('[^A-Z ]', '', str(z).upper()) for z in g.get('product') or []] if len(y) > 3) or 'FALSE'} GROUP BY 1 ORDER BY s DESC LIMIT 14")]
            msgs += [{"role": "assistant", "content": json.dumps({"guesses": o})}, {"role": "user", "content": "What came out:\n" + "\n".join(back) + ("\nLargest contracts for the products you named:\n" + "\n".join(ex) if ex else "") + "\nUse words that really stand in these records to make a filter narrower or wider, or try another idea. Words in one list are alternatives, so a common word makes the filter wide. JSON only."}]
        T.db.close()
    return out


# ---------------------------------------------------------------- 6. forecasts that time will judge
DDL = "CREATE TABLE IF NOT EXISTS forecasts(world TEXT, key TEXT, title TEXT, made REAL, value REAL, lo REAL, hi REAL, sure REAL, way TEXT, truth REAL, judged REAL, PRIMARY KEY(world, key))"


def forecasts(W) -> dict:
    """A number that no paper prints yet is written down with its range. When the paper comes, it is judged. Nobody can say afterwards that it was clear."""
    DB.parent.mkdir(parents=True, exist_ok=True); c = sqlite3.connect(DB); c.execute(DDL); t = time.time(); new = done = 0
    truth = {json.dumps(k): v for k, v in zip(W["keys"], W["T"]) if v == v}
    for (k,) in c.execute("SELECT key FROM forecasts WHERE world = 'lines' AND truth IS NULL").fetchall():
        if k in truth: c.execute("UPDATE forecasts SET truth = ?, judged = ? WHERE world = 'lines' AND key = ?", (float(truth[k]), t, k)); done += 1
    for i, k in enumerate(W["keys"]):
        if W["T"][i] != W["T"][i] and W["p"][i] == W["p"][i] and abs(W["p"][i]) >= 1e6 and W["lo"][i] == W["lo"][i] and k[2] >= fiscal() - 2:
            new += c.execute("INSERT OR IGNORE INTO forecasts VALUES ('lines', ?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL)", (json.dumps(k), W["title"].get(k[:2], ""), t, float(W["p"][i]), float(W["lo"][i]), float(W["hi"][i]), float(W["sure"][i]), W["ways"][W["by"][i]])).rowcount
    n, o, r, inn = c.execute("SELECT count(*), sum(truth IS NULL), sum(abs(value - truth) <= .01 * abs(truth)), sum(truth BETWEEN lo AND hi) FROM forecasts").fetchone(); usd_ = c.execute("SELECT sum(value) FROM forecasts WHERE truth IS NULL").fetchone()[0] or 0
    c.commit(); c.close(); return {"made": n, "open": o or 0, "right": r or 0, "inside": inn or 0, "judged": n - (o or 0), "new": new, "usd": usd_}


# ---------------------------------------------------------------- 7. the round
def questions(M) -> list[dict]:
    """What it wants to know next, the most dollars first. A question is only what no test of its own could settle."""
    Q = []
    for n, c in (M.get("closed") or {}).items():
        for r in c["rows"]:
            if r["grade"] == "hole" and r["whole"] > 5e7: Q.append({"key": f"hole {n} {r['part']}", "kind": "hole", "about": n, "usd": r["whole"], "ask": f"{n}: the cost sheet shows {usd(r['whole'])} for {r['part']}, and no contract action is tied to it. Which contracts paid for it?" + "".join(f" {usd(v)} on contracts of {k.title()} name the ship and have no part yet." for k, v in c["others"][:1] if v > .3 * r["whole"]), "search": f"{n} {r['part']} contract government furnished equipment"})
    for s in M.get("surprises") or []:
        if not s["why"] and not M.get("why"): Q.append({"key": f"surprise {s['account']} {s['line']} {s['fy']}", "kind": "surprise", "about": s["title"], "usd": abs(s["size"]), "ask": f"{s['title']}, account {s['account']}, line {s['line']}, FY{s['fy']}: the last report of the year says {usd(s['want'])}, the budget book printed {usd(s['got'])} later. That way is right in {pct(s['sure'])} of 100 cases. What happened to {usd(abs(s['size']))}?", "search": f"{s['title']} FY{s['fy']} reprogramming transfer rescission"})
    for o in M.get("broken") or []:
        if not o["why"] and not M.get("why"): Q.append({"key": f"rule {o['account']} {o['fy']} {o['line']}", "kind": "broken rule", "about": o["account"], "usd": abs(o["size"]), "ask": f"{o['account']}, FY{o['fy']}: line {o['line']} ({o['name']}) shows {usd(o['got'])}, but {o['from']} gives {usd(o['want'])}. The rule holds in {100 * o['holds']:.1f} percent of the reports of other departments. What explains {usd(abs(o['size']))}?", "search": f"{o['account'].split(' - ')[-1]} opening balance adjustment FY{o['fy']}"})
    for r in (M.get("rules") or {}).get("rules") or []:
        if r.get("wide") and r.get("worst"): Q.append({"key": f"practice {r['line']} {r['from']}", "kind": "another practice", "about": f"SF 133 line {r['line']}", "usd": r["worst"][0], "ask": f"SF 133 line {r['line']} ({r['name']}): {r['from']} gives it in {100 * r['elsewhere'][1]:.1f} percent of the reports of other departments, but only in {100 * r['defense'][1]:.0f} percent of Defense's. The largest gap is {usd(r['worst'][0])}, {r['worst'][1]}, FY{r['worst'][2]}. Which rule or practice makes Defense different?", "search": f"SF 133 line {r['line']} {r['name']} Defense working capital fund contract authority"})
    for r in M.get("why") or []: Q.append({"key": r["key"], "kind": r["kind"], "about": r["about"], "usd": r["left"], "ask": r["ask"] + (f" Known so far: {r['answer']}" if r["answer"] else "") + f" Next test: {r['next']}", "search": f"{r['about']} FY{r['fy']} {r['way']}" if r.get("fy") else r["about"]})      # what kh_why.py could not settle, with the next test
    k = {"another practice": .2}                              # a different practice is one thing to learn. Its dollars stand in many reports and are not at stake
    return sorted(Q, key=lambda x: -x["usd"] * k.get(x["kind"], 1))


def round_(seconds=1500, quiet=False, ask=model, light=False) -> dict:
    t0 = time.time(); M = load(HOME / "mind.json", {}); did = []; left = lambda: seconds - (time.time() - t0)
    L = lying(); n = 0
    for z, m, fy, f in L:                                     # first what is held and lies unread
        if left() < 120: break
        try: n += absorb(z, m, f)
        except Exception as e:  # noqa: BLE001
            did.append(f"{m} could not be loaded: {str(e)[:120]}"); break
    if n: did.append(f"loaded {n:,} contract actions that lay on the disk unread")
    M["loaded"] = {"lying": len(lying()), "years": sorted({p.name[3:] for r in (WARE, EXTRA) for p in (r / "contracts").glob("vintage=*/fy=*")})}
    W = lines_world(); s = learn_lines(W, M.get("lines")); W["ways"] = s["ways"]; was = (M.get("lines") or {}).get("right"); M["lines"] = s
    if was is None or abs(s["right"] - was) > .0005: did.append(f"budget lines: right in {100 * s['right']:.1f} percent of {s['judged']:,} cases it had not seen" + (f", before {100 * was:.1f}" if was is not None else ""))
    M["surprises"] = surprises(W); M["forecasts"] = forecasts(W)
    if SF133.exists():
        A = accounts_world(); r, odd = learn_rules(A); w = M.get("rules", {}).get("rules") or []; M["rules"] = r; odd.sort(key=lambda o: -abs(o["size"]))
        M["broken"] = [{"line": o["rule"]["line"], "name": o["rule"]["name"], "from": o["rule"]["from"], "holds": o["rule"]["elsewhere"][1], **{k: o[k] for k in ("size", "got", "want", "fy", "account", "why")}} for o in odd[:80]]; M["broken_n"] = len(odd); M["written"] = written(A)
        if len(r["rules"]) != len(w): did.append(f"rules of the SF 133: {len(r['rules'])} found by itself, before {len(w)}")
        del A
    a = learn_authority()
    if a:
        w = (M.get("authority") or {}).get("right"); M["authority"] = a
        if w is None or abs(a["right"] - w) > .0005: did.append(f"authority of FMR paragraphs: right in {100 * a['right']:.1f} percent of {a['judged']:,} hidden citations" + (f", before {100 * w:.1f}" if w is not None else ""))
    S = sheets(); H = holders(S); B = learn_builder(S, H); M["builder"] = B; Z = M["second"] = learn_second(S, H); G = M.get("guesses") or []
    C = {n: closed(n, S, H, B, [g for g in G if n in g["ships"]], Z) for n in S if H and H["ships"].get(n, {}).get("by")}; C = {n: c for n, c in C.items() if .1 <= c["share"] <= 1.3}      # more than the ship costs: the contract is for several ships and its text does not part them
    if not quiet and left() > 300 and not (AI / "logs/conductor/OFF").exists():
        g = guess(S, H, C, G, (lambda m: ask(m, "none")) if light else ask); M["guessed"] = time.time()
        if not g: did.append("the model gave no guess that could be tried")
        if g: did.append(f"{len(g)} guesses tried, {sum(x['state'] == 'fits' for x in g)} fit"); G = (G + g)[-80:]; C = {n: closed(n, S, H, B, [x for x in G if n in x["ships"]], Z) for n in C}
    M["guesses"], M["closed"] = G, C; M["why"] = []
    try:                                                      # no question walks out: every one is tested by code before it is asked (kh_why.py)
        import kh_why
        y = kh_why.round_({**M, "questions": questions(M)}); A = {k: r["answer"] for r in y["rows"] if r["state"] == "answered" for k in [r["key"], *(r.get("twins") or [])]}; M["why"] = [{k: r.get(k) for k in ("key", "kind", "about", "usd", "left", "ask", "answer", "next", "fy", "way")} for r in y["rows"] if r["state"] != "answered" and r["kind"] not in ("a hole in an account", "another practice")]; did += y["text"].split(" The largest that")[:1] + y["bad"]
        for u in M["surprises"]: u["why"] = u["why"] or A.get(f"surprise {u['account']} {u['line']} {u['fy']}", "")
        for u in M.get("broken") or []: u["why"] = u["why"] or A.get(f"rule {u['account']} {u['fy']} {u['line']}", "")
    except Exception as e:  # noqa: BLE001  (the lessons are kept when this part fails)
        did.append(f"The questions could not be tested: {type(e).__name__}: {e}"[:200])
    M["questions"] = questions(M)[:60]; due, tr = sum(c["due"] for c in C.values()), sum(min(c["traced"], c["due"]) for c in C.values())
    k = {"at": time.time(), "seconds": round(time.time() - t0), "right": s["right"], "off": s["off"], "rules": len((M.get("rules") or {}).get("rules") or []), "closed": round(tr / due, 4) if due else 0, "cvn79": (C.get("CVN 79") or {}).get("share"), "questions": len(M["questions"]), "settled": sum(bool(x["why"]) for x in (M["surprises"] + (M.get("broken") or []))), "guesses": sum(g["state"] == "fits" for g in G), "did": did}
    M["at"] = k["at"]; M["did"] = did; M["log"] = (M.get("log") or [])[-200:] + [k]; save(HOME / "mind.json", M); say = " ".join(tell(M)); return {"text": say, "did": did, "seconds": k["seconds"]}


def tell(M) -> list[str]:
    """What it can do, in plain words. Every number comes from the record."""
    L = []; s = M.get("lines"); r = (M.get("rules") or {}).get("rules") or []; f = M.get("forecasts") or {}; C = M.get("closed") or {}; B = M.get("builder")
    if s and s.get("mended"): L.append(f"I found {len(s['mended'])} mistakes of my own: reports whose unit had been read wrong. They are put right.")
    if s: h = s["by_hand"].get("the net of the newest report"); L.append(f"I can say what a budget line really got. Right within one percent in {100 * s['right']:.1f} of 100 lines I had never seen ({s['judged']:,} tried)" + (f". The way that was given to me was right in {100 * h[1]:.1f}." if h else "."))
    if r: L.append(f"I found {len(r)} rules of the SF 133 by myself, in the reports of other departments. For Defense {sum(x['defense'][1] >= .99 for x in r)} of them hold in at least 99 of 100 reports.")
    if M.get("written"): w = M["written"]; L.append(f"{len(w)} written edits of Treasury became tests. {sum(x['broken'] == 0 for x in w)} hold in every Defense report I have.")
    a = M.get("authority")
    if a: L.append(f"I can name the law or guidance an FMR paragraph rests on when its citation is hidden. Right in {100 * a['right']:.1f} of 100 cases out of {a['kinds']} possible ones, among my first three in {100 * a['in3']:.1f}. Taking the one most cited in the chapter is right in {100 * a['by_hand']:.1f}."); L.append(f"{a['silent']:,} FMR paragraphs name no authority. For {a['likely']:,} I have a likely one, right in {pct(a['sure'][3])} of 100 such cases. {a['nothing']:,} are like no paragraph that cites one.")
    if B: L.append(f"The money of a ship's largest contractor stands for {', '.join(B['parts'])}. Tested on {B['ships']} ships, the middle ratio is {B['middle']:.2f}.")
    if C: d = sum(c["due"] for c in C.values()); L.append(f"{len(C)} ships are drawn up as an account that has to add up. Contracts explain {pct(sum(min(c['traced'], c['due']) for c in C.values()) / d)} percent of {usd(d)}.")
    if f.get("made"): L.append(f"{f['open']:,} forecasts for {usd(f['usd'])} wait for the paper that will judge them." + (f" Of {f['judged']} judged, {f['right']} were right and {f['inside']} inside the range." if f.get("judged") else ""))
    if M.get("questions"): L.append(f"I have {len(M['questions'])} open questions of my own. The largest: {M['questions'][0]['ask']}")
    return L


# ---------------------------------------------------------------- 8. for missions, pages and people
def cards(names) -> dict:
    M = load(HOME / "mind.json", {}); out, asks = [], []; rx = re.compile(words(names) or r"(?!)", re.I); n = next((k for k in M.get("closed") or {} if rx.search(k)), "")
    if n:
        c = M["closed"][n]; F = [{"fact": f"{n}: the whole is {usd(c['whole'])} (cost sheet). {usd(c['not_due'])} of it is money of FY{fiscal()} or later. Of the {usd(c['due'])} given before, contract actions that name the ship show {usd(c['traced'])}, {pct(c['share'])} percent.", "subject": f"{n} money traced to contracts", "period": f"FY{c['years'][0]} to FY{c['years'][1]}" if c.get("years") else "", "value": usd(c["traced"])}]
        F += [{"fact": f"{n}, {r['part']}: {usd(r['whole'])} in the cost sheet, " + (f"{usd(r['traced'])} on contracts of {r['who'].title()} ({pct(r['traced'] / r['whole'])} percent)." if r["traced"] else "no contract tied to it.")} for r in c["rows"]]
        F += [{"fact": f"{n}: {usd(v)} more on contracts of {k.title()} that name the ship. Which part of the cost sheet it stands for is not proven."} for k, v in c["others"] if v > 1e6][:3]
        out.append(card(c["ref"], f"The account of {n}: what it costs, what contracts explain, and the hole.", F, ["Contract obligations and budget estimates are two measures. They come near each other and are not the same thing.", *[r["note"] for r in c["rows"] if r["grade"] != "hole"][:3]])); asks = [x["search"] for x in M["questions"] if x["about"] == n][:3]
    a = M.get("authority")
    if a and re.search(r"(?i)financial management regulation|7000\.14|\bFMR\b", " ".join(names)):
        out.append(card("data/reference/fmr.sqlite", "FMR paragraphs that name no authority, and the one they probably rest on.", [{"fact": f"{x['ref']}, page {x['page']}: likely {x['authority']}. It says: {x['says']}"} for x in a["found"][:12]], [f"A likely authority was right in {pct(a['sure'][3])} of 100 cases like these. Open the law before you use it.", f"{a['nothing']:,} paragraphs are like none that cites an authority. That does not prove that they have none."])); asks += [f"{x['authority']} {x['says'][:60]}" for x in a["found"][:2]]
    S = [s for s in M.get("surprises") or [] if rx.search(s["title"])][:6]
    if S: out.append(card("data/reference/held.sqlite and gold.sqlite", f"Budget lines of {names[0]} that did not come out as expected.", [{"fact": f"{s['title']}, account {s['account']}, line {s['line']}, FY{s['fy']}: {usd(s['want'])} in the last report of the year, {usd(s['got'])} in the budget book. " + (f"Reason found: {s['why']}." if s["why"] else "No reason found yet.")} for s in S], ["The first number is right for nearly all other lines."]))
    if DB.exists():
        d = read(DB); P = [r for r in d.execute("SELECT * FROM forecasts WHERE truth IS NULL ORDER BY key DESC") if rx.search(r["title"] or "")][:8]; d.close()
        if P: out.append(card("data/reference/mind.sqlite :: forecasts", f"What the budget books will print for {names[0]}, worked out before they do.", [{"fact": f"{r['title']}, account {json.loads(r['key'])[0]}, line {json.loads(r['key'])[1]}, FY{json.loads(r['key'])[2]}: {usd(r['value'])}, range {usd(r['lo'])} to {usd(r['hi'])}. This way was right within one percent in {pct(r['sure'])} of 100 past cases."} for r in P], ["A forecast, not a printed number."]))
    return {"cards": out, "asks": asks, "text": f"{names[0]}: {len(out)} cards from what the framework taught itself." if out else ""}


def why_view(lab) -> dict | None:
    """What kh_why.py settled and what it could not, short enough for the site."""
    O = load(Path(lab) / "why.json", None)
    if not O: return None
    R = [r for r in O["rows"] if r["kind"] not in ("a hole in an account", "another practice")]; cut = lambda r: {"kind": r["kind"], "state": r["state"], "usd": r["usd"], "ask": r["ask"][:330], "answer": r["answer"][:420], "next": r["next"][:220], "proof": (r.get("proof") or [""])[0][-110:]}; by = defaultdict(list)
    for r in sorted((r for r in R if r["state"] == "answered"), key=lambda r: -r["usd"]): by[r["kind"]].append(r)
    done = [r for k in by for r in [x for x in by[k] if x.get("way") != "a hole in the report"][:4]]; t = O.get("tied") or {}
    return {"at": O["at"], "n": len(R), "done": sum(r["state"] == "answered" for r in R), "holes": sum(r.get("way") == "a hole in the report" for r in R), "tied": [t.get("ok", 0), t.get("rows", 0)], "answered": [cut(r) for r in sorted(done, key=lambda r: -r["usd"])[:9]], "open": [cut(r) for r in sorted((r for r in R if r["state"] != "answered"), key=lambda r: -r["left"])[:8]]}


def view(lab=LAB) -> dict | None:
    M = load(Path(lab) / "mind/mind.json", None)
    if not M: return None
    s, r = M.get("lines") or {}, (M.get("rules") or {}).get("rules") or []
    return {"at": M.get("at"), "say": tell(M), "lines": {k: s.get(k) for k in ("right", "off", "judged", "lessons", "ways", "by_hand", "curve", "held", "answered")}, "rules": {"n": len(r), "sample": [x for x in r if x["last"]][:4] + [x for x in r if not x["last"]][:4]}, "written": sorted(M.get("written") or [], key=lambda x: -x["broken"])[:8], "builder": M.get("builder"), "authority": {**{k: v for k, v in (M.get("authority") or {}).items() if k != "found"}, "found": ((M.get("authority") or {}).get("found") or [])[:12]} if M.get("authority") else None,
            "closed": sorted(({k: c[k] for k in ("name", "whole", "due", "not_due", "traced", "share", "hole", "rows")} for c in (M.get("closed") or {}).values()), key=lambda c: (c["name"] != "CVN 79", -c["whole"]))[:14], "surprises": (M.get("surprises") or [])[:10], "broken": (M.get("broken") or [])[:10], "questions": (M.get("questions") or [])[:10], "why": why_view(lab), "guesses": (M.get("guesses") or [])[-8:][::-1], "forecasts": M.get("forecasts"), "log": (M.get("log") or [])[-30:]}


if __name__ == "__main__":
    a = sys.argv[1:]
    try:
        if a[:1] == ["round"]: o = round_(int(a[1]) if len(a) > 1 and a[1].isdigit() else 1500, "quiet" in a, light="light" in a)
        elif a[:1] == ["say"]: print("\n".join(tell(load(HOME / "mind.json", {})) or ["It has not learned anything yet."])); sys.exit()
        elif a[:1] == ["card"]: o = cards([" ".join(a[1:])]); print("\n\n".join(c["text"] for c in o["cards"]) or "Nothing yet."); sys.exit()
        else: o = cards([str(n)[:80] for n in (json.load(sys.stdin).get("names") or []) if words([n])][:8] or ["?"])
    except Exception as e:  # noqa: BLE001
        o = {"error": f"{type(e).__name__}: {e}"[:600]}
    print("@@KH@@" + json.dumps(o, ensure_ascii=False, default=float))
