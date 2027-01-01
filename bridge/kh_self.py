#!/usr/bin/env python3
"""kh_self.py - the framework's picture of itself, and the choice of what to do next. No subject stands in here. Stdlib only.

The conductor mends what breaks. The engine changes the scripts. This part answers the questions that nobody owned:
  what am I working on, and why this       one record of all problems: given by the owner, left open by a case, or found by the machine
  how near am I                            the share of the readers' questions that is answered, measured by code, never said by a model
  what do I expect, and was I right        a forecast before each run, and the difference after it. Who promises too much is trusted less, and that goes for itself too
  what works for this kind of problem      where the facts came from that really answered something, kept for each kind of problem and told to the next lead
  what is worth finding out                two sources that disagree, records that lie in the library and were never used, questions that a case could not place
  when do I stop                           two runs without a step: rest, each time twice as long. A person is asked only for what no search can bring
It starts read-only work by itself. It can not approve, delete, download, change code, an exam or the goal. logs/conductor/OFF stops it.
Files: logs/hub-lab/self.json, self-log.jsonl.      usage: kh_self.py        what it knows about itself, as text for any agent"""
from __future__ import annotations

import json, os, re, sys, time
from pathlib import Path

import kh_case

AI = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA"))
LAB = Path(os.environ.get("KH_LAB", AI / "logs/hub-lab"))
DAY = 86400
LEAST = .03                                                  # a run that is expected to bring less is not started: the hours go to the engine and the learner
WAIT, FOUND, NEW_EVERY = 12, 8, DAY / 2                      # results that may wait for the owner, own problems open at a time, and how often a new one may be opened
WAY = (("contract and account tables", r"^USAspending/|^SF-133/|^SAM-gov/"), ("budget workbooks", r"\.xlsx::"), ("the study of the books", r"^study$"), ("papers that are only downloaded", r"^_raw/"), ("the library", r"."))


def way(ref) -> str:
    return next(n for n, rx in WAY if re.search(rx, str(ref)))



def called(b: dict) -> str:
    """A name a person can read. The key of a question is for the machine: "surprise 097-0300 9999999999 2011"."""
    k = str(b["key"]); m = re.match(r"surprise (\S+) (\S+) (\d{4})$", k, re.I)
    if m:
        return f"Why the report and the budget book differ: {b['about']}, FY{m[3]}"[:110]
    m = re.match(r"[a-z0-9]+(?:-[a-z0-9]+){2,}: (.+)$", k, re.I)
    if m:                                                      # one ask has several open questions, and each is a problem of its own
        return f"Your ask, not met yet: {m[1].split(':')[0]}: {b['about']}"[:130]
    return (k[:1].upper() + k[1:])[:110]


