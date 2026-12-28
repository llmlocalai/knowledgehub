#!/usr/bin/env python3
"""kh_news.py - the contract announcements of war.gov (every contract of $7.5 million or more, each business day at 5 p.m.) as a fact table. Stdlib only.
usage: kh_news.py new            what was announced since the last look
       kh_news.py back [n]       the next n older days, until July 1, 2014, the first day the site holds
       kh_news.py read           reads all saved pages again (after the reader was changed)
       kh_news.py card F-35      as text, for any agent

Why.  An announcement says on the day of the award what no other public file says at all: which year's money of which appropriation pays, and how much of each. The award file comes later and names accounts without a split.
What is kept apart, because it is mixed up most often:
  announced    the value in the headline          ceiling      the most that may be ordered (maximum, IDIQ, not to exceed, face value with options)
  obligated    what is really booked that day      money        that sum by year and appropriation, each line with its account
  dates        announced, awarded (often earlier), completed, and the day this copy was first taken. The site's own window is kept too
A line whose parts do not add up, or that names no number, says so. Every row keeps its sentence and its page.

The site is asked slowly, under an honest name, and only for pages that its robots.txt leaves open. When it says no, the script stops for a day and says so. It does not go around."""
from __future__ import annotations

import html, json, os, re, sqlite3, sys, time, urllib.error, urllib.request
from pathlib import Path

AI = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA"))
BANK = Path(os.environ.get("KH_BANK", AI / "knowledge-bank/DOD-FM-Knowledge-Bank"))
RAW = BANK / "_raw/04-Reference-Data/War-gov-Contract-Announcements"
DB = Path(os.environ.get("KH_NEWS", AI / "data/reference/news.sqlite"))
SITE = os.environ.get("KH_NEWS_SITE", "https://www.war.gov"); LIST = "/News/Contracts/?Page=%d"
UA = "AI_DATA-knowledge-collector/2.0 (personal research archive)"; REST = float(os.environ.get("KH_REST", "5")); VERSION = 2
DDL = """CREATE TABLE IF NOT EXISTS days(id INTEGER PRIMARY KEY, day TEXT, title TEXT, url TEXT, file TEXT, first_seen TEXT, version INT, awards INT);
CREATE TABLE IF NOT EXISTS awards(id TEXT PRIMARY KEY, day_id INT, announced TEXT, awarded TEXT, unit TEXT, company TEXT, place TEXT, piid TEXT, mod TEXT, parents TEXT, solicitation TEXT, what TEXT, kind TEXT, value REAL, ceiling REAL, shared INT, obligated REAL, none_now INT, completes TEXT, office TEXT, abroad TEXT, is_update INT, checks TEXT, text TEXT, url TEXT);
CREATE TABLE IF NOT EXISTS money(award TEXT, fy0 INT, fy1 INT, appn TEXT, service TEXT, account TEXT, amount REAL, share REAL, expires INT);
CREATE INDEX IF NOT EXISTS n1 ON awards(piid); CREATE INDEX IF NOT EXISTS n2 ON money(award); CREATE INDEX IF NOT EXISTS n3 ON money(account, fy0); CREATE TABLE IF NOT EXISTS state(k TEXT PRIMARY KEY, v TEXT);"""
MON = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
M_ = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?"
PIID = re.compile(r"\b((?:[A-Z]{1,2}\d{4}|W[A-Z0-9]{5}|N[A-Z0-9]{5}|FA\d{4}|SP[A-Z0-9]{4}|H[A-Z0-9]{5}|M\d{5}|[A-Z0-9]{6})-?\d{2}-?(?:[A-Z]|9(?=-?[A-Z]))-?[A-Z0-9]{4})\b")
USD = re.compile(r"\$\s?([\d,]+(?:\.\d+)?)(?:\s?(million|billion|trillion))?", re.I)
SVC = (("space force", "057s"), ("air force", "057"), ("marine corps", "017m"), ("navy", "017"), ("army", "021"), ("defense-wide", "097"), ("defense wide", "097"), ("defensewide", "097"), ("missile defense", "097"), ("special operations", "097"), ("defense", "097"))
ACC = [(r"aircraft procurement", {"017": "1506", "057": "3010", "021": "2031"}), (r"shipbuilding", {"017": "1611", "": "017-1611"}), (r"weapons? procurement|weapons, procurement", {"017": "1507"}), (r"tracked combat|weapons and tracked", {"021": "2033"}), (r"missile procurement", {"021": "2032", "057": "3020"}),
       (r"ammunition", {"017": "1508", "021": "2034", "057": "3011"}), (r"space procurement|procurement,? space", {"057s": "3022", "057": "3022"}), (r"other procurement", {"017": "1810", "021": "2035", "057": "3080"}), (r"research,? (?:and )?development|RDT&E", {"017": "1319", "017m": "1319", "021": "2040", "057": "3600", "057s": "3620", "097": "0400"}),
       (r"operations?,? (?:and|&) maintenance|\bO&M\b", {"017": "1804", "017m": "1106", "021": "2020", "057": "3400", "057s": "3410", "097": "0100"}), (r"military construction|\bMILCON\b", {"017": "1205", "017m": "1205", "021": "2050", "057": "3300", "057s": "3300", "097": "0500"}), (r"working capital|stock fund", {"": "097-4930", "017": "097-4930", "021": "097-4930", "057": "097-4930", "097": "097-4930"}),
       (r"civil (?:construction|works)", {"": "096-3122", "021": "096-3122"}), (r"defense health", {"": "097-0130", "097": "097-0130"}), (r"family housing", {}), (r"procurement,? marine corps|procurement", {"017m": "1109", "097": "0300"})]


