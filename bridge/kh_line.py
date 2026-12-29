#!/usr/bin/env python3
"""kh_line.py - the line of accounting of a program: read out of the papers, used as a filter on the money files, and judged by what it filtered. Read only. Run with the agent-server venv.
usage: kh_line.py            {"names": ["F-35"]} on stdin -> cards, questions, the filters and how well each one worked
       kh_line.py patrol     {"subjects": [{"names": [...]}]} on stdin: the subject whose line was looked at longest ago, or whose papers or tables are new
       kh_line.py card F-35  as text, for any agent

Why.  No paper gives the money of a program in the books, and no money file names the program. The elements of the Standard Line of Accounting (SLOA) are what both have in common:
  papers   SAR "Track to Budget": department A1, main account A3, budget activity, program element, line item B4. P-1 and R-1: the same line, its money by year. Budget book: the program year of one ship
  files    File B and C: A1, A3, period of availability A27 and A28, program activity (its number is the budget activity), object class B6, D or R A9. Awards: lists of accounts and activities. SAM.gov: only the solicitation number
What public files do not have: cost center, project (WBS), work order, funding center. With those, in the owner's own ledger, the same card filters single transactions.

The loop.  1 read the elements, each with its page  2 make filters  3 let each filter pick, among contracts whose program is on record, and count right and wrong dollars  4 keep the score for all programs
5 what does not fit becomes a question  6 a new paper or table starts it again. A filter never makes a cost: a cell of File B holds the neighbours too, and the P-1 says how large they are."""
from __future__ import annotations

import json, os, re, sys, time
from pathlib import Path

import kh_ledger as L
import kh_tables as K
from kh_follow_view import low
from kh_raw import AGENCY, BANK, num, printed, rows
from kh_tables import AI, Tables, card, q, usd, words

NARROW = .1
HOME = Path(os.environ.get("KH_LINE", Path(os.environ.get("KH_LAB", AI / "logs/hub-lab")) / "line"))
FOLLOW = Path(os.environ.get("KH_FOLLOW", AI / "logs/hub-lab/follow"))
SARS = BANK / "_raw/10-Congressional-Direction/Mandated-Reports/Selected-Acquisition-Reports"


def sar_files(d) -> list[Path]:
    """The program reports of one year. Some were saved by hand one folder higher: until 2026-12-29 nobody read those, and the Ford class stood with its 2022 total."""
    y = "2027" if d == "PB_2027_MSARs" else next(iter(re.findall(r"20\d\d", d)), "none"); own = sorted((SARS / d).rglob("*.pdf"))
    return own + sorted(f for f in (BANK / "10-Congressional-Direction/Mandated-Reports/Selected-Acquisition-Reports").glob("*.pdf") if re.search(r"M?SAR", f.name) and y in re.sub(r"_20\d\d-\d\d-\d\d", "", f.name) and f.name not in {o.name for o in own})

BOOKS = (BANK / "11-Budget-Justification", BANK / "_raw/11-Budget-Justification")
SAM = BANK / "_raw/04-Reference-Data/SAM-gov/Contract-Opportunities"
SLOA = {"dept": "A1 department", "main": "A3 main account", "py": "A27 and A28 period of availability", "ba": "budget activity, in Files B and C the program activity", "pe": "program element", "li": "B4 budget line item", "oc": "B6 object class"}
DEP = {"navy": "017", "marine corps": "017", "army": "021", "air force": "057", "space force": "057", "defense-wide": "097", "dod": "097"}
LOA = re.compile(r"^(Navy|Marine Corps|Army|Air Force|Space Force|Defense-Wide|DoD) (\d{4})(?: (\d\d))?(?: (\d{7}[A-Z]{1,3}))?(?: .{0,12})?$", re.I)
ITEM = re.compile(r"^([A-Z0-9]{3,12}) (?=.*[A-Za-z])(.+)$")
load = lambda p, d: json.loads(p.read_text()) if p.exists() else d
sid = lambda names: re.sub(r"[^a-z0-9]+", "-", names[0].lower()).strip("-")
norm = lambda s: re.sub(r"[^A-Z0-9]", "", str(s or "").upper())
AWARD = {"piid": ("award_id_piid",), "usd": ("federal_action_obligation",), "code": ("dod_acquisition_program_code",), "prog": ("dod_acquisition_program_description",), "tas": ("treasury_accounts_funding_this_award",), "act": ("program_activities_funding_this_award",), "sol": ("solicitation_identifier",), "office": ("awarding_office_code", "awarding_office_name")}
LB = {**L.B, "opening": ("obligations_undelivered_orders_unpaid_total_fyb",)}
K.MONEY = tuple(dict.fromkeys([*K.MONEY, "opening"]))


def tail(name: str):
    """CVN 79 -> (CVN, 79): one of a class. F-35 -> none: a letter that everything carries says nothing."""
    m = re.fullmatch(r"\s*([A-Za-z]{2,5})[- ]?(\d{1,4})\s*", name); return (m[1].upper(), m[2]) if m else None