class Self:
    def __init__(self, home=LAB, now=time.time):
        self.home, self.now = Path(home), now; self.cases = self.home / "case"
        try:
            self.s = json.loads((self.home / "self.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.s = {"born": now(), "now": None, "runs": [], "kinds": {}, "bias": [0.0, 0.0], "found": {}, "skip": {}}

    def keep(self):
        self.home.mkdir(parents=True, exist_ok=True); t = self.home / "self.tmp"; t.write_text(json.dumps(self.s, indent=1, ensure_ascii=False), encoding="utf-8"); t.replace(self.home / "self.json")

    def log(self, what, **kw):
        with open(self.home / "self-log.jsonl", "a", encoding="utf-8") as h:
            h.write(json.dumps({"at": self.now(), "what": what, **kw}, ensure_ascii=False) + "\n")

    # ---- what there is to do
    def trust(self) -> float:
        """What came of its own forecasts: 0.5 means that half of what it expected came true. It starts at 1 and moves slowly."""
        R = self.s["runs"][-10:]                            # the last ten runs. Old wins hid that ten runs in a row brought 3.8 points where 20 were expected (2026-12-31)
        if len(R) >= 5: return round(max(.2, min(1.5, (sum(max(0, r.get("got") or 0) for r in R) + .1) / (sum(r["expect"] for r in R) + .1))), 3)
        e, g = self.s["bias"]; return round(max(.2, min(1.5, (g + .5) / (e + .5))), 3)

    def expect(self, sol, c) -> float:
        left = 1 - (c or {}).get("share", 0); past = [r.get("gain", max(0, r["to"] - r["from"])) for r in (c or {}).get("runs") or []]
        k = self.s["kinds"].get(sol["family"], {}).get("first") or []; g = past[-1] * .6 if past else sum(k) / len(k) if k else .35
        return round(min(left, max(.02, g) * self.trust()), 3)

    def board(self, sols, waiting=None) -> list[dict]:
        """Every problem with its state and its worth. The owner's own count three times a found one. What waited long rises, so nothing is forgotten."""
        have, out, waiting = {c["id"]: c for c in kh_case.cases(self.cases)}, [], waiting or {}
        for x in sols:
            c = have.get(x["id"]); mine = x["id"] in self.s["found"]; last = (c or {}).get("at") or 0; dry = (c or {}).get("dry", 0); rest = 0 if not c else 20 * 3600 if dry < 2 else 7 * DAY * 2 ** min(3, dry - 2)
            idle = (self.now() - max(last, self.s["born"])) / DAY; e = self.expect(x, c); share = (c or {}).get("share", 0)
            why = "it is solved as far as anyone asked" if share >= 1 else f"it rests {round((last + rest - self.now()) / DAY, 1)} more days: {'two runs brought nothing' if dry >= 2 else 'it ran today'}" if c and self.now() - last < rest else f"it would bring about {round(100 * e, 1)} points, too little for an hour of the models. It comes back after {max(0, round(7 - idle, 1))} days" if c and e < LEAST and idle < 7 else ""
            out.append({"id": x["id"], "name": x["name"], "family": x["family"], "from": "found" if mine else "owner", "share": share, "runs": len((c or {}).get("runs") or []), "dry": dry, "expect": e, "worth": round(e * (1 if mine else 3) + min(.3, .02 * idle), 3), "not_now": why, "waits": waiting.get(x["id"], 0), "open": [a["ask"] for a in (c or {}).get("answers") or [] if a["state"] == "open"][:4]})
        return sorted(out, key=lambda x: (bool(x["not_now"]), -x["worth"]))

    # ---- what nobody asked yet
    def discover(self, sols, ledgers=None, holdings=None) -> dict | None:
        """One new problem at a time, from plain facts: two sources that disagree, or records that are here and that no answer ever used."""
        F = self.s["found"]; done = {c["id"]: c for c in kh_case.cases(self.cases)}
        if sum(done.get(i, {}).get("share", 0) < 1 and done.get(i, {}).get("dry", 0) < 2 for i in F) >= FOUND or F and self.now() - max(F.values()) < NEW_EVERY:
            return None
        sl = lambda t: re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")[:30]; ids = {x["id"] for x in sols}
        for sid, br in (ledgers or {}).items():
            for b in br:
                if b.get("key"):                              # a question that came out of its own lessons (kh_mind.py): a hole in an account, a line that broke the pattern, a rule that does not hold
                    i = f"ask-{abs(hash_(b['key'])) % 10 ** 8}"
                    if i in ids or i in F: continue
                    return {"id": i, "name": called(b), "family": "Asked by the owner" if sid == "asks of the owner" else "Asked by itself", "goal": b["text"][:700], "entities": [b["about"][:80]], "measures": ["what the sources say", "which source explains the difference", "how much of it is explained"], "sources": [], "rules": ["Name the paper that explains it, or say which paper would.", "An explanation counts only with its amount."], "seeds": [b["search"][:120]]}
                t = " ".join(str(b.get("text") or f"{b.get('subject', '')} {b.get('period', '')}: {' against '.join(b.get('values') or [])}").split())[:260]; i = f"why-{sl(sid)[:14]}-{abs(hash_(t)) % 10 ** 6}"
                if i not in ids and i not in F:
                    return {"id": i, "name": (f"Why this line changed: {t.split(', account')[0]}" if sid == "own ideas" else f"Why two sources disagree: {next((x['name'] for x in sols if x['id'] == sid), sid)}")[:80], "family": "Found by itself", "goal": f"A line of the budget did not stay what was asked for. Find which law, transfer or decision moved it, and what it means for the program: {t}" if sid == "own ideas" else f"Two sources give different answers to the same question. Find which holds, and why the other differs: {t}", "entities": next((x.get("entities") for x in sols if x["id"] == sid), []) or [], "measures": ["date of each source", "definition used", "what is included", "later correction"], "sources": [], "rules": ["Say which source holds and what the other one measures.", "When both can be right, say so."], "seeds": []}
        used = " ".join(str(f.get("ref", "")).lower() for c in done.values() for f in c.get("facts") or [])
        for h in sorted(holdings or [], key=lambda h: -h["n"]):
            i = f"use-{sl(h['name'])}"
            if h["n"] >= 5 and i not in ids and i not in F and not any(re.search(p, re.sub(r"[ _]", "-", used)) for p in h["paths"]):
                return {"id": i, "name": f"What we do not use yet: {h['name']}"[:80], "family": "Found by itself", "goal": f"The library holds {h['n']} files of this kind and no answer ever rested on one: {h['name']}. Find what they can answer that nothing else here can, and who would need it.", "entities": [re.sub(r"\s*\(.*", "", h["name"])], "measures": ["what the record states", "who issues it", "how often", "what it can not tell"], "sources": [h["name"]], "rules": ["Give an example from a real page for every claim."], "seeds": [f"{h['name']} example"]}
        return None

    # ---- the choice
    def choose(self, sols, waiting=None, total=0, make=None, ledgers=None, holdings=None) -> dict:
        """{"do": "solve"|"follow"|"rest", "id", "why"}. A forecast is written down before the work starts."""
        self.settle()
        x = self.discover(sols, ledgers, holdings) if make else None
        if x:
            make(x); self.s["found"][x["id"]] = self.now(); self.log("found", id=x["id"], text=x["goal"][:300]); sols = sols + [x]
        B = self.board(sols, waiting); can = [b for b in B if not b["not_now"]]; t = self.now(); mix = [r["from"] for r in self.s["runs"][-5:]]
        if total >= WAIT:
            pick, why = None, f"{total} results wait for the owner. More would only pile up."
        elif not can:
            pick, why = None, "every problem is solved, rests, or waits for the owner"
        else:
            own = [b for b in can if b["from"] == "found"]; pick = own[0] if own and "found" not in mix[-2:] else can[0]       # one run in three goes to something nobody asked for
            why = "it is the turn of a problem that it found itself" if pick["from"] == "found" and pick is not can[0] else f"it brings the most: {round(100 * pick['expect'])} points expected" + (", and it waited" if pick["worth"] > 3 * pick["expect"] + .1 else "")
        if pick:
            self.s["now"] = {"id": pick["id"], "name": pick["name"], "why": why, "at": t, "share": pick["share"], "expect": pick["expect"], "from": pick["from"], "family": pick["family"]}; self.log("chose", **self.s["now"], instead_of=[b["id"] for b in can[1:4]])
        else:
            self.s["now"] = {"id": "", "name": "", "why": why, "at": t}
        self.keep()
        return {"do": "solve" if pick else "follow", "id": pick["id"] if pick else "", "why": why}

    def settle(self):
        """The run is over: what came of the forecast?"""
        n = self.s.get("now") or {}; c = next((c for c in kh_case.cases(self.cases) if c["id"] == n.get("id")), None)
        if not n.get("id") or not c or (c.get("closed_at") or 0) < n["at"]:
            return
        # the goal grows with its own questions, so the share can fall while it learns. What counts is what was newly answered (gain)
        r = c["runs"][-1] if c["runs"] else {"from": 0, "to": 0}; got = r["gain"] if "gain" in r else round(c.get("share", 0) - n["share"], 3); k = self.s["kinds"].setdefault(n["family"], {"first": [], "ways": {}, "runs": 0})
        k["runs"] += 1
        if len(c["runs"]) == 1:
            k["first"] = (k["first"] + [got])[-8:]
        for a in c.get("answers") or []:                     # only a source that answered something counts, not one that was merely read
            for w in {way(x) for x in a["refs"]} if a["state"] != "open" else ():
                k["ways"][w] = k["ways"].get(w, 0) + 1
        self.s["bias"] = [round(.8 * self.s["bias"][0] + n["expect"], 4), round(.8 * self.s["bias"][1] + max(0, got), 4)]
        self.s["runs"] = (self.s["runs"] + [{**n, "got": got, "end": self.now(), "run": r.get("run", "")}])[-60:]; self.s["now"] = None; self.log("settled", id=n["id"], expected=n["expect"], got=got, trust=self.trust())
        self.keep()

    # ---- what it knows about itself
    def advice(self, sol) -> str:
        """For the lead of the next run: what this problem and its kind have taught."""
        c = next((c for c in kh_case.cases(self.cases) if c["id"] == sol["id"]), None); k = self.s["kinds"].get(sol.get("family", ""), {}); L = []
        if k.get("ways"):
            L.append(f"In problems of this kind the answers came from: {', '.join(f'{w} ({n})' for w, n in sorted(k['ways'].items(), key=lambda x: -x[1]))}.")
        if c:
            L.append(f"This is run {len(c['runs']) + 1}. {round(100 * c.get('share', 0))} percent of what the readers ask is answered."); o = [a for a in c.get("answers") or [] if a["state"] != "answered"]
            L += [f"Not settled: {a['ask']} ({a['why']})" for a in o[:6]]; b = [i for i, n in (c.get("blank") or {}).items() if n >= 2]
            L += [f"Two runs found nothing for: {a['ask']} Search in other words, or say who would hold it." for a in o if a["id"] in b][:3]
        return "\n".join(L)

    def say(self) -> list[str]:
        s, r = self.s, self.s["runs"]; n = s.get("now") or {}; L = []
        L.append(f"I work on: {n['name']}. Why: {n['why']}. {round(100 * n['share'])} percent of its questions were answered when I began." if n.get("id") else f"I work on no problem now: {n.get('why') or 'nothing was chosen yet'}.")
        if r:
            up = [x for x in r if x["got"] > .005]; L.append(f"Of my last {len(r)} runs {len(up)} came nearer to a goal. I expected {round(100 * sum(x['expect'] for x in r))} points and got {round(100 * sum(max(0, x['got']) for x in r))}."); t = self.trust(); L.append("I promise too much, so I count on less now." if t < .75 else "I promise too little." if t > 1.2 else "My forecasts are about right.")
            w: dict = {}
            for x in r:
                w.setdefault(x["family"], []).append(x["got"])
            a = {f: sum(v) / len(v) for f, v in w.items() if len(v) >= 2}
            if len(a) > 1:
                L.append(f"I get on best with \"{max(a, key=a.get)}\" and worst with \"{min(a, key=a.get)}\".")
        if s["found"]:
            L.append(f"I found {len(s['found'])} problems that nobody had asked about.")
        return L


def hash_(t) -> int:
    import hashlib
    return int(hashlib.sha256(t.encode()).hexdigest()[:12], 16)


def view(home, sols, waiting=None) -> dict:
    S = Self(home); return {"say": S.say(), "trust": S.trust(), "board": S.board(sols, waiting)[:14], "runs": S.s["runs"][-10:][::-1], "at": (S.s.get("now") or {}).get("at") or (S.s["runs"][-1]["end"] if S.s["runs"] else None)}


if __name__ == "__main__":
    print("\n".join(Self().say()))
