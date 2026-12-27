#!/usr/bin/env python3
"""kh_ledger.py - the accounting files A, B and C: read, understood, asked, watched. Read only. Run with the agent-server venv.
usage: kh_ledger.py absorb   years that were downloaded one by one and are not in the warehouse become tables beside it
       kh_ledger.py learn    studies the files: what one row is, what changed between years, whether A, B and C agree. Kept until the files change
       kh_ledger.py card     what any agent of the fleet should know before it uses them, as text
       kh_ledger.py ask      {"ask": [{"measure": "obligations", "by": ["program_year"], "where": {"account": ["017-1506"]}, "years": [2025]}], "accounts": ["017-1506"]} on stdin

What the files are.  A: one row for each Treasury account and year, the money it had and what became of it. The SF 133 comes from the same reports.
B: the same obligations by object class, program activity, direct or reimbursable.  C: the part that an award number explains.
A and B are positions at a date, not transactions. Single transactions are only in the award files (kh_tables.py).

A model never writes a query and never adds. It fills in a form. Plain code picks the file, keeps the rules, adds, and says which rules it kept."""
from __future__ import annotations

import csv, io, json, os, re, shutil, statistics, sys, tempfile, time, zipfile
from pathlib import Path

import kh_tables as K
from kh_tables import AI, TAS, Tables, card, q, usd

BANK = Path(os.environ.get("KH_BANK", AI / "knowledge-bank/DOD-FM-Knowledge-Bank"))
DEFENSE = ("017", "021", "057", "097")
SERVICE = {"017": "Navy and Marine Corps", "021": "Army", "057": "Air Force and Space Force", "097": "Defense-wide", "011": "Executive Office of the President, not Defense"}
BASE = {"fa": ("federal_account_symbol",), "tas": ("treasury_account_symbol",), "name": ("federal_account_name", "treasury_account_name"), "fy": ("fiscal_year", "fy"), "period": ("submission_period",), "b0": ("beginning_period_of_availability",), "b1": ("ending_period_of_availability",), "bx": ("availability_type_code",)}
A = {**BASE, "resources": ("total_budgetary_resources",), "appropriated": ("budget_authority_appropriated_amount",), "brought_forward": ("budget_authority_unobligated_balance_brought_forward",), "customer_money": ("spending_authority_from_offsetting_collections_amount",),
     "obligations": ("obligations_incurred",), "unobligated": ("unobligated_balance",), "outlays": ("gross_outlay_amount",), "recoveries": ("deobligations_or_recoveries_or_refunds_from_prior_year",)}
B = {**BASE, "occ": ("object_class_code",), "oc": ("object_class_name",), "code": ("program_activity_code",), "park": ("program_activity_reporting_key",), "act": ("program_activity_name",), "dr": ("direct_or_reimbursable_funding_source",), "defc": ("disaster_emergency_fund_code",),
     "obligations": ("obligations_incurred",), "undelivered": ("obligations_undelivered_orders_unpaid_total",), "unpaid_bills": ("obligations_delivered_orders_unpaid_total",), "outlays": ("gross_outlay_amount_fyb_to_period_end",), "recoveries": ("deobligations_or_recoveries_or_refunds_from_prior_year",)}
C = {**BASE, "piid": ("award_id_piid",), "who": ("recipient_name",), "oc": ("object_class_name",), "award_obligations": ("transaction_obligated_amount",)}
K.MONEY = tuple(dict.fromkeys([*K.MONEY, *(k for d in (A, B, C) for k in d if k not in BASE and k not in ("occ", "oc", "code", "park", "act", "dr", "defc", "piid", "who"))]))
SAYS = {"resources": "all money the account could use", "appropriated": "new money from Congress", "brought_forward": "unobligated money carried in from last year", "customer_money": "money earned from customers", "obligations": "obligations", "unobligated": "not obligated at the end of the period",
        "outlays": "paid out in the year, also for obligations of earlier years", "recoveries": "obligations of earlier years taken back", "undelivered": "ordered and not delivered yet, at the end of the period", "unpaid_bills": "delivered and not paid yet, at the end of the period",
        "award_obligations": "obligations that carry an award number", "rate": "obligations as a share of all resources"}