# ---- 1. the elements, from papers
def track(names, kin) -> tuple[list[dict], list[str]]:
    """"Track to Budget" of the newest SARs of the program and of its class. Each line item: whose it is."""
    import fitz
    P, out, refs = re.compile(words(names) or r"(?!)", re.I), {}, []
    for who in (names, kin):
        F = re.compile(words(who) or r"(?!)", re.I) if who else None
        fs = sorted((f for f in SARS.rglob("*.pdf") if F.search(re.sub(r"[_]+", " ", f.name))), key=lambda f: max([int(y) for y in re.findall(r"(?<!\d)(20[0-3]\d)(?!\d|-\d\d-\d\d)", f"{f.parent.name.replace('_', ' ')} {re.sub(r'_20..-..-..', '', f.name)}")] or [0]), reverse=True) if F and SARS.exists() else []
        n = 0
        for f in fs:
            if n >= 3:
                break
            try:
                with fitz.open(f) as d:
                    on, at, got = 0, None, 0
                    for i, p in enumerate(d):
                        if "Track to Budget" in " ".join(p.get_text().split()):
                            on = 6
                        if not on:
                            continue
                        on -= 1
                        for ln in printed(p).splitlines():
                            ln = " ".join(ln.split()); m = LOA.match(ln)
                            if m:
                                at = (DEP[m[1].lower()], m[2], m[3] or "", (m[4] or "").upper()); continue
                            m = ITEM.match(ln)
                            if not at or not m or not re.search(r"\d", m[1]) or re.search(r"UNCLASSIFIED|December 20|\bSAR\b", ln) or at[1] == "9999" or re.fullmatch(r"(.)\1{3,}", m[1]) or re.match(r"Appn\b", m[2]) or not (re.search(r"[A-Za-z]{3}", m[2]) or P.search(m[2])):
                                continue
                            name = re.sub(r"\s*\((?:Shared|Sunk|Shared\) \(Sunk)\)", "", m[2]).strip(); k = (*at, m[1]); got += 1
                            o = out.setdefault(k, {"dept": at[0], "main": at[1], "ba": at[2], "pe": at[3], "li": m[1], "name": name, "shared": "(Shared)" in ln, "sunk": "(Sunk)" in ln, "ref": f"{f.relative_to(BANK)}::page {i + 1}", "seen": 0}); o["seen"] += 1
                    if got:
                        n += 1; refs.append(str(f.relative_to(BANK)))
            except Exception:  # noqa: BLE001  (one broken paper stops nothing)
                continue
    one = tail(names[0]); by: dict = {}
    for e in out.values():                                    # a heading lost in the scan puts an item under the service above it. The service that the item has more often is right, and its own name can say it
        by.setdefault(e["li"], {}).setdefault(e["dept"], 0); by[e["li"]][e["dept"]] += e["seen"]
    said = lambda e: next((d for w, d in (("air force", "057"), ("navy", "017"), ("army", "021")) if w in e["name"].lower()), e["dept"])
    out = {k: e for k, e in out.items() if by[e["li"]][e["dept"]] == max(by[e["li"]].values()) and said(e) == e["dept"]}
    for e in out.values():
        sib = {t for t in re.findall(rf"\b{one[0]}[- ]?(\d{{1,4}})\b", e["name"].upper())} if one else set()
        e["whose"] = "own" if P.search(e["name"]) else "other" if sib and one[1] not in sib else "class" if kin else "own" if not e["shared"] else "shared"
    return [e for e in out.values() if e["whose"] != "other"], refs


def program_year(names) -> tuple[int, str]:
    """One ship of a class: the year it was bought in. The rows "FY 20xx NAME" of the budget book say so."""
    if not tail(names[0]):
        return 0, ""
    import fitz
    from kh_case import shelf
    rx = re.compile(rf"^FY ?(20\d\d) .{{0,40}}?\b{tail(names[0])[0]}[- ]?{tail(names[0])[1]}\b"); V: dict = {}
    for f in shelf(names)[:3]:
        try:
            with fitz.open(f) as d:
                for i, p in enumerate(d):
                    for ln in printed(p).splitlines():
                        m = rx.match(ln)
                        if m:
                            V.setdefault(int(m[1]), []).append(f"{f.relative_to(BANK) if BANK in f.parents else f.name}::page {i + 1}")
        except Exception:  # noqa: BLE001
            continue
        if V:
            break
    if not V:
        return 0, ""
    y, r = max(V.items(), key=lambda x: len(x[1])); return (y, r[0]) if len(r) >= 2 and len(r) >= 2 * max([len(x) for k, x in V.items() if k != y] or [0]) else (0, "")


