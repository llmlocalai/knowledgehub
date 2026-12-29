#!/usr/bin/env python3
"""kh_case.py - a case: one goal that the machine keeps by itself, from run to run, until every reader's question is answered or it can say why not.
Any problem can be a case. Who reads it and what they ask is a plan. For weapon cost the plan is a file (views-dod-fm.json). For every other problem the machine
writes its own (draft, check_plan), and rewrites the questions that two runs could not answer.

  goal      a position that holds, for everyone who has to decide with it
  study     finds relations between tables that nobody told it about: a row that is the sum of two rows of other exhibits, a program's own share inside a class total.
            A relation counts only when it fits to the last printed digit in three columns or more, so chance does not make one
  answer    each reader's questions (views-dod-fm.json) are answered by plain code from facts with a source. A model may word an answer, it can not bring a number
  doubt     its own numbers first: the same amount printed for two things, a limit that is quoted and not seen, facts that no second source carries
  go on     what is open, weighed by how many readers wait for it, becomes the next searches and the next run. Two runs without a step: it stops and says what only a person can get
Files: logs/hub-lab/case/<solution>.json.
usage: kh_case.py study   {"names": ["CVN 79"], "files": [], "pages": []} on stdin, with the agent-server venv (it reads PDFs)
       kh_case.py card <solution>     the position as text, for any agent"""
from __future__ import annotations

import hashlib, json, os, re, sys, time
from pathlib import Path

import kh_tie

AI = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA"))
BANK = Path(os.environ.get("KH_BANK", AI / "knowledge-bank/DOD-FM-Knowledge-Bank"))
LAB = Path(os.environ.get("KH_LAB", AI / "logs/hub-lab"))
VIEWS = json.loads((Path(__file__).resolve().parent / "views-dod-fm.json").read_text(encoding="utf-8"))
CELL = re.compile(r"-?\(?[\d,]*\d\.\d{1,3}\)?|-(?=\s|$)")
HEAD = re.compile(r"Prior\s*Years?|FY ?\d{4}|To\s*Complete|Total", re.I)
DO = {"words": "facts that speak of it, from two documents or more", "latest": "the newest amount", "growth": "how an amount moved over the years", "headroom": "a limit against an estimate: give two sets of words, the limit first", "each": "every fact of two kinds side by side"}
money = lambda v: f"${v:,.3f} million".replace(".000 million", ".0 million")


def rx_of(names) -> re.Pattern:
    """CVN 79, CVN-79 and CVN79 are one. A name of one plain word is not enough."""
    out = [r"\b" + r"[-./ \u2011]{0,2}".join(map(re.escape, re.findall(r"[A-Za-z]+|\d+", n))) + (r"[A-Z]?" if n[-1].isdigit() else "") + r"\b" for n in names if re.search(r"[A-Za-z]", n) and (re.search(r"\d", n) or " " in n.strip())]
    return re.compile("|".join(out) or r"(?!)", re.I)


# ---- the study: rows of tables, and what they have to do with each other
def rows(ref: str, text: str) -> list[dict]:
    """The lines of a page that end in at least three numbers. A dash is a zero that was printed."""
    text = text.replace("\xa0", " "); ex = re.search(r"Exhibit ([A-Z]-\d+\w?),? ?([^:\n]{0,60})", text); li = re.search(r"\bLI (\w+) - ([^\n]{2,60}?)(?: UNCLASSIFIED|\n)", text); out = []
    flat = " ".join(text.split()); cut = flat.find("Total", flat.find("Prior")); heads = [" ".join(h.split()) for h in HEAD.findall(flat[flat.find("Prior"):cut + 5])] if "Prior" in flat and cut > 0 else []
    for line in text.split("\n"):
        m = re.match(r"(.*?)((?:\s+(?:" + CELL.pattern + r")){3,})\s*$", " " + line.strip())
        if not m or not re.search(r"[A-Za-z]{2}", m[1]):
            continue
        v = [0.0 if x == "-" else float(re.sub(r"[(),]", "", x)) * (-1 if x.startswith("(") else 1) for x in CELL.findall(m[2])]
        out.append({"ref": ref, "ex": f"{ex[1]}, {ex[2].strip()}" if ex else "", "li": f"{li[1]} {li[2].strip()}" if li else "", "label": " ".join(m[1].split()), "v": v, "heads": heads if len(heads) == len(v) else []})
    return out


def key(label) -> str:
    return re.sub(r"\s+(?:19|20)\d\d\b.*$", "", label).strip().lower()