def connect():
    DB.parent.mkdir(parents=True, exist_ok=True); c = sqlite3.connect(DB, timeout=30); c.executescript(DDL); c.row_factory = sqlite3.Row; return c


def keep(c, **k):
    with c: c.executemany("INSERT OR REPLACE INTO state VALUES (?, ?)", [(a, json.dumps(v)) for a, v in k.items()])


def state(c) -> dict:
    return {r[0]: json.loads(r[1]) for r in c.execute("SELECT k, v FROM state")}


# ---- the site
class No(Exception):
    """The site does not want this. That is the end of it for today."""


def get(path: str) -> str:
    u = path if path.startswith("http") else SITE + path
    for go in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "text/html"}), timeout=60) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 406, 429, 451): raise No(f"{e.code} for {u}")
            if e.code == 404 or go == 2: raise
        except OSError:
            if go == 2: raise
        time.sleep(20 * (go + 1))
    return ""


def allowed(txt: str, path: str) -> bool:
    """robots.txt with its wildcards, for everyone (*). The longest rule that fits decides."""
    on, best = False, (0, True)
    for l in txt.splitlines():
        k, _, v = l.split("#")[0].partition(":"); k, v = k.strip().lower(), v.strip()
        if k == "user-agent": on = v == "*"
        elif on and k in ("allow", "disallow") and v:
            rx = "".join(".*" if ch == "*" else "$" if ch == "$" and i == len(v) - 1 else re.escape(ch) for i, ch in enumerate(v))
            if re.match(rx, path) and len(v) > best[0]: best = (len(v), k == "allow")
    return best[1]


def ask_leave():
    r = get("/robots.txt"); time.sleep(REST)
    if not (allowed(r, LIST % 2) and allowed(r, "/News/Contracts/Contract/Article/1/contracts-for-x/")): raise No("robots.txt closes the contract pages")


def listing(n: int) -> list[tuple]:
    t = get(LIST % n); out = {}
    for m in re.finditer(r'article-id="(\d+)"\s+article-title="([^"]*)"(.*?)article-url="([^"]+)"', t, re.S):
        out[int(m[1])] = (int(m[1]), html.unescape(m[2]), m[4])
    for m in re.finditer(r'href="([^"]*/Contracts/Contract/Article/(\d+)/([a-z0-9-]*)/?)"', t):
        out.setdefault(int(m[2]), (int(m[2]), m[3].replace("-", " "), m[1] if m[1].startswith("http") else SITE + m[1]))
    return list(out.values())


