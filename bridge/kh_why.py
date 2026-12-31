#!/usr/bin/env python3
"""kh_why.py - no question walks out. Why did this number move, and why do two papers disagree? Answered by code, with parts that add up, or left open with the next test named. Run with the agent-server venv.

usage: kh_why.py round            find the moves and the gaps, test every question, write logs/hub-lab/why.json
       kh_why.py say              what is answered, what is open, and what to try next
       kh_why.py tie              the SF 133 against File A, every account and every month that both hold

Why it exists.  On 2026-12-30 Claude found that the resources of the Department fall by $360 billion in September, and wrote "I did not look into why". The owner: this is what the framework is for. A finding is not finished
with "probably" or "not looked into". The way that solved that case is here as code, for every question of its kind.
The way.  1 what moved, from where to where   2 split it by account   3 split it by the lines of the report, and the parts have to add up   4 look at the same month of every other year: every year is a rule, once is an event or an error
          5 hold it against a source that does not know the first one   6 say what it does to the reader's number   7 what does not fit is the next question, with its next test
Rules.  ANSWERED only when named parts give the whole amount (to $5,000 between two papers, to 5 percent between two months of the SF 133, to 15 percent between obligations and announced contracts, because small ones are not announced). Every kind of test is tried on wrong amounts too. A test that also explains wrong amounts proves nothing and is not counted.
It reads. It changes no paper and no table."""
from __future__ import annotations

import itertools, json, os, re, sqlite3, statistics, sys, time
from collections import Counter, defaultdict
from pathlib import Path

AI = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA")); LAB = Path(os.environ.get("KH_LAB", AI / "logs/hub-lab")); OUT = LAB / "why.json"
SF133 = Path(os.environ.get("KH_SF133", AI / "data/sf133/sf133_lines.parquet")); FILE_A = Path(os.environ.get("KH_PERIODS", AI / "data/usaspending/warehouse/account_periods")) / "file_a"
MON = ("nov", "dec", "jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep"); NAME = dict(zip(MON, ("November", "December", "January", "February", "March", "April", "May", "June", "July", "August", "September")))
OURS = "('097', '021', '017', '057')"; BIG = 5e9                # a move of an account in one month that is worth a question
q = lambda s: "'" + str(s).replace("'", "''") + "'"
usd = lambda v: f"{'-' if v < 0 else ''}${abs(v) / 1e6:,.3f} million"
near = lambda a, b, r=.03: abs(a - b) <= r * max(abs(a), abs(b))
RULES = {1234: "receipts of a trust fund that may not be spent yet are taken out", 1235: "receipts of a trust fund that may not be spent yet are taken out", 1134: "money held back until the year's act is passed, or released by it", 1740: "expected collections are cleared, only real ones stay", 1840: "expected collections are cleared, only real ones stay",
         1029: "canceled balances go back to Treasury", 1087: "canceled balances go back to Treasury", 1089: "canceled balances go back to Treasury", 1250: "an expected appropriation is replaced by the real one", 1150: "an expected appropriation is replaced by the real one"}


def load(p, d):
    try: return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError): return d


# ---------------------------------------------------------------- two papers: a budget line in the report and in the book
def stem(t) -> str:
    return re.sub(r"\s+", " ", re.sub(r"(?i)\b(for )?FY ?(19|20)?\d\d\b|\(.*?\)", "", str(t))).strip(" -:,")


def pool(h, a, l, y, late=False, got=0.) -> list[tuple]:
    """Every named part that one of the two papers has and the other may not have. (name, amount as it would stand in book minus report, paper)"""
    P = []; by = defaultdict(lambda: defaultdict(list)); D = [d for d, in h.execute("SELECT DISTINCT asof FROM facts WHERE account = ? AND line = ? AND fy = ? AND asof GLOB '????-??*' ORDER BY 1", (a, l, y))]
    d = max((x for x in D if x < f"{y + late}-10"), default=None)      # a report of September closes the year
    if not d: return P
    S = defaultdict(dict); ref = f"quarterly report of {d}"; net = h.execute("SELECT sum(value) FROM (SELECT DISTINCT place, title, value FROM facts WHERE account = ? AND line = ? AND fy = ? AND asof = ? AND means = 'sum')", (a, l, y, d)).fetchone()[0] or 0
    for x, n, v in h.execute("SELECT asof, name, sum(value) FROM (SELECT DISTINCT asof, place, title, name, value FROM facts WHERE account = ? AND line = ? AND fy = ? AND means = 'step') GROUP BY asof, name", (a, l, y)):
        n = re.sub(r"^As of [\d-]+ |\s*/ ?\d+$", "", n).strip()
        if not re.search(r"(?i)appropriation|request|enacted|^net", n): S[x][n] = S[x].get(n, 0) + v
    old = max((x for x in D if x < d), default=None); base = net - sum(S[d].values())      # what the report shows without its steps
    for t, v, p in h.execute("SELECT title, value, paper FROM (SELECT DISTINCT place, title, value, paper FROM facts WHERE account = ? AND line = ? AND asof = '' AND fy BETWEEN ? AND ? AND (name LIKE ? OR name LIKE ?) AND name NOT LIKE '%Quantity%')", (a, l, y + 1, y + 2, f"FY {y} Actual%", f"FY {y} (Base + OCO)%")):
        if v: by[(p, stem(t))][t].append(v)
    for (p, s), r in by.items():
        one = [(t if len(v) == 1 else f"{t} ({len(v)} rows)", sum(v)) for t, v in r.items()]; whole = sum(sum(v) for v in r.values()); one += [(f"{s} ({sum(map(len, r.values()))} rows)", whole)] if len(r) > 1 else []
        P += [(t, v, p) for t, v in one if not base or not (near(v, base, .01) or got and near(v, got, .001))]      # the book's own main row is no reason, it is the number itself
    for n, v in S[d].items():
        if abs(v) >= 1e3: P.append((f"{n}, in the report and not in the book", -v, ref))
        w = S[old].get(n, 0) if old else 0
        if w and abs(v - w) >= 1e3: P.append((f"{n}, added between {old} and {d}, in the report and not in the book", -(v - w), ref))
    e = D[-1]
    for n, v in S[e].items():
        if e > d and abs(v - S[d].get(n, 0)) >= 1e3:           # booked after that report, and known when the book was printed
            f = next(x for x in D if x > d and abs(S[x].get(n, 0) - S[d].get(n, 0)) >= 1e3); P.append((f"{n}, booked after {d} (first in the report of {f}), in the book and not yet in the report", S[f][n] - S[d].get(n, 0), f"quarterly report of {f}"))
    return P