def relate(R: list[dict], names) -> list[dict]:
    """Two finds, both by arithmetic alone.
    share   the program's own row stands in a block whose rows add up to the block's total in every column
    split   a row elsewhere in the book is the sum of two such totals. So a number that was only printed for the whole class is now known for the program"""
    P, block, tot, out, seen = rx_of(names), [], [], [], set()
    for r in R:                                               # a block ends at its total
        if block and (block[-1]["ref"].split("::")[0], block[-1]["ex"], block[-1]["li"]) != (r["ref"].split("::")[0], r["ex"], r["li"]):      # a block may run over a page
            block = []
        same = (r["ref"], r["label"], tuple(r["v"]))
        if same in seen:                                      # a page that was cut into overlapping pieces prints a line twice
            continue
        seen.add(same)
        if not re.search(r"\bTotal\b", r["label"]):
            block.append(r); continue
        stem = key(re.sub(r"\bTotal\b.*", "", r["label"])); mem = [x for x in block if stem and key(x["label"]).startswith(stem) and len(x["v"]) == len(r["v"])]; block = []
        cross = lambda x: x["heads"][-1:] != ["Total"] or abs(sum(x["v"][:-1]) - x["v"][-1]) < .0025        # a row that adds up across was read right
        if mem and all(map(cross, mem)) and any(P.search(x["label"]) for x in mem) and all(abs(sum(x["v"][i] for x in mem) - t) < .0025 for i, t in enumerate(r["v"])):
            mine = next(x for x in mem if P.search(x["label"])); tot.append({"mine": mine, "total": r, "n": len(mem)})
    idx: dict = {}
    for i, r in enumerate(R):
        for j, v in enumerate(r["v"]):
            if abs(v) >= 1:
                idx.setdefault(round(v, 3), []).append((i, j))
    used = set()
    for a in range(len(tot)):
        for b in range(a + 1, len(tot)):
            x, y = tot[a]["total"], tot[b]["total"]
            if x["ex"] == y["ex"] or len(x["v"]) != len(y["v"]) or key(x["label"]) != key(y["label"]):
                continue
            hit: dict = {}
            for c, (p, q) in enumerate(zip(x["v"], y["v"])):
                for i, j in idx.get(round(p + q, 3), []) if p and q else []:
                    if R[i] is not x and R[i] is not y:
                        hit.setdefault(i, []).append((c, j))
            for i, h in hit.items():
                cs, js = [c for c, _ in h], [j for _, j in h]
                if len(set(cs)) >= 3 and js == sorted(js):
                    used |= {a, b}; m = [tot[a]["mine"], tot[b]["mine"]]
                    out.append({"kind": "split", "row": R[i]["label"], "where": R[i]["ref"], "n": len(set(cs)), "outside": R[i]["li"] != m[0]["li"] and bool(R[i]["li"]), "parts": [{"ex": t["ex"], "li": t["li"], "ref": t["ref"], "label": key(t["label"]).upper(), "value": t["v"][-1], "by": dict(zip(t["heads"], t["v"]))} for t in m], "value": round(sum(t["v"][-1] for t in m), 3)}); break
    for i, t in enumerate(tot):
        if i not in used and t["n"] > 1:
            m = t["mine"]; out.append({"kind": "share", "row": t["total"]["label"], "where": t["total"]["ref"], "n": len(m["v"]), "outside": False, "parts": [{"ex": m["ex"], "li": m["li"], "ref": m["ref"], "label": key(m["label"]).upper(), "value": m["v"][-1], "by": dict(zip(m["heads"], m["v"]))}], "value": m["v"][-1]})
    return out


def twins(pages, names) -> list[dict]:
    """One amount printed for the program and for its neighbour. It may be chance or a copy. Nobody can tell from the page, so it is a doubt."""
    P = rx_of(names); kin = [re.match(r"([A-Za-z/-]+)[- ]?(\d+)", n) for n in names]; kin = [m for m in kin if m]
    if not kin:
        return []
    K = re.compile(r"\b" + re.escape(kin[0][1].rstrip("- ")) + r"[- ]?(\d+)", re.I); mine, his = {}, {}
    for p in pages:
        for s in re.split(r"(?<=[a-z\d)])\.\s+(?=[A-Z])", " ".join(p["text"].split())):
            for a, _ in kh_tie.amounts(s):
                if a < 100 or len(f"{a:.3f}".replace(".", "").strip("0")) < 4:
                    continue
                other = {m[1] for m in K.finditer(s)} - {kin[0][2]}
                if P.search(s) and not other:
                    mine.setdefault(round(a, 3), (p["ref"], s))
                elif other and not P.search(s):
                    his.setdefault(round(a, 3), (p["ref"], s, f"{kin[0][1]} {sorted(other)[0]}".replace("- ", " ")))
    return [{"kind": "twin", "value": a, "other": his[a][2], "refs": [mine[a][0], his[a][0]], "text": f"{money(a)} is printed for {names[0]} ({mine[a][0]}) and also for {his[a][2]} ({his[a][0]}). One may be a copy of the other. The document behind it has to be seen."} for a in mine if a in his]


def study(b) -> dict:
    names, t0, P = [str(n)[:80] for n in b.get("names") or []][:8], time.time(), rx_of(b.get("names") or []); by: dict = {}
    for p in b.get("pages") or []:
        by.setdefault(p["ref"].split("::")[0], []).append(p)
    fs = [Path(f) for f in b.get("files") or []]
    if not fs and not by:
        fs = shelf(names)
    note = []
    if fs:
        import fitz
        from kh_raw import printed
    for f in fs[:8]:
        if time.time() - t0 > 400:
            note.append("Not every book was studied, the time was up."); break
        try:
            with fitz.open(f) as d:
                rel = str(f.relative_to(BANK)) if BANK in f.parents else f.name; by[rel] = [{"ref": f"{rel}::page {i + 1}", "text": p.get_text(), "rows": printed(p)} for i, p in enumerate(d)]
        except Exception as e:  # noqa: BLE001
            note.append(f"{f.name} could not be opened: {type(e).__name__}.")
    finds, all_ = [], []
    for name, ps in by.items():
        finds += relate([r for p in ps for r in rows(p["ref"], p.get("rows") or p["text"])], names); all_ += [p for p in ps if P.search(p["text"]) or "cost limitation" in p["text"].lower()]
    return {"finds": finds, "doubts": twins(all_, names), "books": list(by), "notes": note, "seconds": round(time.time() - t0, 1)}


