#!/usr/bin/env python3
"""kh_follow.py - follows a weapon through every file, again and again, and learns which ways lead somewhere. Run with the agent-server venv.
usage: kh_follow.py          {"names": ["F-35"], "accounts": [], "pages": {"N0001920C0009": "a.pdf::page 3"}, "words": ["F135"]} on stdin: one pass
       kh_follow.py patrol   {"subjects": [{"names": ["F-35"], "accounts": []}]} on stdin: reads some more papers, then one pass for the program whose turn it is
       kh_follow.py papers   reads some more papers for contract numbers
       kh_follow.py card F-35     what is known about it, as text for any agent
       kh_follow.py list          every program followed so far

No file gives the money of one weapon. Each file holds a piece and a key that opens the next one:
  paper (SAR, budget book)  contract number      ->  award file   program field, text, company, parent contract, accounts
  award file                contract number      ->  File C       Treasury account, program year, object class, activity
  File C                    account              ->  Files A, B   the whole account that the traced money must fit into
  and back: a contract, a company part or an account found in a table is looked for in the papers.
One pass goes round until a round finds nothing new. Then it audits what it found and writes down what is still open. The next pass starts there.
It does not trust a way because it sounds right. The program field is an answer key for a small part of all contracts: every way is tested on contracts whose
answer is known and that it was not learned from. The table's own columns, alone and in pairs, are tried as ways too, so a new data element is found by the machine.
Grades, never mixed: proven (two different records say it), said (one record says it), supported, candidate (a tested pattern, no record says it), against.
Only proven and said are counted as the weapon's money. A pattern is never used to learn another pattern."""
from __future__ import annotations

import json, os, re, sqlite3, sys, time
from pathlib import Path

import kh_tables as K
from kh_follow_view import low, load, view
from kh_tables import AI, AWARD, BAL, PAID, Tables, card, q, usd, words

BANK = Path(os.environ.get("KH_BANK", AI / "knowledge-bank/DOD-FM-Knowledge-Bank"))
HOME = Path(os.environ.get("KH_FOLLOW", AI / "logs/hub-lab/follow"))
READ = int(os.environ.get("KH_FOLLOW_READ", "480"))           # seconds of reading papers in one patrol
AW = {**AWARD, "psc": ("product_or_service_code",), "uei": ("recipient_uei",), "mod": ("modification_number",)}
PC = {**PAID, "parent": ("parent_award_id_piid", "parent_award_id"), "act": ("program_activity_name",)}
FC = ("accounts/file_c_contracts", "accounts/file_c", "accounts/file_c_award")
NOWAY = re.compile(r"acquisition_program|major_program|program_acronym|piid|_key|transaction_number|modification|url|permalink|link|description|date|year|^fy$|amount|value|obligat|outlay|uri|modified|vintage|snapshot|number_of|phone|zip|address|officer|national_interest|disaster", re.I)
DIRECT = ("field", "text", "ledger", "paper")
SAY = {"field": "the program field", "text": "its own text", "ledger": "the activity name in File C", "paper": "a page about the program", "parent": "the contract it is an order of"}
NUM = re.compile(r"(?<![A-Z0-9-])([A-Z][A-Z0-9]{5})[-\u2010-\u2015 ]?(\d\d)[-\u2010-\u2015 ]?([ACDFGHP])[-\u2010-\u2015 ]?([A-Z0-9]{4})(?![A-Z0-9])")


def keep(p, x):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True); t = p.with_suffix(".tmp"); t.write_text(json.dumps(x, indent=1, ensure_ascii=False, default=str)); t.replace(p)


def sid(names) -> str:
    return re.sub(r"[^a-z0-9]+", "-", names[0].lower()).strip("-")


def rx_of(names) -> str:
    """A short name in one word counts only when it is a long acronym: AMRAAM, not SM."""
    return "|".join(x for x in [words(names), *(rf"\b{re.escape(n)}\b" for n in names if re.fullmatch(r"[A-Z]{5,}", n))] if x)


def nm(r) -> str:
    return f'"{r}"'


def dash(p) -> str:
    return f"{p[:6]}-{p[6:8]}-{p[8]}-{p[9:]}" if re.fullmatch(r"[A-Z0-9]{13}", p) else p


# ---- the papers: every contract number that is printed anywhere, with the words around it. Some files each time, until all are read
def shelf():
    HOME.mkdir(parents=True, exist_ok=True); d = sqlite3.connect(HOME / "papers.db", timeout=30)
    d.executescript("CREATE TABLE IF NOT EXISTS files(path TEXT PRIMARY KEY, size INT, pages INT, at REAL, bad TEXT); CREATE TABLE IF NOT EXISTS hits(piid TEXT, path TEXT, page INT, near TEXT); CREATE TABLE IF NOT EXISTS mentions(path TEXT, token TEXT, n INT); CREATE INDEX IF NOT EXISTS mt ON mentions(token); CREATE INDEX IF NOT EXISTS hp ON hits(piid); CREATE INDEX IF NOT EXISTS hf ON hits(path);")
    return d


