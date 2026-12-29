#!/usr/bin/env python3
"""kh_peel.py - the onion: takes the money files apart, layer by layer, until what is left can be held against the gold facts of a program. Read only. Run with the agent-server venv.
usage: kh_peel.py            {"names": ["F-35"]} on stdin -> cards, questions, layers, sights
       kh_peel.py patrol     {"subjects": [{"names": [...]}]} on stdin: first the gold table takes in new papers, then the program that waits longest is peeled
       kh_peel.py card F-35  as text, for any agent

Why.  No line of Files A, B and C names a program. A line may hold ten programs, the same money may stand twice, and some lines only say "undistributed". A true number is not found by one filter. It is closed in from both sides:
  from above  the account, only the money of one year, only direct, only the budget activity, less what the neighbours' budget lines take
  from below  contracts on record for the program that are paid from that account and year alone
  the mark    the gold fact: what SAR, ship cost sheet or budget line say stands there (kh_gold.py)

The way of an analyst, in code.  1 state the number and where it should be  2 write down every explanation of the difference, not only the first  3 test each one and drop what the data refute  4 say what is left, how sure, and what would change it
5 look for what does not fit by itself: repeats, reversals, jumps, broken chains, lines too general to use. A sight is a question with a test, never a verdict.

What makes it better by itself.  Each way of cutting is measured against gold wherever gold exists, for every program. The way with the smallest measured error is used where no paper prints a number, and that error is printed beside it. Each check keeps how often its sights were explained.
A check whose sights are nearly always explained goes to the end of the list."""
from __future__ import annotations

import json, os, re, statistics, sys, time
from pathlib import Path

import kh_gold as G
import kh_ideas as I
import kh_ledger as L
import kh_line as N
from kh_tables import AI, card, q, usd, words

HOME = Path(os.environ.get("KH_PEEL", Path(os.environ.get("KH_LAB", AI / "logs/hub-lab")) / "peel"))
VAGUE = r"UNDISTRIBUTED|UNMATCHED|UNKNOWN|UNASSIGNED|NOT (?:IDENTIFIED|REPORTED|AVAILABLE)|MISCELLANEOUS|^OTHER$"
WAYS = {"account": "the whole account, money of the year", "direct": "only direct", "activity": "only the budget activity", "asked": "the activity times the program's share in the budget request", "share": "the activity times the program's share in the budget lines as they came out", "funded": "the activity times the program's share in the money after all changes by Congress and all transfers"}
CHECK = {"generic": "Lines too general to use", "copies": "One amount under several keys", "twins": "The same amount in two accounts", "late": "New obligations after the money ended", "negative": "More taken back than ordered", "jump": "A year that breaks the pattern", "chain": "Balances that do not roll forward",
         "repeat": "The same contract action booked twice", "reversal": "Booked and taken back", "one": "One action holds most of a contract", "over": "Gold is more than the account got", "outside": "Gold lies outside the bracket"}
load = N.load
pc = lambda a, b: 100 * a / b if b else 0.0


