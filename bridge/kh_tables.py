#!/usr/bin/env python3
"""kh_tables.py - lets a mission ask the big tables: contract awards, USAspending Files A, B and C, SAM.gov notices. Read only.
Run with the agent-server venv, which has duckdb.
usage: kh_tables.py        {"names": ["F-35"], "piids": ["N0001920C0009"]} on stdin -> JSON on stdout
       kh_tables.py fetch  the SF 133 reports of all accounts, FY2018 on, once a month
       kh_tables.py look   which tables are here, how new they are, and which columns were recognised

A search box can not read 25 million rows and a model can not add them up. So plain code asks, adds, and hands back small cards whose
every line is a finished sentence with its number. The way through the levels:
  name -> contracts that name it -> the accounts that paid them (File C) -> the balance of those accounts (File A)
and back: a contract number found on a page is looked up here, and a contract found here is looked for in the pages.
It does not trust itself. A column or folder that has another name is found by its name and by its values, and an unsure match is refused.
Before a sum is used, the tool adds up totals whose answer is known (anchors.json). When one is wrong, no number leaves here as a fact.
What the tables can not say is said too: a contract that does not name the weapon is not found, so a sum by name is a floor, never a total."""
from __future__ import annotations

import csv, hashlib, json, os, re, sys, time, urllib.request
from pathlib import Path

AI = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA"))
WARE = Path(os.environ.get("KH_WAREHOUSE", AI / "data/usaspending/warehouse"))
EXTRA = Path(os.environ.get("KH_EXTRA", AI / "data/usaspending/hub-extra"))        # years that came as single downloads (kh_ledger.py absorb)
MEM, TMP = os.environ.get("KH_MEM", "6GB"), os.environ.get("KH_TMP", "")
STATE = Path(os.environ.get("KH_TABLES_STATE", AI / "logs/hub-lab/tables-state.json"))        # what it learned about the tables, and whether it proved itself
SAM = Path(os.environ.get("KH_SAM", AI / "knowledge-bank/DOD-FM-Knowledge-Bank/_raw/04-Reference-Data/SAM-gov"))
# the names a column may have, best first. The table itself says which one it uses
AWARD = {"piid": ("award_id_piid", "piid"), "parent": ("parent_award_id_piid", "parent_award_id"), "usd": ("federal_action_obligation",), "fas": ("federal_accounts_funding_this_award",), "fy": ("fy", "action_date_fiscal_year", "fiscal_year"), "date": ("action_date",),
         "who": ("recipient_name", "recipient_parent_name"), "agency": ("awarding_sub_agency_name", "awarding_agency_name"), "office": ("awarding_office_name",), "code": ("dod_acquisition_program_code",),
         "prog": ("dod_acquisition_program_description",), "text": ("transaction_description", "award_description"), "base": ("prime_award_base_transaction_description",), "major": ("major_program",)}
PAID = {"piid": ("award_id_piid", "piid"), "usd": ("transaction_obligated_amount",), "fa": ("federal_account_symbol",), "tas": ("treasury_account_symbol",), "name": ("federal_account_name", "treasury_account_name"), "fy": ("fiscal_year", "fy"), "period": ("submission_period",),
        "oc": ("object_class_name",)}
BAL = {"fa": ("federal_account_symbol",), "tas": ("treasury_account_symbol",), "name": ("federal_account_name", "treasury_account_name"), "fy": ("fiscal_year", "fy"), "period": ("submission_period",), "res": ("total_budgetary_resources",), "obl": ("obligations_incurred",),
       "left": ("unobligated_balance",), "out": ("gross_outlay_amount",)}


PLAN = {"code": ("program_activity_code",), "park": ("program_activity_reporting_key",), "dr": ("direct_or_reimbursable_funding_source",), "defc": ("disaster_emergency_fund_code",), "occ": ("object_class_code",), "fa": ("federal_account_symbol",), "tas": ("treasury_account_symbol",), "fy": ("fiscal_year", "fy"), "period": ("submission_period",), "act": ("program_activity_name",), "oc": ("object_class_name",), "obl": ("obligations_incurred",)}


# OMB's own page for the SF 133 asks robots to stay away, so nothing here goes there. This is a public copy of the same public-domain workbooks,
# made by Abigail Haddad (github.com/abigailhaddad/sf133-budget-execution). It is a copy, and every card says so.
SF133 = Path(os.environ.get("KH_SF133", AI / "data/sf133/sf133_lines.parquet"))
SF133_URL = "https://huggingface.co/datasets/abigailhaddad/sf133-budget-execution/resolve/main/data/sf133_lines.parquet"
MONTHS = ("sep", "aug", "jul", "jun", "may", "apr", "mar", "feb", "jan", "dec", "nov")

MONEY = ("usd", "res", "obl", "left", "out")
# what the values of a column must look like before a column with another name may take its place
LOOKS = {"piid": r"^[A-Za-z0-9]{6}-?\d{2}-?[A-Za-z]-?[A-Za-z0-9]{4}$", "fa": r"^\d{3}-\d{4}$", "tas": r"^\d{3}-.*-\d{4}-\d{3}$", "fy": r"^(19|20)\d\d$", "period": r"^FY ?\d{4}P\d\d$", "date": r"^\d{4}-\d\d-\d\d", **{k: r"^-?\d+(\.\d+)?([eE][+-]?\d+)?$" for k in MONEY}}


def q(s) -> str:
    return "'" + str(s).replace("'", "''") + "'"


def usd(v) -> str:
    return f"{'-' if v < 0 else ''}${abs(v) / 1e6:,.3f} million"