def day_of(title: str) -> str:
    m = re.search(rf"({M_})\s*(\d{{1,2}}),?\s*(20\d\d)", title, re.I); return f"{m[3]}-{MON[m[1][:3].lower()]:02d}-{int(m[2]):02d}" if m else ""


def take(c, items) -> int:
    n = 0
    for i, title, url in items:
        if c.execute("SELECT 1 FROM days WHERE id = ?", (i,)).fetchone(): continue
        time.sleep(REST); t = get(url); d = day_of(title) or day_of(url.replace("-", " ")); f = RAW / (d[:4] or "undated") / f"{d or 'undated'}_{i}.html"; f.parent.mkdir(parents=True, exist_ok=True)
        b = re.search(r'<div[^>]*class="body"[^>]*>(.*)', t, re.S); f.write_text(f"<!-- {url} -->\n<h1>{html.escape(title)}</h1>\n" + (b[1][:400000] if b else t), encoding="utf-8")
        with c: c.execute("INSERT INTO days VALUES (?, ?, ?, ?, ?, ?, 0, 0)", (i, d, title, url, str(f.relative_to(BANK)), time.strftime("%Y-%m-%dT%H:%M:%S")))
        store(c, i); n += 1
    return n


# ---- one page into rows
def paragraphs(t: str) -> list[str]:
    t = re.split(r'<div[^>]*class="[^"]*(?:tags|share|related|article-footer|media-inline)', t)[0]; P = re.findall(r"<p\b[^>]*>(.*?)</p>|<div\b[^>]*>([^<]{120,}(?:<(?:br|strong|em|b|i|a|span)[^>]*>|</(?:strong|em|b|i|a|span)>|[^<])*)</div>", t, re.S)
    out = []
    for a, b in P:
        for x in re.split(r"(?:<br\s*/?>\s*){2,}", a or b):
            x = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", x)).replace("\xa0", " ").split())
            if x: out.append(re.sub(r"\s+([,.;)])", r"\1", x))
    return out


def dollars(m) -> float:
    return float(m[1].replace(",", "").rstrip(".") or 0) * {"million": 1e6, "billion": 1e9, "trillion": 1e12}.get((m[2] or "").lower(), 1)


def date(s: str) -> str:
    m = re.search(rf"({M_})\s*(?:(\d{{1,2}}),?\s*)?(20\d\d)", s); return f"{m[3]}-{MON[m[1][:3].lower()]:02d}" + (f"-{int(m[2]):02d}" if m[2] else "") if m else ""


def account(appn: str, svc: str) -> str:
    for rx, by in ACC:
        if re.search(rx, appn, re.I):
            a = by.get(svc) or by.get(svc[:3]) or (by.get("") if not svc or "" in by else None); return "" if not a else a if "-" in a else f"{svc[:3]}-{a}"
    return ""


SHORT = [(r"APN(?:-\d+)?", "aircraft procurement (Navy)"), (r"WPN", "weapons procurement (Navy)"), (r"SCN", "shipbuilding and conversion (Navy)"), (r"OPN", "other procurement (Navy)"), (r"PANMC", "ammunition procurement (Navy)"), (r"PMC", "procurement, Marine Corps"), (r"RDT&?EN|RDTE,? ?N", "research and development (Navy)"), (r"O&MN|OMN", "operation and maintenance (Navy)"), (r"O&MMC", "operation and maintenance (Marine Corps)")]


