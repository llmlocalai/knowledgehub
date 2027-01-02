#!/usr/bin/env python3
"""kh_atlas.py - what the framework knows about the field it works in, and what it knows it does not know. Stdlib only.

Every mission used to start blind: the lead saw facts, never which records should exist; a reader got a card without knowing what kind of
record it came from; and nothing learned about the field outlived the mission. Now each piece of work goes through the same five habits:
  orient    before the work: what is this about, which records should exist, for which service and version, which are in the library, which are not
  notice    while reading: what kind of record is this card, which keys, names and short forms are in it
  wonder    what is missing or surprising becomes a question, and a question becomes a search
  place     every fact gets its kind of record, its stage (asked for, enacted, spent, estimated), its service, its version and its dollars
  remember  what was seen stays, with the page it stands on, so the next mission starts ahead

No subject stands in this code. A field is a file, world-<id>.json: records, keys, services, subjects, traps, each with its source where one was checked.
What the Mac learns goes to logs/hub-lab/atlas/<id>.json, never into the world file. Three grades, never mixed:
  given (in the world file)   seen (plain code read it on a page)   guess (a model said so: it is only a search until a page confirms it)
usage: kh_atlas.py brief "<a task in plain words>"     any part of the framework can ask what it should know before it starts"""
from __future__ import annotations

import json, os, re, sys, threading, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
CARD = {"bill": "bill", "resolution": "bill", "committee report": "creport", "rule report": "creport", "committee print": "creport", "conference report": "stmt", "explanatory statement": "stmt", "public law": "law", "statute": "law", "code": "law"}      # the kind on the card of a paper -> the record of the world
SHORT = re.compile(r"((?:[A-Z][\w&/’'-]+|of|and|the|for|to|in|on)(?:[ -](?:[A-Z][\w&/’'-]+|of|and|the|for|to|in|on)){1,8}) \(([A-Z][A-Za-z&/]{1,8}[A-Z])s?\)")
STAGE = (("request", r"\brequest(?:s|ed)?\b|president'?s budget|\bpb\b"), ("proposed", r"\bpropos(?:es|ed|al)\b|\bcommittee\b.{0,60}\brecommend|\brecommend(?:s|ed|ation)\b|(?:house|senate) bill|passed by the (?:house|senate)"), ("enacted", r"\benacted\b|\bappropriated\b|public law|conference agreement"), ("executed", r"\bobligat|\boutlay|\bexpended\b|\bdisburs"),
         ("estimate", r"\bestimat|\bunit cost\b|life[- ]cycle|baseline"), ("contract", r"\bcontract\b|\bawarded\b|\bmodification\b"))
ANGLES = "Look at it as four people would: the budget analyst, the accountant, the contracting officer and the auditor."


def low(s) -> str:
    return " ".join(str(s).lower().replace("_", " ").split())


def letters(long: str, short: str) -> bool:
    """The short form is made of first letters of the long one, in order. That is what makes a definition on a page a fact and not a guess."""
    w = [x[0].lower() for x in re.findall(r"[A-Za-z][\w’']*", long)]
    i = 0
    for c in re.sub(r"[^a-z]", "", short.lower()):
        while i < len(w) and w[i] != c:
            i += 1
        if i == len(w):
            return False
        i += 1
    return bool(w) and w[0] == short[0].lower()


PARTPAGE = re.compile(r"^[ \t]*(?:\(U\)[ \t]*)?([^\n]{0,60}\bsub-?(?:program|system)s?\b[^\n]{0,30})$", re.I | re.M)


PARTNAME = re.compile(r"^[ \t]*([^\n]{2,40}?[ \t]+(?:engine|aircraft|airframe|propulsion|missile|launcher|radar|sensor|vehicle|payload|interceptor|munition|hull|reactor))\b[^\nA-Za-z]{0,3}[a-z]?[ \t]*$", re.I | re.M)      # "<name> Engine", a heading without the word subprogram. Two or three signs of a bad scan may follow