def words(names) -> str:
    """One pattern for all names. F-35 also stands for F35, F 35 and F-35A. A name in plain words would fit everything, so only proper names count."""
    out = []
    for n in names:
        t = re.findall(r"[A-Za-z]+|\d+", str(n))
        if not t or not (len(t) > 1 and (any(x.isdigit() for x in t) or sum(x[0].isupper() for x in t) > 1)):
            continue
        out.append(r"\b" + "[-./ ]{0,2}".join(map(re.escape, t)) + (r"[A-Z]?" if t[-1].isdigit() else "") + r"\b")
    return "|".join(dict.fromkeys(out))


TAS = "regexp_replace(tas, '^(\\d+)-.*-(\\d{4}).*$', '\\1-\\2')"            # 017-2020/2022-1506-000 is federal account 017-1506


class Tables:
    def __init__(self):
        import duckdb
        self.db = duckdb.connect(":memory:")
        self.db.execute(f"SET memory_limit='{MEM}'; SET threads=4; SET enable_progress_bar=false" + (f"; SET temp_directory='{TMP}'" if TMP else ""))
        self.notes, self.learned, self.unsure = [], [], []
        try:
            self.st = json.loads(STATE.read_text())
        except (OSError, ValueError):
            self.st = {}

    def keep(self):
        try:
            STATE.parent.mkdir(parents=True, exist_ok=True); t = STATE.with_suffix(".tmp"); t.write_text(json.dumps(self.st, indent=1)); t.replace(STATE)
        except OSError:
            pass

    def files(self, kind: str) -> tuple[list[str], str]:
        """The parquet files of a table, newest finished snapshot only."""
        root = WARE / kind
        fs = [f for f in root.rglob("*.parquet")] if root.exists() else []
        half = {b.parent for b in root.rglob("_BUILDING")} if fs else set()
        fs = [f for f in fs if not any(h in f.parents for h in half) and not any(x.startswith(("_tmp", ".")) for x in f.relative_to(root).parts)]
        if kind.startswith("accounts/"):                      # the warehouse goes first. A year it does not have comes from the single downloads
            y = lambda f: (re.findall(r"fiscal_year=(\d{4})", str(f)) or [""])[-1]
            mine = {y(f) for f in fs}; more = [f for f in (EXTRA / kind).rglob("*.parquet")] if (EXTRA / kind).exists() else []
            if fs and "" not in mine:
                fs += [f for f in more if y(f) not in mine]
            elif more and not fs:
                fs, root = more, EXTRA / kind
        day = {}
        for f in fs:
            m = re.search(r"(20\d\d)-?(\d\d)-?(\d\d)", str(f.parent.relative_to(root)) if root in f.parents else "")   # the folder names the snapshot. A date in a file name does not
            day.setdefault("-".join(m.groups()) if m else "", []).append(str(f))
        if not day:
            return [], ""
        new = max(day)
        if not new:
            new_at = max(Path(f).stat().st_mtime for f in day[""])
            return sorted(day[""]), time.strftime("%Y-%m-%d", time.localtime(new_at))
        out = day[new]
        if not kind.startswith("accounts/"):                  # the years before the warehouse begins came as single downloads and are loaded by kh_mind.py. Each such year from its newest copy
            yr = lambda f: (re.findall(r"/fy=(\d{4})/", str(f)) or [""])[-1]; mine, late = {yr(f) for f in out}, {}
            for f in (EXTRA / kind).rglob("*.parquet") if "" not in mine and (EXTRA / kind).exists() else ():
                if yr(f) and yr(f) not in mine and not f.name.startswith("."): late.setdefault(yr(f), {}).setdefault((re.findall(r"vintage=([\d-]+)", str(f)) or [""])[-1], []).append(str(f))
            out = out + [f for v in late.values() for f in v[max(v)]]
        return sorted(out), new

    def columns(self, src) -> dict:
        return {r[0].lower(): r[0] for r in self.db.execute(f"DESCRIBE SELECT * FROM {src}").fetchall()}

    def heal(self, src, cols, c, want, need, kind):
        """A column that is not where it should be: find it by its name AND by its values. Two that fit equally well are no answer."""
        parts = lambda n: {w[:6] for w in re.split(r"[^a-z0-9]+", n.lower()) if w}
        for k in [k for k, v in c.items() if not v and k in LOOKS]:
            seen = []
            for low, real in cols.items():
                if real in c.values():
                    continue
                near = max(len(parts(low) & parts(a)) / len(parts(low) | parts(a)) for a in want[k])
                if near < .34:
                    continue
                n, ok = self.db.execute(f"""SELECT count(*), count(*) FILTER (regexp_matches(x, {q(LOOKS[k])})) FROM (SELECT CAST("{real}" AS VARCHAR) x FROM {src} WHERE "{real}" IS NOT NULL LIMIT 4000)""").fetchone()
                if n and ok / n >= (.3 if k == "piid" else .9):
                    seen.append((round(near, 3), real))
            seen.sort(reverse=True)
            if seen and (len(seen) == 1 or seen[0][0] - seen[1][0] >= .1):
                c[k] = seen[0][1]; self.learned.append(f"{kind}: {want[k][0]} is called {seen[0][1]} here. Name and values fit.")
            elif seen and k in need:
                self.unsure.append(f"{kind}: {want[k][0]} could be {' or '.join(x for _, x in seen[:3])}.")

    def elsewhere(self, want, need) -> list[str]:
        """The folder moved: any folder of parquet files under the same root whose columns fit all that is needed."""
        for root in (WARE, WARE.parent):
            out = []
            for d in sorted({f.parent for f in root.rglob("*.parquet") if not any(x.startswith(("_", ".")) for x in f.relative_to(root).parts)})[:4000] if root.exists() else []:
                while "=" in d.name:
                    d = d.parent
                if d not in out:
                    out.append(d)
            fit = self._fits(out, want, need)
            if fit:
                return fit
        return []

    def _fits(self, out, want, need):
        fit = []
        for d in out:
            try:
                have = self.columns(f"read_parquet({q(next(d.rglob('*.parquet')))}, hive_partitioning=true)")
            except Exception:  # noqa: BLE001
                continue
            if all(any(a in have for a in want[k]) for k in need):
                fit.append(d)
        return fit

    def view(self, name: str, kinds: tuple, want: dict, need: tuple) -> dict | None:
        global WARE
        for kind in kinds + ("?",):
            if kind == "?":
                fit = [] if any(self.files(k)[0] for k in kinds) else self.elsewhere(want, need)      # a table that is there and broken is a fault, not a reason to read another one
                if len(fit) != 1:
                    if fit:
                        self.unsure.append(f"{kinds[0]}: {len(fit)} other folders would fit. None is taken.")
                    return None
                kind = os.path.relpath(fit[0], WARE); self.learned.append(f"{kinds[0]}: found in {kind}.")
            fs, at = self.files(kind)
            if not fs:
                continue
            by = {}                                          # files of one table lie in folders of one shape. A stray one beside them is left out, and said
            for f in fs:
                by.setdefault(tuple(x.split("=")[0] for x in Path(f).parts if "=" in x), []).append(f)
            if len(by) > 1:
                fs = max(by.values(), key=len); self.notes.append(f"{kind}: {sum(map(len, by.values())) - len(fs)} files lie outside the usual folders. They are not read.")
            src = f"read_parquet([{', '.join(map(q, fs))}], union_by_name=true, hive_partitioning=true)"
            cols = self.columns(src)
            c = {k: next((cols[a] for a in al if a in cols), None) for k, al in want.items()}
            self.heal(src, cols, c, want, need, kind)
            miss = [k for k in need if not c.get(k)]
            if miss:
                self.notes.append(f"{kind}: no column for {', '.join(want[k][0] for k in miss)}. It is not used."); continue
            sel = []
            for k, v in c.items():
                x = f'"{v}"' if v else "NULL"
                sel.append(f"TRY_CAST({x} AS DOUBLE) AS {k}" if k in MONEY else f"regexp_replace(upper(CAST({x} AS VARCHAR)), '[^A-Z0-9]', '', 'g') AS {k}" if k in ("piid", "parent") else f"CAST({x} AS VARCHAR) AS {k}")
            self.db.execute(f"CREATE OR REPLACE VIEW {name} AS SELECT {', '.join(sel)} FROM {src}")
            sig = hashlib.sha256("|".join(f"{f}:{os.path.getsize(f)}" for f in fs).encode()).hexdigest()[:16]
            return {"kind": kind, "at": at, "cols": c, "sig": sig, "src": src}
        return None

    def prove(self, v: dict) -> dict:
        """Totals with a known answer. Once for each copy of the table, because a new copy may change its shape without a word."""
        old = self.st.get("proof") or {}
        try:
            A = json.loads(Path(os.environ.get("KH_ANCHORS", Path(__file__).resolve().parent / "anchors.json")).read_text())["anchors"]
        except (OSError, ValueError, KeyError):
            return {"state": "none", "why": "there is no list of known totals", "lines": []}
        key = v["sig"] + hashlib.sha256((json.dumps(A) + json.dumps(v["cols"])).encode()).hexdigest()[:8]
        if old.get("key") == key:
            return old
        yr = self.year(v); have = {r[0]: r[1:] for r in self.rows(f"SELECT {yr} y, sum(usd) FROM a GROUP BY 1")}
        prog = {r[0]: r[1] for r in self.rows(f"SELECT {yr} y, sum(usd) FROM a WHERE code = '198' GROUP BY 1")} if v["cols"].get("code") else {}
        L = []
        for x in A:
            got = (have.get(x["fy"]) or [None])[0] if x["of"] == "all" else prog.get(x["fy"])
            if got is not None:
                L.append({"what": x["what"], "known": x["billion"], "got": round(got / 1e9, 3), "ok": abs(got / 1e9 - x["billion"]) <= max(x["round"], .002 * abs(x["billion"]))})
        bad = [x for x in L if not x["ok"]]
        p = {"key": key, "at": time.time(), "state": "none" if not L else "failed" if bad else "proven", "lines": L, "why": "" if L else "no known total is about the years in this table",
             "text": f"{len(L) - len(bad)} of {len(L)} known totals come out right." + "".join(f" {x['what']}: known {x['known']} billion, here {x['got']}." for x in bad[:4])}
        self.st["proof"] = p; self.keep()
        return p

    def snapshots(self, v: dict) -> list[dict]:
        """File C comes in quarters. Are they slices of the year, or does each state the year so far? The rows answer that: when most contracts of an early quarter
        stand again in the later one with the same amount, they are copies, and adding them counts the money twice. When it is not clear, one copy is used and it is said."""
        if not v["cols"].get("period"):
            return []
        old = self.st.get("periods") or {}
        if old.get("key") == v["sig"]:
            return old["years"]
        yr, out = self.year(v), []
        n = {}
        for y, p, k in self.rows(f"SELECT {yr} y, period, count(*) FROM c WHERE period IS NOT NULL GROUP BY ALL ORDER BY y, period"):
            n.setdefault(y, {})[p] = k
        for y, ps in n.items():
            best = max(ps, key=ps.get); big = sorted(p for p in ps if ps[p] >= .2 * ps[best]); how = "single" if len(big) < 2 else "unclear"; keep = same = None
            if len(big) > 1:
                a, b = big[0], big[-1]
                keep, same = self.rows(f"""WITH e AS (SELECT piid, coalesce(fa, '') f, period, sum(usd) s FROM c WHERE {yr} = {int(y)} AND period IN ({q(a)}, {q(b)}) GROUP BY ALL), x AS (SELECT * FROM e WHERE period = {q(a)}), z AS (SELECT * FROM e WHERE period = {q(b)})
                    SELECT count(z.piid) / count(*)::DOUBLE, count(*) FILTER (abs(x.s - z.s) < .01) / greatest(count(z.piid), 1)::DOUBLE FROM x LEFT JOIN z USING (piid, f)""")[0]
                how = "copies" if keep >= .6 and same >= .3 else "slices" if keep < .4 or same < .1 else "unclear"
            use = big if how == "slices" else [best]
            out.append({"fy": y, "use": use, "how": how, "held": ps, "again": keep, "same": same})
        self.st["periods"] = {"key": v["sig"], "years": out}; self.keep()
        return out

    @staticmethod
    def year(v: dict) -> str:
        c = v["cols"]
        p = "TRY_CAST(regexp_extract(period, 'FY ?(\\d{4})', 1) AS INT)"
        return "TRY_CAST(fy AS INT)" if c.get("fy") else p if c.get("period") else "year(TRY_CAST(date AS DATE)) + CASE WHEN month(TRY_CAST(date AS DATE)) >= 10 THEN 1 ELSE 0 END"

    def rows(self, sql: str) -> list[tuple]:
        return self.db.execute(sql).fetchall()