OF = {"a": ("resources", "appropriated", "brought_forward", "customer_money", "obligations", "unobligated", "outlays", "recoveries", "rate"), "b": ("obligations", "undelivered", "unpaid_bills", "outlays", "recoveries"), "c": ("award_obligations",)}
DIM = {"a": ("year", "account", "service", "program_year", "fund_life"), "b": ("year", "account", "service", "program_year", "fund_life", "object_class", "activity", "funding", "emergency"), "c": ("year", "account", "service", "program_year", "object_class", "company", "contract")}
COL = {"year": "y", "account": "f", "service": "ag", "program_year": "py", "fund_life": "life", "object_class": "oc", "activity": "act", "funding": "dr", "emergency": "defc", "company": "who", "contract": "piid"}
NAME = {"a": ("accounts/file_a", "USAspending/accountbalances File A"), "b": ("accounts/file_b", "USAspending/programactivity File B"), "c": ("accounts/file_c_contracts", "USAspending/awardfinancial File C")}


# ---- years that lie in single downloads
def kind_of(head: list[str]) -> str:
    h = {x.strip().strip('"\ufeff').lower() for x in head}
    if "treasury_account_symbol" not in h:
        return ""                                             # the same data by federal account: a sum of what we have
    if "total_budgetary_resources" in h:
        return "file_a"
    if "transaction_obligated_amount" in h:
        p, f = "award_id_piid" in h, bool(h & {"award_id_fain", "award_id_uri"})
        return "file_c_unlinked" if p and f else "file_c_contracts" if p else "file_c_assistance" if f else ""
    return "file_b" if "object_class_code" in h and "obligations_incurred" in h else ""


def held(kind: str) -> set[int]:
    return {int(m[1]) for r in (K.WARE, K.EXTRA) for d in (r / "accounts" / kind).glob("fiscal_year=*") if (m := re.search(r"=(\d{4})$", d.name)) and any(d.rglob("*.parquet"))}


def waiting() -> dict:
    """{(kind, year): (zip, members, period)}: single downloads whose year no table holds. The latest period wins, then the larger file."""
    out: dict = {}; root = BANK / "_raw/04-Reference-Data/USAspending"
    for z in sorted(root.rglob("*.zip")) if root.exists() else []:
        if time.time() - z.stat().st_mtime < 600:
            continue                                          # maybe still on its way
        try:
            with zipfile.ZipFile(z) as f:
                got: dict = {}
                for i in f.infolist():
                    if not i.filename.lower().endswith(".csv") or i.file_size < 200:
                        continue
                    with f.open(i) as h:
                        r = csv.reader(io.TextIOWrapper(h, encoding="utf-8-sig", errors="replace", newline="")); head = next(r, []); row = next(r, [])
                    k = kind_of(head); low = [x.lower() for x in head]
                    if not k or not row or "submission_period" not in low:
                        continue
                    m = re.match(r"FY ?(\d{4})", row[low.index("submission_period")]); p = max([int(x) for x in re.findall(r"P(\d\d)", z.name + i.filename)] or [0])
                    if m:
                        g = got.setdefault((k, int(m[1])), [[], 0, 0]); g[0].append(i.filename); g[1] = max(g[1], p); g[2] += i.file_size
        except (zipfile.BadZipFile, OSError):
            continue
        for key, (ms, p, n) in got.items():
            if key[1] not in held(key[0]) and (key not in out or (p, n) > out[key][3]):
                out[key] = (z, ms, p, (p, n))
    return out


def absorb() -> dict:
    """Every row is counted twice, once by the reader that writes the table and once by another one. When the counts differ the year is not taken."""
    import duckdb
    done, bad = [], []
    for (kind, fy), (z, ms, p, _) in sorted(waiting().items()):
        tmp = Path(tempfile.mkdtemp(prefix="khl-", dir=K.EXTRA.parent if K.EXTRA.parent.exists() else None))
        try:
            if shutil.disk_usage(tmp).free < 30e9:
                bad.append("Less than 30 GB are free, so nothing more was taken in."); break
            fs, n = [], 0
            with zipfile.ZipFile(z) as f:
                for i, m in enumerate(ms):
                    t = tmp / f"{i}.csv"
                    with f.open(m) as a, open(t, "wb") as b:
                        shutil.copyfileobj(a, b, 1 << 20)
                    fs.append(t)
                    with open(t, encoding="utf-8-sig", errors="replace", newline="") as h:
                        csv.field_size_limit(10 ** 8); n += sum(1 for r in csv.reader(h) if r) - 1
            part = tmp / "part.parquet"; d = duckdb.connect(); d.execute("SET memory_limit='6GB'; SET threads=4")
            d.execute(f"COPY (SELECT * FROM read_csv([{', '.join(map(q, fs))}], all_varchar=true, header=true, union_by_name=true, quote='\"', escape='\"', delim=',', strict_mode=false)) TO {q(part)} (FORMAT parquet)")
            k = d.execute(f"SELECT count(*) FROM read_parquet({q(part)})").fetchone()[0]
            if k != n or not n:
                bad.append(f"{kind} FY{fy}: {n:,} rows in {z.name}, {k:,} came out. Not taken."); continue
            dest = K.EXTRA / "accounts" / kind / f"fiscal_year={fy}"; dest.mkdir(parents=True, exist_ok=True); shutil.move(str(part), dest / "single.parquet"); done.append(f"{kind} FY{fy}: {n:,} rows from {z.name}, through period {p}.")
        except Exception as e:  # noqa: BLE001  (one bad download does not stop the others)
            bad.append(f"{kind} FY{fy}, {z.name}: {type(e).__name__} {e}"[:200])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    return {"ok": not bad, "done": done, "bad": bad, "text": " ".join(done + bad) or "Every downloaded year is in a table."}