def scope(f: dict, text: str, names) -> str:
    """The part of the subject that a page is about, from the last heading above the quote. A table under "X Engine Subprogram" says nothing about the whole X."""
    if not text:
        return ""
    q = str(f.get("quote") or ""); at = next((i for i in (text.find(x) for x in (q, *q.splitlines()[::-1]) if len(x.strip()) > 3) if i >= 0), 0)
    hs = [m[1].strip() for m in sorted([*PARTPAGE.finditer(text), *(m for m in PARTNAME.finditer(text) if any(re.fullmatch(re.escape(low(n)) + r" ?\w+", low(m[1]).strip()) for n in names if n))], key=lambda m: m.start()) if m.start() <= at and any(low(n) in low(m[1]) for n in names if n)]
    return hs[-1] if hs else ""


def bound(f: dict, text: str, names) -> bool:
    """Keeps the heading with the fact. A fact that gives a number of a part as one of the whole is disputed. True when it was."""
    f["scope"] = h = scope(f, text, names)
    own = {w for n in names for w in re.findall(r"[a-z0-9]+", low(n))} | {"program", "subprogram", "subprograms", "system", "subsystem", "subsystems", "sub"}
    ws = [w for w in re.findall(r"[a-z0-9]{3,}", low(h)) if w not in own]; t = low(f"{f.get('subject', '')} {f.get('fact', '')}")
    if ws and not any(w in t for w in ws) and f.get("ok", True):
        f.update(ok=False, why=f"The page is about \"{h}\". The fact gives its number as one of the whole."); return True
    return False