def card(ref: str, head: str, lines: list[dict], notes=()) -> dict:
    """Head, then one sentence a line. Each fact quotes its own line, so the runner's quote check holds for tables too."""
    return {"ref": ref, "text": "\n".join([head, *(f"- {x['fact']}" for x in lines), *(f"Note: {n}" for n in notes)]), "facts": [{**x, "quote": x["fact"], "by": "table"} for x in lines if x.get("value")]}


def awards(T: Tables, names, piids, out, only=False) -> bool:
    """Contracts by name, and contracts by number. The two groups stay apart: a number that stood on a page about the subject does not prove that the contract is for it."""
    v = T.view("a", ("contracts",), AWARD, ("piid", "usd"))
    if not v:
        T.notes.append("Contract awards: no table found."); return False
    out["_a"], out["proof"] = v["cols"], T.prove(v)
    rx, yr, n = words(names), T.year(v), names[0] if names else "the subject"
    hit = " OR ".join(f"regexp_matches(coalesce({k}, ''), {q(rx)}, 'i')" for k in ("prog", "text", "base", "major") if v["cols"].get(k)) if rx else ""
    tag = f"regexp_matches(coalesce(prog, ''), {q(rx)}, 'i')" if rx and v["cols"].get("prog") else "FALSE"
    hit, known = f"({hit})" if hit else "FALSE", f"piid IN ({', '.join(map(q, piids))})" if piids else "FALSE"
    T.db.execute(f"CREATE OR REPLACE TEMP TABLE n AS SELECT piid, usd, {yr} AS y, who, agency, fas, {hit} AS named, {tag} AS tag FROM a WHERE piid <> '' AND ({known}{'' if only else f' OR {hit}'})")
    if not T.rows("SELECT count(*) FROM n")[0][0]:
        T.notes.append(f"Contract awards of {v['at']}: no action names {n}" + (f", and none carries the {len(piids)} numbers from the pages." if piids else ".")); return False
    ref = f"USAspending/contracts_full snapshot {v['at']}"
    late = f"The Defense Department's awards appear about 90 days late, so the newest months of this {v['at']} copy are not complete."
    yrs = [] if only else T.rows("SELECT y, sum(usd), count(*), count(DISTINCT piid), coalesce(sum(usd) FILTER (tag), 0) FROM n WHERE named AND y IS NOT NULL GROUP BY y ORDER BY y")
    if yrs:
        out["signed"] = {int(y): float(g) for y, _, _, _, g in yrs if g}
        out["cards"].append(card(f"{ref} :: {n} by year", f"Contract actions that name {n}, by fiscal year of the action.",
            [{"fact": f"Contract actions naming {n} obligated {usd(s)} in FY{y} (actions: {c:,}, contracts: {k:,}).", "subject": f"{n} contract obligations by name", "period": f"FY{y}", "value": usd(s)} for y, s, c, k, _ in yrs]
            + ([{"fact": f"The program field of the award file says {n} on {usd(g)} of obligations in FY{y}.", "subject": f"{n} obligations by program field", "period": f"FY{y}", "value": usd(g)} for y, _, _, _, g in yrs if g] if any(x[4] for x in yrs) else []),
            [f"This is a floor. Contracts whose text does not name {n} are not in it.", late]))
    # a contract may name the subject once and be about something else: all of its actions are read, and the share that names it is said
    T.db.execute(f"CREATE OR REPLACE TEMP TABLE w AS WITH g AS (SELECT piid, bool_or(named) AS named, count(*) FILTER (named) AS hits FROM n GROUP BY piid) SELECT a.piid, any_value(a.who) AS who, any_value(a.agency) AS agency, sum(a.usd) AS total, min({yr}) AS y0, max({yr}) AS y1, count(*) AS acts, any_value(g.hits) AS hits, any_value(g.named) AS named FROM a JOIN g USING (piid) GROUP BY a.piid")
    for flag in (True, False):
        top = T.rows(f"SELECT piid, who, agency, total, y0, y1, acts, hits FROM w WHERE named = {flag} ORDER BY abs(total) DESC, piid LIMIT 15")
        if not top:
            continue
        many = T.rows(f"SELECT count(*) FROM w WHERE named = {flag}")[0][0]
        out["cards"].append(card(f"{ref} :: " + (f"{n} contracts" + (f" with {top[0][0]}" if only else "") if flag else f"contracts from pages about {n}, with {top[0][0]}"),
            f"{f'Contracts that name {n}' if flag else f'Contracts whose number stood on a page about {n}, and whose own text does not name it'}: {many}. The largest {len(top)}:",
            [{"fact": f"Contract {p} with {w or 'a company not named'} ({g or 'office not named'}): {usd(t)} obligated FY{a} to FY{b}, {c} of {k} actions name {n}.", "subject": f"Contract {p}", "period": f"FY{a} to FY{b}", "value": usd(t)} for p, w, g, t, a, b, k, c in top],
            ["The amount is the whole contract. Where few actions name the subject, part of it is for something else."]))
        out["piids"] += [x[0] for x in top]
    if v["cols"].get("fas"):                                 # the award file names accounts too, all of them for an award, without a split
        rs = T.rows("SELECT array_to_string(list_sort(list_distinct(string_split(trim(regexp_replace(coalesce(fas, ''), '\\s+', '', 'g'), ';'), ';'))), ' + ') k, sum(usd), count(*) FROM n WHERE named GROUP BY k ORDER BY abs(sum(usd)) DESC LIMIT 8")
        none, al = sum(x[1] for x in rs if not x[0]), T.rows("SELECT sum(usd) FROM n WHERE named")[0][0] or 0
        named = [x for x in rs if x[0]]
        out["fas"] = list(dict.fromkeys(a for x in named for a in x[0].split(" + ")))[:8]
        if rs and not only:
            out["cards"].append(card(f"{ref} :: accounts named on {n} contracts", f"The Treasury accounts that the award file names on contract actions naming {n}.",
                [{"fact": f"Contract actions naming {n} for {usd(s)} name account{'s' if '+' in k else ''} {k} (actions: {c:,}).", "subject": f"{n} obligations naming {k}", "period": "all years in the table", "value": usd(s)} for k, s, c in named],
                ["Where several accounts stand together the file gives no split, so no amount may be given to one of them.", f"{usd(none)} of {usd(al)} name no account at all."]))
    ag = [] if only else T.rows("SELECT agency, sum(usd), count(DISTINCT piid) FROM n WHERE named GROUP BY agency ORDER BY abs(sum(usd)) DESC LIMIT 6")
    if ag:
        out["cards"].append(card(f"{ref} :: {n} by buying agency", f"Who signed the contract actions that name {n}.", [{"fact": f"{g or 'An agency not named'} signed contract actions naming {n} for {usd(s)} (contracts: {k:,}).", "subject": f"{n} contract actions signed by {g}", "period": "all years in the table", "value": usd(s)} for g, s, k in ag],
            ["The agency that signs is not always the service that pays or uses it. File C names the account that paid."]))
    return True