def fit(P, gap, most=3, tol=5e3):
    """The fewest parts that give the amount. None when no such parts exist."""
    for n in range(1, most + 1):
        best = min(((abs(sum(p[1] for p in c) - gap), c) for c in itertools.combinations(P, n) if len({stem(p[0].split(", ")[0]) for p in c}) == n), key=lambda x: x[0], default=None)
        if best and best[0] <= max(tol, 2e-5 * abs(gap)): return best[1]
    return None


def papers(S, h) -> list[dict]:
    """The surprises of kh_mind.py that its own tests could not settle."""
    out, hits, tries = [], 0, 0
    for s in S:
        a, l, y, g = s["account"], str(s["line"]), s["fy"], s["size"]; P = pool(h, a, l, y, "next year" in str(s.get("way")), s["got"]); P = sorted({(n, round(v), p) for n, v, p in P}, key=lambda x: -abs(x[1]))[:18]; c = fit(P, g)
        for k in range(1, 9): tries += 1; hits += bool(P) and fit(P, g * (1 + .037 * k) + 1.234567e6 * k) is not None      # the same test on wrong amounts
        r = {"key": f"surprise {a} {l} {y}", "kind": "two papers", "about": s["title"], "usd": abs(g), "ask": f"{s['title']}, account {a}, line {l}, FY{y}: the book printed {usd(abs(g))} {'more' if g > 0 else 'less'} than the last report of the year. Why?"}
        if c: r.update(state="answered", left=0, answer=" plus ".join(f"{usd(v)}: {n}" for n, v, _ in c) + f". Together {usd(sum(v for _, v, _ in c))}, the gap is {usd(g)}.", proof=sorted({p for *_, p in c}), way="row by row between the two papers")
        elif (m := min((p for p in P if p[2].startswith("quarterly")), key=lambda p: abs(g - p[1]), default=None)) and abs(g - m[1]) <= .3 * abs(g): r.update(state="partly", left=abs(g - m[1]), answer=f"The largest part is {usd(m[1])}: {m[0]}.", proof=[m[2]], way="row by row between the two papers", next=f"{usd(g - m[1])} are left. Look for them in the justification book of the line, first as completion of prior year programs.")
        else: r.update(state="open", left=abs(g), answer="", next="No named row or step of the two papers gives the amount." + (" The book's own rows of this line are not held: read the P-1 of that year first." if not any("Exhibits" in str(p[2]) or "P-1" in str(p[2]) for p in P) else " Look for the reprogramming papers (DD 1415, DD 1416) and the justification book of the line."))
        out.append(r)
    rate = hits / tries if tries else 0
    for r in out:
        r["wrong"] = round(rate, 4)
        if r["state"] == "answered" and rate > .02: r.update(state="open", next="The test also explains wrong amounts. It proves nothing here.")
    return out


# ---------------------------------------------------------------- the SF 133, month by month
def world():
    import duckdb
    c = duckdb.connect(); S = f"read_parquet({q(SF133)})"
    c.execute(f"""CREATE TABLE s AS SELECT CAST(fiscal_year AS INT) y, tafs, coalesce(CAST(allocation_code AS VARCHAR), '') al, lpad(CAST(agency_code AS VARCHAR), 3, '0') || '-' || lpad(CAST(account_code AS VARCHAR), 4, '0') f, any_value(omb_account) title, CAST(line_no AS INT) l, any_value(line_type) lt, any_value(CAST(section_no AS VARCHAR)) sn, max(source_updated) seen,
        {', '.join(f'sum(coalesce("{m}", 0)) "{m}"' for m in MON)} FROM {S} WHERE lpad(CAST(agency_code AS VARCHAR), 3, '0') IN {OURS} AND line_no IS NOT NULL GROUP BY 1, 2, 3, 4, 6""")
    c.execute("CREATE TABLE held AS SELECT y, " + ", ".join(f'max(abs("{m}")) FILTER (l = 1910) > 0 "{m}"' for m in MON) + " FROM s GROUP BY y")
    c.execute(f"""CREATE TABLE d AS SELECT *, v - lag(v) OVER (PARTITION BY f, y, l ORDER BY i) dv FROM (SELECT f, y, l, list_position({list(MON)!r}, m) i, m, v FROM (UNPIVOT (SELECT f, y, l, {', '.join(f'sum("{m}") "{m}"' for m in MON)} FROM s WHERE sn = '1' AND lt = 'D' OR l IN (1910, 2190) GROUP BY f, y, l) ON {', '.join(chr(34) + m + chr(34) for m in MON)} INTO NAME m VALUE v))""")
    return c


