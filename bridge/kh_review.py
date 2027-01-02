#!/usr/bin/env python3
"""kh_review.py - who says that a fact is right, when nobody has to ask the owner.

Three readers that fail in different ways:
  code      every number of the fact stands on its page, the copied words stand there, no proven table says otherwise
  a second AI from another family than the writer. It must answer yes or no for each fact. No answer is a no
  a test inside each group: a copy of a true fact with one thing changed (another number of the same page, before for after, must for may).
            It is false for certain and code can not see it. When the second AI lets it through, its other answers in that group count for nothing

A fact that fails is written again once, by the first AI, from what the page says, and read again. What fails twice is left out and says why.
The share of false copies that were caught is the measured strength of the second AI. Below the bar the answers go to the owner again.
What this proves: the page says it. It does not prove that the page is right."""
from __future__ import annotations

import hashlib, json, os, re, time
from pathlib import Path

import kh_identity

LAB = Path(os.environ.get("KH_LAB", Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA")) / "logs/hub-lab"))
BAR, LEAST, GROUP = .9, 20, 8                                  # caught share, after this many false copies, facts in one question
WORDS = dict(zip("one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty ninety".split(), [*range(1, 21), 30, 40, 50, 60, 90]))
SWAP = [("must", "may"), ("shall", "may"), ("may not", "may"), ("cannot", "can"), ("are not", "are"), ("is not", "is"), ("unexpired", "expired"), ("expired", "unexpired"), ("unobligated", "obligated"), ("before", "after"), ("after", "before"), ("at least", "at most"), ("no later than", "no earlier than"),
        ("increased", "decreased"), ("decreased", "increased"), ("increase", "decrease"), ("higher", "lower"), ("lower", "higher"), ("up from", "down from"), ("down from", "up from"), ("more than", "less than"), ("less than", "more than"), ("maximum", "minimum"), ("procurement", "research and development"), ("rdt&e", "procurement"),
        ("requires", "prohibits"), ("requested", "enacted"), ("enacted", "requested"), ("obligated", "disbursed"), ("exempt from", "subject to"), ("required", "forbidden"), ("cites", "does not cite"), ("establishes", "abolishes")]


def norm(t: str) -> str:
    return re.sub(r"[^a-z0-9.%$]+", " ", str(t).lower()).strip()


def raw(t: str) -> list[str]:
    """The numbers of a text as printed. F-35 and CVN-79 are names, no numbers."""
    return [m[0].rstrip(".,") for m in re.finditer(r"(?<![A-Za-z\d.,/])(?<![A-Za-z][-‑–])\d[\d,]*(?:\.\d+)?", str(t))]


def val(x: str) -> str:
    x = x.replace(",", "").lstrip("0") or "0"
    return x.rstrip("0").rstrip(".") if "." in x else x


def nums(t: str) -> set[str]:
    return {val(x) for x in raw(t)}


def there(t: str) -> set[str]:
    """Every number a text holds, in each form a fact may use: FY13 as 2013, five as 5, numbers inside names as well."""
    t = str(t); s = {val(x.rstrip(".,")) for x in re.findall(r"\d[\d,]*(?:\.\d+)?", t)}
    s |= {f"20{m[1]}" if int(m[1]) < 60 else f"19{m[1]}" for m in re.finditer(r"\b(?:FY|CY|PB|BY|TY)\s*['’]?(\d\d)\b", t, re.I)} | {m[1] for m in re.finditer(r"(?:FY|CY|PB|BY|TY)\s*(\d{4})", t, re.I)}
    return s | {str(WORDS[w]) for w in re.findall(r"[a-z]+", t.lower()) if w in WORDS}


def scaled(n: str, have: set[str]) -> bool:
    """$3.35 billion on a page that prints 3,350 million is the same number."""
    try: v = float(n)
    except ValueError: return False
    return any(val(f"{v * k:.6f}") in have for k in (1000, .001))


def known(ref: str, names=()) -> set[str]:
    """Numbers that a fact may hold because its paper is called so."""
    return there(re.sub(r"[_\-]+", " ", str(ref).split("::")[0])) | there(" ".join(names))


RULES = 3                                                      # goes up when code learns to see a new kind of fault: facts accepted before are read again (kh_flows._recheck)
UNIT = {"thousand": r"thousands?|k\b|000\b", "million": r"millions?|mil\b|mm?\b", "billion": r"billions?|bn?\b"}


def unit(f: dict, page: str) -> str:
    """"$61,163 million" from a table in thousands: the number stands there and is wrong by a factor of 1,000. Empty when the unit is on the page."""
    t = f"{f.get('fact', '')} {f.get('value', '')}"; say = lambda u: re.search(rf"(?:\bin (?:\w+ )?|\$ ?|\b(?:TY|BY|CY|FY) ?(?:\d{{4}} ?)?\$? ?|dollars in )(?:{UNIT[u]})", page, re.I)
    for m in re.finditer(r"(?<![A-Za-z][-‑–])(?<![\d.,A-Za-z])(\d[\d,]*(?:\.\d+)?)(?:[ -](thousand|million|billion)\b|(?<=\d)([KMB])\b)", t):
        u = {"k": "thousand", "m": "million", "b": "billion"}.get((m[3] or "").lower(), (m[2] or "").lower()); n = m[1].rstrip(",")
        if m[3] and t[max(0, m.start() - 2):m.start()].strip()[-1:] != "$": continue      # Volume 2B is no amount
        P = [p for p in re.finditer(r"\d[\d,]*(?:\.\d+)?", page) if val(p[0].rstrip(".,")) == val(n)]
        if not P or any(re.match(rf"[\s\-|*]{{0,3}}(?:{UNIT[u]})", page[p.end():p.end() + 12], re.I) for p in P) or say(u): continue
        if re.search(rf"\b{u}s?\b", page, re.I) and not any(say(w) for w in UNIT if w != u): continue      # the page uses the word, and no other unit rules it
        other = next((w for w in UNIT if w != u and say(w)), "")
        if other: return f"The page counts in {other}s, so {n} is not {n} {u}."
        if u != "thousand" and re.fullmatch(r"\d{1,3}(?:,\d{3})+", n): return f"The page does not say that {n} is in {u}s. Whole numbers with a comma are thousands in most budget tables. Leave the unit out, or say that the page does not print it."
    return ""


def code(f: dict, page: str, names=()) -> str:
    """What plain code finds wrong. Empty when it finds nothing."""
    q = norm(f.get("quote", ""))
    if len(q) < 12 or q not in norm(page): return "The copied words do not stand on the page."
    have = there(page) | known(f.get("ref", ""), names); big = re.search(r"\b(?:million|billion|thousand)\b", f.get("fact", "") + str(f.get("value", "")), re.I)
    no = [x for x in dict.fromkeys(raw(f"{f.get('fact', '')} {f.get('value', '')}")) if val(x) not in have and not (big and scaled(val(x), have))]
    if no: return f"The page does not hold the number {', '.join(no[:4])}."
    if w := unit(f, page): return w
    if w := kh_identity.refuse(f): return w                   # it says enacted and its paper is no law, or its paper is not what its name says
    if re.match(r"\s*(?:this|these|those|such|it|they)\b", f.get("fact", ""), re.I): return "Read alone, it does not say what it is about."
    return ""


def false_copy(f: dict, page: str, turn=0) -> str:
    """The same fact with one thing changed, so that it is false and plain code still finds nothing. Empty when there is no safe way."""
    t, out = f["fact"], []
    for a, b in SWAP:
        if re.search(rf"\b{re.escape(a)}\b", t, re.I) and not (a in ("must", "shall", "can", "is", "are") and re.search(rf"\b{a} not\b", t, re.I)):
            out.append(re.sub(rf"\b{re.escape(a)}\b", b, t, count=1, flags=re.I)); break
    head = set(re.findall(r"\b(?:Vol(?:ume)?|Ch(?:apter)?|Part|Annex)\.?\s*(\d+)", t))      # the page does not print its own volume, so nobody could judge that
    mine = [x for x in raw(t) if len(x) > 1 and x not in head]; other = [x for x in dict.fromkeys(raw(page)) if val(x) not in nums(t)]
    for x in sorted(mine, key=lambda x: -len(x)):
        year = re.fullmatch(r"(?:19|20)\d\d", x); same = [y for y in other if (bool(re.fullmatch(r"(?:19|20)\d\d", y)) == bool(year)) and ("." in y) == ("." in x) and abs(len(y) - len(x)) <= (0 if year else 1)]
        if same: out.append(re.sub(rf"(?<![\d.,]){re.escape(x)}(?![\d]|[.,]\d)", same[int(hashlib.md5(t.encode()).hexdigest(), 16) % len(same)], t, count=1)); break
    out = [o for o in out if o != t]
    return out[turn % len(out)] if out else ""


ASK = ("You check facts against the page they were taken from. Another AI wrote them. Some are wrong on purpose. For each fact answer true only when the page itself says all of it: the right subject, number, unit, year and kind of amount, "
       "with no condition lost and nothing added. A number that stands on the page but belongs to another row, year or item makes the fact false. must and may are not the same, before and after are not the same. "
       'Reply with JSON only, one entry for every fact: {"verdicts": [{"id": "N1", "ok": true, "why": ""}]}. Give a short reason in why when ok is false.')
AGAIN = ("You repair facts taken from a page. A checker refused them. For each one write what the page really says, changing as little as you can: correct what is wrong, take out what the page does not say, keep every condition. It is read alone, so name what it is about. "
         'Copy the exact words that prove it, in one piece, from the page. If the page says nothing of the kind, set drop to true. Reply with JSON only: {"facts": [{"id": "N1", "fact": "...", "value": "...", "quote": "copied exactly", "drop": false}]}.')


def groups(fs: list[dict], page: dict, room=16000) -> list[list[dict]]:
    """Facts of one page together, eight at most, so that the reader has the page before it and each fact gets an answer."""
    out, now, size, last = [], [], 0, None
    for f in sorted(fs, key=lambda f: f["ref"]):
        n = 0 if f["ref"] == last else len(page.get(f["ref"], ""))
        if now and (len(now) >= GROUP or size + n > room): out.append(now); now, size, n = [], 0, len(page.get(f["ref"], ""))
        now.append(f); size += n; last = f["ref"]
    return out + ([now] if now else [])


def sheet(items: list[tuple[str, dict, str]], page: dict, why=None) -> list[str]:
    """One part for each page: its text, then the facts to judge."""
    by = {}
    for i, f, t in items: by.setdefault(f["ref"], []).append((i, f, t))
    return [f"Page {r}:\n{page.get(r, '')[:24000]}\n\nFacts:\n" + "\n".join(f"{i}: {t}" + (f"\n   refused because: {why[i]}" if why else "") for i, f, t in fs) for r, fs in by.items()]


def judge(fs: list[dict], page: dict, ask, book: dict, turn=0, names=()) -> dict[int, tuple[bool, str]]:
    """The second AI on one group. ask(parts) gives back the parsed replies. The answers count only when it refuses the false copies hidden among them."""
    lies = [(f, x) for f in fs for x in [false_copy(f, page.get(f["ref"], ""), turn)] if x and not code({**f, "fact": x, "value": ""}, page.get(f["ref"], ""), names)]; lies.sort(key=lambda p: hashlib.md5(f"{turn}{p[1]}".encode()).hexdigest()); lies = lies[:max(1, len(fs) // 4)]
    items = [(f, f["fact"], False) for f in fs] + [(f, x, True) for f, x in lies]; items.sort(key=lambda p: hashlib.md5(f"{turn}{p[1]}".encode()).hexdigest())
    tag = {f"N{n + 1}": p for n, p in enumerate(items)}; got = {}
    for r in ask(sheet([(i, f, t) for i, (f, t, _) in tag.items()], page)):
        for v in (r.get("verdicts") if isinstance(r, dict) else r) or []:
            if isinstance(v, dict): got[str(v.get("id"))] = (v.get("ok") is True, str(v.get("why") or "")[:240])
    missed = [t for i, (f, t, lie) in tag.items() if lie and got.get(i, (False,))[0]]; book["false"] += len(lies); book["caught"] += len(lies) - len(missed)
    if missed: book.setdefault("missed", []).extend(missed)
    if missed and turn < 1:                                    # it was not careful here. Smaller groups and other false copies
        h = (len(fs) + 1) // 2; return {**judge(fs[:h], page, ask, book, 1, names), **(judge(fs[h:], page, ask, book, 1, names) if fs[h:] else {})}
    if missed: return {id(f): (False, "The second AI let a false copy through in this group, so its yes does not count.") for f in fs}
    return {id(f): got.get(i, (False, "The second AI gave no answer.")) for i, (f, t, lie) in tag.items() if not lie}


def review(fs: list[dict], page: dict, ask, fix, names=(), say=lambda t: None, saved=lambda: None, rule=None, clash=()) -> dict:
    """Every fact gets ok, why and a review record. ask and fix are the two AIs. rule(f, page) may refuse for a reason of its own field."""
    book = {"n": len(fs), "yes": 0, "no": 0, "again": 0, "false": 0, "caught": 0, "code": 0}
    def test(some, last):
        left, bad = [], []
        for f in some:
            why = code(f, page.get(f["ref"], ""), names) or (rule and rule(f, page.get(f["ref"], ""))) or (f["id"] in clash and "A table that proves itself gives another number.") or ""
            if why: book["code"] += 1; bad.append((f, "code", why))
            else: left.append(f)
        for g in groups(left, page):
            v = judge(g, page, ask, book, names=names)
            for f in g:
                y, why = v.get(id(f), (False, "The second AI gave no answer."))
                if y: f.update(ok=True, why="", review={"by": "code and a second AI", "at": time.time(), **({"was": f["was"]} if f.get("was") else {})}); book["yes"] += 1
                else: bad.append((f, "second", why or "The second AI says the page does not state this."))
            saved()
        if last:
            for f, by, why in bad: f.update(ok=False, why=why, review={"by": by, "at": time.time()}); book["no"] += 1
            saved()
        return bad
    bad = test(fs, False); say(f"{book['yes']} of {len(fs)} facts passed code and the second AI. {len(bad)} did not and are written again from their page.")
    ready, done = [], []
    for g in groups([f for f, _, _ in bad], page):
        why = {id(f): w for f, _, w in bad}; tag = {f"N{n + 1}": f for n, f in enumerate(g)}; new = {}
        for r in fix(sheet([(i, f, f"{f['fact']}\n   value: {f.get('value', '')}\n   quote: \"{f.get('quote', '')}\"") for i, f in tag.items()], page, {i: why[id(f)] for i, f in tag.items()})):
            for x in (r.get("facts") if isinstance(r, dict) else r) or []:
                if isinstance(x, dict): new[str(x.get("id"))] = x
        for i, f in tag.items():
            x = new.get(i) or {}; t = str(x.get("fact") or "").strip()[:400]
            if x.get("drop") is True or not t or norm(t) == norm(f["fact"]): f.update(ok=False, why=why[id(f)], review={"by": "both AIs" if x.get("drop") else "second", "at": time.time()}); book["no"] += 1; done.append(f); continue
            f["was"] = f.get("was") or f["fact"]; f.update(fact=t, value=str(x.get("value") or "")[:80], quote=str(x.get("quote") or f["quote"])[:600]); book["again"] += 1; ready.append(f)
        saved()
    test(ready, True)
    return book


def load() -> dict:
    try: return json.loads((LAB / "review.json").read_text(encoding="utf-8"))
    except (OSError, ValueError): return {"false": 0, "caught": 0, "yes": 0, "no": 0, "runs": []}


def keep(book: dict, title: str, flow: str, out: list[dict], who: str) -> dict:
    """The record over all runs. The last 200 false copies decide whether the second AI is good enough."""
    s = load(); s["runs"] = ([{"at": time.time(), "title": title, "flow": flow, "who": who, **{k: book[k] for k in ("n", "yes", "no", "again", "false", "caught", "code")}, "missed": book.get("missed", [])[:4], "out": [{k: str(f.get(k) or "")[:300] for k in ("fact", "why", "ref")} for f in out][:60]}] + s.get("runs", []))[:40]
    for k in ("yes", "no"): s[k] = s.get(k, 0) + book[k]
    n = c = 0
    for r in s["runs"]:
        if n >= 200: break
        n += r["false"]; c += r["caught"]
    s.update(false=n, caught=c, at=time.time()); LAB.mkdir(parents=True, exist_ok=True); t = LAB / "review.tmp"; t.write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8"); t.replace(LAB / "review.json")
    return s


def trusted(s=None) -> bool:
    s = s or load(); return s["false"] < LEAST or s["caught"] / s["false"] >= BAR


def view() -> dict:
    s = load(); return {**{k: s.get(k) for k in ("at", "false", "caught", "yes", "no")}, "trusted": trusted(s), "bar": BAR, "runs": [{**r, "out": r["out"][:25]} for r in s.get("runs", [])[:8]]}