def paid(T: Tables, names, out) -> list[str]:
    v = T.view("c", ("accounts/file_c_contracts", "accounts/file_c", "accounts/file_c_award"), PAID, ("piid", "usd"))
    if not v:
        T.notes.append("File C: no table found, so no contract could be followed to its account."); return []
    n, ref = names[0] if names else "the subject", f"USAspending/awardfinancial File C {v['at']}"
    snap = T.snapshots(v); use = [p for x in snap for p in x["use"]]
    only = f" AND period IN ({', '.join(map(q, use))})" if use else ""
    how = f"File C states the year up to a quarter. Used: {', '.join(use)}." + (" The quarters are copies of the year so far, so one is used for each year." if any(x["how"] == "copies" for x in snap) else "") + (" The quarters are slices and were added." if any(x["how"] == "slices" for x in snap) else "") if use else ""
    for x in snap:
        if x["how"] == "unclear":
            T.unsure.append(f"File C FY{x['fy']}: it is not clear whether the quarters are copies or slices ({x['again']:.0%} stand again, {x['same']:.0%} with the same amount). One is used.")
    T.db.execute(f"CREATE OR REPLACE TEMP TABLE p AS SELECT c.piid, usd, {T.year(v)} AS y, coalesce(fa, {TAS}) AS fa, name, named, TRY_CAST(right(period, 2) AS INT) AS pm FROM c JOIN w USING (piid) WHERE usd IS NOT NULL{only}")
    if not T.rows("SELECT count(*) FROM p")[0][0]:
        T.notes.append(f"File C of {v['at']}: none of the contracts is in it. That says nothing about their obligations: File C leaves out most large contracts."); return []
    for flag in (True, False):
        k0, first = T.rows(f"SELECT count(DISTINCT piid), min(piid) FROM p WHERE named = {flag}")[0]
        rs = T.rows(f"SELECT fa, any_value(name), y, sum(usd), count(DISTINCT piid) FROM p WHERE named = {flag} GROUP BY fa, y ORDER BY abs(sum(usd)) DESC LIMIT 40")
        if rs and flag:
            for _, _, y, s, _ in rs:
                out.setdefault("ledger", {})[int(y)] = out.get("ledger", {}).get(int(y), 0) + s
        if rs:
            what = f"contracts that name {n}" if flag else f"contracts from pages about {n}"
            out["cards"].append(card(f"{ref} :: accounts behind {what}, with {first}", f"The Treasury accounts that paid {k0} {what}. File C comes from the agencies' ledgers.",
                [{"fact": f"Account {f} ({m or 'name not given'}) obligated {usd(s)} in FY{y} on {what} (contracts: {k}).", "subject": f"Account {f} on {what}", "period": f"FY{y}", "value": usd(s)} for f, m, y, s, k in sorted(rs, key=lambda x: (str(x[0]), str(x[2])))],
                ["Whole contracts, as in the contract card.", how or "File C has no quarters here."]))
    # the tie: what the contract file says and what the ledger says, contract by contract, for the years both have
    got = T.rows("SELECT count(*), sum(abs(total)), count(*) FILTER (piid IN (SELECT piid FROM p)), sum(abs(total)) FILTER (piid IN (SELECT piid FROM p)) FROM w")[0]
    share = f"File C holds {got[2]} of these {got[0]} contracts, with {100 * (got[3] or 0) / (got[1] or 1):.0f} percent of their dollars. A contract that is missing there was still obligated."
    # an award is compared up to the same month that the File C copy reaches
    mon = "((month(TRY_CAST(date AS DATE)) + 2) % 12 + 1)" if out["_a"].get("date") else "0"
    T.db.execute(f"CREATE OR REPLACE TEMP TABLE d AS SELECT a.piid, {T.year({'cols': out['_a']})} AS y, sum(a.usd) AS s FROM a JOIN (SELECT y, max(pm) pm FROM p GROUP BY y) m ON {T.year({'cols': out['_a']})} = m.y WHERE a.piid IN (SELECT piid FROM p) AND {mon} <= coalesce(m.pm, 12) GROUP BY ALL")
    t = T.rows("""WITH l AS (SELECT piid, y, sum(usd) s FROM p GROUP BY ALL) SELECT piid, count(*), sum(d.s), sum(l.s), string_agg('FY' || y, ', ' ORDER BY y) FILTER (abs(d.s - l.s) > greatest(1000, .01 * abs(d.s)))
        FROM d JOIN l USING (piid, y) GROUP BY piid ORDER BY abs(sum(d.s) - sum(l.s)) DESC, piid""")
    if t:
        gap = [f"Contract {p}: the award file says {usd(a)} and File C says {usd(b)} for the {k} fiscal years both have, a difference of {usd(a - b)}, in {w}." for p, k, a, b, w in t if w]
        out["cards"].append(card(f"{ref} :: contract file against ledger, {n}, with {t[0][0]}", f"{len(t) - len(gap)} of {len(t)} contracts agree within 1 percent in every year both files have.", [{"fact": x} for x in gap[:12]],
            [share, "Both sides stop at the same month of each year.", "A difference is a question, not an error: late awards and orders reported under another number make one too."]))
        out["tie"] = {"compared": len(t), "agree": len(t) - len(gap), "open": gap[:12], "share": share}
    return [r[0] for r in T.rows("SELECT fa FROM p WHERE fa IS NOT NULL GROUP BY fa ORDER BY sum(abs(usd)) DESC LIMIT 6")]