# ---- one shape for all three
class Ledger:
    def __init__(self):
        self.T, self.v = Tables(), {}
        for n, want, need in (("a", A, ("obligations", "resources")), ("b", B, ("obligations",)), ("c", C, ("piid", "award_obligations"))):
            try:
                v = self.T.view("raw_" + n, (NAME[n][0],), want, need)
                if v and (v["cols"].get("tas") or v["cols"].get("fa")):
                    self.v[n] = v; getattr(self, "make_" + n)(v)
            except Exception as e:  # noqa: BLE001
                self.v.pop(n, None); self.T.notes.append(f"File {n.upper()} could not be read: {type(e).__name__}: {e}"[:250])

    def common(self, v) -> str:
        """Year, account, service, program year and fund life. The Treasury account symbol writes the years too: 017-2025/2027-1506-000, X means no year."""
        n = lambda c: f"nullif(TRY_CAST(TRY_CAST({c} AS DOUBLE) AS INT), 0)"
        a = "coalesce(regexp_extract(tas, '^\\d+-(\\d{4})', 1), '')"
        b = "coalesce(regexp_extract(tas, '^\\d+-\\d{4}/(\\d{4})', 1), '')"
        py = f"CASE WHEN upper(coalesce(bx, '')) = 'X' OR regexp_matches(coalesce(tas, ''), '-X-') THEN NULL ELSE coalesce({n('b0')}, {n(a)}) END"
        pe = f"coalesce({n('b1')}, {n(b)}, {py})"
        return f"{Tables.year(v)} AS y, coalesce(fa, {TAS}) AS f, left(coalesce(fa, tas), 3) AS ag, tas, name, {py} AS py, {pe} AS pe, CASE WHEN {py} IS NULL THEN 'no-year' WHEN {pe} - {py} < 1 THEN 'one year' ELSE ({pe} - {py} + 1) || ' years' END AS life, TRY_CAST(regexp_extract(coalesce(period, ''), '(\\d\\d)$', 1) AS INT) AS pd"

    def last(self, v, n) -> str:
        """A and B hold the year so far at each period. Only the last one of a year may be read."""
        return f"SELECT * FROM (SELECT *, max(coalesce(pd, 0)) OVER (PARTITION BY y) AS mx FROM (SELECT {self.common(v)}, * EXCLUDE (tas, name) FROM raw_{n})) WHERE coalesce(pd, 0) = mx AND y IS NOT NULL"

    def make_a(self, v):
        self.T.db.execute(f"CREATE OR REPLACE TEMP TABLE a AS {self.last(v, 'a')}")

    def make_b(self, v):
        # from FY2026 one amount may stand under several activity keys: the same money again. It counts once, and its activity is not known
        self.T.db.execute(f"""CREATE OR REPLACE TEMP TABLE b AS WITH x AS ({self.last(v, 'b')}),
            g AS (SELECT *, count(*) OVER k n, count(code) OVER k nc, count(park) OVER k np, min(round(obligations, 2)) OVER k lo, max(round(obligations, 2)) OVER k hi, row_number() OVER k rn FROM x
                  WINDOW k AS (PARTITION BY y, tas, f, coalesce(occ, oc), dr, defc ORDER BY act, park ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING)), h AS (SELECT *, n > 1 AND nc = 0 AND np = n AND lo = hi AS rep FROM g)
            SELECT * REPLACE (CASE WHEN rep THEN NULL ELSE act END AS act) FROM h WHERE NOT rep OR rn = 1""")
        self.copies = self.T.rows(f"SELECT x.y, x.s, b.s FROM (SELECT y, sum(obligations) s FROM ({self.last(v, 'b')}) GROUP BY y) x JOIN (SELECT y, sum(obligations) s FROM b GROUP BY y) b USING (y) WHERE abs(x.s - b.s) > .001 * abs(b.s) ORDER BY 1")

    def make_c(self, v):
        self.T.db.execute("CREATE OR REPLACE VIEW c0 AS SELECT * RENAME (award_obligations AS usd) FROM raw_c")
        old = self.T.st.get("periods") or {}
        if old.get("key") != v["sig"]:                        # copies or slices of the year: kh_tables measures it once for each copy of the file
            self.T.db.execute("CREATE OR REPLACE VIEW c AS SELECT * FROM c0"); self.T.snapshots(v); self.T.db.execute("DROP VIEW c")
        self.use = {y["fy"]: y["use"] for y in self.T.st["periods"]["years"]} if (self.T.st.get("periods") or {}).get("key") == v["sig"] else {}
        ps = [p for u in self.use.values() for p in u]
        self.T.db.execute(f"CREATE OR REPLACE VIEW c AS SELECT {self.common(v)}, * EXCLUDE (tas, name) FROM raw_c" + (f" WHERE period IN ({', '.join(map(q, ps))})" if ps else ""))

    def rows(self, sql):
        return self.T.rows(sql)