KNOWN = set(RULES) | {1000, 1100, 1101, 1120, 1121, 1200, 1201}      # a law, a transfer or an entry of the calendar moves these lines. That is no question. 1000 comes back when it is odd in the same year


def back(V, i, dv):
    """The month in which the amount went the other way: at once, or little by little until the year ended."""
    D = [V[0]] + [V[k] - V[k - 1] for k in range(1, len(V))]; b = min((k for k in range(len(D)) if k != i and abs(D[k] + dv) <= .1 * abs(dv)), key=lambda k: abs(k - i), default=None)
    if b is not None: return b, "once"
    e = max((k for k in range(len(V)) if V[k]), default=0)
    return (next(k for k in range(i + 1, len(V)) if abs(V[k] - V[i - 1]) <= .3 * abs(dv)), "in steps") if e > i and abs(V[e] - V[i - 1]) <= .3 * abs(dv) else (None, "")


def inside(c, y, f, l) -> tuple[list, dict]:
    """The same year in each Treasury account of the account, without its holes. A month without figures between two with figures is a hole: what follows is measured from the last month that has figures, so a hole neither looks like a move nor hides one. Back: the Treasury accounts, and the moves of the whole account on line l, on recoveries (1021) and on obligations (2190)."""
    A = defaultdict(dict); out, n = [], len(MON); net = {k: [0.] * n for k in (l, 1021, 2190)}
    for tafs, al, k, *v in c.execute(f"""SELECT tafs, al, l, {', '.join(f'coalesce("{m}", 0)' for m in MON)} FROM s WHERE y = ? AND f = ? AND l IN (?, 1021, 1910, 2190)""", [y, f, l]).fetchall(): A[(tafs, al)][k] = v
    for (tafs, _), L in A.items():
        full = L.get(1910) or [1] * n; V = L.get(l) or [0] * n; empty = {k for k in range(n) if (full[k] == 0 and any(full[:k]) and any(full[k + 1:])) or (0 < k < n - 1 and V[k] == 0 and V[k - 1] and V[k + 1])}; since, D = [0] * n, {}
        for k in net:
            D[k], last, at = [0.] * n, 0., -1
            for j, v in enumerate(L.get(k) or [0] * n):
                if j not in empty: D[k][j], last, since[j], at = v - last, v, at, j
                net[k][j] += D[k][j]
        out.append({"tafs": tafs, "v": V, "d": D[l], "rec": D[1021], "obl": D[2190], "empty": empty, "since": since})
    return out, net