def shelf(names) -> list[Path]:
    """Which books speak of it most, the newest first. The reading of papers (kh_follow.py) counted that."""
    import sqlite3
    db = LAB / "follow/papers.db"
    if not db.exists():
        return []
    ks = [re.sub(r"[^A-Z0-9]", "", n.upper()) for n in names if re.search(r"\d", n)]
    with sqlite3.connect(db) as d:
        try:
            r = d.execute(f"SELECT path, sum(n) FROM mentions WHERE token IN ({','.join('?' * len(ks))}) GROUP BY path", ks).fetchall()
        except sqlite3.Error:
            return []
    y = lambda p: max([int(x) for x in re.findall(r"(?<!\d)(20\d\d)(?!\d)", p)] or [0])
    return [BANK / p for p, n in sorted(r, key=lambda x: (y(x[0]), x[1]), reverse=True)[:8] if (BANK / p).exists()]


# ---- the answers: plain code, facts with a source
def when(f) -> int:
    t = f"{f.get('period', '')} {f.get('fact', '')}"; pb = re.search(r"FY ?(20\d\d) (?:President|budget|PB)", t, re.I) or re.search(r"\bPB ?(20\d\d)", t)
    return int(pb[1]) if pb else max([int(x) for x in re.findall(r"\b(20[0-4]\d)\b", t)] or [0])


def base(f) -> str:
    """Then-year or base-year dollars, from the words of the fact. Both in one fact: the words next to the first amount decide."""
    t = str(f.get("fact") or ""); a = re.search(r"\$[\d,.]+", t); t = t[max(0, a.start() - 60):a.end() + 60] if a and len(re.findall(r"then[- ]year|base[- ]year|constant", t, re.I)) > 1 else f"{t} {f.get('value', '')}"
    return "base-year" if re.search(r"base[- ]year|constant|\b[BC]Y ?20\d\d", t, re.I) else "then-year" if re.search(r"then[- ]year|\bTY", t, re.I) else ""


def apart(f, parts=()) -> bool:
    """An amount for one unit, for one part, or the request of one year is not a total."""
    t = f"{f.get('subject', '')} {f.get('fact', '')}"
    return bool(f.get("scope")) or any(re.search(rf"\b{re.escape(p)}s?\b", t, re.I) for p in parts) or bool(re.search(r"\bunit cost\b|\bper (?:aircraft|unit|ship)\b|\bsub-?program\b|divided by", t, re.I)) or bool(re.search(r"\brequest(?:ed)?\b", t, re.I) and not re.search(r"estimate", t, re.I))


# ---- the plan: who reads it, what they ask, which words answer it
def check_plan(p) -> dict:
    """A plan of a model is data. Code makes the patterns from plain words, and refuses a plan that asks nobody, asks the same twice, or leaves no room to be wrong."""
    if not isinstance(p, dict):
        raise ValueError("the plan is not one record")
    sl = lambda t: re.sub(r"[^a-z0-9]+", "-", str(t).lower()).strip("-")[:30]; txt = lambda t, n: " ".join(str(t or "").split())[:n]
    roles = [{"id": sl(r.get("name")), "name": txt(r.get("name"), 60), "decides": txt(r.get("decides"), 140)} for r in p.get("readers") or [] if isinstance(r, dict) and r.get("name") and r.get("decides")][:7]; ids = {r["id"] for r in roles}
    Q, qs, seen = {}, [], set()
    for q in p.get("questions") or []:
        ask = txt((q or {}).get("ask"), 160) if isinstance(q, dict) else ""; do = str((q or {}).get("do", "words")) if ask else ""; who = [sl(w) for w in (q.get("for") or [])] if ask else []; who = [w for w in who if w in ids]
        sets = [w if isinstance(w, list) else [w] for w in (q.get("words") if isinstance(q.get("words"), list) and any(isinstance(w, list) for w in q.get("words")) else [q.get("words")])] if ask else []
        sets = [[txt(w, 40).lower() for w in s if isinstance(w, str) and len(w.strip()) > 2 and re.search(r"[a-z]{3}", w, re.I)][:8] for s in sets if s]; sets = [s for s in sets if s]
        if not ask or do not in DO or not who or not sets or do in ("headroom", "each") and len(sets) < 2 or sl(ask) in seen:
            continue
        seen.add(sl(ask)); i = f"q{len(qs) + 1}"; of = []
        for j, s in enumerate(sets[:2]):
            Q[f"{i}{'ab'[j]}"] = "|".join(re.escape(w).replace(r"\ ", r"[\s-]+") for w in s); of.append(f"{i}{'ab'[j]}")
        qs.append({"id": i, "for": who, "ask": ask, "do": do, "of": of, "find": txt(q.get("find"), 160) or f"{{s}} {' '.join(sets[0][:4])}", "words": sets[:2]})
    asked = {w for q in qs for w in q["for"]}; roles = [r for r in roles if r["id"] in asked]
    if len(roles) < 2 or len(qs) < 4:
        raise ValueError(f"the plan has {len(roles)} readers and {len(qs)} usable questions. Two and four are the least")
    return {"own": True, "quantities": Q, "roles": roles, "questions": qs[:14] + [{"id": "doubt", "for": [r["id"] for r in roles][:2], "ask": "Which numbers should not be used before they are confirmed?", "do": "doubts", "of": [], "find": ""}]}