def funds(t: str, unit: str) -> list[dict]:
    """"Fiscal 2025 aircraft procurement (Navy) funds in the amount of $11,180,110": the year, the kind, the service and the sum."""
    for a, b in SHORT: t = re.sub(rf"\b{a}\b(?=(?: \([^)]*\))? funds)", b, t)
    out = []; home = next((s for w, s in SVC if w in unit.lower()), "")
    seg = re.finditer(r"(?:(?P<fy>(?:fiscal(?: year)?s?|FY)\s*(?:20\d\d|\d\d)(?:\s*(?:,|and|through|-|/|to)\s*(?:20\d\d))*)\s+)?(?P<a>[A-Za-z&,'’()\-/. ]{3,140}?)\s*(?:funds?|funding|dollars|appropriations?)\s*(?P<p>\([^)]{2,40}\))?\s*(?:\([^)]*\)\s*)?(?:,? of no fiscal year,?\s*)?(?:in the (?:[\w'’]+ ){0,3}?amounts? of|totaling|of|for|:)?\s*(?P<u>\$\s?[\d,]+(?:\.\d+)?(?:\s?(?:million|billion))?)\s*(?:\((?P<s>\d{1,3}(?:\.\d+)?)%\))?", t, re.I)
    for m in seg:
        w = f"{m['a']} {m['p'] or ''}"; w = re.split(r";|\band\b(?=\s+(?:fiscal|FY|FMS|non-))|(?<![A-Z])\. ", w)[-1]; ys = [int(y) for y in re.findall(r"20\d\d", m["fy"] or "")]; low = w.lower()
        if re.search(r"foreign military|\bFMS\b|non-U\.?S|cooperative|partner|participant|customer|international", w, re.I): kind, svc, acc = "foreign or partner money", "", ""
        else:
            svc = next((s for x, s in SVC if x in low), home); kind = next((k for k in ("aircraft procurement", "shipbuilding and conversion", "weapons procurement", "missile procurement", "ammunition procurement", "space procurement", "other procurement", "research and development", "operation and maintenance", "military construction", "working capital", "defense health") if re.search({"research and development": r"research|RDT&E", "operation and maintenance": r"operations?,? (?:and|&) maint|O&M", "ammunition procurement": "ammunition", "shipbuilding and conversion": "shipbuilding", "working capital": r"working capital|stock fund", "weapons procurement": r"weapons?,? procurement", "space procurement": r"space procurement|procurement,? space"}.get(k, k), w, re.I)), ""); acc = account(w, svc)
            if not kind and not ys: continue
            kind = kind or ("procurement" if "procurement" in low else " ".join(w.split())[-60:])
        out.append({"fy0": min(ys) if ys else None, "fy1": max(ys) if ys else None, "appn": kind, "service": svc, "account": acc, "amount": dollars(USD.search(m["u"])), "share": float(m["s"]) if m["s"] else None, "pos": m.start()})
    if not out:                                               # the kind of money is named and no amount: orders will say it later
        m = re.search(r"(?:Type of appropriation is|using|Annual|with)?\s*(?:fiscal|FY)?\s*((?:20\d\d)(?: through 20\d\d)?)?\s*((?:[A-Za-z&,\-]+ ){0,5}?working capital|operations? and maintenance[A-Za-z, ()]{0,30}?|defense health[a-z ]{0,20}?) funds", t, re.I)
        if m:
            ys = [int(y) for y in re.findall(r"20\d\d", m[1] or "")]; low = t[m.start():m.end() + 30].lower(); svc = next((s for x, s in SVC if x in low), home)
            out.append({"fy0": min(ys) if ys else None, "fy1": max(ys) if ys else None, "appn": "working capital" if "working capital" in m[2].lower() else "defense health" if "health" in m[2].lower() else "operation and maintenance", "service": svc, "account": account(m[2], svc), "amount": None, "share": None, "pos": m.start()})
    return out