def balance(T: Tables, accounts, names, out) -> None:
    v = T.view("b", ("accounts/file_a_federal_account", "accounts/file_a"), BAL, ("obl",))
    if not v or not (v["cols"].get("fa") or v["cols"].get("tas")):
        T.notes.append("File A: no table found, so the accounts have no balance here."); return
    fa = f"coalesce(fa, {TAS})"
    # File A is a balance: each period holds the year so far, so only the last period of a year may be read
    last = f"SELECT *, {T.year(v)} y, {fa} f, regexp_extract(coalesce(period, ''), 'P?(\\d\\d)$', 1) pd FROM b"
    rs = T.rows(f"WITH x AS ({last}), m AS (SELECT y, max(pd) pd FROM x GROUP BY y) SELECT f, any_value(name), y, sum(res), sum(obl), sum(\"left\") FROM x JOIN m USING (y, pd) WHERE f IN ({', '.join(map(q, accounts))}) GROUP BY f, y ORDER BY f, y")
    out["_bal"] = [(f, int(y), o) for f, _, y, _, o, _ in rs if y and o is not None]
    if rs:
        out["cards"].append(card(f"USAspending/accountbalances File A {v['at']} :: whole accounts behind {names[0] if names else 'the subject'}: {', '.join(accounts)}", "The whole of each account, all programs together. It is the frame, never the cost of one weapon.",
            [{"fact": f"Account {f} ({m or 'name not given'}) obligated {usd(o)} in FY{y} for all its programs" + (f", of {usd(r)} in resources" if r else "") + ".", "subject": f"Whole account {f}", "period": f"FY{y}", "value": usd(o)} for f, m, y, r, o, _ in rs[:36] if o is not None]))