def budget() -> dict:
    """Every line of every P-1 and R-1: {(ex, pb): [line]}. Kept until the workbooks change."""
    fs: dict = {}
    for root in BOOKS:
        for f in sorted(root.rglob("*.xlsx")) if root.exists() else []:
            m, y = re.match(r"(?i)(p1|r1)[_-]", f.name) or re.search(r"(?i)[_-](p1|p-1|r1|r-1)[_.-]", f.name), re.search(r"FY_?(\d{4})", str(f.relative_to(root)))
            if m and y and "_ooc" not in f.name.lower():
                k = (m[1].lower().replace("-", ""), int(y[1])); o = lambda g: ("display" not in g.name.lower(), len(str(g)))
                fs[k] = min([fs[k], f], key=o) if k in fs else f
    sig = "|".join(f"{f}:{f.stat().st_size}" for f in sorted(fs.values())); c = HOME / "budget.json"; old = load(c, {})
    if old.get("sig") == sig:
        return {tuple(k.split("|")): v for k, v in old["by"].items()}
    by = {}
    for (ex, pb), f in sorted(fs.items()):
        try:
            head, R = None, []
            for r in rows(f):
                if head is None:
                    if r and str(r[0]).strip() == "Account":
                        head = [str(x or "") for x in r]; k = {re.sub(r"[\s/\-]+", "", h).lower(): i for i, h in enumerate(head)}; col = lambda *al: next((k[a] for a in al if a in k), None)
                        c = {"ba": col("budgetactivity"), "bat": col("budgetactivitytitle"), "li": col("budgetlineitem", "lineitem", "pebli", "programelementbudgetlineitem(bli)", "programelement"), "t": next((i for a, i in k.items() if a.endswith("title") and ("lineitem" in a or "programelement" in a or "(bli)" in a)), None), "kind": col("costtypetitle"), "add": col("addnonadd"), "toa": col("includeintoa")}
                        ys = [i for i, h in enumerate(head) if re.search(rf"FY\s*{pb}\b", h) and "Quantity" not in h]; t = [i for i in ys if "Total" in head[i]]; ys = t[-1:] or ys
                        if c["ba"] is None or c["li"] is None or not ys:
                            break
                    continue
                g = lambda i: str(r[i] or "").strip() if i is not None and i < len(r) else ""
                a = re.fullmatch(r"(\d{4})([A-Z])", g(0)); v = sum(num(r[i]) for i in ys if i < len(r))
                if a and a[2] in AGENCY and v and g(c["add"]) != "Non-Add" and g(c["toa"]) != "N" and "MEMO NON ADD" not in g(c["kind"]).upper():
                    R.append([AGENCY[a[2]], a[1], g(c["ba"]).zfill(2)[-2:], g(c["bat"]), g(c["li"]), " ".join(g(c["t"]).split()), g(c["kind"]), v * 1e3])
            if R:
                by[f"{ex}|{pb}"] = {"ref": str(f.relative_to(BANK)), "rows": R}
        except Exception:  # noqa: BLE001
            continue
    HOME.mkdir(parents=True, exist_ok=True); (HOME / "budget.json").write_text(json.dumps({"sig": sig, "by": by})); return {tuple(k.split("|")): v for k, v in by.items()}


# ---- 2. File B, also after its key was changed
def keys(T, last: int) -> dict:
    """From one year on File B gives an activity key in place of the number. The opening balance of an account under the new key is the closing balance of the year before under the old number.
    Equal to the cent in at least one account, and never against another number: then the key is that number. What is left over is matched by the whole row of balances, when the best fit is three times as close as the next."""
    r = T.db.execute(f"SELECT fa, tas, park, sum(opening) FROM fb WHERE fy = {last} AND period = (SELECT max(period) FROM fb WHERE fy = {last}) AND coalesce(park, '') <> '' AND coalesce(code, '') = '' GROUP BY 1, 2, 3").fetchall()
    if not r:
        return {}
    o = T.db.execute(f"SELECT fa, tas, code, max(act), sum(undelivered) FROM fb WHERE fy = {last - 1} AND period = (SELECT max(period) FROM fb WHERE fy = {last - 1}) AND coalesce(code, '') <> '' GROUP BY 1, 2, 3").fetchall()
    old, nm = {}, {}
    for fa, tas, c, a, v in o:
        if not re.search(r"UNMATCHED", a or "", re.I):
            old.setdefault((fa, tas), {})[c] = v or 0; nm[(fa, c)] = a or ""
    V, new = {}, {}
    for fa, tas, k, v in r:
        new.setdefault((fa, k), {})[tas] = v or 0
        for c, x in old.get((fa, tas), {}).items():
            if abs((v or 0) - x) < 1 and abs(x) > 1000:
                V.setdefault((fa, k), {}).setdefault(c, 0); V[(fa, k)][c] += 1
    out = {}
    for (fa, k), h in V.items():
        c = max(h, key=h.get)
        if len(h) == 1 or h[c] >= 3 * sorted(h.values())[-2]:
            out[(fa, k)] = [c, nm.get((fa, c), ""), h[c], "to the cent"]
    for fa, k in new:
        if (fa, k) in out:
            continue
        left = {c for (f, c) in nm if f == fa} - {v[0] for (f, _), v in out.items() if f == fa}; size = sum(abs(x) for x in new[(fa, k)].values()); D = []
        for c in left:
            t = {t for (f, t), d in old.items() if f == fa and c in d} | set(new[(fa, k)]); D.append((sum(abs(new[(fa, k)].get(x, 0) - old.get((fa, x), {}).get(c, 0)) for x in t), c))
        D.sort()
        if D and size > 1e6 and D[0][0] < .15 * size and (len(D) == 1 or D[1][0] > 3 * D[0][0]):
            out[(fa, k)] = [D[0][1], nm.get((fa, D[0][1]), ""), 0, f"by the whole row, {100 * D[0][0] / size:.1f} percent apart"]
    return out