# ---- what it learns
def study(L: Ledger) -> dict:
    """Facts about the files themselves, each measured on their rows. ok = False is a finding that somebody has to look at."""
    out, R, D = [], L.rows, ", ".join(map(q, DEFENSE))
    say = lambda what, text, ok=True, short="": out.append({"what": what, "text": text, "ok": bool(ok), "short": short})
    for n in "abc":
        if n not in L.v:
            say(f"File {n.upper()}", f"File {n.upper()} is not here or could not be read.", False); continue
        ys = R(f"SELECT y, count(*), max(pd) FROM {n} GROUP BY y ORDER BY y")
        say(f"File {n.upper()}, years", f"File {n.upper()} holds " + ", ".join(f"FY{y} through period {p or '?'} ({k:,} rows)" for y, k, p in ys) + ".")
        gap = [y for y in range(int(ys[0][0]), int(ys[-1][0]) + 1) if y not in {int(r[0]) for r in ys}]
        if gap:
            say(f"File {n.upper()}, gaps", f"File {n.upper()} has no rows for " + ", ".join(f"FY{y}" for y in gap) + ".", False)
        for c in ("fa", "code", "park", "act", "occ", "dr", "defc", "piid", "who") if n != "a" else ():         # a column that goes empty or fills up from one year to the next: the source changed its shape
            if L.v[n]["cols"].get(c):
                s = R(f"SELECT y, count(*) FILTER ({c} IS NULL OR CAST({c} AS VARCHAR) = '') / count(*)::DOUBLE FROM {n if c != 'act' or n != 'b' else '(SELECT ' + K.Tables.year(L.v['b']) + ' y, act FROM raw_b)'} GROUP BY y ORDER BY y")
                for (y0, a), (y1, b) in zip(s, s[1:]):
                    if abs(b - a) >= .5:
                        say(f"File {n.upper()}, {c}", f"File {n.upper()}: {(A | B | C)[c][0]} is empty on {a:.0%} of the rows in FY{y0} and on {b:.0%} in FY{y1}. The source changed its shape, so the two years can not be compared by it.")
    if "a" in L.v:
        k, d = R("SELECT count(*), count(DISTINCT (y, tas)) FROM a")[0]; say("File A, one row", f"One row of File A is one Treasury account in one year ({d:,} of {k:,} are single)." if d == k else f"File A has {k - d:,} rows more than Treasury accounts and years, so rows are parts and must be added.", d >= .98 * k)
        if L.v["a"]["cols"].get("unobligated"):
            t, g = R("SELECT count(*), count(*) FILTER (abs(resources - obligations - unobligated) <= 1) FROM a WHERE resources IS NOT NULL AND unobligated IS NOT NULL")[0]
            if t:
                say("File A, its own sum", f"Resources less obligations equal the unobligated balance on {g:,} of {t:,} rows.", g >= .98 * t)
        x = R(f"SELECT ag, sum(obligations) FROM a WHERE y = (SELECT max(y) FROM a) AND ag NOT IN ({D}) GROUP BY ag ORDER BY 2 DESC")
        if x:
            say("File A, not all Defense", "File A also holds accounts of " + ", ".join(f"{a} ({SERVICE.get(a, 'another agency')}): {usd(s)}" for a, s in x[:4]) + " in the newest year. They are left out of every Defense total.")
    if "a" in L.v and "b" in L.v:
        t = R(f"SELECT y, sa, sb FROM (SELECT y, sum(obligations) sa FROM a WHERE ag IN ({D}) GROUP BY y) JOIN (SELECT y, sum(obligations) sb FROM b WHERE ag IN ({D}) GROUP BY y) USING (y) ORDER BY y")
        for y, a, b in t:
            say(f"A against B, FY{y}", f"FY{y}: File A says {usd(a)} obligated, File B {usd(b)}, {abs(a - b) / max(abs(a), 1):.2%} apart.", abs(a - b) <= .02 * abs(a))
        for y, raw, b in L.copies:
            say(f"File B, copies in FY{y}", f"FY{y}: File B as published adds up to {usd(raw)}. One amount stands under several activity keys. Counted once it is {usd(b)}.")
        r = R(f"SELECT y, sum(obligations) FILTER (upper(left(dr, 1)) = 'R') / sum(obligations) FROM b WHERE ag IN ({D}) GROUP BY y ORDER BY y DESC LIMIT 1")
        if r and r[0][1]:
            say("Direct and reimbursable", f"{r[0][1]:.0%} of the obligations of FY{r[0][0]} are work for a paying customer. When the customer is another Defense account, both accounts report it, so direct and reimbursable are not added.")
    if "c" in L.v and "b" in L.v:
        for y, c, b in R(f"SELECT y, sc, sb FROM (SELECT y, sum(award_obligations) sc FROM c WHERE ag IN ({D}) GROUP BY y) JOIN (SELECT y, sum(obligations) sb FROM b WHERE ag IN ({D}) GROUP BY y) USING (y) ORDER BY y"):
            say(f"C against B, FY{y}", f"FY{y}: File C explains {c / b if b else 0:.1%} of the obligations by a contract number, read at {', '.join(L.use.get(y, [])) or 'its only period'}. The rest has no number there. It is not missing money.", (c or 0) <= 1.02 * b)
    return {"at": time.time(), "lines": out}