def signed(f, y, i, dv) -> tuple[str, bool]:
    """The contracts that war.gov announced in that month and that name this account. Only when the month stands out against the others of that account."""
    N = Path(os.environ.get("KH_NEWS", AI / "data/reference/news.sqlite"))
    if not N.exists(): return "", False
    n = i + 11; m = f"{y - 1 if n <= 12 else y}-{n if n <= 12 else n - 12:02d}"; h = sqlite3.connect(f"file:{N}?mode=ro", uri=True)      # index 0 is November
    try:
        by = dict(h.execute("SELECT substr(a.announced, 1, 7), sum(w.amount) FROM money w JOIN awards a ON a.id = w.award WHERE w.account = ? GROUP BY 1", (f,)).fetchall()); top = h.execute("SELECT a.company, a.announced, a.piid, sum(w.amount) v FROM money w JOIN awards a ON a.id = w.award WHERE w.account = ? AND substr(a.announced, 1, 7) = ? GROUP BY a.id ORDER BY v DESC LIMIT 3", (f, m)).fetchall()
    finally: h.close()
    s = by.get(m) or 0; rest = sorted(v or 0 for k, v in by.items() if k != m)
    if len(rest) < 6 or s < .5 * dv or s < 3 * rest[len(rest) // 2]: return "", False
    return f"New contracts: the announcements of {m} obligate {usd(s)} from this account, {round(100 * s / dv)} percent of it, against {usd(rest[len(rest) // 2])} in a usual month. The largest: " + "; ".join(f"{a}, {d}, {p}, {usd(v)}" for a, d, p, v in top), .85 <= s / dv <= 1.15


def moves(c) -> list[dict]:
    """Every month in which the resources or obligations of an account moved as in no other year. One question for an account and a month. What a law or the calendar moves every year is no question."""
    M = defaultdict(list); V = defaultdict(dict); name = dict(c.execute("SELECT f, any_value(title) FROM s GROUP BY f").fetchall()); out, done = [], set(); title = lambda f: re.sub(r"^[\d-]+ ", "", str(name.get(f, "")))
    past = dict(c.execute("SELECT f, count(DISTINCT y) FROM d WHERE l = 1910 AND v <> 0 GROUP BY f").fetchall())
    for y, f, l, i, dv, oth, yrs, same in c.execute(f"""SELECT y, f, l, i, dv, (SELECT coalesce(max(abs(e.dv)), 0) FROM d e WHERE e.f = d.f AND e.l = d.l AND e.i = d.i AND e.y <> d.y), (SELECT count(*) FROM d e WHERE e.f = d.f AND e.l = d.l AND e.i = d.i AND e.y <> d.y),
            (SELECT count(*) FROM d e WHERE e.f = d.f AND e.l = d.l AND e.i = d.i AND e.y <> d.y AND e.dv * d.dv > 0 AND abs(e.dv) > .2 * abs(d.dv)) FROM d WHERE abs(dv) >= {BIG} AND l <> 1910""").fetchall():
        if past.get(f, 0) >= 3 and l not in KNOWN and abs(dv) > 4 * oth and not (yrs >= 4 and same >= .6 * yrs): M[(y, f, i - 1)].append((l, dv, oth))
    for y, f, l, i, v in c.execute("SELECT y, f, l, i, v FROM d").fetchall(): V[(y, f, l)][i - 1] = v or 0
    V = {k: [v.get(i, 0) for i in range(len(MON))] for k, v in V.items()}; lines = defaultdict(list)
    for k in V:
        if k[2] != 1910: lines[k[:2]].append(k)
    for (y, f, i), L in sorted(M.items()):
        l, dv, oth = max(L, key=lambda x: abs(x[1])); m = MON[i]
        if (f, y, l, i) in done: continue
        T, net = inside(c, y, f, l); holes = sorted(x["tafs"] for x in T if {i, i - 1} & x["empty"] and x["v"][i] != x["v"][i - 1]); one = max(T, key=lambda x: abs(x["d"][i])); free = net[l][i]; span = i - one["since"][i] if holes and i not in one["empty"] else 1
        if holes:                                            # is what is left after the hole more than such a stretch of the year brings anyway?
            u = [v for v, in c.execute("SELECT sum(dv) FROM d WHERE f = ? AND l = ? AND y <> ? AND i BETWEEN ? AND ? GROUP BY y", [f, l, y, i + 2 - span, i + 1]).fetchall() if v]; mid = statistics.median(u) if len(u) >= 3 else 0; usual = abs(free) <= .2 * abs(dv) or (mid * free > 0 and abs(free) <= 1.5 * abs(mid))
        if holes and not usual: dv = free
        b, how = back(list(itertools.accumulate(net[l])), i, dv)
        all_ = {k: V[(y, f, k)][i] - V[(y, f, k)][i - 1] for (yy, ff, k) in lines[(y, f)]}; most = near(one["d"][i], dv, .15); rec, o = (one["rec"][i], one["obl"][i]) if most else (net[1021][i], net[2190][i]); up = l in (1021, 1085, 2190) and rec and o and near(rec, o, .15) and rec * o > 0
        if up and b is None: b, how = back(list(itertools.accumulate(net[1021])), i, net[1021][i])
        if most and how != "once":      # other Treasury accounts can hide what one of them did
            x = min((k for k in range(len(MON)) if k != i and one["d"][k] * one["d"][i] < 0 and near(one["d"][k], -one["d"][i], .05)), key=lambda k: abs(k - i), default=None)
            if x is not None: b, how = x, "inside"
        r = {"key": f"move {f} {y} {m}", "kind": "a month that moved", "about": f"{f} {title(f)}", "usd": abs(dv), "ask": f"{title(f)}, account {f}, {NAME[m]} of FY{y}: line {l} of the SF 133 moved by {usd(dv)}{' since the last month that has figures' if holes and not usual else ''}. In no other year did it move by more than {usd(oth)} in that month. Why?", "account": f, "fy": y, "month": m, "line": l, "proof": [f"SF-133/sf133_lines.parquet :: {f}, FY{y}, line {l}, {m}"]}
        pair = {1010: 1011, 1011: 1010}.get(l); there = c.execute("SELECT f, sum(dv) w FROM d WHERE y = ? AND l = ? AND i BETWEEN ? AND ? GROUP BY f HAVING sum(dv) <> 0 ORDER BY abs(sum(dv)) DESC", [y, pair, i + 2 - span, i + 1]).fetchall() if pair else []; came = sum(v for _, v in there); gave = c.execute("SELECT sum(dv) FROM d WHERE y = ? AND l = ? AND i BETWEEN ? AND ?", [y, l, i + 2 - span, i + 1]).fetchone()[0] or 0 if pair else 0
        side = c.execute(f"SELECT f, dv FROM d WHERE y = {y} AND i = {i + 1} AND l = {l} AND dv <> 0 ORDER BY abs(dv) DESC").fetchall(); total = sum(v for _, v in side); to = [(a, v) for a, v in side if a != f and v * dv < 0]
        two = next(((k, v) for k, v in sorted(all_.items(), key=lambda z: -abs(z[1])) if k not in (l, 2190, 1085, 1021) and near(v, -dv, .05)), None); say = ""
        where = f". Nearly all of it stands in one Treasury account, {one['tafs']}" if most and len(T) > 1 else ""
        if holes and usual:
            r["way"] = "a hole in the report"; say = f"No money moved out of the ordinary. {len(holes)} of its Treasury accounts, {'the first ' if len(holes) > 1 else ''}{holes[0]}, {'have' if len(holes) > 1 else 'has'} no figures in one of the two months, {NAME[MON[i - 1]]} or {NAME[m]}" + (f". Measured from the last month with figures it is {usd(free)}, and {usd(mid)} in the same stretch of a usual year" if mid else ""); done |= {(f, y, k[2], x) for k in lines[(y, f)] for x in range(i - 2, i + 3)}
        elif how == "inside":
            r["way"] = "two lines cancel out" if up else "taken back"; x, z = sorted(((i, one["d"][i]), (b, one["d"][b]))); say = f"It stands in one Treasury account, {one['tafs']}: {usd(x[1])} in {NAME[MON[x[0]]]} and {usd(z[1])} in {NAME[MON[z[0]]]}, so it was entered and taken back" + (". Recoveries of prior year obligations and new obligations moved together, so the balance did not change and no money was added" if up else "")
        elif up and b is not None: r["way"] = "two lines cancel out"; say = f"Recoveries of prior year obligations and new obligations moved together ({usd(rec)} and {usd(o)}), so the balance did not change and no money was added{where}. It was taken back {'in ' + NAME[MON[b]] if how == 'once' and b > i else 'by ' + NAME[MON[b]] if how != 'once' else 'here, it had been entered in ' + NAME[MON[b]]}"
        elif b is not None and how == "once": r["way"] = "taken back"; say = f"The same amount went the other way in {NAME[MON[b]]}: " + ("entered and taken back" if b > i else "this month takes back what stood there")
        elif to and abs(total) <= .15 * abs(side[0][1]): done |= {(a, y, l, i) for a, _ in side}; r["way"] = "other accounts"; say = f"It {'went to' if dv < 0 else 'came from'} other accounts on the same line in the same month: " + ", ".join(f"{a} {title(a)} {usd(v)}" for a, v in to[:5]) + f". All accounts together moved by {usd(total)}"
        elif two: r["way"] = "two lines cancel out"; say = f"Line {two[0]} moved by {usd(two[1])} in the same month, so the total did not change"
        elif b is not None: r["way"] = "taken back"; say = f"It was taken back step by step until {NAME[MON[b]]}"
        if up or r.get("way") == "taken back": done |= {(f, y, k, x) for k in (1021, 1085, 2190, l) for x in range(i, 11)}      # what follows in that year belongs to the same entry
        if not say and came * dv < 0 and near(came, -gave, .35):
            r["way"] = "other accounts"; say = f"It {'went to' if dv < 0 else 'came from'} other accounts, line {pair}, in the same months: " + ", ".join(f"{a} {title(a)} {usd(v)}" for a, v in there[:5]) + f". All of Defense: {usd(gave)} on line {l} and {usd(came)} on line {pair}"
        won, all_of_it = signed(f, y, i, dv) if not say and l == 2190 and dv > 0 and not up else ("", False)
        if won and all_of_it: r["way"] = "announced contracts"; say = won
        if say and pair and r["way"] == "other accounts" and there and not near(came, -gave, .15): r.update(state="partly", left=abs(came + gave), answer=say + ".", next=f"{usd(came + gave)} are left between the two lines. Look for the other side in the accounts of other departments, lines {l} and {pair}.")
        elif say: r.update(state="answered", left=0, answer=say + ".")
        elif won: r.update(state="partly", left=abs(dv), way="announced contracts", answer=won + ".", next="Find the rest in the award file: contract actions of that account and month.")
        elif up: r.update(state="partly", left=abs(dv), way="two lines cancel out", answer=f"Recoveries of prior year obligations and new obligations moved together ({usd(rec)} and {usd(o)}), so the balance did not change and no money was added{where}. It was not taken back in the months held.", next="Hold it against File A of the same month. When File A does not have it, the SF 133 was reported wrong and a later version should show it.")
        else: r.update(state="open", left=abs(dv), answer="", next="Which contracts were signed for this account in that month? Announcements of war.gov and the award file." if l == 2190 else "Read the footnotes and the apportionment of that account and month, and the law of that month.")
        out.append(r)
    return out


def yearend(c) -> list[dict]:
    """What the whole Department shows every September. A reader who does not know it takes it for lost money. One question: the newest year is asked, all the others are its proof."""
    Y = []
    for y, a, b in c.execute("SELECT y, sum(aug), sum(sep) FROM s WHERE l = 1910 GROUP BY y HAVING abs(sum(aug)) > 0 AND abs(sum(sep)) > 0 ORDER BY y").fetchall():
        g = defaultdict(float)
        for l, d in c.execute(f"SELECT l, sum(sep) - sum(aug) d FROM s WHERE y = {y} AND sn = '1' AND lt = 'D' GROUP BY l").fetchall():
            if d < -1e9 and l in RULES: g[RULES[l]] += d
        Y.append((y, b - a, dict(g)))
    if len(Y) < 4: return []
    y, d, g = Y[-1]; n = sum(g.values()); every = sum(1 for _, x, k in Y if x < 0 and sum(k.values()) <= .7 * x); r = {"key": f"september {y}", "kind": "the whole Department", "about": "Department of Defense", "usd": abs(d), "ask": f"All accounts, FY{y}: total resources moved by {usd(d)} from August to September. Why?", "proof": [f"SF-133/sf133_lines.parquet :: line 1910 and its parts, FY{Y[0][0]} to FY{y}"], "way": "split by line, seen in every year"}
    if every >= .8 * len(Y) and d < 0 and n <= .7 * d: r.update(state="answered", left=0, answer="Entries of the year end, not lost money: " + "; ".join(f"{t} {usd(v)}" for t, v in sorted(g.items(), key=lambda z: z[1])) + f". All other lines together {usd(d - n)}. The same lines explain the fall in {every} of {len(Y)} years.")
    else: r.update(state="open", left=abs(d), answer="", next="The known lines of the year end do not give it. Split it by account.")
    return [r]


# ---------------------------------------------------------------- two sources: the SF 133 against File A, every account
def tas(t) -> str:
    """'57-3080 24/26 - Other Procurement' as File A writes it: 057-2024/2026-3080. '/X' has no end."""
    m = re.match(r"^(\d{2,3})-(\d{4})\d*\s+(\d\d)?/(\d\d|X)\b", str(t)); f = lambda x: ("20" if int(x) < 60 else "19") + x
    return "" if not m else f"{m[1].zfill(3)}-" + ("X" if m[4] == "X" else f"{f(m[3] or m[4])}/{f(m[4])}") + f"-{m[2]}"


def tie(c) -> list[dict]:
    """One row for each account and month that both hold: resources and obligations of the two."""
    out = []
    for p in sorted(FILE_A.glob("fiscal_year=*/period=*/data_0.parquet")):
        y, n = int(p.parts[-3].split("=")[1]), int(p.parts[-2].split("=")[1]); m = MON[n - 2] if 2 <= n <= 12 else None
        if not m or not c.execute(f'SELECT "{m}" FROM held WHERE y = {y}').fetchone() or not c.execute(f'SELECT "{m}" FROM held WHERE y = {y}').fetchone()[0]: continue
        for f, t, ra, rs, oa, os_ in c.execute(f"""WITH a AS (SELECT agency_identifier_code || '-' || lpad(CAST(main_account_code AS VARCHAR), 4, '0') f, any_value(federal_account_name) t, sum(total_budgetary_resources) r, sum(obligations_incurred) o FROM read_parquet({q(p)}) WHERE agency_identifier_code IN {OURS} GROUP BY 1),
                b AS (SELECT f, sum("{m}") FILTER (l = 1910) r, sum("{m}") FILTER (l = 2190) o FROM s WHERE y = {y} GROUP BY f) SELECT a.f, a.t, a.r, coalesce(b.r, 0), a.o, coalesce(b.o, 0) FROM a LEFT JOIN b USING (f) ORDER BY a.f""").fetchall():
            gap = max(abs(rs - ra), abs(os_ - oa)); out.append({"fy": y, "month": m, "account": f, "title": t, "res_a": round(ra, 2), "res_s": round(rs, 2), "obl_a": round(oa, 2), "obl_s": round(os_, 2), "gap": round(gap, 2), "ok": int(gap <= max(1e8, .01 * max(abs(ra), abs(oa)))), "file": str(p)})
    return out


def ledger(r, T) -> dict:
    """An entry that was not taken back: does File A have it too? Then it stands in the ledgers and is no error of the report."""
    if r["state"] == "partly" and r["way"] == "two lines cancel out":
        x = next((t for t in T if (t["fy"], t["account"]) == (r["fy"], r["account"]) and MON.index(t["month"]) >= MON.index(r["month"])), None)
        if x and x["ok"]: r["answer"] += f" File A of {NAME[x['month']]} agrees with the SF 133 (obligations {usd(x['obl_a'])} and {usd(x['obl_s'])}), so the entry stands in the ledgers and is no error of the report."; r["next"] = "No public paper says why it was entered. Ask the owner of the account which documents were closed and entered again in that month."; r["proof"].append(x["file"])
    return r


def sources(c, T) -> list[dict]:
    out = []
    for t in sorted((t for t in T if not t["ok"]), key=lambda t: -t["gap"]):
        y, m, f = t["fy"], t["month"], t["account"]; A = {}; B = defaultdict(lambda: [0., 0., 0.])
        for s, r, o in c.execute(f"SELECT treasury_account_symbol, sum(total_budgetary_resources), sum(obligations_incurred) FROM read_parquet({q(t['file'])}) WHERE agency_identifier_code || '-' || lpad(CAST(main_account_code AS VARCHAR), 4, '0') = {q(f)} GROUP BY 1").fetchall(): A[re.sub(r"-\d{3}$", "", str(s))] = (r or 0, o or 0)
        for s, r, o, v in c.execute(f'SELECT tafs, sum("{m}") FILTER (l = 1910), sum("{m}") FILTER (l = 2190), sum("{m}") FILTER (l = 1021) FROM s WHERE y = {y} AND f = {q(f)} GROUP BY 1').fetchall():
            k = tas(s); B[k][0] += r or 0; B[k][1] += o or 0; B[k][2] += v or 0
        rg, og = t["res_s"] - t["res_a"], t["obl_s"] - t["obl_a"]; by_o = abs(og) > abs(rg); G = sorted(((B[k][by_o] - A.get(k, (0, 0))[by_o], k) for k in set(A) | set(B)), key=lambda x: -abs(x[0])); g = og if by_o else rg; d, k = G[0]; seen = c.execute(f"SELECT max(seen) FROM s WHERE y = {y}").fetchone()[0]
        r = {"key": f"source {f} {y} {m}", "kind": "two sources", "about": f"{f} {t['title']}", "usd": t["gap"], "ask": f"{t['title']}, account {f}, {NAME[m]} of FY{y}: the SF 133 gives {usd(t['res_s'])} of resources and {usd(t['obl_s'])} of obligations, File A gives {usd(t['res_a'])} and {usd(t['obl_a'])}. Why, and which one can be used?", "account": f, "fy": y, "month": m, "proof": [f"SF-133/sf133_lines.parquet :: {f}, version {seen}", f"USAspending/account_periods File A FY{y} P{MON.index(m) + 2:02d}"]}
        if near(d, g, .1) and near(rg, og, .1) and B[k][2] and near(B[k][2], d, .1): r.update(state="partly", way="two lines cancel out", left=t["gap"], answer=f"It stands in one Treasury account, {k}: the SF 133 has {usd(B[k][2])} of recoveries and as much more obligations, File A has neither. The balance is the same in both. Use File A, not the SF 133, for this account and month.", next=f"The version held is of {seen}. A later version should no longer have it. If it still has it, ask who changed File A.")
        elif near(d, g, .1): r.update(state="partly", way="one Treasury account", left=t["gap"], answer=f"It stands in one Treasury account, {k}: {usd(d)}.", next="Compare that account line by line, and with a later version of the SF 133.")
        else: r.update(state="open", left=t["gap"], answer="", next=f"It is spread over several Treasury accounts, the largest is {k} with {usd(d)}. The two were taken on different days: compare again with a later version of the SF 133.")
        out.append(r)
    return out


# ---------------------------------------------------------------- a rule of the SF 133 that one report breaks
def broken(O, c) -> list[dict]:
    out = []; S = f"read_parquet({q(SF133)})"; usual = dict(c.execute(f"SELECT CAST(line_no AS INT), mode(line_desc) FROM {S} GROUP BY 1").fetchall()); word = lambda t: re.sub(r"[^a-z]+", " ", str(t).lower()).split()
    G = {}
    for o in O: G.setdefault((o["account"], o["fy"], round(abs(o["size"]) / 1e4)), []).append(o)      # one cause breaks several rules of the same report by the same amount
    for L in G.values():
        o = L[0]; a, y, l, g = o["account"], o["fy"], int(o["line"]), o["size"]; r = {"key": f"rule {a} {y} {l}", "kind": "a rule that broke", "about": a, "usd": abs(g), "ask": f"{a}, FY{y}: line {l} ({o['name']}) shows {usd(o['got'])}, but {o['from']} gives {usd(o['want'])}. What explains {usd(abs(g))}?", "proof": [f"SF-133/sf133_lines.parquet :: {a}, FY{y}, line {l}"], "twins": [f"rule {a} {y} {x['line']}" for x in L[1:]]}; ls = [l] + [int(x) for x in re.findall(r"\d{4}", o["from"])]; say = ""
        for k in ls:                                          # a number of a line that meant something else in that year
            t = c.execute(f"SELECT mode(line_desc) FROM {S} WHERE fiscal_year = {y} AND line_no = {k}").fetchone()[0]
            if t and usual.get(k) and k < 2000 and not {w for w in word(t) if len(w) > 3 and w not in ("unob", "disc", "mand")} & {w for w in word(usual[k]) if len(w) > 3 and w not in ("unob", "disc", "mand")}: say = f"Line {k} had another meaning in FY{y}: \"{t}\". Today it is \"{usual[k]}\". The rule does not apply to that year"; r["way"] = "the line had another meaning"; break
        if not say:
            for k in ls:                                      # one amount printed in two rows
                D = c.execute(f'SELECT round(sep, 2), count(*) FROM {S} WHERE fiscal_year = {y} AND tafs = {q(a)} AND line_no = {k} AND sep <> 0 GROUP BY 1, coalesce(cat_b, \'\'), coalesce(program_category, \'\') HAVING count(*) > 1').fetchall(); x = next((v for v, n in D if abs(abs(v * (n - 1)) - abs(g)) <= 1.5), None)
                if x is not None: say = f"The file prints the same amount in two rows of line {k}, once for each name of the same project ({usd(x)}). Counted once, the rule holds"; r["way"] = "one amount in two rows"; break
        if not say and "last year" in o["from"]:              # the opening balance: did it go to another account?
            z = c.execute(f"SELECT b.tafs, b.v - a.v FROM (SELECT tafs, sum(sep) v FROM s WHERE y = {y - 1} AND l = 2490 GROUP BY 1) a JOIN (SELECT tafs, sum(sep) v FROM s WHERE y = {y} AND l = 1000 GROUP BY 1) b USING (tafs) WHERE abs(b.v - a.v + ({g})) <= greatest(1.5, .001 * abs({g})) AND b.tafs <> {q(a)} LIMIT 1").fetchone()
            if z: say = f"{z[0]} opened with the same amount more: the balance moved to it at the start of the year"; r["way"] = "another account"
        if not say and "last year" in " ".join(x["from"] for x in L):      # did the opening only move between obligated and not obligated?
            v = lambda yy, k: c.execute(f"SELECT coalesce(sum(sep), 0) FROM s WHERE y = {yy} AND tafs = {q(a)} AND l = {k}").fetchone()[0]; B = {n: v(y, u) - v(y - 1, w) for n, u, w in (("not obligated", 1000, 2490), ("unpaid obligations", 3000, 3050), ("payments not yet collected", 3060, 3090), ("obligated, net", 3100, 3200))}
            z = next(((m, n) for m, n in (("not obligated", "obligated, net"), ("not obligated", "unpaid obligations"), ("unpaid obligations", "payments not yet collected")) if abs(B[m]) > 1e5 and abs(B[m] + B[n]) <= .01 * abs(B[m]) and near(abs(B[m]), abs(g), .02)), None)
            if z: say = f"The close of the year before was corrected at the opening: {usd(B[z[0]])} on \"{z[0]}\" and {usd(B[z[1]])} on \"{z[1]}\". The two cancel out, no money was added or lost"; r["way"] = "two lines cancel out"
        r.update(state="answered", left=0, answer=say + ".") if say else r.update(state="open", left=abs(g), answer="", next="Compare the closing report of the year before with the opening one line by line, and look for a correction in line 1020." if "last year" in o["from"] else "Read the footnote of that report, and the report of the month before.")
        out.append(r)
    return out


# ---------------------------------------------------------------- the round
def round_(M=None) -> dict:
    t0 = time.time(); M = M or load(LAB / "mind/mind.json", {}); R, T, bad = [], [], []; old = {r["key"]: r for r in load(OUT, {}).get("rows") or []}
    def part(name, f):
        try: return f()
        except Exception as e:  # noqa: BLE001  (one kind of question must not stop the others)
            bad.append(f"{name}: {type(e).__name__}: {e}"[:300]); return []
    H = Path(os.environ.get("KH_HELD", AI / "data/reference/held.sqlite")); S = [s for s in M.get("surprises") or [] if not s.get("why")]
    if H.exists() and S:
        h = sqlite3.connect(f"file:{H}?mode=ro", uri=True); R += part("two papers", lambda: papers(S, h)); h.close()
    if SF133.exists():
        c = part("SF 133", world)
        if c:
            T = part("tie", lambda: tie(c)); R += part("two sources", lambda: sources(c, T)); K = {(r["account"], r["fy"], r["month"]) for r in R if r["kind"] == "two sources"}
            R += [ledger(r, T) for r in part("months", lambda: moves(c)) if (r["account"], r["fy"], r["month"]) not in K]; R += part("year end", lambda: yearend(c)); R += part("broken rules", lambda: broken([o for o in M.get("broken") or [] if not o.get("why")], c)); c.close()
    seen = {r["key"] for r in R}
    for x in M.get("questions") or []:                        # the kinds that have no way yet stay on the list, so nobody can say that they are answered
        if x["kind"] in ("hole", "another practice") and x["key"] not in seen: R.append({"key": x["key"], "kind": "a hole in an account" if x["kind"] == "hole" else "another practice", "about": x["about"], "usd": x["usd"], "ask": x["ask"], "state": "open", "left": x["usd"], "answer": "", "next": f"Search: {x['search']}."})
    now = time.time()
    for r in R:
        w = old.get(r["key"]) or {}; r["since"] = w.get("since") or now; r["done"] = (w.get("done") or now) if r["state"] == "answered" else None; r.setdefault("next", ""); r.setdefault("way", "")
    R.sort(key=lambda r: ({"open": 0, "partly": 1, "answered": 2}[r["state"]], -r["usd"])); n = Counter(r["state"] for r in R); O = {"at": now, "seconds": round(now - t0, 1), "rows": R, "count": dict(n), "tied": {"rows": len(T), "ok": sum(t["ok"] for t in T), "months": sorted({f"FY{t['fy']} {t['month']}" for t in T}), "open": [{k: v for k, v in t.items() if k != "file"} for t in T if not t["ok"]]}, "bad": bad, "log": (load(OUT, {}).get("log") or [])[-120:] + [{"at": now, **n}]}
    OUT.parent.mkdir(parents=True, exist_ok=True); p = OUT.with_suffix(".tmp"); p.write_text(json.dumps(O, indent=1, ensure_ascii=False, default=float), encoding="utf-8"); p.replace(OUT); O["text"] = " ".join(tell(O)); return O


def tell(O) -> list[str]:
    R = O.get("rows") or []
    if not R: return []
    a = [r for r in R if r["state"] == "answered"]; k = [r for r in R if r["kind"] not in ("a hole in an account", "another practice")]; t = O.get("tied") or {}
    L = [f"Why did a number move, and why do two papers disagree: {sum(r['state'] == 'answered' for r in k)} of {len(k)} such questions are answered by code, with parts that add up."]
    if t.get("rows"): L.append(f"The SF 133 and File A agree for {t['ok']} of {t['rows']} accounts and months.")
    o = next((r for r in R if r["state"] != "answered" and r["kind"] not in ("a hole in an account", "another practice")), None)
    if o: L.append(f"The largest that is not settled: {o['ask']} Next test: {o['next']}")
    return L


def doubts(accounts=()) -> list[str]:
    """For a mission: numbers of its accounts that must not be used before they are confirmed."""
    return [f"{r['about']}, {NAME[r['month']]} of FY{r['fy']}: {r['answer'] or r['next']}" for r in load(OUT, {}).get("rows") or [] if r["kind"] == "two sources" and r["state"] != "answered" and (not accounts or r.get("account") in accounts)]


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["say"]:
        O = load(OUT, {}); print("\n".join(tell(O)) or "No round yet.")
        for r in O.get("rows") or []:
            if r["state"] != "answered" and r["kind"] not in ("a hole in an account",): print(f"  {r['state']:7} {usd(r['usd']):>24}  {r['ask'][:150]}  NEXT: {r['next'][:120]}")
    elif a[:1] == ["tie"]:
        for t in sorted(tie(world()), key=lambda t: -t["gap"])[:20]: print(t["fy"], t["month"], t["account"], t["title"][:44], usd(t["gap"]), "agree" if t["ok"] else "GAP")
    else:
        try: o = round_(); o = {"text": o["text"], "seconds": o["seconds"], "count": o["count"], "bad": o["bad"]}
        except Exception as e:  # noqa: BLE001
            o = {"error": f"{type(e).__name__}: {e}"[:600]}
        print("@@KH@@" + json.dumps(o, ensure_ascii=False, default=float))