def draft(sol) -> tuple[str, str]:
    """What a model is asked when a new problem has no plan yet."""
    return ("You plan how to know that a problem is solved, before any work is done. Name the people who will decide with the result, three to six different ones, and what each decides. Then six to twelve questions they need answered. "
            "At least one question looks for evidence against the expected answer, and one asks what somebody outside says. For each question give plain words that a sentence with the answer would contain, two to eight, common words of that field, never the name of the subject. "
            "Kinds of question: " + "; ".join(f"{k}: {v}" for k, v in DO.items()) + '. Reply with JSON only: {"readers": [{"name": "...", "decides": "..."}], "questions": [{"ask": "...", "for": ["reader name"], "do": "words", "words": ["..."], "find": "search words"}]}',
            f"Problem: {sol['name']}\nGoal: {sol['goal']}\nNames: {', '.join(sol.get('entities') or [])}\nFacts to find: {', '.join(sol.get('measures') or [])}\nDocuments: {', '.join(sol.get('sources') or [])}")


def plan_of(home, sol) -> dict | None:
    f = Path(home) / "plans" / f"{re.sub(r'[^a-z0-9-]', '', sol['id'])}.json"
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return VIEWS if re.search(r"weapon.*cost|cost.*weapon", f"{sol.get('family', '')} {sol['id']}", re.I) else None


def keep_plan(home, sid, p):
    f = Path(home) / "plans" / f"{re.sub(r'[^a-z0-9-]', '', sid)}.json"; f.parent.mkdir(parents=True, exist_ok=True); f.write_text(json.dumps(p, indent=1, ensure_ascii=False), encoding="utf-8")



MEASURE = 2                                                   # 1: a source speaks to the question. 2: the lines answer the question that was asked, and own questions count


def recount(home) -> list[tuple]:
    """Cases that were measured the old way are measured again. What was closed with lines about something else opens again."""
    out = []
    for f in sorted(Path(home).glob("*.json")):
        try:
            c = json.loads(f.read_text(encoding="utf-8"))
            if c.get("answers") and c.get("measure") != MEASURE: was = c.get("share", 0); now = Case(home, c["id"], c["names"], c.get("goal", "")).round([], None, "", go=False)["share"]; out.append((c["id"], was, now))
        except Exception:  # noqa: BLE001  (one bad file must not stop the others)
            continue
    return out