def plan(T: Tables, accounts, names, out) -> None:
    v = T.view("e", ("accounts/file_b_federal_account", "accounts/file_b"), PLAN, ("obl", "act"))
    if not v or not (v["cols"].get("fa") or v["cols"].get("tas")):
        T.notes.append("File B: no table found, so the accounts are not split by program activity."); return
    n, rx = names[0] if names else "the subject", words(names)
    # since FY2026 a row may stand once under each activity key with the same amount: the same money, published again. It counts once
    T.db.execute(f"""CREATE OR REPLACE TEMP TABLE f AS WITH x AS (SELECT *, {T.year(v)} y, coalesce(fa, {TAS}) f, regexp_extract(coalesce(period, ''), 'P?(\\d\\d)$', 1) pd FROM e WHERE {"coalesce(dr, 'D') = 'D'" if v['cols'].get('dr') else 'TRUE'}), m AS (SELECT y, max(pd) pd FROM x GROUP BY y),
        g AS (SELECT x.*, count(*) OVER k c, count(code) OVER k cc, count(park) OVER k cp, min(round(obl, 2)) OVER k lo, max(round(obl, 2)) OVER k hi, row_number() OVER k rn FROM x JOIN m USING (y, pd) WHERE f IN ({', '.join(map(q, accounts))}) WINDOW k AS (PARTITION BY y, tas, fa, coalesce(occ, oc), dr, defc ORDER BY act ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING)),
        h AS (SELECT *, c > 1 AND cc = 0 AND cp = c AND lo = hi AS rep FROM g)
        SELECT f, CASE WHEN rep THEN 'published again under ' || c || ' activity keys, counted once' ELSE act END act, oc, y, sum(obl) s, {f"regexp_matches(coalesce(act, ''), {q(rx)}, 'i')" if rx else 'FALSE'} AS named FROM h WHERE NOT rep OR rn = 1 GROUP BY ALL""")
    rs = T.rows("SELECT f, act, y, sum(s), named FROM f GROUP BY f, act, y, named QUALIFY named OR (y = max(y) OVER () AND row_number() OVER (PARTITION BY f, y ORDER BY sum(s) DESC) <= 4) ORDER BY named DESC, f, y, sum(s) DESC LIMIT 36")
    if rs:
        out["cards"].append(card(f"USAspending/programactivity File B {v['at']} :: program activities of {n} accounts {', '.join(accounts)}", f"How the accounts split by program activity. {'Some activities name ' + n + '.' if rs[0][4] else 'No program activity names ' + n + ', so File B can not give its cost.'}",
            [{"fact": f"Account {f}, program activity {a or 'not named'}: {usd(s)} {'directly ' if v['cols'].get('dr') else ''}obligated in FY{y}.", "subject": f"Account {f} {a}", "period": f"FY{y}", "value": usd(s)} for f, a, y, s, _ in rs if s is not None]))