def award(t: str, unit: str, day: str) -> list[dict]:
    """One paragraph. Several winners of one contract are several rows that share one ceiling."""
    v = re.search(r"\b(?:is being|has been|have been|was|were|is|are|will be)?\s*(?:awarded|each awarded|added as an awardee)\b|\bwill compete for\b", t)
    if not v or not USD.search(t): return []
    upd = bool(re.match(r"\W*(?:UPDATE|CORRECTION)", t)); head = re.sub(r"^\W*(?:UPDATE|CORRECTION)\W*", "", t[:v.start()]); body = t[v.start():]
    hs = [(m[1], m.start()) for m in PIID.finditer(head)]; W = []
    for part in re.split(r";\s*(?:and\s+)?", head):
        p = PIID.search(part); nm = re.sub(r"^\s*and\s+", "", part.split(",* ")[0] if ",* " in part else re.split(r",\s(?!(?:Inc|LLC|L\.L\.C|Ltd|Corp|LP|LLP|Co|PLLC|JV)\b)", part)[0]).strip(" ,*("); pl = re.sub(r"\([^)]*\)", "", part[len(nm):]).strip(" ,*;")
        if len(nm) > 2: W.append((nm[:120], pl[:80], p[1] if p else "", dollars(USD.search(part)) if USD.search(part) else None))
    W = W or [("", "", "", None)]; ids = [(m[1].replace("-", ""), body[max(0, m.start() - 60):m.start()].lower()) for m in PIID.finditer(body)]; sol = next((i for i, b in ids if re.search(r"solicitation\W*$", b)), ""); own = [x for x in ids if x[0] != sol]
    over = [i for i, b in own if re.search(r"(?:basic ordering agreement|ordering agreement|under (?:a |an |the )?[^.;]{0,40}|against (?:a |an |the )?[^.;]{0,40}|base contract)\W*$", b)]; chg = bool(re.search(r"modif|exercis|adds? scope", body[:900])); rest = [i for i, _ in own if i not in over]
    mod = re.search(r"\(\s*((?:P|A|PZ|ARZ)?\d{3,6}|[A-Z]{1,3}\d{2,5}|[A-Z0-9]{6})\s*\)", re.sub(PIID, "", body)[:900]) if chg else None; main = (rest[0] if chg else rest[-1]) if rest else over[0] if over and (chg or len(over) == 1) else ""; par = [i for i in over if i != main]      # what is changed or ordered is the contract itself. What it hangs on is the parent
    u = USD.search(body); val = dollars(u) if u else 0.0; near_ = body[(u.start() if u else 0):(u.end() if u else 0) + 160]
    roof = re.search(r"\b(?:maximum|estimated|not[- ]to[- ]exceed)\b", body[max(0, (u.start() if u else 0) - 60):(u.start() if u else 0)], re.I) or re.search(r"\b(?:ceiling|not[- ]to[- ]exceed|indefinite[- ]delivery|requirements contract|blanket purchase|shared)\b", near_, re.I); big = [dollars(m) for m in USD.finditer(body) if re.search(r"(?:cumulative|total|combined|potential|overall|ceiling|face)[^.$]{0,70}$", body[max(0, m.start() - 90):m.start()], re.I) and not re.search(r"funds|obligat", body[max(0, m.start() - 60):m.start()], re.I)]
    F = funds(body, unit); none = bool(re.search(r"no (?:additional )?funds (?:are|will be|were|have been)(?: being)?(?: \w+)? ?obligated|no funds (?:are|will|were)|funding will be determined with each order|will be obligated (?:on|at) (?:the )?(?:individual|order|task)", body, re.I)); ob = sum(f["amount"] or 0 for f in F); say = re.search(r"\$\s?([\d,]+(?:\.\d+)?)(?:\s?(million|billion))?\s+(?:is|are|was|were|will be|in [^.]{0,60})?\s*(?:being )?obligated", body, re.I)
    if not ob and say and not none: ob = dollars(say)
    ceil = max([*big, val if roof else 0.0]); aw = re.search(rf"\(\s*(?:This contract was )?Awarded(?: on)? ({M_} ?\d{{1,2}}, ?20\d\d)", t, re.I); end = [date(m[0]) for m in re.finditer(rf"(?:complet|end date|ordering period|through)[^.]{{0,90}}?{M_}\s*(?:\d{{1,2}},?\s*)?20\d\d|{M_}\s*(?:\d{{1,2}},?\s*)?20\d\d,? (?:performance completion|ordering period end|estimated completion)", body)]
    off = re.search(r"(?:\. |^)([^.]*(?:[A-Z]\.[A-Z]\.[^.]*)*?),? is the contracting activity|The contracting activity is (?:the )?(.+?)(?:\.|\(|$)", body); what = re.search(r"\b(?:for|to provide|to exercise|to procure)\b (.{10,260}?)(?:\. |$)", body); types = re.findall(r"firm-fixed-price|cost-plus-[a-z]+-fee|fixed-price-incentive[a-z-]*|indefinite-delivery/indefinite-quantity|time-and-materials|undefinitized|requirements contract|sole[- ]source|multiple[- ]award", body, re.I)
    chk = []
    if F and val and ob > 1.01 * max(val, ceil): chk.append("the money lines give more than the announced value")
    if F and any(f["share"] for f in F) and not 97 <= sum(f["share"] or 0 for f in F) <= 103: chk.append("the shares do not add up to 100")
    if not F and not none and not upd: chk.append("no money line could be read")
    if F and any(not f["account"] and "foreign" not in f["appn"] for f in F): chk.append("an appropriation without a known account")
    if F and not ob and not none: chk.append("the kind of money is named, the amount is not")
    if not main and not any(w[2] for w in W): chk.append("no contract number printed")
    exp = bool(re.search(r"(?<!not )expire at the end", body)); out = []
    for k, (nm, pl, p, own_) in enumerate(W):
        out.append({"announced": day, "awarded": date(aw[1]) if aw else "", "unit": unit, "company": nm, "place": pl, "piid": (p.replace("-", "") or (main if len(W) == 1 else "")), "mod": mod[1] if mod else "", "parents": ",".join(dict.fromkeys(par)), "solicitation": sol, "what": what[1] if what else "", "kind": ", ".join(dict.fromkeys(x.lower() for x in types)), "value": own_ or ((val or None) if k == 0 else None), "ceiling": ceil or None, "shared": int(len(W) > 1), "obligated": (ob or None) if k == 0 else None, "none_now": int(none and not ob), "completes": max([e for e in end if e] or [""]), "office": (off[1] or off[2] or "").strip()[-120:] if off else "", "abroad": ", ".join(dict.fromkeys(re.findall(r"(?:Foreign Military Sales \(|government of )([A-Z][A-Za-z, ]{2,60}?)(?=[);.]| \()", body))) if re.search(r"Foreign Military Sales \(|government of [A-Z]", body) else "", "is_update": int(upd), "checks": "; ".join(chk), "text": t[:6000], "funds": [{**f, "expires": int(exp)} for f in F] if k == 0 else []})
    return out