class Line:
    def __init__(self, b):
        self.names = [str(n)[:80] for n in b.get("names") or [] if str(n).strip()][:8]; self.id = sid(self.names); self.old = load(HOME / f"{self.id}.json", {}); f = load(FOLLOW / f"{self.id}.json", {})
        self.kin = [w for w in (f.get("part_of") or {}).values() if w]; self.mine = {k: v for k, v in (f.get("contracts") or {}).items()}; self.T = Tables(); self.asks, self.finds, self.cards, self.score = [], [], [], {}

    def elements(self):
        self.E, self.sars = track(self.names, self.kin); self.py, self.pyref = program_year(self.names) if self.kin else (0, ""); self.B = budget(); P = re.compile(words(self.names) or r"(?!)", re.I)
        li = {(e["dept"], e["main"], e["li"]): e for e in self.E if e["whose"] in ("own", "class", "shared")}; pe = {(e["dept"], e["main"], e["pe"]) for e in self.E if e["whose"] == "own" and e["pe"]}
        self.lines: list = []                                 # the program's lines in each budget, and the activity they stand in
        for (ex, pb), b in sorted(self.B.items()):
            pb = int(pb); W = {}
            for r in b["rows"]:
                w = W.setdefault((r[0], r[1], r[2]), {"all": 0.0, "mine": 0.0, "title": r[3], "li": set(), "next": {}}); w["all"] += r[7]; hit = P.search(r[5]) or ex == "r1" and (r[0], r[1], r[4]) in pe
                e = li.get((r[0], r[1], r[4])); m = re.search(r"\bFY ?(20\d\d)\s*$", r[6])
                if not hit and e and e["whose"] == "class" and ex == "p1" and not e["shared"] | bool(self.kin):
                    hit = True
                hit = hit or bool(e and not self.kin and e["whose"] == "own")      # the paper says that this line is the program, whatever its title is
                if not hit and e and self.kin and self.py and ex == "p1":      # a line of the class: only the part for the program year of this one
                    hit = (int(m[1]) == self.py) if m else pb == self.py and r[2] == e["ba"]
                if hit:
                    w["mine"] += r[7]; w["li"].add((r[4], r[5], r[6]))
                else:
                    w["next"][r[5]] = w["next"].get(r[5], 0) + r[7]
            for (dept, main, ba), w in W.items():
                if w["mine"] > 0:
                    self.lines.append({"ex": ex, "pb": pb, "dept": dept, "main": main, "ba": ba, "title": w["title"], "mine": w["mine"], "all": w["all"], "li": sorted(w["li"]), "next": sorted(w["next"].items(), key=lambda x: -x[1])[:4], "ref": b["ref"]})
        C: dict = {}                                          # the filter: account and activity, with the money years in which the program has a line there
        for e in self.E:
            if e["ba"] and e["whose"] in ("own", "class") and not e["sunk"] and not (self.kin and e["whose"] == "class" and re.search(r"outfitting|completion", e["name"], re.I)):
                C.setdefault((f"{e['dept']}-{e['main']}", e["ba"]), {"years": set(), "src": set()})["src"].add(e["ref"])
        for l in self.lines:
            c = C.setdefault((f"{l['dept']}-{l['main']}", l["ba"]), {"years": set(), "src": set()}); c["src"].add(l["ref"]); c["years"].add(l["pb"])
        if self.py:
            for (fa, ba), c in C.items():                     # one ship is bought in one year. Its later money is added to that year's account
                if any(l["ex"] == "p1" and f"{l['dept']}-{l['main']}" == fa and l["ba"] == ba for l in self.lines):
                    c["years"] = {self.py}
        self.C = C

    def file_b(self):
        v = self.T.view("fb0", (L.NAME["b"][0],), LB, ("fa", "obligations"))
        if not v or not self.C:
            return
        fas = sorted({fa for fa, _ in self.C}); self.T.db.execute(f"CREATE OR REPLACE TEMP TABLE fb AS SELECT fa, tas, TRY_CAST(fy AS INT) fy, period, b0, b1, code, park, act, occ, dr, obligations, undelivered, opening FROM fb0 WHERE fa IN ({', '.join(map(q, fas))})")
        ys = [y for y, in self.T.db.execute("SELECT DISTINCT fy FROM fb ORDER BY 1").fetchall()]; self.keymap: dict = {}
        for y in ys:
            self.keymap.update(keys(self.T, y))
        # one amount can be printed again under more keys: the copies are the same row in everything but the key. It is counted once
        rws = self.T.db.execute("""WITH m AS (SELECT fy, max(period) p FROM fb GROUP BY 1) SELECT f.fa, f.fy, f.tas, f.b0, coalesce(f.code, ''), coalesce(f.park, ''), max(f.act), f.occ, sum(obligations) FROM fb f JOIN m ON f.fy = m.fy AND f.period = m.p GROUP BY 1, 2, 3, 4, 5, 6, 8""").fetchall()
        whole, cell, self.lost, self.occ = {}, {}, {}, {}
        for fa, fy, tas, b0, code, park, act, occ, v in rws:
            v = v or 0; whole[(fa, fy)] = whole.get((fa, fy), 0) + v; c = code or (self.keymap.get((fa, park)) or [""])[0]
            if not c:
                self.lost[(fa, fy)] = self.lost.get((fa, fy), 0) + abs(v); continue
            for (f, ba), F in self.C.items():
                if f == fa and c.zfill(4) == ba.zfill(4):
                    w = cell.setdefault((fa, ba, fy), {"ba": 0.0, "py": 0.0, "by": {}, "tas": set()}); w["ba"] += v; y = int(b0) if str(b0 or "").isdigit() else 0
                    if self.py and F["years"] == {self.py}:
                        if y == self.py: w["py"] += v; w["tas"].add(tas)
                    if y: w["by"][y] = w["by"].get(y, 0) + v
                    if v > 0: self.occ[occ] = self.occ.get(occ, 0) + v
        self.whole, self.cell = whole, cell; share = {(f"{l['dept']}-{l['main']}", l["ba"], l["pb"]): l for l in self.lines}; F, notes = [], []
        name = {(f"{l['dept']}-{l['main']}", l["ba"]): l["title"] for l in self.lines}; n = self.names[0]; self.wide = {}; part = {}
        for l in self.lines:                                  # how large the program is in that activity, in its newest three budgets
            part.setdefault((f"{l['dept']}-{l['main']}", l["ba"]), []).append((l["pb"], l["mine"] / l["all"] if l["all"] > 0 else 0))
        for k, c in self.C.items():                           # a filter that lets everything through is none: the program has to be a tenth of what is left, or the money year has to cut
            p = max([x for _, x in sorted(part.get(k, []))[-3:]] or [0])
            if not (self.py and c["years"] == {self.py}) and p < NARROW:
                self.wide[k] = p
        for (fa, ba, fy), w in sorted(cell.items()):
            if (fa, ba) in self.wide:
                continue
            tot = whole[(fa, fy)]; t = name.get((fa, ba), "")
            if self.py and self.C[(fa, ba)]["years"] == {self.py}:
                if w["tas"] and abs(w["py"]) > 5e5:
                    F.append({"fact": f"File B, the filter for {n} (account {fa}, budget activity {ba} {t}, money of FY{self.py}): {usd(w['py'])} obligated in FY{fy}, {100 * w['py'] / tot if tot else 0:.1f} percent of the whole account.", "subject": f"{n} accounting filter, ceiling", "period": f"FY{fy}", "value": usd(w["py"])})
            elif w["ba"] > 0 and fy >= max(y for *_, y in cell) - 2:
                l = share.get((fa, ba, fy)); s = f" In the FY{fy} budget {n} is {100 * l['mine'] / l['all']:.0f} percent of that activity." if l and l["all"] > 0 else ""
                F.append({"fact": f"File B, the filter for {n} (account {fa}, budget activity {ba} {t}): {usd(w['ba'])} obligated in FY{fy}, {100 * w['ba'] / tot if tot else 0:.0f} percent of the whole account.{s}", "subject": f"{n} accounting filter, ceiling", "period": f"FY{fy}", "value": usd(w["ba"])})
        if self.py:
            l = next((l for l in self.lines if l["pb"] == self.py and l["ex"] == "p1"), None)
            if l and l["next"]:
                notes.append(f"Money of FY{self.py} in this activity was also asked for: {'; '.join(f'{t} {usd(v)}' for t, v in l['next'])}. So the amount is a ceiling.")
        if self.wide:
            notes.append(f"Not used, because {n} is less than {100 * NARROW:.0f} percent of what they let through: {', '.join(f'{fa} activity {ba}' for fa, ba in sorted(self.wide))}.")
        notes += ["A filter gives a frame that holds the program and its neighbours. It is never the cost of the program."]
        if self.keymap:
            z = [v for (f, _), v in self.keymap.items() if f in fas]; notes.append(f"The newest year gives activity keys in place of numbers. {len(z)} keys were read back into numbers by arithmetic: the opening balance under the key is the closing balance under the number ({sum(v[2] > 0 for v in z)} to the cent).")
        for (fa, fy), v in self.lost.items():
            if whole.get((fa, fy)) and v > .02 * abs(whole[(fa, fy)]):
                self.finds.append({"kind": "key", "what": f"Account {fa}, FY{fy}: {usd(v)} stands under activity keys that could not be read back."})
        if F:
            self.cards.append(card(f"{L.NAME['b'][1]} {time.strftime('%Y-%m-%d', time.gmtime(v_at(v_ := self.T.files(L.NAME['b'][0]))))} :: line of accounting of {n}", f"What is left of File B when it is filtered by the line of accounting of {n}.", F[-40:], notes))

    def awards(self):
        """The same elements on the contracts. Contracts whose program is on record judge the filter: how many of the dollars it picks are right."""
        v = self.T.view("aw", ("contracts",), AWARD, ("piid", "usd"))
        if not v or not v["cols"].get("tas"):
            return
        P = q(words(self.names + self.kin) or r"(?!)"); real = "coalesce(code, '') NOT IN ('', '0', '00', '000')"; self.T.db.execute("CREATE OR REPLACE TEMP TABLE mine (k VARCHAR)")
        if self.mine:
            ks = list(self.mine)
            for i in range(0, len(ks), 4000):
                self.T.db.execute("INSERT INTO mine VALUES " + ", ".join(f"({q(k)})" for k in ks[i:i + 4000]))
        self.T.db.execute(f"CREATE OR REPLACE TEMP TABLE aw1 AS SELECT piid AS k, max(code) code, max(prog) prog, sum(usd) usd, max(tas) tas, max(act) act, max(regexp_replace(upper(sol), '[^A-Z0-9]', '', 'g')) sol, max(office) office FROM aw WHERE {real} OR piid IN (SELECT k FROM mine) GROUP BY 1")
        fas = sorted({fa for fa, b in self.C}); has = lambda fa: f"regexp_matches(coalesce(tas, ''), '(^|;){fa[:3]}-[^;]*-{fa[4:]}-')"; ba = lambda b: f"regexp_matches(coalesce(act, ''), '(^|;){b.zfill(4)}:')"
        own = f"(regexp_matches(coalesce(prog, ''), {P}, 'i') OR k IN (SELECT k FROM mine))"
        G = {"account": " OR ".join(has(f) for f in fas), "account and budget activity": " OR ".join(f"({has(f)} AND {ba(b)})" for f, b in sorted(self.C) if (f, b) not in self.wide) or "FALSE"}
        if not fas:
            return
        for w, x in G.items():
            r, o, n, m = self.T.db.execute(f"SELECT coalesce(sum(usd) FILTER ({own} AND ({x})), 0), coalesce(sum(usd) FILTER (NOT {own} AND ({x})), 0), count(*) FILTER ({own} AND ({x})), count(*) FILTER (NOT {own} AND ({x})) FROM aw1 WHERE {real} AND tas IS NOT NULL AND usd > 0").fetchone()
            t = self.T.db.execute(f"SELECT coalesce(sum(usd), 0) FROM aw1 WHERE {own} AND {real} AND tas IS NOT NULL AND usd > 0").fetchone()[0]
            self.score[w] = {"right": r, "wrong": o, "n": n, "m": m, "missed": max(0, t - r)}
        # the office that buys is learned on one half of the contracts and judged on the other half, so it can not praise itself
        off = f"SELECT office FROM aw1 WHERE {real} AND usd > 0 AND hash(k) % 2 = 0 AND office IS NOT NULL GROUP BY 1 HAVING count(*) FILTER ({own}) >= 2 AND sum(usd) FILTER ({own}) >= .3 * sum(usd)"
        for w, x in (("account, budget activity and buying office", f"({G['account and budget activity']}) AND office IN ({off})"), ("buying office alone", f"office IN ({off})")):
            r, o, n, m, t = self.T.db.execute(f"SELECT coalesce(sum(usd) FILTER ({own} AND {x}), 0), coalesce(sum(usd) FILTER (NOT {own} AND {x}), 0), count(*) FILTER ({own} AND {x}), count(*) FILTER (NOT {own} AND {x}), coalesce(sum(usd) FILTER ({own}), 0) FROM aw1 WHERE {real} AND tas IS NOT NULL AND usd > 0 AND hash(k) % 2 = 1").fetchone()
            if n + m >= 5: self.score[w] = {"right": r, "wrong": o, "n": n, "m": m, "missed": max(0, t - r)}
        a, s = self.T.db.execute(f"SELECT coalesce(sum(usd), 0), coalesce(sum(usd) FILTER (tas IS NOT NULL), 0) FROM aw1 WHERE k IN (SELECT k FROM mine)").fetchone(); self.named = (a, s); n = self.names[0]; F = []
        for w, z in self.score.items():
            if z["right"] + z["wrong"] > 0:
                F.append({"fact": f"The {w} of {n} as a filter on contracts whose program is on record: {100 * z['right'] / (z['right'] + z['wrong']):.0f} percent of the dollars it picks belong to {n if not self.kin else n + ' or its class'}, and it finds {100 * z['right'] / (z['right'] + z['missed']) if z['right'] + z['missed'] else 0:.0f} percent of them."})
        for k, u, t in self.T.db.execute(f"SELECT k, usd, tas FROM aw1 WHERE k IN (SELECT k FROM mine) AND tas IS NOT NULL AND usd > 1e6 AND NOT ({G['account']}) ORDER BY usd DESC LIMIT 6").fetchall():
            self.finds.append({"kind": "outside", "what": f"Contract {k} ({usd(u)}) is counted for {n}, and none of its accounts is in the line of accounting: {', '.join(sorted({'-'.join((x.split('-')[0], x.split('-')[2])) for x in t.split(';') if x.count('-') >= 3})[:4])}."}); self.asks.append(f"{n} contract {k} appropriation funding")
        self.cards.append(card(f"USAspending/contracts_full :: line of accounting of {n} on contracts", f"The line of accounting of {n} against the award file.", F, [f"Contracts for {n} worth {usd(a)} are known. The award file names an account for {100 * s / a if a else 0:.0f} percent of that money, so for the rest this filter is blind.", "An award can name many accounts without a split."])) if F else None

    def sam(self):
        """SAM.gov has no accounting element. The solicitation number of a known contract is the key."""
        import csv
        fs = sorted(SAM.glob("*.csv")) if SAM.exists() else []
        if not fs or not self.mine or "aw1" not in {r[0] for r in self.T.db.execute("SHOW TABLES").fetchall()}:
            return
        S = {s: k for k, s in self.T.db.execute("SELECT k, sol FROM aw1 WHERE k IN (SELECT k FROM mine) AND length(sol) >= 11").fetchall()}; csv.field_size_limit(10 ** 9); P = re.compile(words(self.names) or r"(?!)", re.I); got, F = {}, []
        with open(fs[-1], encoding="cp1252", errors="replace", newline="") as h:
            for r in csv.DictReader(h):
                k = S.get(norm(r.get("Sol#"))) or (norm(r.get("AwardNumber")) if norm(r.get("AwardNumber")) in self.mine else None)
                if k and (k, r.get("Title")) not in got:
                    got[(k, r.get("Title"))] = r
        new = [(k, r) for (k, t), r in got.items() if not P.search(t or "")]
        for k, r in new[:10]:
            F.append({"fact": f"SAM.gov notice \"{str(r.get('Title'))[:120]}\" ({r.get('Type')}, {str(r.get('PostedDate'))[:10]}) belongs to {self.names[0]} contract {k}. The notice does not name {self.names[0]}.", "subject": f"{self.names[0]} notice", "period": str(r.get("PostedDate"))[:10], "value": k})
        self.sams = {"keys": len(S), "found": len(got), "new": len(new)}
        if F:
            self.cards.append(card(f"SAM-gov/{fs[-1].name} :: {self.names[0]} by solicitation number", f"Notices found by the solicitation or award number of {self.names[0]} contracts.", F))

    def learn(self):
        """The score of each filter over all programs. A program counts once, with its newest result."""
        p = HOME / "filters.json"; W = load(p, {})
        for w, z in self.score.items():
            W.setdefault(w, {})[self.id] = [round(z["right"]), round(z["wrong"]), z["n"], z["m"]]
        HOME.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(W, indent=1)); self.W = W

    def run(self) -> dict:
        t0 = time.time(); self.sams = {}; self.whole = self.cell = self.wide = {}; self.named = (0, 0); self.keymap = {}; self.elements(); n = self.names[0]
        for f in (self.file_b, self.awards, self.sam):
            try:
                f()
            except Exception as e:  # noqa: BLE001  (one file that can not be read does not stop the others)
                self.finds.append({"kind": "fault", "what": f"{f.__name__}: {type(e).__name__}: {str(e)[:160]}"})
        self.learn(); F = []
        for e in sorted(self.E, key=lambda e: (e["whose"] != "own", e["sunk"], e["dept"], e["main"], e["ba"]))[:24]:
            F.append({"fact": f"SAR, Track to Budget: {e['name']} is line item {e['li']} in account {e['dept']}-{e['main']}" + (f", budget activity {e['ba']}" if e["ba"] else "") + (f", program element {e['pe']}" if e["pe"] else "") + (", shared with other programs" if e["shared"] else "") + ".", "subject": f"{n} line of accounting", "value": e["li"], "ref": e["ref"]})
        if self.py:
            F.insert(0, {"fact": f"{n} was bought with the money of FY{self.py}, says the budget book.", "subject": f"{n} program year", "period": f"FY{self.py}", "value": f"FY{self.py}"})
        for l in sorted(self.lines, key=lambda l: -l["pb"])[:14]:
            F.append({"fact": f"FY{l['pb']} budget, {'Exhibit P-1' if l['ex'] == 'p1' else 'Exhibit R-1'}: {'the program elements that hold a project for' if self.kin and l['ex'] == 'r1' else 'the lines of'} {n} in account {l['dept']}-{l['main']}, budget activity {l['ba']} {l['title']}, ask for {usd(l['mine'])} of {usd(l['all'])} in that activity.", "subject": f"{n} budget lines", "period": f"FY{l['pb']}", "value": usd(l["mine"])})
        if F:
            self.cards.insert(0, card(f"SLOA :: line of accounting of {n}", f"The accounting elements of {n}, from its own papers.", F, ["Not in public papers: cost center, project (WBS), work order, funding center."]))
        else:
            self.asks += [f"{n} track to budget appropriation program element line item", f"{n} budget line item P-1 account"]
        try:                                                 # the same lines in all years, and what OMB released for the program (kh_loa.py)
            import kh_loa
            self.cards[1 if F else 0:1 if F else 0] = [card(r, h, f, ["Each budget line is the whole line. It can hold other programs too."] if "budget lines" in r else []) for r, h, f in kh_loa.about(self.names, {(e["dept"], e["main"], e["li"]) for e in self.E if e["whose"] in ("own", "class")})]
        except Exception as e:  # noqa: BLE001
            self.finds.append({"kind": "fault", "what": f"lines of all years: {type(e).__name__}: {str(e)[:160]}"})
        years = sorted({y for *_, y in self.cell}); best = max((w for w, z in self.score.items() if z["n"] >= 2 and z["right"] > 0), key=lambda w: 2 * self.score[w]["right"] / (2 * self.score[w]["right"] + self.score[w]["wrong"] + self.score[w]["missed"]), default=""); z = self.score.get(best) or {}; r = z.get("right", 0) + z.get("wrong", 0)
        use = {(fa, y) for fa, ba, y in self.cell if (fa, ba) not in self.wide}; whole = sum(v for k, v in self.whole.items() if k in use); left = sum((w["py"] if self.py and self.C[(fa, ba)]["years"] == {self.py} else w["ba"]) for (fa, ba, y), w in self.cell.items() if (fa, ba) not in self.wide)
        text = f"{n}: {len(self.E)} accounting elements from {len(self.sars)} SARs, {len(self.lines)} budget lines, {len(self.C) - len(self.wide)} filters that cut, {len(self.wide)} too wide." + (f" File B, FY{years[0]} to FY{years[-1]}: {100 * left / whole:.1f} percent of the accounts is left." if years and whole > 0 else "") + (f" On contracts the best filter is the {best}: {100 * z['right'] / r:.0f} percent of the dollars it picks are right." + (" That is not enough to count a contract by it." if z["right"] < .8 * r else "") if r else "")
        s = {"id": self.id, "names": self.names, "at": time.time(), "sig": sig(self), "py": self.py, "elements": self.E, "filters": [{"account": fa, "activity": ba, "years": sorted(c["years"]), "wide": (fa, ba) in self.wide, "src": sorted(c["src"])[:3]} for (fa, ba), c in sorted(self.C.items())], "keys": {f"{a}|{k}": v for (a, k), v in self.keymap.items()}, "score": self.score, "best": best, "left": [left, whole], "named": self.named, "sam": self.sams,
             "finds": self.finds, "text": text, "runs": (self.old.get("runs") or [])[-30:] + [{"at": time.time(), "elements": len(self.E), "lines": len(self.lines), "left": round(left / whole, 4) if whole > 0 else None, "right": round(z["right"] / r, 4) if r else None}], "cards": [c["text"] for c in self.cards]}
        t = HOME / f"{self.id}.tmp"; t.write_text(json.dumps(s, ensure_ascii=False)); t.replace(HOME / f"{self.id}.json")
        return {"id": self.id, "text": text, "cards": self.cards, "asks": self.asks[:6], "finds": self.finds, "score": self.score, "seconds": round(time.time() - t0, 1)}