def papers(names=(), seconds=READ) -> dict:
    import fitz
    d, t0, rx = shelf(), time.time(), re.compile(rx_of(names) or r"(?!)", re.I)
    had = {p: s for p, s in d.execute("SELECT path, size FROM files")}; todo, seen = [], set()
    for f in BANK.rglob("*.pdf") if BANK.exists() else []:
        rel = f.relative_to(BANK)
        if any(x.startswith((".", "_")) and x != "_raw" for x in rel.parts) or not re.search(r"(?i)sar[_. -]|acquisition-report|budget-just|/gao|gao-|oversight|direction", "/" + str(rel)):
            continue
        n = f.stat().st_size
        if had.get(str(rel)) == n or (f.name, n) in seen:
            continue
        seen.add((f.name, n)); s = str(rel)
        todo.append((not rx.search(f.name.replace("_", " ")), not re.search(r"(?i)sar[_. -]|acquisition-report", s), not re.search(r"(?i)procurement", s), -max([int(y) for y in re.findall(r"(?<!\d)(20\d\d)(?!\d)", s)] or [0]), s, n))
    todo.sort(); done = found = 0
    for *_, s, n in todo:
        if time.time() - t0 > seconds:
            break
        L, bad, pages, M = [], "", 0, {}
        try:
            with fitz.open(BANK / s) as x:
                for i, p in enumerate(x):
                    t = " ".join(p.get_text().split()); pages += 1
                    for w in re.findall(r"\b[A-Z][A-Z/-]{0,5}[- ]?\d{1,3}\b", t):    # which ships, aircraft and missiles a paper speaks of (kh_case.py picks its books by that)
                        w = re.sub(r"[^A-Z0-9]", "", w); M[w] = M.get(w, 0) + 1
                    for m in NUM.finditer(t):
                        if sum(c.isdigit() for c in m[1]) >= 2:
                            L.append(("".join(m.groups()), s, i + 1, f"{t[:140]} ... {t[max(0, m.start() - 220):m.end() + 120]}"))
        except Exception as e:  # noqa: BLE001
            bad = f"{type(e).__name__}: {e}"[:150]
        with d:
            d.execute("DELETE FROM hits WHERE path = ?", (s,)); d.execute("DELETE FROM mentions WHERE path = ?", (s,)); d.executemany("INSERT INTO mentions VALUES (?,?,?)", [(s, w, k) for w, k in M.items() if k >= 3]); d.executemany("INSERT INTO hits VALUES (?,?,?,?)", L); d.execute("INSERT OR REPLACE INTO files VALUES (?,?,?,?,?)", (s, n, pages, time.time(), bad))
        done += 1; found += len(L)
    a = d.execute("SELECT count(*), coalesce(sum(pages), 0), count(nullif(bad, '')) FROM files").fetchone(); h = d.execute("SELECT count(DISTINCT piid) FROM hits").fetchone()[0]
    d.close()
    return {"read": done, "new": found, "files": a[0], "pages": a[1], "bad": a[2], "numbers": h, "waiting": len(todo) - done}


def printed(rx) -> dict:
    """Contract numbers on pages about the subject: its name stands in the file's name, or close to the number."""
    if not rx or not (HOME / "papers.db").exists():
        return {}
    d, P, out = shelf(), re.compile(rx, re.I), {}
    for p, f, n, near in d.execute("SELECT piid, path, page, near FROM hits"):
        if P.search(near) or P.search(Path(f).name.replace("_", " ")):
            out.setdefault(p, []).append(f"{f}::page {n}")
    d.close()
    return out