def sf133(T: Tables, accounts, out) -> None:
    """The SF 133 of the accounts behind the subject, and the same account in File A beside it: two reports of one ledger should agree."""
    if not SF133.exists():
        T.notes.append("SF 133: not on this Mac yet."); return
    src = f"read_parquet({q(SF133)})"
    acc = "lpad(regexp_replace(CAST(agency_code AS VARCHAR), '\\D', '', 'g'), 3, '0') || '-' || lpad(CAST(account_code AS VARCHAR), 4, '0')"
    T.db.execute(f"""CREATE OR REPLACE TEMP TABLE s AS SELECT * FROM (SELECT CAST(fiscal_year AS INT) y, {acc} f, CAST(line_no AS VARCHAR) l, tafs, {', '.join(f'CAST("{m}" AS DOUBLE) m_{m}' for m in MONTHS)} FROM {src}
        WHERE financing LIKE 'NON%' AND coalesce(CAST(allocation_code AS VARCHAR), '') IN ('', '0', '000') AND CAST(line_no AS VARCHAR) IN ('1900', '2500', '2190', '2490', '4190')) WHERE f IN ({', '.join(map(q, accounts))})""")
    last = {y: next((m for m, k in zip(MONTHS, r) if k), None) for y, *r in T.rows(f"SELECT y, {', '.join(f'count(m_{m})' for m in MONTHS)} FROM s GROUP BY y")}
    L = []; own = {}
    for y, m in sorted(last.items()):
        for f, *v in T.rows(f"SELECT f, {', '.join(f'sum(m_{m}) FILTER (l = {q(n)})' for n in ('1900', '2500', '2190', '2490', '4190'))} FROM s WHERE y = {int(y)} GROUP BY f ORDER BY f") if m else []:
            if v[2] is not None:
                own[(f, y)] = v[2]; say = [f"{t} {usd(x)}" for t, x in (("budget authority (line 1900)", v[0]), ("total resources (line 2500)", v[1]), ("unobligated at the end (line 2490)", v[3]), ("net outlays (line 4190)", v[4])) if x is not None]
                L.append({"fact": f"SF 133, account {f}, FY{y} through {m.capitalize()}: new obligations (line 2190) {usd(v[2])}" + (f"; {', '.join(say)}" if say else "") + ".", "subject": f"Whole account {f} on the SF 133", "period": f"FY{y}", "value": usd(v[2])})
    if not L:
        T.notes.append("SF 133: none of the accounts is in it."); return
    out["cards"].append(card(f"SF-133/sf133_lines.parquet :: {', '.join(accounts)}", "Report on Budget Execution of the accounts behind the subject. The whole account, all programs, all its years of money together.", L[-40:],
        ["It is the frame, never the cost of one weapon.", "Read from a public copy of OMB's workbooks, not from OMB's site.", "Money that another agency spends for the account (allocation accounts) is left out."]))
    a = {(f, y): o for f, y, o in out.get("_bal", [])}; both = [(k, own[k], a[k]) for k in own if k in a and last[k[1]] == "sep"]
    gap = [f"Account {f}, FY{y}: SF 133 {usd(x)}, File A {usd(z)}, a difference of {usd(x - z)}." for (f, y), x, z in both if abs(x - z) > max(1e6, .01 * abs(x))]
    if both:
        out["sf_tie"] = {"compared": len(both), "agree": len(both) - len(gap), "open": gap[:10]}
        out["cards"].append(card(f"SF-133/sf133_lines.parquet :: against File A, {', '.join(accounts)}", f"{len(both) - len(gap)} of {len(both)} account years agree within 1 percent between the SF 133 and File A.", [{"fact": g} for g in gap[:10]], ["Allocation accounts and corrections after the year end can make a difference."]))
    try:                                                      # the same check over every account and month, made by kh_why.py: what may not be used of these accounts
        import kh_why
        D = kh_why.doubts(set(accounts))
    except Exception:  # noqa: BLE001
        D = []
    if D: out["cards"].append(card(f"logs/hub-lab/why.json :: SF 133 against File A, {', '.join(accounts)}", "Numbers of these accounts that may not be used before they are confirmed.", [{"fact": d} for d in D[:8]], ["Found by comparing every account and every month that both sources hold."]))


def fetch() -> dict:
    """Once a month. A file that can not be opened, or is smaller in years than the one here, does not replace it."""
    import duckdb
    if SF133.exists() and time.time() - SF133.stat().st_mtime < 25 * 86400:
        return {"ok": True, "text": "It is here and fresh."}
    SF133.parent.mkdir(parents=True, exist_ok=True); t = SF133.with_suffix(".part")
    with urllib.request.urlopen(urllib.request.Request(SF133_URL, headers={"User-Agent": "knowledgehub (private research, one file a month)"}), timeout=120) as r, open(t, "wb") as h:
        while b := r.read(1 << 20):
            h.write(b)
    look = lambda p: duckdb.connect().execute(f"SELECT count(*), min(fiscal_year), max(fiscal_year), count(DISTINCT fiscal_year) FROM read_parquet({q(p)}) WHERE line_no IS NOT NULL").fetchone()
    new = look(t); old = look(SF133) if SF133.exists() else (0, 0, 0, 0)
    if new[0] < 1000 or new[3] < old[3]:
        t.unlink(); return {"ok": False, "text": f"The new file has {new[0]:,} rows for {new[3]} years. It was not taken."}
    t.replace(SF133)
    return {"ok": True, "text": f"SF 133: {new[0]:,} lines, FY{new[1]} to FY{new[2]}."}