def store(c, i: int) -> int:
    d = c.execute("SELECT * FROM days WHERE id = ?", (i,)).fetchone(); f = BANK / d["file"]
    if not f.exists(): return 0
    unit, rows = "", []
    for p in paragraphs(f.read_text(encoding="utf-8")):
        if len(p) < 90 and p.upper() == p and re.search(r"[A-Z]{4}", p): unit = p.strip(" :*"); continue
        rows += award(p, unit, d["day"])
    with c:
        c.execute("DELETE FROM money WHERE award IN (SELECT id FROM awards WHERE day_id = ?)", (i,)); c.execute("DELETE FROM awards WHERE day_id = ?", (i,))
        for k, r in enumerate(rows):
            a = f"{i}-{k + 1}"; c.execute(f"INSERT INTO awards VALUES ({', '.join('?' * 25)})", (a, i, *(r[x] for x in "announced awarded unit company place piid mod parents solicitation what kind value ceiling shared obligated none_now completes office abroad is_update checks text".split()), d["url"]))
            c.executemany("INSERT INTO money VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", [(a, m["fy0"], m["fy1"], m["appn"], m["service"], m["account"], m["amount"], m["share"], m["expires"]) for m in r["funds"]])
        c.execute("UPDATE days SET version = ?, awards = ? WHERE id = ?", (VERSION, len(rows), i))
    return len(rows)