class Pass:
    def __init__(self, b):
        self.names = [str(n)[:80] for n in b.get("names") or [] if str(n).strip()][:8]; self.id = sid(self.names); self.rx = rx_of(self.names); self.b = b
        self.old = load(HOME / f"{self.id}.json", {}); self.pool = load(HOME / "ways.json", {}); self.T = Tables(); self.db = self.T.db
        self.log, self.finds, self.ways = [], [], {}

    def x(self, sql):
        return self.db.execute(sql).fetchall()

    def open(self) -> dict:
        self.v = v = self.T.view("a", ("contracts",), AW, ("piid", "usd"))
        if not v:
            raise RuntimeError("there is no table of contract awards")
        self.proof = self.T.prove(v)
        if self.proof["state"] == "failed":
            raise RuntimeError("the contract table gets known totals wrong. " + self.proof["text"])
        c = v["cols"]; self.src, self.yr = v["src"], self.T.year(v)
        n = lambda k: f"regexp_replace(upper(CAST(\"{c[k]}\" AS VARCHAR)), '[^A-Z0-9]', '', 'g')" if c.get(k) else "NULL"
        # before 2017 an order had a number like 0001, the same under every contract. Its own name is then contract and order together
        self.k = "CASE WHEN length(piid) >= 13 OR coalesce(parent, '') = '' THEN piid ELSE parent || '/' || piid END"
        self.kraw = self.k.replace("piid", "\0").replace("parent", n("parent")).replace("\0", n("piid"))
        self.real = "coalesce(code, '') NOT IN ('', '0', '00', '000')"
        raw = lambda k: f"CAST({nm(c[k])} AS VARCHAR)" if c.get(k) else "NULL"
        self.rawreal = f"coalesce({raw('code')}, '') NOT IN ('', '0', '00', '000')"; self.rawnamed = "(" + " OR ".join(f"regexp_matches(coalesce({raw(t)}, ''), {q(self.rx)}, 'i')" for t in ("text", "base")) + ")" if self.rx else "FALSE"
        # what the program field knows, small enough to keep
        self.db.execute(f"CREATE OR REPLACE TEMP TABLE z0 AS SELECT {self.k} AS k, code, prog, usd, text, base FROM a WHERE {self.real}")
        self.named = "(" + " OR ".join(f"regexp_matches(coalesce({t}, ''), {q(self.rx)}, 'i')" for t in ("text", "base") if c.get(t)) + ")" if self.rx and (c.get("text") or c.get("base")) else "FALSE"
        L = self.x(f"SELECT code, any_value(prog), count(DISTINCT k), count(DISTINCT k) FILTER ({self.named}), sum(usd), count(*), count(*) FILTER ({self.named}) FROM z0 GROUP BY code")
        given = {str(x) for x in self.b.get("codes") or []}; P = re.compile(self.rx or r"(?!)", re.I)
        self.own = [r[0] for r in L if r[0] in given or P.search(r[1] or "")]
        self.kin = {r[0]: r[1] for r in L if r[0] not in self.own and (r[3] >= 3 and r[3] / r[2] >= .2 or r[3] >= 2 and r[6] / r[5] >= .2)}      # a wider program that the subject is a part of, as a ship in its class
        self.others = "|".join(sorted({w for r in L if r[0] not in self.own and r[0] not in self.kin and re.search(r"\d", r[1] or "") for w in [words([r[1]])] if w}))
        return v

    # ---- round after round: who belongs to it
    def members(self):
        own = f"code IN ({', '.join(map(q, self.own))})" if self.own else "FALSE"; c = self.v["cols"]; self.isown = own
        self.ev: dict = {}
        add = lambda k, w, ref="": self.ev.setdefault(k, {}).setdefault(w, ref)
        for k, f, t in self.x(f"SELECT {self.k}, bool_or({own}), bool_or({self.named}) FROM a WHERE piid <> '' AND ({own} OR {self.named}) GROUP BY 1"):
            if f: add(k, "field")
            if t: add(k, "text")
        self.C = self.T.view("c", FC, PC, ("piid", "usd")); self.use = ""
        if self.C:
            p = [x for y in self.T.snapshots(self.C) for x in y["use"]]; self.use = f" AND period IN ({', '.join(map(q, p))})" if p else ""
            if self.rx and self.C["cols"].get("act"):
                for (k,) in self.x(f"SELECT DISTINCT {self.k} FROM c WHERE regexp_matches(coalesce(act, ''), {q(self.rx)}, 'i')"):
                    add(k, "ledger")
        pages = {k: [str(v)] for k, v in (self.b.get("pages") or {}).items()}
        for k, v in printed(self.rx).items():
            pages.setdefault(k, []).extend(v)
        self.pages = {re.sub("[^A-Z0-9]", "", k.upper()): v for k, v in pages.items()}
        self.lost = []
        if self.pages:                                        # a number from a page counts when the award file has it. A letter O read as a zero is mended when exactly one number fits
            have = {r[0] for r in self.x(f"SELECT DISTINCT piid FROM a WHERE piid IN ({', '.join(map(q, self.pages))})")}
            for p, ref in self.pages.items():
                if p in have:
                    add(p, "paper", ref[0]); continue
                alt = {p[:i] + {"O": "0", "0": "O", "I": "1", "1": "I"}[ch] + p[i + 1:] for i, ch in enumerate(p) if ch in "O0I1"}
                self.lost.append((p, ref[0], alt))
            al = {a for *_, s in self.lost for a in s}; fit = {r[0] for r in self.x(f"SELECT DISTINCT piid FROM a WHERE piid IN ({', '.join(map(q, al))})")} if al else set(); left = []
            for p, ref, s in self.lost:
                g = s & fit
                if len(g) == 1:
                    add(next(iter(g)), "paper", ref); self.log.append(f"{p} on {ref} is {next(iter(g))}: one sign was read wrong.")
                else:
                    left.append((p, ref))
            self.lost = left
        self.learn(); self.wordway()
        for self.rounds in range(1, 6):                       # an order of a contract that is for the subject, then the orders beside it
            n = len(self.ev); self.parents()
            if len(self.ev) == n:
                break
        self.judge()

    def sure(self):
        return [k for k, e in self.ev.items() if "field" in e or "text" in e or "ledger" in e]

    def tmp(self, name, ks):
        self.db.execute(f"CREATE OR REPLACE TEMP TABLE {name} (k VARCHAR)")
        if ks:
            for i in range(0, len(ks), 4000):
                self.db.execute(f"INSERT INTO {name} VALUES " + ", ".join(f"({q(k)})" for k in ks[i:i + 4000]))

    def trust(self, w):
        p = self.pool.get(w) or {"right": 0, "wrong": 0}
        return low(p["right"], p["right"] + p["wrong"]), p["right"] + p["wrong"]

    def parents(self):
        if not self.v["cols"].get("parent"):
            return
        self.tmp("s", self.sure())
        # a parent counts when it is a member itself or when nearly all of its orders with a known answer are for the subject. Three known orders among ten thousand say nothing
        for k, why in self.x(f"""WITH o AS (SELECT DISTINCT {self.k} AS k, parent, piid FROM a WHERE coalesce(parent, '') <> ''), g AS (SELECT parent, count(*) FILTER (k IN (SELECT k FROM s)) h, count(*) FILTER (k IN (SELECT k FROM s) OR k IN (SELECT k FROM z0)) n, count(*) t FROM o GROUP BY parent)
            SELECT o.k, g.parent FROM o JOIN g USING (parent) WHERE (g.h >= 3 AND g.h >= .9 * g.n AND g.h >= .1 * g.t) OR g.parent IN (SELECT k FROM s)"""):
            if "parent" not in self.ev.get(k, {}):
                self.ev.setdefault(k, {})["parent"] = why

    def pull(self, r) -> float:
        """How strongly the values of a column gather around the subject. Only the learning half is asked."""
        return self.x(f"SELECT coalesce(max(l), 0) FROM (SELECT count(*) FILTER (y) * 1.0 / count(*) * ln(1 + count(*) FILTER (y)) l FROM z WHERE part < 2 AND nullif({nm(r)}, '') IS NOT NULL GROUP BY {nm(r)})")[0][0]

    def learn(self):
        """The machine looks for its own ways. Each column of the award file, alone and in pairs, is tried as a sign of the subject.
        Learned on half of the contracts whose answer is known, chosen on a quarter, and judged on the last quarter that nothing was chosen on."""
        self.keys = []; Y = self.sure()
        if len(Y) < 16:
            return self.log.append(f"{len(Y)} contracts say that they are for it. That is too few to learn a pattern from.")
        self.tmp("s", Y); cols = self.T.columns(self.src); use = [r for l, r in cols.items() if not NOWAY.search(l)]
        z = f"(SELECT {self.kraw} AS k, {', '.join(f'CAST({nm(r)} AS VARCHAR) AS {nm(r)}' for r in use)} FROM {self.src} WHERE {self.rawreal} OR {self.rawnamed})"
        self.db.execute(f"CREATE OR REPLACE TEMP TABLE z AS SELECT k, k IN (SELECT k FROM s) AS y, hash(k) % 4 AS part, {', '.join(f'any_value({nm(r)}) AS {nm(r)}' for r in use)} FROM {z} GROUP BY k")
        n = self.x("SELECT count(*) FROM z")[0][0]
        if n - len(Y) < 16:
            return self.log.append("There are no contracts of other programs to tell it apart from.")
        d = self.x("SELECT " + ", ".join(f'approx_count_distinct("{r}")' for r in use) + " FROM z")[0]; use = [r for r, m in zip(use, d) if 2 < m < max(8, .5 * n)]

        def test(g):
            G = ", ".join(map(nm, g)); full = " AND ".join(f"nullif({nm(r)}, '') IS NOT NULL" for r in g)
            return self.x(f"""WITH g AS (SELECT {G}, count(*) FILTER (part < 2) n, count(*) FILTER (part < 2 AND y) h, count(*) FILTER (part = 2) n2, count(*) FILTER (part = 2 AND y) h2, count(*) FILTER (part = 3) n3, count(*) FILTER (part = 3 AND y) h3 FROM z WHERE {full} GROUP BY {G})
                SELECT count(*), coalesce(sum(n2), 0), coalesce(sum(h2), 0), coalesce(sum(n3), 0), coalesce(sum(h3), 0) FROM g WHERE n >= 3 AND h >= .9 * n""")[0]
        one = [(g, test(g)) for g in [(r,) for r in use]]
        near = [r for (r,), _ in sorted((((r,), self.pull(r)) for r in use), key=lambda t: -t[1])[:9]]
        two = [(g, test(g)) for i, a in enumerate(near) for g in [(a, b) for b in near[i + 1:]]]
        good = sorted((x for x in one + two if x[1][0] and x[1][1] >= 4 and low(x[1][2], x[1][1]) >= .7), key=lambda x: (-x[1][2], len(x[0])))
        self.tried = len(one) + len(two)
        for g, (m, _, _, n3, h3) in good[:3]:
            w = " + ".join(g); t = {"right": h3, "wrong": n3 - h3, "tried": self.tried}; self.ways[w] = t
            if n3 < 4 or h3 / n3 < .8:
                t["state"] = "failed its test"; continue
            tr, k = self.trust(w)
            if k >= 20 and tr < .6:
                t["state"] = "resting: it was wrong too often on other programs"; continue
            t["state"] = "used"; self.keys.append(g); G = ", ".join(map(nm, g)); on = " AND ".join(f"CAST(x.{nm(r)} AS VARCHAR) = g.{nm(r)}" for r in g); some = " AND ".join(f"nullif({nm(r)}, '') IS NOT NULL" for r in g)
            got = self.x(f"""WITH g AS (SELECT {G} FROM z WHERE {some} GROUP BY {G} HAVING count(*) FILTER (part < 2) >= 3 AND count(*) FILTER (part < 2 AND y) >= .9 * count(*) FILTER (part < 2)),
                x AS (SELECT {self.kraw} AS k, {G} FROM {self.src}) SELECT DISTINCT x.k FROM x JOIN g ON {on} WHERE x.k NOT IN (SELECT k FROM z0) LIMIT 20000""")
            if len(got) > max(200, 2 * len(Y)):               # it was tested on contracts with a known program only. Among the others it takes everything
                t.update(state="too wide: it fits more than twice as many other contracts", found=len(got)); self.keys.pop(); continue
            t["found"] = len(got); t["say"] = sum(1 for (k,) in got if k in self.ev and "text" in self.ev[k])
            for (k,) in got:
                self.ev.setdefault(k, {})[w] = ""

    def wordway(self):
        """Words that stand in the texts of the subject's contracts, and words that a model proposed. Each is tested on contracts with a known program before it finds anything."""
        if not self.own or not self.v["cols"].get("text"):
            return
        pat = lambda w: r"\b" + re.escape(w) + r"\b"
        ask = [str(w).upper()[:30] for w in self.b.get("words") or [] if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 .-]{2,29}", str(w))][:10]; P = re.compile(self.rx or r"(?!)", re.I)
        mine = [r[0] for r in self.x(f"""SELECT w FROM (SELECT DISTINCT k, unnest(regexp_extract_all(upper(coalesce(text, '') || ' ' || coalesce(base, '')), '[A-Z]+-?[0-9]+[A-Z]*|[A-Z]{{4,}}')) w, {self.isown} AS y FROM z0 WHERE hash(k) % 2 = 0) GROUP BY w HAVING count(*) FILTER (y) >= 4 AND count(*) FILTER (y) >= .8 * count(*) ORDER BY count(*) FILTER (y) DESC LIMIT 25""")]
        self.words = []
        for w in dict.fromkeys([*ask, *mine]):
            if P.search(w) or re.fullmatch(r"(LOT|CLIN|FY|MOD|PR|CY)-?\d+|[A-Z]\d{5}.*", w):
                continue
            # the half that proposed the word does not judge it
            half = "" if w in ask else "AND hash(k) % 2 = 1"
            n, h = self.x(f"SELECT count(*), count(*) FILTER (y) FROM (SELECT k, bool_or({self.isown}) y FROM z0 WHERE regexp_matches(upper(coalesce(text, '') || ' ' || coalesce(base, '')), {q(pat(w))}) {half} GROUP BY k)")[0]
            t = {"word": w, "right": h, "wrong": n - h, "by": "a model" if w in ask else "the texts", "used": n >= 5 and h / n >= .8 and low(h, n) >= .7}
            self.words.append(t)
        for t in [t for t in self.words if t["used"]][:8]:
            got = self.x(f"SELECT DISTINCT {self.k} FROM a WHERE regexp_matches(upper(coalesce(text, '') || ' ' || coalesce(base, '')), {q(pat(t['word']))}) AND {self.k} NOT IN (SELECT k FROM z0) LIMIT 20000")
            t["found"] = len(got)
            if len(got) > max(200, 2 * len(self.ev)):
                t["used"] = False; t["wide"] = True; continue
            for (k,) in got:
                self.ev.setdefault(k, {})[f"word {t['word']}"] = ""

    def judge(self):
        """The money of every contract, then its grade. What speaks against it counts as much as what speaks for it."""
        self.tmp("m", list(self.ev)); oth = f"regexp_matches(coalesce(text, '') || ' ' || coalesce(base, ''), {q(self.others)}, 'i') AND NOT {self.named}" if self.others else "FALSE"
        # a neighbour with the same letters and another number: CVN 80 in the text of a CVN 79 contract
        fam = sorted({m[1] for n in self.names for m in [re.match(r"([A-Za-z][A-Za-z/-]*?)[- ]?\d+[A-Z]?$", n)] if m}); nb = " OR ".join(f"regexp_matches(coalesce(text, ''), {q(chr(92) + 'b' + re.escape(x) + '[- ]?' + chr(92) + 'd')}, 'i')" for x in fam)
        nb = f"(({nb}) AND NOT {self.named})" if nb and self.named != "FALSE" else "FALSE"
        kin = f"code IN ({', '.join(map(q, self.kin))})" if self.kin else "FALSE"; fas = "list_sort(list_distinct([e for e in string_split(regexp_replace(coalesce(fas, ''), '\\s+', '', 'g'), ';') if e <> '']))" if self.v["cols"].get("fas") else "[]::VARCHAR[]"
        self.db.execute(f"CREATE OR REPLACE TEMP TABLE t AS SELECT {self.k} AS k, usd, {self.yr} AS y, who, psc, coalesce(text, '') AS text, TRY_CAST(date AS DATE) AS d, {fas} AS f, ({self.isown} OR {self.named}) AS tag, {self.isown} AS own, {self.real} AND NOT {self.isown} AND NOT {kin} AS alien, {oth} AS other, {nb} AS nb, FALSE AS mute FROM a WHERE {self.k} IN (SELECT k FROM m)")
        # an action like "FUND CLIN 0001" names nobody. On a contract most of whose actions are for the subject, and none for another program, it is the subject's money too
        self.db.execute("CREATE OR REPLACE TEMP TABLE wh AS SELECT k FROM t GROUP BY k HAVING count(*) FILTER (tag) >= .5 * count(*) AND coalesce(sum(abs(usd)) FILTER (alien OR other OR nb), 0) <= .1 * sum(abs(usd))")
        self.db.execute("UPDATE t SET tag = TRUE, mute = TRUE WHERE NOT tag AND NOT alien AND NOT other AND NOT nb AND k IN (SELECT k FROM wh)")
        self.c = {}
        for k, who, s, tag, al, own, ab, ot, y0, y1, n in self.x("SELECT k, any_value(who), sum(usd), coalesce(sum(usd) FILTER (tag), 0), coalesce(sum(abs(usd)) FILTER (alien), 0), coalesce(sum(abs(usd)) FILTER (own), 0), sum(abs(usd)), bool_or(other), min(y), max(y), count(*) FROM t GROUP BY k"):
            e = self.ev[k]; rec = [w for w in ("field", "text", "ledger") if w in e]; pat = [w for w in e if w not in DIRECT]
            g = "against" if al > own and al > .5 * (ab or 1) or (ot and not rec) else "proven" if len(rec) + ("paper" in e) >= 2 else "said" if rec else "supported" if "paper" in e and pat else "candidate"
            self.c[k] = {"who": who or "", "usd": s or 0, "tag": tag, "from": y0, "to": y1, "acts": n, "ev": e, "grade": g}
        was = self.old.get("open") or {}                      # what an earlier pass only suspected: did a record say it since?
        self.later = {w: list(v) for w, v in (self.old.get("later") or {}).items()}; self.tmp("o", list(was)); gone = {r[0] for r in self.x(f"SELECT DISTINCT k FROM z0 WHERE k IN (SELECT k FROM o) AND NOT {self.isown}")}
        for k, w in was.items():
            g = (self.c.get(k) or {}).get("grade") or ("against" if k in gone else "")
            for x in w if g in ("proven", "said", "against") else []:
                self.later.setdefault(x, [0, 0])[g == "against"] += 1
        for x, (y, n) in self.later.items():
            p = self.ways.setdefault(x, {"right": 0, "wrong": 0, "state": "from earlier passes"}); p["right"] += y; p["wrong"] += n; p["later"] = y + n
        self.tmp("g", [k for k, c in self.c.items() if c["grade"] in ("proven", "said")])

    # ---- where the money came from
    def accounts(self):
        self.db.execute("CREATE OR REPLACE TEMP TABLE u AS SELECT row_number() OVER () AS i, t.* FROM t JOIN g USING (k) WHERE tag AND y IS NOT NULL")
        self.db.execute("CREATE OR REPLACE TEMP TABLE l (k VARCHAR, y INT, fa VARCHAR, tas VARCHAR, name VARCHAR, usd DOUBLE)")
        if self.C:
            y = self.T.year(self.C)
            self.db.execute(f"INSERT INTO l SELECT k, y, coalesce(fa, {K.TAS}), any_value(tas), any_value(name), sum(usd) FROM (SELECT {self.k} AS k, {y} AS y, fa, tas, name, usd FROM c WHERE usd IS NOT NULL{self.use}) WHERE k IN (SELECT k FROM g) GROUP BY k, y, coalesce(fa, {K.TAS}), tas")
        # a way from an action without an account to its account, tested on the actions that do name one: hide it, guess it, compare
        self.guess = []
        for name, by, apart in (("the other actions of the same contract", "k", "o.i <> u.i"), ("contracts of the same company for the same kind of thing", "who, psc", "o.k <> u.k"), ("contracts for the same kind of thing", "psc", "o.k <> u.k")):
            join = " AND ".join(f"o.{b} = u.{b}" for b in by.split(", "))
            r = self.x(f"""WITH w AS (SELECT u.i, any_value(u.f) f, any_value(abs(u.usd)) s, o.f AS p, count(*) n FROM u JOIN u o ON {join} AND {apart} AND len(o.f) > 0 WHERE len(u.f) > 0 GROUP BY u.i, o.f QUALIFY row_number() OVER (PARTITION BY u.i ORDER BY n DESC, o.f) = 1)
                SELECT count(*), count(*) FILTER (f = p), sum(s), sum(s) FILTER (f = p) FROM w""")[0]
            self.guess.append({"way": name, "by": by, "apart": apart, "n": r[0], "right": r[1], "money": (r[3] or 0) / r[2] if r[2] else 0, "used": r[0] >= 10 and low(r[1], r[0]) >= .8 and (r[3] or 0) >= .8 * (r[2] or 1)})
        self.db.execute("CREATE OR REPLACE TEMP TABLE h (i BIGINT, f VARCHAR[], way INT)")
        for j, w in enumerate(self.guess):
            if w["used"]:
                join = " AND ".join(f"o.{b} = u.{b}" for b in w["by"].split(", "))
                self.db.execute(f"INSERT INTO h SELECT u.i, o.f, {j} FROM u JOIN u o ON {join} AND len(o.f) > 0 WHERE len(u.f) = 0 AND u.i NOT IN (SELECT i FROM h) GROUP BY u.i, o.f QUALIFY row_number() OVER (PARTITION BY u.i ORDER BY count(*) DESC, o.f) = 1")
        # every dollar stands in one column only: one account named, several named together, a tested guess, or nothing. File C is the second report and stands beside it
        self.year = [dict(zip(("y", "all", "one", "many", "guess", "none", "n"), r)) for r in self.x("""SELECT u.y, sum(usd), coalesce(sum(usd) FILTER (len(u.f) = 1), 0), coalesce(sum(usd) FILTER (len(u.f) > 1), 0), coalesce(sum(usd) FILTER (len(u.f) = 0 AND h.i IS NOT NULL), 0), coalesce(sum(usd) FILTER (len(u.f) = 0 AND h.i IS NULL), 0), count(DISTINCT k) FROM u LEFT JOIN h USING (i) GROUP BY u.y ORDER BY u.y""")]
        led = dict(self.x("SELECT y, sum(usd) FROM l GROUP BY y"))
        for r in self.year:
            r["ledger"] = led.get(r["y"])
        self.acc = {}
        for f, y, s in self.x("SELECT f[1], y, sum(usd) FROM u WHERE len(f) = 1 GROUP BY ALL"):
            self.acc.setdefault(f, {}).setdefault(int(y), {})["award"] = s
        for f, y, s, nm in self.x("SELECT fa, y, sum(usd), any_value(name) FROM l WHERE fa IS NOT NULL AND y IS NOT NULL GROUP BY fa, y"):
            self.acc.setdefault(f, {}).setdefault(int(y), {}).update(ledger=s, name=nm)
        self.sets = self.x("SELECT array_to_string(f, ' + '), sum(usd), count(*) FROM u WHERE len(f) > 1 GROUP BY f ORDER BY abs(sum(usd)) DESC LIMIT 8")

    # ---- the audit: what can not be true, and what is still open
    def find(self, kind, what, ask="", ok=False):
        self.finds.append({"kind": kind, "what": what, "ask": ask})

    def audit(self):
        n = self.names[0]; top = lambda L, m: sorted(L, key=lambda x: -abs(x[1]["usd"]))[:m]
        for k, c in top([(k, c) for k, c in self.c.items() if c["grade"] == "against" and {"paper", "text", "field"} & set(c["ev"])], 5):
            self.find("against", f"Contract {k} ({c['who']}, {usd(c['usd'])}): {' and '.join(SAY.get(w, w) for w in c['ev'])} points to {n}, but its record is about another program.", f"contract {dash(k)} {k}")
        for k, y, f, tas, s in self.x("SELECT k, y, fa, tas, usd FROM l WHERE usd > 1000 AND regexp_matches(coalesce(tas, ''), '-\\d{4}/\\d{4}-') AND (y > CAST(regexp_extract(tas, '-(\\d{4})/(\\d{4})-', 2) AS INT) OR y < CAST(regexp_extract(tas, '-(\\d{4})/(\\d{4})-', 1) AS INT)) ORDER BY usd DESC LIMIT 5"):
            self.find("period", f"Contract {k}: File C shows {usd(s)} in FY{y} on {tas}, outside the years in which that money may be newly obligated. A correction of an older obligation can explain it.", f"{n} upward obligation adjustment expired account {f}")
        try:
            v = self.T.view("b", ("accounts/file_a_federal_account", "accounts/file_a"), BAL, ("obl",)); self.whole = {}
            if v and self.acc:
                fa = f"coalesce(fa, {K.TAS})"; y = self.T.year(v)
                self.whole = {(f, int(yy)): o for f, yy, o in self.x(f"WITH x AS (SELECT {fa} f, {y} y, obl, regexp_extract(coalesce(period, ''), 'P?(\\d\\d)$', 1) pd FROM b), m AS (SELECT y, max(pd) pd FROM x GROUP BY y) SELECT f, y, sum(obl) FROM x JOIN m USING (y, pd) WHERE f IN ({', '.join(map(q, self.acc))}) GROUP BY ALL") if yy and o is not None}
        except Exception as e:  # noqa: BLE001
            self.log.append(f"File A could not be read: {type(e).__name__}"); self.whole = {}
        for f, ys in self.acc.items():
            for y, r in ys.items():
                s, w = max(r.get("award") or 0, r.get("ledger") or 0), self.whole.get((f, y))
                if w and w > 0 and s > w * 1.01 + 1e6:            # File A shows nothing for a trust fund that another office reports (011-8242). Nothing is no limit
                    self.find("too much", f"Account {f}, FY{y}: {usd(s)} was traced to it for {n}, but the whole account obligated only {usd(w)}. One of the links is wrong, or another agency spent it for the account.", f"{n} allocation transfer account {f}")
        for n2, s in self.x("SELECT any_value(text), sum(usd) FROM t WHERE nb AND k IN (SELECT k FROM g) HAVING abs(sum(usd)) > 1000"):
            self.find("neighbour", f"{usd(s)} on contracts for {n} names another one, for example \"{' '.join(n2.split())[:90]}\". It is not counted.", "")
        if self.C and self.v["cols"].get("date"):             # the ledger may lag behind the contract. It can not run ahead of it
            m = f"((month(d) + 2) % 12 + 1)"; pm = f"SELECT {self.k} AS k, {self.T.year(self.C)} AS y, max(TRY_CAST(right(period, 2) AS INT)) pm, min(TRY_CAST(right(period, 2) AS INT)) lo, sum(usd) s FROM c WHERE usd IS NOT NULL{self.use} GROUP BY 1, 2"
            for k, y, s, w, mm in self.x(f"SELECT p.k, p.y, any_value(p.s), sum(t.usd), any_value(p.pm) FROM ({pm}) p JOIN t ON t.k = p.k AND t.y = p.y AND {m} <= p.pm WHERE p.k IN (SELECT k FROM g) GROUP BY 1, 2 HAVING any_value(p.s) > 1.05 * sum(t.usd) + 1e6 ORDER BY any_value(p.s) - sum(t.usd) DESC LIMIT 5"):
                self.find("ledger ahead", f"Contract {k}, FY{y}: File C reports {usd(s)} up to month {mm}, but the contract's own actions up to then are {usd(w)}. {usd(s - w)} has no action behind it, so an account share built on File C is too high.", f"{n} contract {dash(k)} funding fiscal year {y} obligation")
        known = set(self.b.get("accounts") or []) | set(self.old.get("accounts") or {})
        new = sorted(((f, sum(max(r.get("award") or 0, r.get("ledger") or 0, key=abs) for r in ys.values())) for f, ys in self.acc.items() if f not in known), key=lambda x: -abs(x[1]))
        for f, s in new[:4] if known else []:
            self.find("new account", f"Account {f} paid {usd(s)} for {n}. It was not on the list." + (" Agency 011 holds foreign military sales, so this is not Defense's own money." if f.startswith("011") else ""), f"{n} account {f}")
        for r in self.year:
            o = (self.old.get("peak") or {}).get(str(r["y"])) or 0
            if o and r["all"] < .98 * o - 1e6:
                self.find("less", f"FY{r['y']}: {usd(r['all'])} now, {usd(o)} in an earlier pass. A sum of a finished year should not shrink.", "")
        for k, c in top([(k, c) for k, c in self.c.items() if c["grade"] in ("proven", "said") and "paper" not in c["ev"]], 40):
            self.find("no paper", f"No paper that was read prints contract {k} ({c['who']}, {usd(c['usd'])}).", f"contract {dash(k)} {k} {n}")
        for p, ref in self.lost[:6]:
            self.find("not in the file", f"{ref} prints contract {p}. The award file does not have it: it may be older than the file, or read wrong.", f"contract {dash(p)} {n}")
        for k, c in top([(k, c) for k, c in self.c.items() if c["grade"] in ("candidate", "supported")], 12):
            self.find("unproven", f"Contract {k} ({c['who']}, {usd(c['usd'])}) fits {n} by {', '.join(SAY.get(w, w) for w in c['ev'])}. No record says it.", f"contract {dash(k)} {k} {c['who']}")
        w = next((r for r in reversed(self.year) if r["all"] > 0 and (r["none"] + r["many"]) > .2 * r["all"]), None)
        if w:
            self.find("no account", f"FY{w['y']}: {usd(w['none'])} of {usd(w['all'])} names no account at all, and {usd(w['many'])} names several without a split. The split has to come from a paper.", f"{n} contract modification fiscal year {w['y']} funds obligated at time of award appropriation")

    # ---- what leaves here
    def cards(self):
        n, at = self.names[0], self.v["at"]; ref = f"USAspending/contracts_full snapshot {at} :: trace of {n}"; pct = lambda a, b: f"{100 * a / b:.0f} percent" if b else "nothing"; G = {g: [k for k, c in self.c.items() if c["grade"] == g] for g in ("proven", "said", "supported", "candidate", "against")}
        self.count = {g: len(v) for g, v in G.items()}; out = []
        if self.year:
            out.append(card(f"{ref}, year by year", f"{n}, contract actions that carry its program or its name, and how far each dollar could be followed. {len(G['proven'])} contracts are proven by two records, {len(G['said'])} by one.",
                [{"fact": f"FY{r['y']}: {usd(r['all'])} was obligated on {n} contract actions. One account is named for {usd(r['one'])}, several together for {usd(r['many'])}, none for {usd(r['none'] + r['guess'])}.", "subject": f"{n} contract actions, traced", "period": f"FY{r['y']}", "value": usd(r["all"])} for r in self.year],
                [f"{usd(self.x('SELECT coalesce(sum(usd), 0) FROM t WHERE mute AND k IN (SELECT k FROM g)')[0][0])} of it stands in actions that name nobody, on contracts that are for {n}.", "This is a floor. It holds contracts only: pay, fuel and work in government depots are not in it.", "It is money obligated, not the cost of the aircraft or ship, and it can hold foreign partners' money.", *(f"FY{r['y']}: File C reports {usd(r['ledger'])} for these contracts. It is a second report and must not be added." for r in self.year if r["ledger"])][:8]))
        L = []
        for f, ys in sorted(self.acc.items(), key=lambda x: -sum(abs(r.get("award") or r.get("ledger") or 0) for r in x[1].values()))[:10]:
            for y, r in sorted(ys.items()):
                for w, t in (("award", "the award file"), ("ledger", "File C")):
                    if r.get(w):
                        a = self.whole.get((f, y)); L.append({"fact": f"Account {f}, FY{y}: {usd(r[w])} for {n} by {t}" + (f", {100 * r[w] / a:.1f} percent of what the whole account obligated" if a and a > 0 else "") + ".", "subject": f"Account {f} for {n}, {t}", "period": f"FY{y}", "value": usd(r[w])})
        if L:
            out.append(card(f"{ref}, accounts", f"The Treasury accounts behind {n}, where one account could be tied to the money.", L[:40], ["The two files are two reports of the same money. Never add them."] + [f"{usd(s)} names {a} together, without a split ({c} actions)." for a, s, c in self.sets[:4]]))
        g = [w for w in self.guess if w["used"]]; s = sum(r["guess"] for r in self.year)
        if g and s:
            rs = self.x("SELECT array_to_string(h.f, ' + '), sum(u.usd) FROM h JOIN u USING (i) GROUP BY 1 ORDER BY abs(sum(u.usd)) DESC LIMIT 6")
            out.append({"ref": f"{ref}, estimate", "facts": [], "text": f"An estimate, not a record. {usd(s)} of {n} obligations names no account. Tested ways point to:\n" + "\n".join(f"- {a}: {usd(x)}" for a, x in rs) + "\n" + "\n".join(f"Note: judged by {w['way']}: right for {w['right']} of {w['n']} actions whose account is known, {100 * w['money']:.0f} percent of their dollars." for w in g) + "\nNote: actions without an account may differ from those with one, so this must be confirmed by a paper."})
        C = G["supported"] + G["candidate"]
        if C:
            out.append({"ref": f"{ref}, not proven", "facts": [], "text": f"{len(C)} contracts fit {n} and no record says so. They hold {usd(sum(self.c[k]['usd'] for k in C))} and are in no total. The largest:\n" + "\n".join(f"- {k}, {self.c[k]['who']}, {usd(self.c[k]['usd'])}: {', '.join(SAY.get(w, w) for w in self.c[k]['ev'])}" for k in sorted(C, key=lambda k: -abs(self.c[k]["usd"]))[:10])})
        F = [f for f in self.finds if f["kind"] not in ("no paper", "unproven")]
        if F:
            out.append({"ref": f"{ref}, audit", "facts": [], "text": f"What does not fit yet about {n}. Each line is a question, not an error:\n" + "\n".join(f"- {f['what']}" for f in F[:14])})
        return out

    def run(self) -> dict:
        t0 = time.time(); self.open(); self.members(); self.accounts(); self.audit(); self.finds.sort(key=lambda f: f["kind"] in ("no paper", "unproven")); cards = self.cards(); n = self.names[0]
        old = self.old.get("contracts") or {}; now = {k: c for k, c in self.c.items() if c["grade"] in ("proven", "said")}; tot, one = sum(r["all"] for r in self.year), sum(r["one"] for r in self.year)
        fresh = [k for k in now if k not in old]; up = [k for k in now if k in (self.old.get("open") or {})]; asked = self.old.get("asked") or []; again = [f["ask"] for f in self.finds if f["ask"]]
        by = {}
        for f in self.finds:
            if f["ask"] and f["ask"] not in asked: by.setdefault(f["kind"], []).append(f["ask"])
        ask = list(dict.fromkeys(L[i] for i in range(8) for L in by.values() if i < len(L)))[:8]; asked = (asked + ask)[-400:]
        if not ask and again:                                  # every question was asked once. New papers may answer the old ones
            asked, ask = again[:4], again[:4]
        dry = 0 if fresh or up or len(self.pages) != self.old.get("pages") else self.old.get("dry", 0) + 1
        for w, t in self.ways.items():                        # what a way did here counts for every other program. The same test is not counted twice
            p = self.pool.setdefault(w, {"right": 0, "wrong": 0, "by": {}}); p["by"][self.id] = [t["right"], t["wrong"]]; p["right"], p["wrong"] = (sum(x[i] for x in p["by"].values()) for i in (0, 1))
        keep(HOME / "ways.json", self.pool)
        P = {"at": time.time(), "table": self.v["sig"], "contracts": len(now), "new": len(fresh), "up": len(up), "open": self.count["candidate"] + self.count["supported"], "usd": tot, "one": one, "rounds": self.rounds, "seconds": round(time.time() - t0, 1)}
        st = {"id": self.id, "names": self.names, "codes": self.own, "part_of": self.kin, "at": P["at"], "table": P["table"], "dry": dry, "pages": len(self.pages), "passes": (self.old.get("passes") or [])[-30:] + [P], "year": self.year, "peak": {str(r["y"]): max(r["all"], (self.old.get("peak") or {}).get(str(r["y"])) or 0) for r in self.year}, "accounts": {f: {str(y): r for y, r in ys.items()} for f, ys in self.acc.items()},
              "contracts": {k: {"who": c["who"], "usd": c["usd"], "grade": c["grade"], "ev": list(c["ev"])} for k, c in sorted(now.items(), key=lambda x: -abs(x[1]["usd"]))[:4000]}, "open": {k: [w for w in c["ev"] if w not in DIRECT] for k, c in sorted(((k, c) for k, c in self.c.items() if c["grade"] in ("candidate", "supported")), key=lambda x: -abs(x[1]["usd"]))[:4000]},
              "ways": self.ways, "later": self.later, "words": getattr(self, "words", []), "guess": self.guess, "finds": self.finds[:60], "asked": asked, "count": self.count, "cards": [c["text"] for c in cards]}
        keep(HOME / f"{self.id}.json", st)
        best = [f"{w}: right {t['right']} of {t['right'] + t['wrong']}" for w, t in self.ways.items() if t.get("state") == "used"]
        txt = f"{n}, pass {len(st['passes'])}: {len(now)} contracts ({len(fresh)} new, {len(up)} were only suspected before), {P['open']} still unproven. {usd(tot)} followed, {100 * one / tot if tot else 0:.0f} percent of it to one account. {len(self.finds)} open questions." + (f" {self.tried} ways tried, kept: {'; '.join(best)}." if best else "")
        return {"id": self.id, "text": txt, "cards": cards, "asks": ask, "piids": sorted(fresh, key=lambda k: -abs(self.c[k]["usd"]))[:10], "log": self.log[:12], "notes": self.T.notes + self.T.unsure, "ways": self.ways, "words": st["words"], "guess": [{k: v for k, v in g.items() if k not in ("by", "apart")} for g in self.guess], "count": self.count, "finds": self.finds[:30], "seconds": P["seconds"], "dry": dry, "proof": self.proof.get("text", "")}