class Peel:
    def __init__(self, b):
        self.line = N.Line(b); self.names, self.id, self.kin = self.line.names, self.line.id, self.line.kin; self.finds, self.asks, self.sights, self.cells = [], [], [], []
        self.old = load(HOME / f"{self.id}.json", {})

    def see(self, check, size, what, tested, explained):
        """One sight: what stands there, which test was made, and whether the test explains it."""
        self.sights.append({"check": check, "size": abs(size), "what": what, "tested": tested, "explained": bool(explained)})

    # ---- the ledger in one shape, with the activity keys of the newest years read back
    def ledger(self):
        o = self.line; o.elements(); self.gold = G.Gold(self.names, self.kin, [(f"{e['dept']}-{e['main']}", e["li"]) for e in o.E if e["whose"] == "own"]); self.target = self.gold.target()
        self.accounts = sorted({a for a, _, _ in self.target} | {a for a, _ in o.C}); o.C.update({(a, ""): {"years": set(), "src": set()} for a in self.accounts if a not in {x for x, _ in o.C}})
        o.cell, o.whole, o.wide, o.keymap = {}, {}, {}, {}; o.file_b(); self.L = L.Ledger(); D = self.D = self.L.T.db; ac = ", ".join(map(q, self.accounts)) or "''"
        if "b" not in self.L.v or "a" not in self.L.v:
            return False
        D.execute("CREATE OR REPLACE TEMP TABLE km (f VARCHAR, k VARCHAR, c VARCHAR)")
        for (f, k), v in o.keymap.items(): D.execute("INSERT INTO km VALUES (?, ?, ?)", [f, k, v[0]])
        D.execute(f"CREATE OR REPLACE TEMP TABLE pb AS SELECT b.y, b.f, b.tas, b.py, b.pe, b.pd, upper(left(coalesce(b.dr, 'D'), 1)) dr, CASE WHEN rep THEN '' ELSE coalesce(nullif(b.code, ''), km.c, '') END ba, rep, coalesce(b.act, '') act, coalesce(b.occ, b.oc) occ, b.oc, b.obligations v, b.undelivered u, b.outlays o, b.unpaid_bills w FROM b LEFT JOIN km ON km.f = b.f AND km.k = b.park WHERE b.f IN ({ac})")
        self.years = [r[0] for r in D.execute("SELECT DISTINCT y FROM pb ORDER BY 1").fetchall()]; return bool(self.years)

    # ---- the layers
    def layers(self):
        """For each account and year of money where gold says the program stands: what every cut leaves, and what explains the rest."""
        D, o, n = self.D, self.line, self.names[0]; y0, y9 = self.years[0], self.years[-1]; act: dict = {}
        for (a, ba) in o.C:
            if ba: act.setdefault(a, set()).add(ba.zfill(4))
        M: dict = {}                                          # budget lines of the whole account: mine and the neighbours', by activity, for each year of money
        for r in self.gold.c.execute(f"SELECT account, fy, max(pb) FROM gold WHERE kind IN ('P-1', 'R-1') AND account IN ({', '.join('?' * len(self.accounts))}) GROUP BY 1, 2", self.accounts):
            M[(r[0], r[1])] = {"pb": r[2]}
        for (a, y), m in M.items():
            m["all"] = self.gold.c.execute("SELECT sum(value) FROM gold WHERE kind IN ('P-1', 'R-1') AND account = ? AND fy = ? AND pb = ?", (a, y, m["pb"])).fetchone()[0] or 0
        S: dict = {}                                          # the share of the program inside its activity, from the budget of that year
        for l in o.lines:
            s = S.setdefault((f"{l['dept']}-{l['main']}", l["pb"]), [0.0, 0.0, []]); s[0] += l["mine"]; s[1] += l["all"]; s[2] += l["next"]
        ba_of = {(f"{x[0]}-{x[1]}", x[4]): x[2].zfill(4) for z in o.B.values() for x in z["rows"]}; mine = {(r["kind"], r["line"], r["program"], r["account"]) for r in self.gold.B}; R: dict = {}      # the newest book that prints a year says how it came out
        for (a, y), m in M.items():
            for r in self.gold.c.execute("SELECT kind, line, program, account, value FROM gold WHERE kind IN ('P-1', 'R-1') AND account = ? AND fy = ? AND pb = ?", (a, y, m["pb"])):
                x = R.setdefault((a, y, ba_of.get((a, r[1]), "")), [0.0, 0.0]); x[1] += r[4]; x[0] += r[4] if tuple(r[:4]) in mine else 0
        con: dict = {}
        if self.line.mine:
            con = self.contracts()
        got: dict = {}
        for f, py, *z in D.execute("SELECT f, py, sum(v), sum(v) FILTER (dr = 'D'), min(y), max(y), sum(v) FILTER (rep OR ba = '') FROM pb WHERE py IS NOT NULL GROUP BY 1, 2").fetchall(): got[(f, py)] = z
        bas = {}
        for f, py, ba, v in D.execute("SELECT f, py, ba, sum(v) FROM pb WHERE py IS NOT NULL AND dr = 'D' AND ba <> '' GROUP BY 1, 2, 3").fetchall(): bas[(f, py, ba.zfill(4))] = v or 0
        res = {(f, py): (r, p) for f, py, r, p in D.execute(f"SELECT f, py, sum(resources), sum(appropriated) FROM a WHERE y = py AND f IN ({', '.join(map(q, self.accounts))}) GROUP BY 1, 2").fetchall()}
        own = {(r["account"], I.flat(r["line"])) for r in self.gold.B}; Z = {} if self.gold.sheet else I.funded(self.accounts); bz = {(a, I.flat(l)): ba for (a, l), ba in ba_of.items()}      # sources that the framework adopted by itself: what each line has after Congress, the statutes and the transfers
        for (a, y, late), t in sorted(self.target.items()):
            if (a, y) not in got or late or t["value"] <= 0:
                continue
            whole, direct, f0, f1, blind = [x or 0 for x in got[(a, y)]]; whole_seen = y >= y0; A = act.get(a) or set(); activity = sum(bas.get((a, y, x), 0) for x in A) if A else None; asked = S.get((a, y)); x = [sum(R.get((a, y, k), (0, 0))[i] for k in A) for i in (0, 1)]; share = x if x[0] > 0 else asked; appr = (res.get((a, y)) or (0, 0))[1] or 0
            e = {"account": a, "year": y, "gold": t["value"], "by": t["by"], "ref": t["ref"], "asof": t["asof"], "seen": whole_seen, "years": [f0, f1], "whole": whole, "direct": direct, "activity": activity, "blind": blind, "share": share[0] / share[1] if share and share[1] > 0 else None, "appropriated": appr, "rate": min(1.0, direct / appr) if appr > 0 and direct > 0 and whole_seen else None, "floor": con.get((a, y), (0, 0))[0], "touch": con.get((a, y), (0, 0))[1], "budget": (M.get((a, y)) or {}).get("all")}
            if e["share"] is None and self.gold.sheet and A:      # one ship: its cost sheet against all budget lines of the activity. This says what the neighbours take. It is no second source
                tot = sum(x[7] for (ex, pb), z in o.B.items() if ex == "p1" and int(pb) == y for x in z["rows"] if f"{x[0]}-{x[1]}" == a and x[2].zfill(4) in A); e["share"] = min(1.0, t["value"] / tot) if tot > 0 else None; e["own"] = bool(tot)
            e["asked"] = activity * asked[0] / asked[1] if activity and asked and asked[1] > 0 and not e.get("own") else None; e["own"] = e.get("own") or t["by"].startswith("budget lines"); F = Z.get((a, y)) or {}; F = {} if not appr or not .85 <= sum(F.values()) / appr <= 1.15 else F      # a paper that does not hold the whole account is not used to split it
            nb = {r['line']: r['value'] for r in sorted(self.gold.B, key=lambda r: r['pb']) if r['account'] == a and r['fy'] == y}; F = {} if sum(v for l, v in nb.items() if I.flat(l) not in F) > .05 * sum(nb.values()) else F      # nor one in which a line of the program is missing
            F = {l: v for l, v in F.items() if A and bz.get((a, l)) in A}; fm, fa = sum(v for l, v in F.items() if (a, l) in own), sum(F.values()); e["net"] = fm or None
            e["funded"] = activity * fm / fa if activity and fm > 0 and fa > 0 else None; e["split"] = e["funded"] or (activity * e["share"] if activity and e["share"] else None); self.judge(e, share); self.cells.append(e)

    def judge(self, e, share):
        """Every explanation of the distance between gold and what is left is tested. The number is closed in, and the grade says how far."""
        n, a, y, g = self.names[0], e["account"], e["year"], e["gold"]; roof = min([x for x in (e["whole"], e["direct"], (e["activity"] + e["blind"]) if e["activity"] is not None else None) if x is not None], default=0); e["roof"] = roof; W = []
        if not e["seen"]:
            W.append(("years before the files begin", f"File B begins in FY{self.years[0]}, the money is of FY{y}. What was obligated before is not in it.", None))
        if e["rate"] is not None and e["rate"] < .97:
            W.append(("not all obligated yet", f"{100 * e['rate']:.0f} percent of the new money of this account and year is obligated.", g * (1 - e["rate"])))
        if e["blind"] and abs(e["blind"]) > .02 * abs(e["direct"] or 1):
            W.append(("activity not readable", f"{usd(e['blind'])} stands without a readable activity.", e["blind"]))
        if e["share"]:
            W.append(("neighbours", f"The budget gives {n} {100 * e['share']:.0f} percent of the activity.", None))
        if e["appropriated"] and g > 1.02 * e["appropriated"]:
            self.see("over", g - e["appropriated"], f"{n}, account {a}, FY{y}: gold says {usd(g)}, the whole account got {usd(e['appropriated'])} from Congress.", "the paper against File A", False)
        x = g * (e["rate"] or 1); e["expect"] = x
        if e["seen"] and roof > 0:
            low, off = e["floor"] > 1.05 * g, x > 1.05 * roof
            if low or off:
                self.see("outside", (e["floor"] - g) if low else x - roof, f"{n}, account {a}, money of FY{y}: gold is {usd(g)}, " + (f"but contracts paid from this account and year alone already hold {usd(e['floor'])}." if low else f"but only {usd(roof)} is left in the activity."), "floor, gold and roof in one line", False)
            e["fits"] = not (low or off)
        s = e["split"]; e["off"] = abs(s - x) / x if s and x and e["seen"] else None
        e["grade"] = "none" if not e["seen"] or not roof else ("low" if not e["fits"] else "middle" if e["off"] is not None and e["off"] <= .1 else "low") if e.get("own") else "high" if e["fits"] and e["off"] is not None and e["off"] <= .1 else "middle" if e["fits"] and (e["off"] is None or e["off"] <= .3) and x > .1 * roof else "low"; e["why"] = [{"cause": c, "text": t, "size": v} for c, t, v in W]

    def contracts(self) -> dict:
        """{(account, year of money): (paid from this one alone, also paid from others)} over the contracts on record for the program."""
        v = self.L.T.view("pw", ("contracts",), {**N.AWARD, "date": ("action_date",), "mod": ("modification_number",)}, ("piid", "usd"))
        if not v or not v["cols"].get("tas"):
            return {}
        self.D.execute("CREATE OR REPLACE TEMP TABLE pm (k VARCHAR)"); ks = list(self.line.mine)
        for i in range(0, len(ks), 4000): self.D.execute("INSERT INTO pm VALUES " + ", ".join(f"({q(k)})" for k in ks[i:i + 4000]))
        self.D.execute(f"CREATE OR REPLACE TEMP TABLE act AS SELECT piid k, usd, tas, {'date' if v['cols'].get('date') else 'NULL'} AS d, {'mod' if v['cols'].get('mod') else 'NULL'} AS m FROM pw WHERE piid IN (SELECT k FROM pm)"); out: dict = {}
        for tas, u in self.D.execute("SELECT max(tas), sum(usd) FROM act GROUP BY k HAVING max(tas) IS NOT NULL AND sum(usd) > 0").fetchall():
            ks = {(f"{m[1]}-{m[3]}", int(m[2])) for x in tas.split(";") if (m := re.match(r"(\d{3})-(\d{4})/\d{4}-(\d{4})-", x.strip()))}; other = any(not re.match(r"\d{3}-\d{4}/\d{4}-\d{4}-", x.strip()) for x in tas.split(";") if x.strip())
            for k in ks:
                a, b = out.get(k, (0.0, 0.0)); out[k] = (a + u, b) if len(ks) == 1 and not other else (a, b + u)
        return out

    # ---- what does not fit by itself
    def look(self):
        D, n = self.D, self.names[0]; T = lambda s: D.execute(s).fetchall(); mine = sorted({a for a, y, _ in self.target if y >= self.years[0]}) or self.accounts      # an account that only shares a line item is not looked at
        D.execute(f"CREATE OR REPLACE TEMP TABLE pb0 AS SELECT * FROM pb; DELETE FROM pb WHERE f NOT IN ({', '.join(map(q, mine))})")
        for f, y, v, t in T(f"SELECT f, y, sum(abs(v)) FILTER (rep OR ba = '' OR (act <> '' AND regexp_matches(upper(trim(act)), {q(VAGUE)}))), sum(abs(v)) FROM pb GROUP BY 1, 2 HAVING sum(abs(v)) > 0"):
            if v and v > .05 * t and v > 50e6:
                w = T(f"SELECT coalesce(nullif(max(act), ''), 'no name'), sum(abs(v)) FROM pb WHERE f = {q(f)} AND y = {y} AND (rep OR ba = '' OR (act <> '' AND regexp_matches(upper(trim(act)), {q(VAGUE)}))) GROUP BY upper(trim(act)) ORDER BY 2 DESC LIMIT 1")[0]
                self.see("generic", v, f"Account {f}, FY{y}: {usd(v)}, {pc(v, t):.0f} percent, stands in lines that name no activity (most of it: {w[0].lower()}).", "activity name, activity number and the keys read back", False)
        for y, raw, b in self.L.copies:
            self.see("copies", raw - b, f"File B, FY{y}: as published {usd(raw)}, counted once {usd(b)}.", "same account, object class and amount under every key", True)
        P = {}
        for y, v, f, tas, dr, ba, occ in T("SELECT y, round(v, 2), f, tas, dr, ba, occ FROM pb WHERE abs(v) > 1e6 QUALIFY count(*) OVER (PARTITION BY y, round(abs(v), 2)) BETWEEN 2 AND 4"): P.setdefault((y, abs(v)), []).append((f, tas, dr, ba, occ, v))
        for (y, v), h in sorted(P.items(), key=lambda x: -x[0][1])[:40]:
            if len({x[0] for x in h}) > 1 or len({x[1] for x in h}) > 1:
                why = "one is ordered as a customer, one as a supplier" if len({x[2] for x in h}) > 1 else "one is the reversal of the other" if len({x[5] > 0 for x in h}) > 1 else ""
                self.see("twins", v, f"FY{y}: exactly {usd(v)} stands in {' and in '.join(x[1] + ' (activity ' + (x[3] or 'none') + ', object class ' + str(x[4]) + ')' for x in h[:3])}.", why or "direct against reimbursable, plus against minus", why)
        for f, tas, y, pe, v, t in T("SELECT f, tas, y, max(pe), sum(v), (SELECT sum(v) FROM pb x WHERE x.tas = pb.tas AND x.y <= x.pe) FROM pb WHERE pe < y GROUP BY 1, 2, 3 HAVING sum(v) > 4e6 ORDER BY 5 DESC LIMIT 8"):
            self.see("late", v, f"{tas}: {usd(v)} obligated in FY{y}, although the money could be newly obligated only until FY{pe}.", "growth of old orders is allowed (31 U.S.C. 1553). More than $4 million on one contract needs approval above the program" + (f". It is {pc(v, t):.1f} percent of what was obligated in time" if t and t > 0 else ""), bool(t and t > 0 and v < .01 * t))
        for f, tas, y, ba, v in T("SELECT f, tas, y, ba, sum(v) FROM pb WHERE dr = 'D' GROUP BY 1, 2, 3, 4 HAVING sum(v) < -5e6 ORDER BY 5 LIMIT 6"):
            k, net = T(f"SELECT max(pe), sum(v) FROM pb WHERE f = {q(f)} AND y = {y} AND py = (SELECT max(py) FROM pb WHERE tas = {q(tas)})")[0]; moved = abs(net or 0) < .15 * abs(v)
            self.see("negative", v, f"{tas}, activity {ba or 'none'}, FY{y}: {usd(v)}, more was taken back than ordered.", f"all activities and end years of the same money together: {usd(net or 0)}, so it was moved" if moved else f"all activities of the same money together still give {usd(net or 0)}, and the money could be newly obligated until FY{k}", moved)
        H: dict = {}
        for f, ba, y, v in T("SELECT f, ba, y, sum(v) FROM pb WHERE dr = 'D' AND py = y AND ba <> '' GROUP BY 1, 2, 3"): H.setdefault((f, ba), {})[y] = v or 0
        done = max([r[0] for r in T("SELECT y FROM pb GROUP BY y HAVING max(pd) = 12")] or [0])
        B = {(r[0], r[1]): r[2] for r in self.gold.c.execute(f"SELECT g.account, g.fy, sum(g.value) FROM gold g WHERE g.kind IN ('P-1', 'R-1') AND g.pb = (SELECT max(pb) FROM gold h WHERE h.kind = g.kind AND h.account = g.account AND h.fy = g.fy) AND g.account IN ({', '.join('?' * len(self.accounts))}) GROUP BY 1, 2", self.accounts)}
        for (f, ba), h in H.items():
            h = {y: v for y, v in h.items() if y <= done}
            if len(h) >= 5 and max(h.values()) > 100e6:
                m = statistics.median(h.values()); d = statistics.median(abs(v - m) for v in h.values()) or .05 * abs(m) or 1
                for y, v in h.items():
                    z = .6745 * (v - m) / d
                    if abs(z) > 5 and abs(v - m) > 100e6:
                        c = [x for (a, k), x in B.items() if a == f]; bm = statistics.median(c) if c else 0; b = B.get((f, y)); fit = bool(b and bm and (b - bm) * (v - m) > 0 and abs(b / bm - v / m) <= .5 * abs(v / m - 1)) if m else False
                        self.see("jump", v - m, f"Account {f}, activity {ba}: {usd(v)} of its new money obligated in FY{y}. The middle of its years is {usd(m)}.", "the budget lines of the account moved the same way" if fit else "the budget lines of the account do not move that way" if b else "no budget line for that year", fit)
        # the opening column of File B is short in most accounts. The closing balances are what can be tested: last year's orders and bills, plus new orders, less what was paid, must be this year's orders and bills
        for f, py, y, a, v, o, b in T("WITH s AS (SELECT f, coalesce(CAST(py AS VARCHAR), 'no-year') py, y, sum(coalesce(u, 0) + coalesce(w, 0)) c, sum(coalesce(v, 0)) v, sum(coalesce(o, 0)) o FROM pb GROUP BY 1, 2, 3) SELECT y.f, y.py, y.y, x.c, y.v, y.o, y.c FROM s x JOIN s y ON y.f = x.f AND y.py = x.py AND y.y = x.y + 1 WHERE abs(x.c + y.v - y.o - y.c) > greatest(25e6, .02 * abs(x.c)) ORDER BY abs(x.c + y.v - y.o - y.c) DESC LIMIT 6"):
            d = a + v - o - b; gone = abs(b) < 1e6 and abs(a) > 25e6
            self.see("chain", d, f"Account {f}, money of {'FY' + py if py[:1] == '2' else py}: {usd(a)} was still owed at the end of FY{y - 1}. With {usd(v)} of orders and {usd(o)} of payments in FY{y}, {usd(a + v - o)} should be left. The file says {usd(b)}.", "the account was closed or its rows left the file, so the old orders are no longer shown" if gone else "no usual cause", gone)
        if {"act"} <= {r[0] for r in T("SHOW TABLES")}:
            for k, d, u, c, ms in T("SELECT k, d, usd, count(*), string_agg(DISTINCT m, ', ') FROM act WHERE abs(usd) > 1e5 AND d IS NOT NULL GROUP BY 1, 2, 3 HAVING count(*) > 1 ORDER BY abs(usd) * (count(*) - 1) DESC LIMIT 5"):
                self.see("repeat", u * (c - 1), f"Contract {k}, {str(d)[:10]}: {c} actions of exactly {usd(u)} on one day (modifications {ms or 'not named'}).", "the modification number", len(set((ms or "").split(", "))) == c)
            for k, u, g_, z in T("SELECT a.k, sum(a.usd), (SELECT sum(abs(usd)) FROM act x WHERE x.k = a.k), 2 * count(*) FROM act a WHERE a.usd > 1e6 AND EXISTS (SELECT 1 FROM act b WHERE b.k = a.k AND b.usd = -a.usd) GROUP BY 1 ORDER BY 2 DESC LIMIT 5"):
                self.see("reversal", u, f"Contract {k}: {usd(u)} was booked and taken back to the cent, in {z} actions. Gross activity of the contract is {usd(g_)}.", "plus and minus of the same size in one contract. The net is right, a sum of only the positive actions is not", True)
        O = {k: v for k, v in load(HOME / "checks.json", {}).items()}; rank = {k: N.low(sum(x[1] for x in v.values()), sum(x[0] for x in v.values())) for k, v in O.items()}      # a check whose sights were open more often comes first
        self.count = {k: [sum(s["check"] == k for s in self.sights), sum(s["check"] == k and not s["explained"] for s in self.sights)] for k in CHECK}; seen: dict = {}; keep = []
        for s in sorted(self.sights, key=lambda s: (s["explained"], -s["size"])):
            seen[s["check"]] = seen.get(s["check"], 0) + 1; keep += [s] if seen[s["check"]] <= 3 else []
        self.sights = keep; self.sights.sort(key=lambda s: (s["explained"], s["check"] not in ("over", "outside"), -s["size"] * (.2 + rank.get(s["check"], .5))))

    # ---- what it learns
    def learn(self):
        """How far each way of cutting is from gold, wherever gold comes from a program paper and the files hold all years of the money."""
        HOME.mkdir(parents=True, exist_ok=True); W = load(HOME / "ways.json", {}); C = load(HOME / "checks.json", {}); E: dict = {}
        for e in self.cells:
            if e["seen"] and e["by"] in ("SAR", "ship cost sheet") and e["rate"] and e["rate"] > .5 and e["expect"] > 20e6:
                for w, v in (("account", e["whole"]), ("direct", e["direct"]), ("activity", e["activity"]), ("asked", e["asked"]), ("share", None if e.get("own") or not e["share"] or not e["activity"] else e["activity"] * e["share"]), ("funded", None if e.get("own") else e.get("funded"))):
                    if v: E.setdefault(w, []).append((abs(v - e["expect"]), e["expect"]))
        for w in WAYS:
            W.setdefault(w, {}).pop(self.id, None)
            if E.get(w): W[w][self.id] = [round(sum(x[0] for x in E[w]) / sum(x[1] for x in E[w]), 4), len(E[w])]      # dollars wrong for each dollar of gold, so ten small lines do not outweigh one large one
        for k in CHECK:
            C.setdefault(k, {})[self.id] = self.count[k]
        for f, v in (("ways.json", W), ("checks.json", C)): (HOME / f).write_text(json.dumps(v, indent=1))
        self.W = {w: (statistics.median(x[0] for x in v.values()), len(v), sum(x[1] for x in v.values())) for w, v in W.items() if v}; self.best = min(self.W, key=lambda w: self.W[w][0]) if self.W else ""

    def cards(self) -> list[dict]:
        n, out, F = self.names[0], [], []; K = [e for e in self.cells if e["seen"]]
        for e in sorted(K, key=lambda e: -e["gold"])[:12]:
            cut = [f"all money of the year in the account {usd(e['whole'])}", f"direct {usd(e['direct'])}"] + ([f"budget activity {usd(e['activity'])}"] if e["activity"] is not None else []) + ([f"less the neighbours' share {usd(e['split'])}"] if e["split"] else [])
            F.append({"fact": f"{n}, account {e['account']}, money of FY{e['year']}, obligated FY{e['years'][0]} to FY{e['years'][1]}: {'; '.join(cut)}. Gold ({e['by']}) is {usd(e['gold'])} of budget" + (f", {usd(e['expect'])} at the account's rate of obligation" if e["rate"] else "") + (f". Contracts paid from it alone: {usd(e['floor'])}" if e["floor"] else "") + f". Confidence {e['grade']}.", "subject": f"{n} {e['account']} money of FY{e['year']}, closed in", "period": f"FY{e['year']}", "value": usd(e["split"] or e["roof"])})
        notes = ["Each cut takes away money that cannot be the program's. Budget is what may be ordered, obligations are what was ordered.", "High: the ledger, cut down, and a paper that is no budget line are within 10 percent. Middle: within 30 percent, or within 10 percent when gold itself is the budget line or the ship sheet and so is no second source. Low: gold only lies inside the bracket."]
        if self.best:
            notes.append(f"Measured against gold over {max(x[1] for x in self.W.values())} programs, the closest way is: {WAYS[self.best]}, {100 * self.W[self.best][0]:.0f} percent of the dollars off, in the middle program. " + " ".join(f"{WAYS[w][0].upper()}{WAYS[w][1:]}: {100 * x[0]:,.0f} percent off." for w, x in self.W.items() if w != self.best))
        if F: out.append(card(f"{L.NAME['b'][1]} :: {n}, layer by layer", f"The money files, peeled until what is left can be held against the gold facts of {n}.", F, notes))
        S = [s for s in self.sights if not s["explained"]][:14]; X = [s for s in self.sights if s["explained"]][:6]
        if S or X:
            out.append(card(f"{L.NAME['b'][1]} :: sights in the accounts of {n}", f"What does not fit by itself in the accounts and contracts of {n}. Each is a question with the test that was made.", [{"fact": f"{CHECK[s['check']]}. {s['what']} Tested: {s['tested']}. {'Explained' if s['explained'] else 'Open'}."} for s in [*S, *X]], ["An open sight is not an error. It is a line that must not be used for a cost before somebody knows why it is there."]))
        return out

    def run(self) -> dict:
        t0 = time.time(); n = self.names[0]; notes = []; self.W, self.best, self.count = {}, "", {k: [0, 0] for k in CHECK}
        if self.ledger():
            for f in (self.layers, self.look, self.learn):
                try: f()
                except Exception as e:  # noqa: BLE001  (one layer that breaks does not stop the others)
                    notes.append(f"{f.__name__}: {type(e).__name__}: {e}"[:220])
        K = [e for e in self.cells if e["seen"]]; op = [s for s in self.sights if not s["explained"]]; g = {k: sum(e["grade"] == k for e in K) for k in ("high", "middle", "low")}; fits = sum(bool(e.get("fits")) for e in K)
        text = f"{n}: {len(K)} accounts and years closed in. Gold lies between floor and roof in {fits} of them. Confidence high in {g['high']}, middle in {g['middle']}, low in {g['low']}. {sum(x[0] for x in self.count.values())} sights, {sum(x[1] for x in self.count.values())} open." if K or self.sights else f"{n}: nothing to peel yet, no gold fact meets the money files." + (f" {notes[0]}" if notes else "")
        for s in op[:6]:
            self.finds.append({"kind": s["check"], "what": f"{CHECK[s['check']]}. {s['what']}"})
            m = re.search(r"\d{3}-\d{4}", s["what"]); y = re.search(r"FY(20\d\d)", s["what"])
            if m or y: self.asks.append(f"{n} {'account ' + m[0] if m else ''} {'FY' + y[1] if y else ''} {'reprogramming transfer' if s['check'] in ('over', 'outside', 'jump') else 'adjustment'}".replace("  ", " "))
        s = {"id": self.id, "names": self.names, "at": time.time(), "sig": sig(self), "text": text, "cells": self.cells, "sights": self.sights[:60], "best": self.best, "ways": self.W, "finds": self.finds, "notes": notes, "runs": (self.old.get("runs") or [])[-30:] + [{"at": time.time(), "cells": len(K), "fits": fits, **g, "sights": sum(x[0] for x in self.count.values()), "open": sum(x[1] for x in self.count.values())}]}; C = self.cards(); s["cards"] = [c["text"] for c in C]
        HOME.mkdir(parents=True, exist_ok=True); t = HOME / f"{self.id}.tmp"; t.write_text(json.dumps(s, ensure_ascii=False, default=str)); t.replace(HOME / f"{self.id}.json")
        return {"id": self.id, "text": text, "cards": C, "asks": list(dict.fromkeys(self.asks))[:5], "finds": self.finds, "notes": notes, "seconds": round(time.time() - t0, 1)}