class Case:
    def __init__(self, home, sid, names, goal="", plan=None):
        self.V = plan or plan_of(home, {"id": sid}) or VIEWS
        self.f = Path(home) / f"{re.sub(r'[^a-z0-9-]', '', sid)}.json"; self.names, self.sid, self.P = [n for n in names if n], sid, rx_of(names)
        try:
            self.s = json.loads(self.f.read_text(encoding="utf-8"))
            if self.s["names"]:
                self.names, self.P = self.s["names"], rx_of(self.s["names"])
        except (OSError, ValueError):
            self.s = {"id": sid, "names": self.names, "goal": goal, "facts": [], "study": {"finds": [], "doubts": []}, "runs": [], "asked": [], "wonder": [], "dry": 0}

    def keep(self):
        self.f.parent.mkdir(parents=True, exist_ok=True); t = self.f.with_suffix(".tmp"); t.write_text(json.dumps(self.s, indent=1, ensure_ascii=False), encoding="utf-8"); t.replace(self.f)

    def learn(self, facts, study=None):
        have = {(f["fact"], f["ref"]) for f in self.s["facts"]}; facts = list(facts); self._heads(facts)
        for f in facts:
            if f.get("ok", True) and (f["fact"], f["ref"]) not in have:
                have.add((f["fact"], f["ref"])); self.s["facts"].append({k: f.get(k, "") for k in ("fact", "subject", "period", "value", "ref", "by", "scope")} | {"quote": str(f.get("quote") or "")[:300]})
        self.s["facts"] = self.s["facts"][-600:]
        if study and not study.get("error"):
            for k in ("finds", "doubts"):
                self.s["study"][k] = study.get(k) or self.s["study"].get(k) or []

    def _heads(self, facts):
        """Headings of pages about a part. Their words tell later which other facts speak of that part too."""
        self.s["heads"] = list(dict.fromkeys((self.s.get("heads") or []) + [f["scope"] for f in facts if f.get("scope")]))[-40:]

    def parts(self) -> list[str]:
        """The words that name a part, learned from headings. A word that most facts carry names the whole."""
        own = {w for n in self.names for w in re.findall(r"[a-z0-9]+", n.lower())} | {"program", "subprogram", "subsystem", "system", "sub"}; F = [f["fact"].lower() for f in self.s["facts"]]
        ws = {w for h in self.s.get("heads") or [] for w in re.findall(r"[a-z]{4,}", h.lower())} - own
        return [w for w in ws if sum(w in t for t in F) <= .3 * len(F)]

    def drop(self, facts):
        self._heads(facts)
        no = {(f["fact"], f["ref"]) for f in facts}; self.s["facts"] = [f for f in self.s["facts"] if (f["fact"], f["ref"]) not in no]

    def get(self, q, need_name=True) -> list[dict]:
        """Facts that carry a quantity for this program, the newest first. A fact about a neighbour is not one."""
        rx, out = re.compile(self.V["quantities"][q], re.I), []; need_name = need_name and not self.V.get("own")      # an answer about a rule or an audit need not repeat the name
        for f in self.s["facts"]:
            t = f"{f['subject']}. {f['fact']}"
            if rx.search(t) and (self.P.search(t) or not need_name):
                m = re.search(rx.pattern + r"[^$]{0,90}", f["fact"], re.I); a = kh_tie.amounts(f["fact"][m.start():]) if m else []; a = a or kh_tie.amounts(f.get("value") or "") or kh_tie.amounts(f["fact"])
                if a and len(a) > 1 and m and re.search(r"\bfrom \$[\d.,]+ (?:million|billion) to \$", f["fact"][m.start():]): a = a[1:]      # "raised from A to B": B is the amount that holds now. Until 2026-12-29 the old limit of CVN 79 was read as the new one
                out.append({**f, "usd": a[0][0] if a else None, "y": when(f), "what": next((k for k in self.V.get("kinds") or [] if m and k in re.search(rx.pattern, f["fact"], re.I)[0].lower()), ""), "dollars": base(f), "piid": next(iter(re.findall(r"\b[A-Z0-9]{6}-?\d\d-?[A-Z]-?[A-Z0-9]{4}\b", t)), "").replace("-", "")})
        return sorted(out, key=lambda x: -x["y"])

    def answer(self, q) -> dict:
        """state: answered, partly or open. lines: finished sentences. why: what is missing."""
        n, L, refs, why, do, parts = self.names[0], [], [], "", q["do"], self.parts(); g = {k: self.get(k) for k in q["of"]}; amt = lambda k: [f for f in g.get(k, []) if f["usd"] is not None and not (q["do"] in ("growth", "headroom", "outside") and apart(f, parts) and k == "total" or f.get("scope"))]
        def say(t, *fs): L.append(t); refs.extend(f["ref"] for f in fs)
        if do == "headroom":
            a, b = amt("limit"), amt("total")
            if a and b:
                x, y = a[0], b[0]; d = x["usd"] - y["usd"]
                say(f"The newest limit found is {money(x['usd'])} ({x['y'] or 'no year given'}). The newest estimate is {money(y['usd'])} ({y['y'] or 'no year given'}). The estimate is {money(abs(d))} {'under' if d >= 0 else 'over'} it.", x, y)
                olds = {f["usd"]: f for f in a[1:] if abs(f["usd"] - x["usd"]) > .5}
                for v, f in list(olds.items())[:3]:
                    say(f"Another limit in the record is {money(v)} ({f['y'] or 'no year'}). Against that one the estimate is {money(abs(v - y['usd']))} {'under' if v >= y['usd'] else 'over'}.", f)
                if any(abs(t["value"] - x["usd"]) < .5 for t in self.s["study"]["doubts"]):
                    why = "the newest limit is a number in doubt: see the doubts"
            else:
                why = "no limit was found" if not a else "no total estimate was found"
        elif do == "growth":
            G: dict = {}                                     # like with like: one kind of amount, one kind of dollars
            for f in reversed([f for k in q["of"] for f in amt(k) if not apart(f, parts)]):
                if f["y"]:
                    G.setdefault((f["what"], f["dollars"] == "base-year"), {})[f["y"]] = f
            s = sorted(max(G.values(), key=lambda v: (len(v), max(v)), default={}).values(), key=lambda f: f["y"])
            if len(s) >= 2:
                a, b = s[0], s[-1]; say(f"From {money(a['usd'])} ({a['y']}) to {money(b['usd'])} ({b['y']}): {100 * (b['usd'] / a['usd'] - 1):+.1f} percent in {b['y'] - a['y']} years, " + ("in base-year dollars." if a["dollars"] == "base-year" else "in then-year dollars." if all(f["dollars"] or f.get("by") == "table" for f in (a, b)) else "in then-year dollars as far as the sources say."), a, b)
                j = max(zip(s, s[1:]), key=lambda p: abs(p[1]["usd"] - p[0]["usd"])); say(f"The largest step was {money(j[1]['usd'] - j[0]['usd'])}, between {j[0]['y']} and {j[1]['y']}.", *j)
            else:
                why = "fewer than two dated estimates of the same kind, in the same kind of dollars, were found"
        elif do == "outside":
            F, b = [f for f in self.s["study"]["finds"] if f.get("outside")], amt("total")
            for f in F:
                p = "; ".join(f"{x['ex']} {money(x['value'])} ({x['ref']})" for x in f["parts"])
                say(f"{n} has {money(f['value'])} in other budget lines: {p}. " + (f"Proof: the two class totals add up to \"{f['row']}\" ({f['where']}) in {f['n']} years, to the last digit."), {"ref": f["parts"][0]["ref"]})
            if F and b:
                s = sum(f["value"] for f in F); say(f"With the newest estimate of {money(b[0]['usd'])} that makes {money(b[0]['usd'] + s)}.", b[0])
            why = "" if F else "no table was found yet that shows its own share outside the main line"
        elif do == "exposure":
            C = {f["piid"]: f for f in reversed(amt("ceiling")) if f["piid"]}
            for f in {f["piid"]: f for f in reversed(amt("eac")) if f["piid"]}.values():
                c = C.get(f["piid"])
                say(f"Contract {f['piid']}: the estimate at completion is {money(f['usd'])}. " + (f"The ceiling is {money(c['usd'])}, so {money(c['usd'] - f['usd'])} is left. Above the ceiling the contractor pays, unless the work changes." if c and c["usd"] >= f["usd"] else f"That is {money(f['usd'] - c['usd'])} over the ceiling, which the contractor bears unless the work changes." if c else "No ceiling was found. Where a contract has none, the government pays most of any growth."), f, *([c] if c else []))
            why = "" if L else "no estimate at completion with its contract number was found"
        elif do == "togo":
            got = self.traced().get("contracts") or {}; e = {f["piid"]: f for f in reversed(amt("eac")) if f["piid"]}; s = 0
            for k, f in e.items():
                o = (got.get(k) or {}).get("usd")
                if o:
                    s += f["usd"] - o / 1e6; say(f"Contract {k}: {money(o / 1e6)} obligated of {money(f['usd'])} at completion, {money(f['usd'] - o / 1e6)} to go.", f)
            if len(L) > 1:
                say(f"Together {money(s)} to go. The two dates differ, so this is a frame and not a bill.")
            why = "" if L else "the estimate at completion and the obligations of the same contract are not both here"
        elif do == "latest":
            f = sorted((f for f in amt(q["of"][0]) if f["y"]), key=lambda f: (-f["y"], f.get("by") != "table", -f["usd"] if f.get("by") == "table" else 0))      # sums that code made and checked come first
            for x in [x for x in f if x["y"] == f[0]["y"]][:3] if f else []:
                say(x["fact"], x)
            why = "" if L else "no dated request was found"
        elif do == "each":
            for k in q["of"]:
                for x in g[k][:3]:
                    say(x["fact"], x)
            why = "" if all(g[k] for k in q["of"]) else "one side is missing: " + ", ".join(k for k in q["of"] if not g[k])
        elif do == "words":
            for x in g[q["of"][0]][:4]:
                say(x["fact"], x)
            why = "nothing was found yet" if not L else "only one document says it" if self.V.get("own") and len({f["ref"].split("::")[0] for f in g[q["of"][0]]}) < 2 else ""
        elif do == "traced":
            t = self.traced()
            if t.get("year"):
                a, o = sum(y["all"] for y in t["year"]), sum(y["one"] for y in t["year"]); say(f"{money(a / 1e6)} of contract actions was followed. {100 * o / a if a else 0:.0f} percent names exactly one account.", {"ref": "kh_follow"})
                for f in [f for f in t.get("finds") or [] if f["kind"] in ("too much", "period", "new account", "against")][:4]:
                    say(f["what"])
            why = "" if L else "the program was not followed through the award files yet"
        elif do == "doubts":
            for d in self.s["study"]["doubts"][:6]:
                say(d["text"], {"ref": d["refs"][0]})
            one = [f for k in [k for k in ("limit", "total") if k in self.V["quantities"]] or [k for x in self.V["questions"] if x["do"] in ("latest", "headroom") for k in x["of"]] for f in self.get(k)[:1] if f["usd"] and not any(o["ref"].split("::")[0] != f["ref"].split("::")[0] and o["usd"] and abs(o["usd"] - f["usd"]) < .6 for o in self.get(k))]
            for f in one:
                say(f"Only one source carries this: {f['fact']}", f)
            L or say("Nothing found so far that forbids the use of these numbers. That is not a proof that they are right.")
        b = self.books().get(q["id"])                         # rows of the program reports, the budget books, the award file and the outside reports, each with its page (kh_answer.py)
        if b:
            old = [l for l in L if l not in b["lines"]]; L = (old[:4] + b["lines"] if self.hull and do in ("headroom", "growth", "outside") else b["lines"] + old[:2])[:14]; refs = b["refs"] + refs
            if b["full"] and not (old and self.hull and do == "headroom"): why = ""      # a limit in doubt stays in doubt
            elif not old: why = "public papers answer only a part of it"
        return {"id": q["id"], "ask": q["ask"], "for": q["for"], "state": "answered" if L and not why else "partly" if L else "open", "lines": L, "refs": list(dict.fromkeys(refs))[:8], "why": why}

    def books(self) -> dict:
        if not hasattr(self, "_b"):
            try:
                import kh_answer
                self._b = {} if self.V.get("own") else kh_answer.answers(self.names); self.hull = bool(kh_answer.find(self.names)[1])
            except Exception as e:                            # tables are missing or broken: the case goes on with its facts and says so
                self._b, self.hull = {}, False; self.s["books"] = f"{type(e).__name__}: {e}"[:200]
        return self._b

    def stuck(self) -> list[dict]:
        """Questions that two runs could not answer. The words may be wrong, not the world."""
        return [q for q in self.V["questions"] if self.V.get("own") and q["of"] and self.s.get("blank", {}).get(q["id"], 0) >= 2]

    def traced(self) -> dict:
        try:
            return json.loads((self.f.parent.parent / "follow" / f"{re.sub(r'[^a-z0-9]+', '-', self.names[0].lower()).strip('-')}.json").read_text())
        except (OSError, ValueError, IndexError):
            return {}

    # ---- does the answer answer the question? Until 2026-12-28 a question counted when a source spoke, and "how did the review window in days change" was closed with a sum of dollars
    def check(self, a) -> dict:
        """First code: a question about days or a count is not answered by dollars, and an answer shares words with its question. Then the word of the second AI, when it has read this answer."""
        L = " ".join(a["lines"]); a["key"] = hashlib.sha256((a["ask"] + L).encode()).hexdigest()[:12]
        if a["state"] == "open" or not L or a["id"] == "doubts" or "should not be used" in a["ask"]: return a
        t, why = a["ask"].lower(), ""
        again = any(isinstance(w, list) for w in (next((q for q in self.V["questions"] if q["id"] == a["id"]), {}).get("words") or []))      # a question that was asked in other words has an answer in other words. Only the second AI can judge it
        if self.V.get("own"):                                 # a plan that the model wrote. The hand-written views know what they ask for
            stem = lambda x: {w[:6] for w in re.findall(r"[a-z]{5,}", x.lower())} - {"which", "about", "there", "their", "these", "years", "report", "states", "stated", "number", "appear", "change"}
            if re.search(r"\bhow (many|did the (number|count))|\bcount of|\bnumber of|\bin days\b|\bhow long", t) and re.search(r"\$[\d,.]+", L) and not re.search(r"(?<![$\d,.])\b\d{1,4}\b(?! ?(?:million|billion|percent|U\.S\.C|\)))", re.sub(r"\((?:19|20)\d\d\)|\bin \d+ years|\b(?:19|20)\d\d\b", "", L)): why = "the question asks for a count or for days, the lines hold dollars"
            elif len(stem(t) & stem(L)) < 2 and not again: why = "the lines share no two words with the question"
        f = (self.s.get("fit") or {}).get(a["key"])
        if not why and f == 0: why = "a second AI read it: these lines do not answer this question"
        if why: a.update(state="open", why=why, lines=[], refs=[])
        return a

    def own(self) -> list[dict]:
        """Questions of its own. They stood in a drawer: 66 were written in three days and none was ever answered, because none was part of the goal. Now each one counts like a question of the readers."""
        out = []
        for i, w in enumerate(self.s["wonder"][-8:]):
            ws = {x[:6] for x in re.findall(r"[a-z]{5,}", w["find"].lower())}; pool = self.s["facts"] + [{"fact": l, "ref": r} for b in self.books().values() for l, r in zip(b["lines"], b["refs"])]; nums = {x.replace(",", "") for x in re.findall(r"\d[\d,]*\.\d+|\d{2,3},\d{3}", w["find"])}
            near = lambda f: (len(nums & {x.replace(",", "") for x in re.findall(r"\d[\d,]*\.\d+|\d{2,3},\d{3}", f["fact"])}), len(ws & {x[:6] for x in re.findall(r"[a-z]{5,}", f["fact"].lower())}))
            F = sorted((f for f in pool if near(f)[1] >= max(3, .5 * len(ws)) or near(f)[0] and near(f)[1] >= 2 or near(f)[1] >= max(4, .3 * len(ws)) and f in pool[len(self.s["facts"]):]), key=lambda f: (-near(f)[0], -near(f)[1]))[:4]
            a = {"id": f"own-{hashlib.sha256(w['find'].encode()).hexdigest()[:6]}", "ask": w["find"], "for": ["own"], "state": "partly" if F else "open", "lines": [f["fact"] for f in F], "refs": [f["ref"] for f in F], "why": "found, and not yet read by the second AI" if F else "nothing was found yet", "own": True}
            a = self.check(a); a["state"] = "answered" if a["state"] != "open" and (self.s.get("fit") or {}).get(a["key"]) == 1 else a["state"]; w["hit"] = a["state"] == "answered"; out.append(a)
        return out

    def pairs(self, most=10) -> tuple[list, dict]:
        """What the second AI has to read: each answer it has not read with its question, and between them wrong pairs, a question with the lines of another one. {number: key or None}"""
        fit = self.s.setdefault("fit", {}); A = [a for a in self.s.get("answers") or [] if a["state"] != "open" and a["lines"] and a.get("key") and a["key"] not in fit and "should not be used" not in a["ask"]][:most]; P = [(a["ask"], a["lines"][:4], a["key"]) for a in A]
        full = [a for a in self.s.get("answers") or [] if a["lines"] and "should not be used" not in a["ask"]]
        for a in A[:3]:
            o = min((x for x in full if x["lines"] != a["lines"]), key=lambda x: hashlib.sha256((a["ask"] + x["ask"]).encode()).hexdigest(), default=None)
            if o: P.append((a["ask"], o["lines"][:4], None))
        P.sort(key=lambda x: hashlib.sha256((x[0] + str(x[1])).encode()).hexdigest()); return P, {str(i + 1): k for i, (_, _, k) in enumerate(P)}

    def verdict(self, said: dict, keys: dict) -> dict:
        """No answer is a no. When it says yes to half of the wrong pairs, its yes is worth nothing and nothing is written down."""
        yes = {k for k, v in (said or {}).items() if str(v).strip().lower().startswith("y")}; false = [k for k, v in keys.items() if v is None]; let = sum(k in yes for k in false)
        if false and let * 2 >= len(false): return {"used": False, "false": len(false), "let": let}
        for k, v in keys.items():
            if v: self.s["fit"][v] = int(k in yes)
        self.s["fit"] = dict(list(self.s["fit"].items())[-400:]); self.keep(); return {"used": True, "false": len(false), "let": let, "yes": sum(1 for k, v in keys.items() if v and k in yes), "no": sum(1 for k, v in keys.items() if v and k not in yes)}

    def round(self, facts=(), study=None, run="", go=True) -> dict:
        """One look at the whole: what is answered now, what moved since the last look, what to do next."""
        self.learn(facts, study); A = [self.check(self.answer(q)) for q in self.V["questions"]] + self.own(); Q = {q["id"]: q for q in self.V["questions"]}; was = {a["id"]: a for a in self.s.get("answers") or []}
        rank = {"open": 0, "partly": 1, "answered": 2}; better = [a["id"] for a in A if rank[a["state"]] > rank[(was.get(a["id"]) or {"state": "open"})["state"]]]; moved = [a["id"] for a in A if a["id"] in was and a["state"] == was[a["id"]]["state"] and a["lines"] != was[a["id"]]["lines"]]
        need = sorted((a for a in A if a["state"] != "answered" and not a.get("own") and Q[a["id"]]["find"]), key=lambda a: (-len(a["for"]) * (2 if a["state"] == "open" else 1)))
        ask = [Q[a["id"]]["find"].replace("{s}", self.names[0]) for a in need] + [w["find"] for w in self.s["wonder"] if not w.get("hit")] + [f"{self.names[0]} {money(d['value'])} notification to Congress letter" for d in self.s["study"]["doubts"][:2]]
        again = [w for w in self.s["wonder"] if not w.get("hit") and w.get("run") != run]      # an own question that was not answered is asked again in every run, two at a time, those that waited longest first
        for w in sorted(again, key=lambda w: w.get("last", 0))[:2 if go and run else 0]:
            w.update(run=run, last=time.time())
            if w["find"] in self.s["asked"]: self.s["asked"].remove(w["find"])
        new = [a for a in dict.fromkeys(ask) if a not in self.s["asked"]][:4 if go else 0]; self.s["asked"] = (self.s["asked"] + new)[-200:]
        st = self.s.get("began") or {}
        if run and st.get("run") != run: st = self.s["began"] = {"run": run, "states": {i: a["state"] for i, a in was.items()}}      # where this run began. An answer that was won and refused again in the same run is no gain
        gain = round(sum(max(0, rank[a["state"]] - rank[st.get("states", {}).get(a["id"], "open")]) for a in A) / (2 * max(1, len(A))), 3); self.s.update(measure=MEASURE, answers=A, at=time.time(), share=round(sum(rank[a["state"]] for a in A) / (2 * len(A)), 3), better=better, moved=moved)
        if run and (not self.s["runs"] or self.s["runs"][-1]["run"] != run):
            self.s["runs"] = (self.s["runs"] + [{"run": run, "at": time.time(), "from": self.s["runs"][-1]["to"] if self.s["runs"] else 0, "to": self.s["share"], "gain": gain}])[-40:]
        elif run:
            self.s["runs"][-1].update(to=self.s["share"], gain=gain)
        if not run and st and self.s["runs"] and self.s["runs"][-1]["run"] == st["run"]: self.s["runs"][-1].update(to=self.s["share"], gain=gain)      # facts that were refused after the run count too
        self.keep()
        return {"share": self.s["share"], "answers": A, "better": better, "moved": moved, "asks": new, "text": f"{sum(a['state'] == 'answered' for a in A)} of {len(A)} questions of the readers are answered, {sum(a['state'] == 'partly' for a in A)} partly." + (f" New: {', '.join(better)}." if better else "")}

    def finish(self):
        """After a run: did it bring the goal nearer? Two that did not, and the case rests until something changes."""
        r = (self.s["runs"] or [{"from": 0, "to": 0}])[-1]; self.s["dry"] = 0 if r["to"] > r["from"] or r.get("gain", 0) > 0 else self.s["dry"] + 1
        b = self.s.setdefault("blank", {})
        for a in self.s.get("answers") or []:
            b[a["id"]] = b.get(a["id"], 0) + 1 if a["state"] == "open" else 0
        if self.s["dry"]:                                     # the old questions may be asked again in another run: the library grew
            self.s["asked"] = []
        self.s["closed_at"] = time.time(); self.keep()

    def report(self, words=None) -> str:
        """For each reader: first what it means to that reader, then the lines it rests on."""
        A, out = {a["id"]: a for a in self.s.get("answers") or []}, []
        for r in self.V["roles"]:
            mine = [a for a in A.values() if r["id"] in a["for"]]; out += ["", f"### {r['name']}: {r['decides']}", ""]
            if (words or {}).get(r["id"]):
                out += [words[r["id"]], ""]
            for a in mine:
                if a["lines"]:
                    out += [f"**{a['ask']}**" + (f" (not settled: {a['why']})" if a["why"] else ""), "", *[f"- {l}" for l in a["lines"][:5]], ""]
            gap = [f"{a['ask']} {a['why'][:1].upper() + a['why'][1:]}." for a in mine if not a["lines"]]
            if gap:
                out += ["Still open:", *[f"- {g}" for g in gap]]
        return "\n".join(out)