def go(b) -> dict:
    if not (b.get("names") or [""])[0] or not rx_of([str(n) for n in b["names"]]) and not b.get("codes"):
        return {"error": "a proper name is needed, as F-35 or CVN 79"}
    return Pass(b).run()


def patrol(b) -> dict:
    """Nobody has to ask. Programs come from the missions and from the award file itself: every program that Defense writes into it."""
    subs = [s for s in b.get("subjects") or [] if s.get("names") and rx_of(s["names"])]; have = {sid(s["names"]) for s in subs}; T = Tables(); v = T.view("a", ("contracts",), AW, ("piid", "usd"))
    if not v:
        return {"error": "there is no table of contract awards"}
    if v["cols"].get("code") and v["cols"].get("prog"):
        for c, p, s in T.rows("SELECT code, any_value(prog), sum(usd) s FROM a WHERE coalesce(code, '') NOT IN ('', '0', '00', '000') AND upper(coalesce(prog, '')) NOT IN ('', 'NONE') GROUP BY code ORDER BY s DESC LIMIT 60"):
            if sid([p]) not in have and not any(re.search(rx_of(s2["names"]), p, re.I) for s2 in subs):
                have.add(sid([p])); subs.append({"names": [p], "codes": [c]})
    read = papers([n for s in subs[:3] for n in s["names"]])
    def turn(i):
        st = load(HOME / f"{sid(subs[i]['names'])}.json", {})
        if not st:
            return (0, i)
        rest = st["table"] == v["sig"] and st.get("dry", 0) >= 2 and not read["new"]          # two passes without anything new: it rests until a file changes or a paper brings numbers
        return (2 if rest else 1, st["at"])
    i = min(range(len(subs)), key=turn)
    if turn(i)[0] == 2:
        return {"text": f"All {len(subs)} programs are followed as far as these files go. They rest until something changes.", "papers": read, "rest": True}
    T.db.close(); o = go(subs[i])
    return {**{k: o[k] for k in ("id", "text", "asks", "count", "seconds", "error") if k in o}, "papers": read, "programs": len(subs)}


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["card"]:
        s = load(HOME / f"{sid([' '.join(a[1:]) or 'x'])}.json", {}); print("\n\n".join(s["cards"]) if s else "It was not followed yet."); sys.exit()
    if a[:1] == ["list"]:
        for p in (view(HOME) or {"programs": []})["programs"]:
            print(f"{p['name']}: {p['contracts']} contracts, {usd(p['usd'])}, {p['passes']} passes, {p['open']} unproven")
        sys.exit()
    try:
        o = papers() if a[:1] == ["papers"] else patrol(json.load(sys.stdin)) if a[:1] == ["patrol"] else go(json.load(sys.stdin))
    except Exception as e:  # noqa: BLE001
        o = {"error": f"{type(e).__name__}: {e}"[:400]}
    print("@@KH@@" + json.dumps(o, default=str))