def sums(L: Ledger) -> dict:
    """Known totals of A and B. As with the contracts: a wrong one stops the use."""
    try:
        X = json.loads(Path(os.environ.get("KH_ANCHORS", Path(__file__).resolve().parent / "anchors.json")).read_text()).get("ledger") or []
    except (OSError, ValueError):
        X = []
    got = []
    for x in X:
        if x["file"] in L.v:
            r = L.rows(f"SELECT sum(obligations) FROM {x['file']} WHERE y = {int(x['fy'])} AND ag IN ({', '.join(map(q, DEFENSE))})" + (f" AND upper(left(dr, 1)) = {q(x['dr'])}" if x.get("dr") else ""))[0][0]
            if r is not None:
                got.append({"what": x["what"], "known": x["billion"], "got": round(r / 1e9, 3), "ok": abs(r / 1e9 - x["billion"]) <= .003 * x["billion"]})
    bad = [g for g in got if not g["ok"]]
    return {"state": "none" if not got else "failed" if bad else "proven", "text": f"{len(got) - len(bad)} of {len(got)} known totals of Files A and B come out right." + "".join(f" {g['what']}: known {g['known']} billion, here {g['got']}." for g in bad[:3])}


def know(L: Ledger) -> dict:
    sig = "|".join(f"{n}{v['sig']}" for n, v in sorted(L.v.items())) + str(Path(os.environ.get("KH_ANCHORS", Path(__file__).resolve().parent / "anchors.json")).stat().st_mtime if Path(os.environ.get("KH_ANCHORS", Path(__file__).resolve().parent / "anchors.json")).exists() else "") + "v1"
    old = L.T.st.get("ledger") or {}
    if old.get("sig") != sig:
        s = study(L); was = {x["what"]: x["text"] for x in old.get("lines") or []}
        s.update(sig=sig, proof=sums(L), new=[x["text"] for x in s["lines"] if was and was.get(x["what"]) != x["text"]][:12]); L.T.st["ledger"] = old = s; L.T.keep()
    return old


def brief(k: dict) -> str:
    """What an agent reads before it asks. Rules first, then what the files say about themselves."""
    return "\n".join(["The accounting files. File A: the money of each account and what became of it. File B: the same obligations by object class, activity, direct or reimbursable. File C: the part that carries an award number. A and B are positions at a date, not transactions.",
                      "The name of an account is not a weapon: these files never give the cost of one weapon.", "One year holds money of several program years. A rate that mixes them says little, so ask by program_year.", "Unobligated balances of different years are never added.",
                      *(f"- {x['text']}" for x in (k.get("lines") or []))])


def form_help() -> str:
    return ("measures: " + "; ".join(f"{m} ({SAYS[m]})" for m in SAYS) + "\nby: " + ", ".join(COL) + "\nwhere: any of these with a list of values. account looks like 017-1506. service is one of Navy, Army, Air Force, Defense-wide. funding is D or R. object_class, activity, company take a part of the name.")