def fair(text: str, lines) -> bool:
    """A model may word it. Every number it writes has to stand in the lines it was given."""
    n = lambda t: {x.strip(".,").replace(",", "") for x in re.findall(r"\d[\d,.]*", t)}
    have = n(" ".join(lines)); have |= {x.rstrip("0").rstrip(".") for x in have if "." in x}
    return bool(text) and all(x in have or (x.rstrip("0").rstrip(".") if "." in x else x) in have for x in n(text))


def cases(home) -> list[dict]:
    out = []
    for f in sorted(Path(home).glob("*.json")) if Path(home).exists() else []:
        try:
            out.append(json.loads(f.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
    return out


def view(home) -> list[dict]:
    plan = lambda c: plan_of(home, {"id": c["id"]}) or VIEWS
    return [{"id": c["id"], "name": c["names"][0] if c["names"] else c["id"], "share": c.get("share", 0), "runs": len(c["runs"]), "dry": c.get("dry", 0), "at": c.get("at"), "doubts": [d["text"] for d in c["study"]["doubts"]][:4], "finds": [{"value": f["value"], "row": f["row"], "n": f["n"]} for f in c["study"]["finds"]][:4],
             "own": bool(plan(c).get("own")), "roles": [{"name": r["name"], "decides": r["decides"], "answers": [{k: a[k] for k in ("ask", "state", "lines", "why")} for a in c.get("answers") or [] if r["id"] in a["for"]]} for r in plan(c)["roles"]]} for c in cases(home)[:12]]


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["card"]:
        c = next((c for c in cases(LAB / "case") if c["id"] == " ".join(a[1:])), None); print(Case(LAB / "case", c["id"], c["names"]).report() if c else "There is no such case yet."); sys.exit()
    try:
        o = study(json.load(sys.stdin))
    except Exception as e:  # noqa: BLE001
        o = {"error": f"{type(e).__name__}: {e}"[:400]}
    print("@@KH@@" + json.dumps(o, default=str))