# ---- the runs
def run(how: str, n: int = 120) -> dict:
    c = connect(); S = state(c); t0 = time.time(); got = 0; said = ""
    if how == "read":
        for (i,) in c.execute("SELECT id FROM days").fetchall(): store(c, i); got += 1
    elif time.time() - S.get("refused", {}).get("at", 0) < 82800: return {**view(c), "text": f"The site said no ({S['refused']['why']}). The next try is a day later."}
    else:
        try:
            ask_leave()
            if how == "new":
                for p in range(1, 40):
                    L = listing(p); k = take(c, L); got += k
                    if not L or k < len(L): break            # it met a day that it has
                    time.sleep(REST)
                keep(c, looked=time.time())
            elif not S.get("bottom"):
                p = max(1, c.execute("SELECT count(*) FROM days").fetchone()[0] // 10)
                while got < n:
                    L = listing(p)
                    if not L: keep(c, bottom=True); break
                    got += take(c, L[:n - got] if got + len(L) > n else L); p += 1; time.sleep(REST)
                keep(c, back=time.time())
        except No as e:
            keep(c, refused={"at": time.time(), "why": str(e)}); said = f" The site said no: {e}. It is not asked again today."
        except (OSError, ValueError) as e:
            said = f" Stopped: {type(e).__name__}: {e}"[:200]
    for (i,) in c.execute("SELECT id FROM days WHERE version < ?", (VERSION,)).fetchall(): store(c, i)
    v = view(c); c.close(); return {**v, "got": got, "text": f"{got} days taken in. {v['text']}{said}", "seconds": round(time.time() - t0, 1)}


def view(c=None) -> dict:
    if c is None:
        if not DB.exists(): return {"days": 0, "text": "No announcement has been read yet."}
        c = connect()
    d, a, b = c.execute("SELECT count(*), min(nullif(day, '')), max(day) FROM days").fetchone(); w, v, g, o, s = c.execute("SELECT count(*), count(value), sum(checks = ''), sum(obligated), sum(piid <> '') FROM awards").fetchone(); m, k = c.execute("SELECT count(*), sum(account <> '') FROM money").fetchone(); S = state(c)
    return {"days": d, "from": a, "to": b, "first_on_site": "2014-07-01", "awards": w, "clean": g or 0, "with_number": s or 0, "obligated": o or 0, "money": m, "with_account": k or 0, "complete": bool(S.get("bottom")), "refused": S.get("refused") if time.time() - S.get("refused", {}).get("at", 0) < 86400 else None, "looked": S.get("looked"),
            "text": f"Contract announcements: {d:,} days ({a} to {b}), {w:,} awards, {s or 0:,} with a contract number, {m:,} money lines by year and appropriation, {k or 0:,} of them with their account." if d else "No announcement has been read yet."}


def of(names, piids=(), c=None) -> list[dict]:
    """The announcements of one program: its name in the text, or one of its contract numbers."""
    from kh_tables import words as rx
    c = c or connect(); P = re.compile(rx(names) or r"(?!)", re.I); K = set(piids); out = []
    for r in c.execute("SELECT * FROM awards"):
        ids = {r["piid"], *(r["parents"] or "").split(",")} - {""}; by = "name" if P.search(r["text"]) else "number" if ids & K else ""
        if by: out.append({**dict(r), "by": by, "funds": [dict(m) for m in c.execute("SELECT * FROM money WHERE award = ?", (r["id"],))]})
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["card"]:
        R = of([" ".join(a[1:])]); print(f"{len(R)} announcements"); [print(f"- {r['announced']} {r['company']} {r['piid']} {r['mod']}: announced ${(r['value'] or 0) / 1e6:,.1f} million, obligated ${(r['obligated'] or 0) / 1e6:,.1f} million. {r['what'][:120]}") for r in sorted(R, key=lambda r: r["announced"])[-40:]]; sys.exit()
    try: o = run(a[0] if a and a[0] in ("new", "back", "read") else "new", int(a[1]) if len(a) > 1 and a[1].isdigit() else 120)
    except Exception as e: o = {"error": f"{type(e).__name__}: {e}"[:300]}  # noqa: BLE001
    print("@@KH@@" + json.dumps(o))