# ---- one question
def one(L: Ledger, f: dict) -> dict:
    """A form becomes a sum. What the form gets wrong is said, never guessed at."""
    m = str(f.get("measure", "")).strip().lower(); by = [str(x).strip().lower() for x in f.get("by") or []][:3]; where = {str(k).strip().lower(): v if isinstance(v, list) else [v] for k, v in (f.get("where") or {}).items() if v not in (None, "", [])}
    if m not in SAYS:
        return {"error": f"There is no measure '{m[:40]}'."}
    odd = [x for x in [*by, *where] if x not in COL]
    if odd:
        return {"error": f"The files have no '{odd[0][:40]}'."}
    n = next((n for n in "abc" if n in L.v and m in OF[n] and all(x in DIM[n] for x in [*by, *where])), None)
    if not n:
        return {"error": f"No file gives {m} by {', '.join([*by, *where]) or 'year'}."}
    v, kept, W = L.v[n], [], []
    if any(not L.v[n]["cols"].get({"object_class": "oc", "activity": "act", "funding": "dr", "emergency": "defc", "company": "who", "contract": "piid"}.get(x, "tas")) and not (x in ("account", "service", "year")) for x in [*by, *where]) or (m != "rate" and not v["cols"].get(m)):
        return {"error": f"File {n.upper()} has no column for that here."}
    ys = sorted({int(y) for y in (f.get("years") or []) + where.pop("year", []) if re.fullmatch(r"(19|20)\d\d", str(y))}); have = [r[0] for r in L.rows(f"SELECT DISTINCT y FROM {n} ORDER BY 1")]
    if ys and not set(ys) & set(have):
        return {"error": f"File {n.upper()} holds FY{have[0]} to FY{have[-1]}, not " + ", ".join(f"FY{y}" for y in ys) + "."}
    if ys:
        W.append(f"y IN ({', '.join(map(str, ys))})")
    if "year" not in by:
        by = ["year", *by]; kept.append("Shown year by year. Years are not added: balances would be counted again, and a year holds money of several program years.") if len(ys) != 1 else None
    for k, vs in where.items():
        vs = [str(x)[:80] for x in vs][:12]; c = COL[k]
        if k == "service":
            vs = [a for x in vs for a, s in SERVICE.items() if x == a or (a in DEFENSE and (set(re.findall(r"[a-z]+", x.lower())) - {"force", "corps", "of", "and"}) & set(re.findall(r"[a-z]+", s.lower())))]
        if k == "account":
            vs = [x for x in vs if re.fullmatch(r"\d{3}-\d{4}", x)]
        if k == "funding":
            W.append(f"upper(left(dr, 1)) IN ({', '.join(q(x[:1].upper()) for x in vs)})"); continue
        if k == "program_year":
            vs = [x for x in vs if re.fullmatch(r"(19|20)\d\d", x) or "no" in x.lower()]; W.append("(" + " OR ".join("py IS NULL" if "no" in x.lower() else f"py = {int(x)}" for x in vs or ["0000"]) + ")"); continue
        if not vs:
            return {"error": f"None of the values for {k} can be read."}
        W.append("(" + " OR ".join(f"lower(CAST({c} AS VARCHAR)) LIKE {q('%' + x.lower().replace('%', '') + '%')}" for x in vs) + ")" if k in ("object_class", "activity", "company") else f"CAST({c} AS VARCHAR) IN ({', '.join(q(re.sub('[^A-Z0-9]', '', x.upper()) if k == 'contract' else x) for x in vs)})")
    if "service" not in where and "account" not in where:
        W.append(f"ag IN ({', '.join(map(q, DEFENSE))})"); kept.append("Defense accounts only. The file also holds accounts of another agency.")
    if n == "b" and "funding" not in where and "funding" not in by and v["cols"].get("dr"):
        W.append("upper(left(dr, 1)) = 'D'"); kept.append("Direct obligations only. Work for paying customers stands under funding R and is not added, because the customer may report it too.")
    if n == "a" and m in ("obligations", "resources", "rate", "unobligated"):
        kept.append("Direct and reimbursable together: File A does not split them.")
    if n == "c":
        kept.append("Only obligations with a contract number. File C leaves out most large contracts, so this is a part, never the total.")
    if m in ("unobligated", "undelivered", "unpaid_bills", "resources", "brought_forward"):
        kept.append("A balance at the end of the period.")
    cs = [COL[x] for x in by]; g = ", ".join(cs); val = "100 * sum(obligations) / nullif(sum(resources), 0)" if m == "rate" else f"sum({m})"; top = min(max(int(f.get("top") or 15), 1), 30) if str(f.get("top") or 15).isdigit() else 15
    order = "abs(v) DESC NULLS LAST"; cond = " AND ".join(W) or "TRUE"
    rs = L.rows(f"SELECT {g}, {val} v, count(*) n, any_value(name) nm, max(pd) pd FROM {n} WHERE {cond} GROUP BY {g} QUALIFY row_number() OVER (PARTITION BY y ORDER BY {order}) <= {top} ORDER BY y, {order} LIMIT 60"); full = L.rows(f"SELECT count(*) FROM (SELECT {g} FROM {n} WHERE {cond} GROUP BY {g})")[0][0]
    rs = [r for r in rs if r[-4] is not None]
    if not rs:
        return {"error": f"File {n.upper()} has no rows for that. This is not the same as zero dollars."}
    def label(x, val, nm):
        return f"FY{val}" if x == "year" else f"account {val}" + (f" ({nm})" if nm else "") if x == "account" else SERVICE.get(val, val) if x == "service" else (f"program year {val}" if val else "no-year money") if x == "program_year" else {"D": "direct", "R": "reimbursable"}.get(str(val)[:1].upper(), str(val)) if x == "funding" else f"{x.replace('_', ' ')} {val or 'not named'}"
    lim = [f"{k} {', '.join(map(str, vs[:4]))}" for k, vs in where.items()]; lines = []
    for r in rs:
        *key, x, _, nm, pd = r; what = ", ".join(label(b, k, nm if b == "account" else "") for b, k in zip(by, key) if b != "year"); amount = f"{x:.1f} percent" if m == "rate" else usd(x)
        lines.append({"fact": f"File {n.upper()}, FY{key[by.index('year')]}" + (f" through period {pd}" if pd and pd != 12 else "") + f": {SAYS[m]}" + (f", {what}" if what else "") + (f", for {'; '.join(lim)}" if lim else "") + f": {amount}.", "subject": f"{m} {what} {' '.join(lim)}".strip()[:160], "period": f"FY{key[by.index('year')]}", "value": amount})
    if full > len(rs):
        kept.append(f"{full - len(rs)} smaller lines are not shown.")
    if n == "b" and "activity" in by and any("not named" in x["fact"] for x in lines):
        kept.append("Where an activity is not named, the source gives only a key, or one amount under several keys.")
    ttl = f"{m} by {', '.join(by)}" + (f", {'; '.join(lim)}" if lim else "") + (f", FY{', FY'.join(map(str, ys))}" if ys else "")
    return {"card": card(f"{NAME[n][1]} {v['at']} :: {ttl}", f"{SAYS[m][0].upper()}{SAYS[m][1:]}, added up by plain code from File {n.upper()}.", lines, kept)}