def sig(x) -> str:
    g = x.gold.c.execute("SELECT count(*), max(at) FROM papers").fetchone() if getattr(x, "gold", None) else (0, 0); return f"{N.sig(x.line)}|{g[0]}|{round(g[1] or 0)}"


def patrol(b) -> dict:
    """The gold table first. Then the program whose papers or tables are newer than its last look."""
    g = G.build(int(b.get("seconds") or 900)); done = {f.stem: load(f, {}) for f in HOME.glob("*.json") if f.name not in ("ways.json", "checks.json")} if HOME.exists() else {}; S = {N.sid(s["names"]): s for s in b.get("subjects") or [] if s.get("names") and words(s["names"])}
    for f in N.FOLLOW.glob("*.json") if N.FOLLOW.exists() else []:
        x = load(f, {})
        if isinstance(x, dict) and x.get("names") and x.get("contracts"): S.setdefault(N.sid(x["names"]), {"names": x["names"]})
    c = G.connect(); at = c.execute("SELECT max(at) FROM papers").fetchone()[0] or 0; c.close()
    for i, s in sorted(S.items(), key=lambda x: (done.get(x[0]) or {}).get("at", 0)):
        d = done.get(i) or {}
        if d.get("at", 0) < at or not (HOME.parent / "gold" / f"{i}.json").exists() or time.time() - d.get("at", 0) > 7 * 86400:      # a new paper, or a week gone: the money files change once a month
            r = Peel(s).run(); a = G.ask(s); (HOME.parent / "gold").mkdir(parents=True, exist_ok=True); (HOME.parent / "gold" / f"{i}.json").write_text(json.dumps(a, ensure_ascii=False, default=str)); return {**r, "text": f"{g['text']} {r['text']}", "gold": {k: g[k] for k in ("new", "left", "values", "gold", "tables", "proven", "papers")}}
    return {"text": f"{g['text']} {len(S)} programs are peeled and up to date.", "rest": not g["left"]}


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["card"]:
        s = load(HOME / f"{N.sid([' '.join(a[1:])])}.json", {}); print("\n\n".join([s["text"], *s["cards"]]) if s else "This program is not peeled yet."); sys.exit()
    try:
        b = json.load(sys.stdin); o = patrol(b) if a[:1] == ["patrol"] else Peel(b).run()
    except Exception as e:  # noqa: BLE001
        o = {"error": f"{type(e).__name__}: {e}"[:400]}
    print("@@KH@@" + json.dumps(o, default=str))