def sam(names, out, notes) -> None:
    fs = sorted([f for f in SAM.rglob("*.csv") if "opportunit" in f.name.lower()], key=lambda f: f.stat().st_mtime) if SAM.exists() else []
    rx = words(names)
    if not fs or not rx:
        return notes.append("SAM.gov: no notice file found.") if not fs else None
    P, hit, seen = re.compile(rx, re.I), [], set()
    csv.field_size_limit(10 ** 8)
    with open(fs[-1], encoding="cp1252", errors="replace", newline="") as h:
        for r in csv.DictReader(h):
            g = {re.sub(r"[^a-z]", "", str(k).lower()): v or "" for k, v in r.items() if k}
            t = g.get("title", "")
            if P.search(t) or P.search(g.get("description", "")[:4000]):
                k = (g.get("sol"), t)
                if k not in seen:
                    seen.add(k); hit.append((bool(P.search(t)), g.get("posteddate", "")[:10], g))
    if not hit:
        return notes.append(f"SAM.gov {fs[-1].name}: no notice names {names[0]}.")
    hit.sort(key=lambda x: (x[0], x[1]), reverse=True)
    L = [f"{g.get('posteddate', '')[:10]}: {g.get('type', 'notice')}, \"{' '.join(g.get('title', '').split())[:140]}\", solicitation {g.get('sol') or 'not given'}, {g.get('office') or g.get('subtier') or 'office not given'}" + (f", award {g['awardnumber']}" if g.get("awardnumber") else "") + "." for _, _, g in hit[:20]]
    out["cards"].append(card(f"SAM-gov/{fs[-1].name} :: {names[0]} notices", f"{len(hit)} notices on SAM.gov name {names[0]}. A notice says what was going to be bought. It is not a purchase.", [{"fact": x} for x in L]))


def ask(b: dict) -> dict:
    names = [str(n)[:80] for n in b.get("names") or [] if str(n).strip()][:8]
    piids = [p for p in dict.fromkeys(re.sub("[^A-Z0-9]", "", str(x).upper()) for x in b.get("piids") or []) if re.fullmatch(r"[A-Z0-9]{13}", p)][:60]
    out, t0, only = {"cards": [], "piids": []}, time.time(), bool(b.get("only"))
    T, found, acc = Tables(), False, []
    out["_a"] = {}
    for step in ("awards", "paid", "balance", "plan", "sf133", "sam"):         # one table that can not be read does not stop the others
        try:
            if step == "awards":
                found = awards(T, names, piids, out, only)
            elif step == "paid" and found:
                acc = out["accounts"] = list(dict.fromkeys([*(b.get("accounts") or []), *paid(T, names, out), *out.get("fas", [])]))[:8]
            elif step == "balance" and acc:
                balance(T, acc, names, out)
            elif step == "plan" and acc:
                plan(T, acc, names, out)
            elif step == "sf133" and (acc or b.get("accounts")):
                sf133(T, list(dict.fromkeys([*(b.get("accounts") or []), *acc]))[:8], out)
            elif step == "sam" and not only:
                sam(names, out, T.notes)
        except Exception as e:  # noqa: BLE001
            T.notes.append(f"{step} could not be read: {type(e).__name__}: {e}"[:300])
    out.pop("_a"); out.pop("fas", None); out.pop("_bal", None)
    return {**out, "notes": T.notes, "learned": T.learned, "unsure": T.unsure, "seconds": round(time.time() - t0, 1)}


def look() -> dict:
    T = Tables(); r, proof, quarters = {}, {"state": "none", "why": "no award table", "lines": []}, []
    for n, k, w, need in (("awards", ("contracts",), AWARD, ("piid", "usd")), ("file C", ("accounts/file_c_contracts", "accounts/file_c", "accounts/file_c_award"), PAID, ("piid", "usd")), ("file A", ("accounts/file_a_federal_account", "accounts/file_a"), BAL, ("obl",)), ("file B", ("accounts/file_b_federal_account", "accounts/file_b"), PLAN, ("obl", "act"))):
        try:
            v = T.view("x", k, w, need)
        except Exception as e:  # noqa: BLE001
            v = None; T.notes.append(f"{n}: {type(e).__name__}: {e}"[:200])
        if n == "awards" and v:                              # the views have fixed names, so the proof can run here too
            T.view("a", k, w, need); proof = T.prove(v)
        if n == "file C" and v:
            T.view("c", k, w, need); quarters = T.snapshots(v)
        r[n] = {**v, "missing": [c for c, x in v["cols"].items() if not x]} if v else None
    return {"tables": r, "proof": proof, "quarters": quarters, "learned": list(dict.fromkeys(T.learned)), "unsure": list(dict.fromkeys(T.unsure)), "sf133": SF133.exists() and round((time.time() - SF133.stat().st_mtime) / 86400, 1), "folders": sorted(str(p.relative_to(WARE)) for p in WARE.glob("*/*") if p.is_dir())[:40] if WARE.exists() else [], "sam": [f.name for f in SAM.rglob("*.csv")][:6] if SAM.exists() else [], "notes": T.notes}


if __name__ == "__main__":
    try:
        o = look() if sys.argv[1:] == ["look"] else fetch() if sys.argv[1:] == ["fetch"] else ask(json.load(sys.stdin))
    except Exception as e:  # noqa: BLE001
        o = {"error": f"{type(e).__name__}: {e}"[:400]}
    print("@@KH@@" + json.dumps(o, default=str))