# ---- what stands out
def notice(L: Ledger, accounts: list[str]) -> dict | None:
    """Looks at the accounts as a budget analyst does, without being asked. Each sight is a question, never a verdict."""
    ac = [x for x in accounts if re.fullmatch(r"\d{3}-\d{4}", str(x))][:8]
    if not ac or "a" not in L.v:
        return None
    I, S, asks = f"f IN ({', '.join(map(q, ac))})", [], []
    add = lambda fact, value, period, subject, ask: (S.append({"fact": fact, "value": value, "period": period, "subject": subject}), asks.append(ask))
    y = L.rows(f"SELECT max(y) FROM a WHERE {I}")[0][0]
    if y is None:
        return None
    if L.v["a"]["cols"].get("unobligated"):
        for f, p, e, u, r, pd in L.rows(f"SELECT f, py, pe, sum(unobligated), sum(resources), max(pd) FROM a WHERE {I} AND y = {y} AND pe = {y} GROUP BY f, py, pe HAVING sum(unobligated) > 1e6 AND sum(unobligated) > .02 * sum(resources) ORDER BY 4 DESC LIMIT 4"):
            add(f"Account {f}, money of program year {p}: {usd(u)} was not obligated at period {pd} of FY{y}, the last year in which it can be obligated.", usd(u), f"FY{y}", f"{f} expiring balance", f"{f} program year {p} unobligated balance expiring reprogramming rescission")
    c = {}
    for f, yy, o, r, pd in L.rows(f"SELECT f, y, sum(obligations), sum(resources), max(pd) FROM a WHERE {I} GROUP BY f, y ORDER BY f, y"):
        c.setdefault(f, []).append((yy, o or 0, r or 0, pd))
    for f, h in c.items():
        done = [x for x in h if x[3] in (12, None)]            # an open year is not compared with closed ones
        for (y0, o0, _, _), (y1, o1, _, _) in list(zip(done, done[1:]))[-3:]:
            if o0 > 0 and y1 == y0 + 1 and abs(o1 - o0) > .3 * o0:
                add(f"Account {f}: obligations went from {usd(o0)} in FY{y0} to {usd(o1)} in FY{y1}, {(o1 - o0) / o0:+.0%}.", usd(o1), f"FY{y1}", f"{f} change of obligations", f"account {f} FY{y1} increase decrease procurement supplemental reconciliation")
        rt = [(x[0], x[1] / x[2]) for x in done if x[2] > 0]
        if len(rt) >= 4 and abs(rt[-1][1] - statistics.median(r for _, r in rt[:-1])) > .1:
            add(f"Account {f}: {rt[-1][1]:.0%} of its resources were obligated in FY{rt[-1][0]}. In the years before the middle value was {statistics.median(r for _, r in rt[:-1]):.0%}.", f"{rt[-1][1]:.0%}", f"FY{rt[-1][0]}", f"{f} obligation rate", f"account {f} FY{rt[-1][0]} obligation rate execution delay")
    if "b" in L.v:
        if L.v["b"]["cols"].get("undelivered"):
            for f, p, u in L.rows(f"SELECT f, min(py), sum(undelivered) FROM b WHERE {I} AND y = {y} AND pe < {y} - 2 GROUP BY f HAVING sum(undelivered) > 1e7 ORDER BY 3 DESC LIMIT 3"):
                add(f"Account {f}: {usd(u)} ordered with money that expired before FY{y - 2} was still not delivered in FY{y}. The oldest is of program year {p}.", usd(u), f"FY{y}", f"{f} old undelivered orders", f"{f} unliquidated obligations dormant account review expired")
        for f, yy, sa, sb in L.rows(f"SELECT f, y, sa, sb FROM (SELECT f, y, sum(obligations) sa FROM a WHERE {I} GROUP BY f, y) JOIN (SELECT f, y, sum(obligations) sb FROM b WHERE {I} GROUP BY f, y) USING (f, y) WHERE abs(sa - sb) > greatest(1e6, .01 * abs(sa)) ORDER BY abs(sa - sb) DESC LIMIT 3"):
            add(f"Account {f}, FY{yy}: File A says {usd(sa)} obligated and File B {usd(sb)}, a difference of {usd(sa - sb)}.", usd(sa - sb), f"FY{yy}", f"{f} File A against File B", f"account {f} FY{yy} adjustment reconciliation GTAS")
    if not S:
        return None
    return {"card": card(f"{NAME['a'][1]} {L.v['a']['at']} :: what stands out in {', '.join(ac)}", "What stands out in these accounts. The whole account, all its programs.", S[:12], ["Each line is a question. A lawful reason may stand behind every one of them."]), "asks": asks[:6]}