def v_at(files) -> float:
    return max((os.path.getmtime(f) for f in files[0]), default=time.time())


def sig(x) -> str:
    fs = [*(SARS.rglob("*.pdf") if SARS.exists() else []), *(f for r in BOOKS if r.exists() for f in r.rglob("*.xlsx"))]; a, b = x.T.files("contracts"), x.T.files(L.NAME["b"][0])
    return f"{len(fs)}|{sum(os.path.getsize(f) for f in a[0])}|{sum(os.path.getsize(f) for f in b[0])}|{len(x.mine)}"


def patrol(b) -> dict:
    done = {f.stem: load(f, {}) for f in HOME.glob("*.json") if f.name not in ("filters.json", "budget.json")} if HOME.exists() else {}; S = {sid(s["names"]): s for s in b.get("subjects") or [] if s.get("names") and words(s["names"])}
    for f in FOLLOW.glob("*.json") if FOLLOW.exists() else []:      # every program that was followed gets its line too
        x = load(f, {})
        if isinstance(x, dict) and x.get("names") and x.get("contracts"):
            S.setdefault(sid(x["names"]), {"names": x["names"]})
    for i, s in sorted(S.items(), key=lambda x: (done.get(x[0]) or {}).get("at", 0)):
        o = Line(s)
        if (done.get(i) or {}).get("sig") != sig(o):
            return o.run()
    return {"text": f"The lines of accounting of {len(S)} programs are up to date.", "rest": True}


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["card"]:
        s = load(HOME / f"{sid([' '.join(a[1:])])}.json", {}); print("\n\n".join([s["text"], *s["cards"], *(f"Question: {f['what']}" for f in s["finds"])]) if s else "This program has no line of accounting yet."); sys.exit()
    try:
        b = json.load(sys.stdin); o = patrol(b) if a[:1] == ["patrol"] else Line(b).run()
    except Exception as e:  # noqa: BLE001
        o = {"error": f"{type(e).__name__}: {e}"[:400]}
    print("@@KH@@" + json.dumps(o, default=str))