class Atlas:
    def __init__(self, home, worlds=HERE):
        self.home, self.lk = Path(home) / "atlas", threading.RLock()
        self.home.mkdir(parents=True, exist_ok=True)
        self.worlds = {}; self.card = None                   # kh_identity.card: what a paper is, read from the paper
        for f in sorted(Path(worlds).glob("world-*.json")):
            try:
                w = json.loads(f.read_text(encoding="utf-8")); self.worlds[w["id"]] = w
            except (OSError, ValueError, KeyError):
                continue
        self.worlds.setdefault("open", {"id": "open", "name": "A field nobody has described yet", "match": "", "records": [], "keys": [], "services": {}, "subjects": [], "needs": {}, "traps": [], "stages": {}})

    # ---- memory
    def know(self, wid) -> dict:
        try:
            k = json.loads((self.home / f"{wid}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            k = {}
        return {"terms": {}, "keys": {}, "subjects": {}, "runs": 0, **k}

    def _keep(self, wid, k):
        t = self.home / f"{wid}.tmp"
        t.write_text(json.dumps(k, indent=1, ensure_ascii=False), encoding="utf-8"); t.replace(self.home / f"{wid}.json")

    # ---- orient
    def world(self, text: str) -> dict:
        n = {i: len(set(re.findall(w["match"], text, re.I))) for i, w in self.worlds.items() if w["match"]}
        best = max(n, key=n.get, default="open")
        return self.worlds[best] if n.get(best) else self.worlds["open"]

    def subject(self, w: dict, text: str, names=()) -> dict:
        t = low(text)
        for s in w["subjects"]:
            if any(low(n) in t for n in s["names"]):
                return s
        # not described: its own words say what it is called, and names that share a stem are taken as its versions, to be confirmed by pages
        cand = [n for n in names if n] or [x.strip() for x in re.findall(r"\b[A-Z][A-Za-z]*[- ]?\d{1,4}[A-Z]?\b|\b(?:[A-Z][a-z]+ ){1,3}(?:class|system|program|fund|act)\b|\b[A-Z]{3,8}\b", text)]
        if not cand:
            return {"id": "", "names": [], "parts": {}, "none": []}
        head = min(cand[:6], key=len) if names else cand[0]
        return {"id": re.sub(r"[^a-z0-9]+", "-", head.lower()).strip("-")[:40], "names": list(dict.fromkeys(cand))[:6], "parts": {n: [] for n in cand if n != head and re.fullmatch(re.escape(head) + r"[A-Z]", n)}, "none": []}

    def kind(self, w: dict, ref: str) -> dict | None:
        """What kind of record a file is: by its card, which was read from the paper itself (kh_identity.py), and where it has none by its place and name."""
        i = CARD.get(((self.card(ref) if self.card else None) or {}).get("kind"))
        if i:
            o = self.card(ref); i = "law" if i == "bill" and "BECAME-LAW" in (o.get("standing") or "") else i
            r = next((r for r in w["records"] if r["id"] == i), None)
            if r: return r
        f = low(str(ref).split("::")[0]).replace(" ", "-")
        return next((r for r in w["records"] if any(re.search(p, f) for p in r["paths"])), None)

    def orient(self, text: str, names=(), files=None) -> dict:
        w = self.world(text + " " + " ".join(names)); s = self.subject(w, text + " " + " ".join(names), names); k = self.know(w["id"]); old = k["subjects"].get(s["id"], {})
        want = list(dict.fromkeys(i for rx, ids in w["needs"].items() if re.search(rx, text + " " + " ".join(names), re.I) for i in ids))
        count = {}
        for f in files or []:
            r = self.kind(w, f)
            if r:
                count[r["id"]] = count.get(r["id"], 0) + 1
        rec = []
        for i in want:
            r = next(x for x in w["records"] if x["id"] == i)
            rec.append({"id": i, "name": r["name"], "stage": r["stage"], "state": "tables" if r.get("tables") else "here" if count.get(i) else "unknown" if files is None else "missing", "files": count.get(i, 0), "cards": 0, "before": old.get("records", {}).get(i, 0)})
        return {"world": w["id"], "subject": s["id"], "names": s["names"], "parts": s.get("parts") or {}, "none": s.get("none") or [], "note": s.get("note", ""), "records": rec, "guesses": [], "surprises": [], "found": {}, "runs": old.get("runs", 0),
                "keys": {i: list(v)[:4] for i, v in old.get("keys", {}).items()}}

    # ---- the words a model gets
    def text(self, a: dict, who="lead") -> str:
        w = self.worlds[a["world"]]; R = {r["id"]: r for r in w["records"]}; L = []
        if who == "lead" and a["records"]:
            L.append("What an experienced analyst knows before starting. It tells you where to look. It is never a fact to report.")
            L += [f"- {r['name']}: {R[r['id']]['tells']}. " + ("Not read yet." if not r["cards"] and r["state"] == "here" else f"{r['cards']} cards read." if r["cards"] else "Not in the library." if r["state"] == "missing" else "Held as tables. Plain code asks them by name and by contract number." if r["state"] == "tables" else "") for r in a["records"][:14]]
        if a["parts"] or a["none"]:
            L.append("Versions: " + "; ".join(f"{p} ({', '.join(v) or 'service not known yet'})" for p, v in a["parts"].items()) + (f". No such record is expected for: {', '.join(a['none'])}." if a["none"] else ".") + (f" {a['note']}" if a["note"] else ""))
        led = {x: v for x, v in (w.get("ledgers") or {}).items() if x not in a["none"] and (not a["parts"] or any(x in p for p in a["parts"].values()))}
        if who == "lead" and led:
            L.append("Accounting systems, for records that come from a ledger: " + "; ".join(f"{x}: {v}" for x, v in led.items()) + ".")
        if who == "lead" and a["keys"]:
            L.append("Keys seen in earlier work, good for a search: " + "; ".join(f"{next((x['name'] for x in w['keys'] if x['id'] == i), i)} {', '.join(v)}" for i, v in a["keys"].items()))
        if who == "lead" and a["found"]:
            L.append("Facts so far by stage: " + ", ".join(f"{k} {n}" for k, n in sorted(a["found"].items())))
        if w["traps"] and who != "code":
            L.append("Mistakes people make here: " + " ".join(w["traps"]))
        if who == "code" and a["records"]:
            L += ["What is known about these records. Use it to ask better questions, never as data."] + [f"- {r['name']}: {R[r['id']]['tells']}; {R[r['id']]['not']}." for r in a["records"][:8]] + [f"- Key: {x['name']}, {x['why']}." for x in w["keys"][:5]]
        return "\n".join(L)

    def label(self, wid: str, ref: str) -> str:
        """Stands behind the reference of a card, so its reader knows what it holds."""
        w = self.worlds.get(wid) or {}
        r = self.kind(w, ref) if w.get("records") else None
        return f" | kind: {r['name']}. {w['stages'].get(r['stage'], r['stage']).capitalize()}; {r['not']}" if r else ""

    # ---- wonder
    def ask(self, a: dict, model) -> list[str]:
        """Once a mission: what is not on the list? The answers are guesses. Each is worth one search and nothing more until a page holds it."""
        w = self.worlds[a["world"]]
        try:
            r = model('You are curious and you know that your list is not complete. Name records, splits or identifiers that would help with this subject and are NOT on the list. ' + ANGLES
                      + ' Reply with JSON only: {"more": [{"what": "short name", "search": "words that such a page would print", "why": "one sentence"}]}. Four at most. An empty list is a good answer.',
                      f"Subject: {', '.join(a['names'])}\n\nOn the list already:\n" + ("\n".join(f"- {r['name']}" for r in a["records"]) or "nothing: this field is new"))
            for x in (r.get("more") or [])[:4]:
                if isinstance(x, dict) and len(str(x.get("search", ""))) > 5:
                    a["guesses"].append({"what": str(x.get("what", ""))[:80], "search": str(x["search"])[:160], "why": str(x.get("why", ""))[:200], "state": "guess"})
        except Exception:  # noqa: BLE001  (without a guess the work goes on)
            pass
        return [g["search"] for g in a["guesses"]]

    def open(self, a: dict, asked=()) -> list[str]:
        """Searches that plain code owes the mission: a kind of record that is in the library and was never opened, a version nobody looked at, a guess to test."""
        w = self.worlds[a["world"]]; R = {r["id"]: r for r in w["records"]}; n = (a["names"] or [""])[0]; have = {low(q) for q in asked}
        q = [f"{n} {R[r['id']]['ask']}" for r in a["records"] if n and r["state"] in ("here", "unknown") and not r["cards"] and R[r["id"]]["ask"]]
        q += [f"{p} {' '.join(v[:1])} cost quantity" for p, v in a["parts"].items() if not a.get("seen_parts", {}).get(p)]
        q += [f"{n} {g['search']}" if n and low(n) not in low(g["search"]) else g["search"] for g in a["guesses"] if g["state"] == "guess"]
        return [x for x in dict.fromkeys(q) if low(x) not in have]

    # ---- notice, place, remember
    def absorb(self, a: dict, passages: list[dict]) -> dict:
        """Read by plain code: every new card once. What it holds is kept with the page."""
        w, new = self.worlds[a["world"]], {"terms": 0, "keys": 0, "cards": 0}
        names = [low(n) for n in a["names"]] + [low(p) for p in a["parts"]]
        with self.lk:
            k = self.know(w["id"]); s = k["subjects"].setdefault(a["subject"] or "general", {"records": {}, "keys": {}, "parts": {}, "runs": 0, "surprises": []})
            for p in passages:
                if p.get("noticed"):
                    continue
                p["noticed"] = True; new["cards"] += 1
                t, lt = p["text"], low(p["text"] + " " + p["ref"]); mine = not names or any(n in lt for n in names)
                r = self.kind(w, p["ref"])
                if r and mine:
                    for x in a["records"]:
                        x["cards"] += x["id"] == r["id"]
                    s["records"][r["id"]] = s["records"].get(r["id"], 0) + 1
                for long, short in SHORT.findall(t):
                    ws = long.split(); long = next((" ".join(ws[i:]) for i in range(len(ws) - 1, -1, -1) if ws[i][0].isupper() and letters(" ".join(ws[i:]), short)), "")
                    if long and short not in k["terms"]:
                        k["terms"][short] = {"means": long, "ref": p["ref"]}; new["terms"] += 1
                for d in w["keys"]:
                    for v in re.findall(d["re"], t) if mine else []:
                        v = re.sub(r"[-\s]", "", v) if d["id"] == "piid" else v
                        if v not in s["keys"].setdefault(d["id"], {}) and len(s["keys"][d["id"]]) < 200:
                            s["keys"][d["id"]][v] = p["ref"]; new["keys"] += 1
                for part in a["parts"]:
                    if low(part) in lt:
                        a.setdefault("seen_parts", {})[part] = a.get("seen_parts", {}).get(part, 0) + 1
                for g in a["guesses"]:                        # a guess holds when a page about this subject prints its words
                    ws = [x for x in re.findall(r"[a-z0-9]{4,}", low(g["search"])) if x not in names]
                    if g["state"] == "guess" and mine and ws and sum(x in lt for x in ws) >= max(2, .7 * len(ws)):
                        g.update(state="seen", ref=p["ref"]); s.setdefault("learned", []).append({x: g[x] for x in ("what", "search", "why", "ref")})
            a["keys"] = {i: list(v)[:4] for i, v in s["keys"].items() if v}
            self._keep(w["id"], k)
        return new

    def stage(self, f: dict, r: dict | None, said=None) -> str:
        """Asked for, proposed, enacted, spent ... A paper that is no law can not give its own year's amount as enacted, whatever words it uses."""
        if said is None:
            wide = low(f"{f.get('subject', '')} {f.get('fact', '')} {f.get('quote', '')}"); said = [n for n, rx in STAGE if re.search(rx, wide)]
        st = said[0] if len(said) == 1 else (r["stage"] if r and (not said or r["stage"] in said) else said[0] if said else "")
        if st == "enacted" and r and r["stage"] == "proposed":
            t = low(f"{f.get('fact', '')} {f.get('period', '')}"); m = re.search(r"\benacted\b|\bappropriated\b|public law \d+-\d+", t); own = (self.card(f.get("ref", "")) if self.card else None) or {}
            Y = sorted((min(abs(x.start() - m.end()), abs(x.end() - m.start())), int(x[1]) if len(x[1]) == 4 else 2000 + int(x[1])) for x in re.finditer(r"(?:fiscal years?|fy)\s*'?((?:19|20)\d\d|\d\d)\b", t)) if m else []
            if not (m and (m[0].startswith("public law") or Y and own.get("fy") and Y[0][1] < int(own["fy"]))): st = "proposed"      # a report also prints what was enacted the year before
        return st

    def place(self, a: dict, f: dict, passage: dict | None) -> None:
        """What a number is, next to the number. What does not fit the picture is kept and shown, never dropped: it may be the picture that is wrong."""
        w = self.worlds[a["world"]]; r = self.kind(w, f.get("ref", "")); t = low(f"{f.get('subject', '')} {f.get('fact', '')}"); wide = t + " " + low(f.get("quote", ""))
        said = [n for n, rx in STAGE if re.search(rx, wide)]
        f["rec"] = r["name"] if r else ""
        f["stage"] = self.stage(f, r, said)
        f["part"] = next((p for p in a["parts"] if low(p) in wide), "")
        f["who"] = next((n for n, rx in w["services"].items() if re.search(rx, wide, re.I)), "") or ((a["parts"].get(f["part"]) or [""])[0] if len(a["parts"].get(f["part"]) or []) == 1 else "")
        f["dollars"] = "base-year" if re.search(r"base[- ]year|constant|\bby ?20\d\d", wide) else "then-year" if re.search(r"then[- ]year|current dollars|\bty\b", wide) else ""
        if passage:
            bound(f, passage["text"] if isinstance(passage, dict) else str(passage), a.get("names") or [])
        if f["stage"]:
            a["found"][f["stage"]] = a["found"].get(f["stage"], 0) + 1
        odd = f"{f['who']} is not expected here" if f["who"] in a["none"] else f"{f['part']} was expected for {' and '.join(a['parts'][f['part']])}, this says {f['who']}" if f["part"] and f["who"] and a["parts"][f["part"]] and f["who"] not in a["parts"][f["part"]] else ""
        if odd and len(a["surprises"]) < 20:
            a["surprises"].append({"fact": f["id"], "why": odd, "text": f["fact"][:200], "ref": f.get("ref", "")})

    def close(self, a: dict) -> None:
        with self.lk:
            k = self.know(a["world"]); s = k["subjects"].setdefault(a["subject"] or "general", {"records": {}, "keys": {}, "parts": {}, "runs": 0, "surprises": []})
            s["runs"] = s.get("runs", 0) + 1; s["at"] = time.time(); s["names"] = a["names"]
            s["surprises"] = (s.get("surprises", []) + a["surprises"])[-40:]; s["picture"] = [{x: r[x] for x in ("id", "name", "stage", "state", "files", "cards")} for r in a["records"]]
            s["parts"] = {p: {"services": v, "cards": a.get("seen_parts", {}).get(p, 0)} for p, v in a["parts"].items()}; s["open"] = [g["what"] for g in a["guesses"] if g["state"] == "guess"]
            k["runs"] += 1
            self._keep(a["world"], k)

    def unread(self, a: dict) -> list[str]:
        return [r["name"] for r in a["records"] if r["state"] == "here" and not r["cards"]]

    def report(self, a: dict) -> list[str]:
        """What this work should rest on, and what it rests on."""
        st = {"here": "in the library", "missing": "not in the library", "tables": "held as tables, asked by plain code", "unknown": "not checked", "raw": "downloaded, read from the raw store"}
        L = ["", "## What this work should rest on", "", "| Kind of record | What it holds | Library | Cards read |", "|---|---|---|---|"] + [f"| {r['name']} | {self.worlds[a['world']]['stages'].get(r['stage'], r['stage'])} | {st[r['state']]} | {r['cards'] or 'none'} |" for r in a["records"]]
        if a["parts"]:
            L += ["", "Versions seen: " + ", ".join(f"{p} {a.get('seen_parts', {}).get(p, 0)} cards" for p in a["parts"]) + "."]
        for t, xs in (("Does not fit the picture", [f"{x['fact']}: {x['why']} ({x['ref']})" for x in a["surprises"]]), ("Looked for on a guess", [f"{g['what']}: " + (f"found, {g['ref']}" if g["state"] == "seen" else "no page found") for g in a["guesses"]])):
            if xs:
                L += ["", f"### {t}", ""] + [f"- {x}" for x in xs]
        return L if a["records"] or a["guesses"] else []

    # ---- for the page
    def view(self) -> dict:
        out = []
        for i, w in self.worlds.items():
            k = self.know(i)
            if i == "open" and not k["subjects"]:
                continue
            out.append({"id": i, "name": w["name"], "checked": w.get("checked", ""), "records": len(w["records"]), "terms": len(k["terms"]), "latest": [{"s": s, **v} for s, v in list(k["terms"].items())[-8:]],
                        "subjects": [{"id": s, "names": v.get("names") or [s], "runs": v.get("runs", 0), "at": v.get("at"), "picture": v.get("picture") or [], "parts": v.get("parts") or {}, "surprises": v.get("surprises", [])[-6:], "open": v.get("open") or [], "learned": v.get("learned", [])[-8:],
                                      "keys": [{"name": d["name"], "n": len(v["keys"].get(d["id"], {}))} for d in w["keys"] if v.get("keys", {}).get(d["id"])]} for s, v in sorted(k["subjects"].items(), key=lambda x: -(x[1].get("at") or 0))[:12]]})
        return {"worlds": out}


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] != "brief":
        print(__doc__); sys.exit(1)
    A = Atlas(Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA")) / "logs/hub-lab")
    a = A.orient(" ".join(sys.argv[2:])); print(A.text(a) or "This field is new. Describe it in a world file, or let a mission learn it.")