def ask(b: dict) -> dict:
    t0 = time.time(); L = Ledger(); k = know(L); out = {"cards": [], "notes": list(L.T.notes), "proof": k["proof"], "asks": [], "answers": []}
    if k["proof"]["state"] == "failed":
        out["notes"].append(f"Files A and B get known totals wrong, so none of their sums is used. {k['proof']['text']}"); return {**out, "seconds": round(time.time() - t0, 1)}
    for f in [f for f in b.get("ask") or [] if isinstance(f, dict)][:6]:
        try:
            r = one(L, f)
        except Exception as e:  # noqa: BLE001
            r = {"error": f"{type(e).__name__}: {e}"[:200]}
        out["answers"].append({"ask": f, **({"error": r["error"]} if r.get("error") else {"ref": r["card"]["ref"]})})
        if r.get("card"):
            out["cards"].append(r["card"])
    if b.get("accounts"):
        n = notice(L, b["accounts"])
        if n:
            out["cards"].append(n["card"]); out["asks"] = n["asks"]
    return {**out, "learned": L.T.learned, "unsure": L.T.unsure, "seconds": round(time.time() - t0, 1)}


def learn() -> dict:
    L = Ledger(); k = know(L)
    return {**k, "brief": brief(k), "form": form_help(), "waiting": [f"{a} FY{y}" for a, y in sorted(waiting())], "years": {n: [int(r[0]) for r in L.rows(f"SELECT DISTINCT y FROM {n} ORDER BY 1")] for n in L.v}, "notes": L.T.notes}


if __name__ == "__main__":
    how = sys.argv[1] if len(sys.argv) > 1 else "ask"
    try:
        o = absorb() if how == "absorb" else learn() if how in ("learn", "card") else ask(json.load(sys.stdin))
    except Exception as e:  # noqa: BLE001
        o = {"error": f"{type(e).__name__}: {e}"[:400]}
    print((o.get("error") or o["brief"] + "\n\nTo ask, fill in a form:\n" + o["form"]) if how == "card" else "@@KH@@" + json.dumps(o, default=str))
