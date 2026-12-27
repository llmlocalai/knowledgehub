"""kh_lab.py - what the flow runner does beyond one mission: many solutions, tuning, and learning from its own failures.

Everything here runs on the Mac's own models. Claude Code is the coach: it sees a ticket when the local models are
stuck and answers with a rule. That rule must pass the same trial as a rule the Mac wrote itself.

  design    brief -> approve -> solutions                    plain words become a solution brief anyone can run again
  teach     lead -> search -> worker -> reconcile -> checker -> approve -> dataset      training rows and a sealed exam
  tune      base -> dataset -> approve -> tune -> exam -> serve                         an adapter, kept only if it wins
  improve   harvest -> lesson -> trial -> approve -> playbook                          a lesson, kept only if the score rises

Files, all under logs/hub-lab/: solutions/<id>.json, ledgers/<id>.json, rows.jsonl, playbook.json, adapters.json, coach/<id>.json
"""
from __future__ import annotations

import hashlib, json, random, re, threading, time, uuid
from math import comb
from pathlib import Path

import kh_case, kh_owner, kh_tie
from kh_flows import Bad, Cut, Fail, Flows, LIVE, _norm, json_part, quote_ok  # noqa: F401

SLUG = re.compile(r"[a-z0-9][a-z0-9-]{1,40}")
TICKET = re.compile(r"c\d{8}-\d{6}-[a-f0-9]{4}")
LISTS = {"entities": 12, "measures": 14, "sources": 12, "rules": 8, "seeds": 6}
TRIAL_N, MARGIN, MIN_EXAM, MIN_TRAIN = 60, 5, 16, 200    # MARGIN: with nothing lost, five more right is the least that luck gives under 5 % of the time


def lucky(won: int, lost: int) -> float:
    """How likely is it to win at least this many of the changed questions when the rule does nothing? (one-sided sign test)
    The old gate, two more of 16, let a useless rule through about 28 % of the time, and 63 % over three tries."""
    n = won + lost
    return sum(comb(n, k) for k in range(won, n + 1)) / 2 ** n if n else 1.0
WHO = {"lead": "the lead, who plans searches", "worker": "the worker, who pulls facts out of passages", "expert": "the specialist, who answers from passages"}
TOPICS = ["apportionment and reapportionment", "expired and canceled appropriations", "Antideficiency Act violations", "reimbursable orders", "USSGL budgetary accounts",
          "fund balance with Treasury", "GTAS edit checks", "undelivered orders and accounts payable", "Statement of Budgetary Resources", "unit cost growth thresholds",
          "Selected Acquisition Report contents", "military construction funding", "working capital funds", "advance procurement and full funding", "intragovernmental transactions"]


def clean_solution(x: dict, builtin=False) -> dict:
    """A solution is data, never code. Only these fields, only short text."""
    if not isinstance(x, dict):
        raise Bad("a solution must be one record")
    name, goal = str(x.get("name", "")).strip()[:80], str(x.get("goal", "")).strip()[:600]
    sid = str(x.get("id") or "-".join(re.findall(r"[a-z0-9]+", name.lower())[:6]))[:40].strip("-")
    if not name or len(goal) < 20 or not SLUG.fullmatch(sid):
        raise Bad("a solution needs a name and a goal of at least 20 characters")
    out = {"id": sid, "name": name, "family": str(x.get("family") or "Other").strip()[:40], "goal": goal, "builtin": builtin}
    for k, n in LISTS.items():
        v = x.get(k) or []
        out[k] = [str(i).strip()[:200] for i in (v if isinstance(v, list) else [v]) if str(i).strip()][:n]
    if not out["measures"]:
        raise Bad("a solution must say which facts it looks for")
    out["grid"] = []                                         # searches that code makes one by one, so no year is forgotten: {"q": "... FY{y} ...", "from": 2017, "to": 2027}
    for g in (x.get("grid") if isinstance(x.get("grid"), list) else [])[:4]:
        q, a, z = str((g or {}).get("q", "")).strip()[:200], (g or {}).get("from"), (g or {}).get("to")
        if len(q) > 10 and ("{y}" not in q or isinstance(a, int) and isinstance(z, int) and 1950 < a <= z < a + 40):
            out["grid"].append({"q": q, **({"from": a, "to": z} if "{y}" in q else {})})
    return out


def grid(x: dict) -> list[str]:
    return [g["q"].replace("{y}", str(y)) for g in x.get("grid") or [] for y in (range(g["to"], g["from"] - 1, -1) if "from" in g else [0])]


def brief_text(x: dict) -> str:
    return "\n".join([f"{x['name']} ({x['family']})", "", x["goal"], ""] + [f"{t}:\n" + "\n".join(f"- {i}" for i in x[k]) + "\n" for k, t in
                     (("entities", "Names to look for"), ("measures", "Facts to find"), ("sources", "Documents to prefer"), ("rules", "Rules"), ("seeds", "First searches")) if x[k]])


class Lab(Flows):
    def __init__(self, *a, home: Path, builtin: Path, base_model="", **kw):
        self.home, self.base_model = Path(home), base_model
        for d in ("solutions", "ledgers", "coach", "data", "adapters"):
            (self.home / d).mkdir(parents=True, exist_ok=True)
        self.builtin = [clean_solution(x, True) for x in json.loads(Path(builtin).read_text())]
        self.lk = threading.RLock()
        super().__init__(*a, **kw)
        threading.Thread(target=self._autopilot, daemon=True).start()

    # ---- small files
    def _get(self, rel, default):
        try:
            return json.loads((self.home / rel).read_text())
        except (OSError, ValueError):
            return default

    def _put(self, rel, obj):
        f = self.home / rel
        t = f.with_name(f.name + ".tmp")
        t.write_text(json.dumps(obj, indent=1, default=str)); t.replace(f)

    # ---- solutions
    def solutions(self) -> list[dict]:
        own = []
        for f in sorted((self.home / "solutions").glob("*.json")):
            try:
                own.append(clean_solution(json.loads(f.read_text())))
            except (OSError, ValueError, Bad):
                continue
        ids = {x["id"] for x in own}
        out = own + [x for x in self.builtin if x["id"] not in ids]
        for x in out:
            led = self._get(f"ledgers/{x['id']}.json", [])
            x["facts"], x["breaks"] = len(led), len(kh_tie.tie(json.loads(json.dumps(led)))["breaks"])
            x["runs"] = sum(1 for s in self.mem.values() if s["params"].get("solution") == x["id"])
        return out

    def solution(self, sid: str) -> dict | None:
        x = next((x for x in self.solutions() if x["id"] == sid), None)
        return {**x, "ledger": self._get(f"ledgers/{sid}.json", [])[-600:]} if x else None

    def extra_params(self, m, p):
        if m == "solve":
            sid = str(p.get("solution", ""))
            x = next((x for x in self.solutions() if x["id"] == sid), None)
            if not x:
                raise Bad("pick a solution")
            return {"solution": sid, "title": x["name"]}
        if m == "tune":
            try:
                it = int(p.get("iters") or 600)
            except (TypeError, ValueError):
                raise Bad("iterations must be a number") from None
            return {"iters": max(50, min(3000, it)), "title": "Train and test an adapter"}
        if m == "improve":
            t = str(p.get("ticket") or "")
            if t and not (TICKET.fullmatch(t) and self._get(f"coach/{t}.json", {}).get("reply")):
                raise Bad("that ticket has no answer yet")
            return {"ticket": t, "title": "Test the coach's rule" if t else "Learn from recent failures"}
        return {}

    def mission_text(self, s):
        b = s["ctx"].get("brief")
        return ((brief_text(b) + (f"\nFocus for this run: {s['params']['ask']}" if s["params"]["ask"] else "")) if b else s["params"]["ask"]) + kh_owner.brief_text(s["params"].get("brief"))

    def solve_brief(self, s, b):
        x = self.solution(s["params"]["solution"])
        if not x:
            raise Fail("that solution is gone")
        c = s["ctx"]
        led = x.pop("ledger")
        c["brief"] = {k: x[k] for k in ("id", "name", "family", "goal", "grid", *LISTS)}
        have = {(f.get("fact"), f.get("ref")) for f in led}  # what an earlier run found and the owner has not judged yet: known, so nobody searches for it twice, and not accepted
        led = led + [{**f, "pending": True, "quote": f.get("quote", "")} for f in kh_case.Case(self.home / "case", x["id"], x["entities"] or [x["name"]]).s["facts"] if (f["fact"], f["ref"]) not in have]
        c["ledger"] = [{**f, "id": f"F{i + 1}", "round": 0} for i, f in enumerate(led[-600:])]
        self._tell(s, b, "out", f"{x['name']}: {len(x['measures'])} kinds of fact to find. Starting from {len(c['ledger'])} accepted facts.")

    def least_rounds(self, m, params):
        n = len(grid(self.solution(params["solution"]) or {})) if m == "solve" else 0
        return min(10, -(-n // 6) + 1) if n else 1

    def still_listed(self, s):
        return sum(q not in s["ctx"].get("asked", []) for q in grid(s["ctx"]["brief"])) if s["mission"] == "solve" and s["ctx"].get("brief") else 0

    def solve_lead(self, s, b):
        c = s["ctx"]
        if s["round"] == 1 and not c.get("asked") and c["brief"]["seeds"] and not c["ledger"]:
            c["asked"] = c["queries"] = list(c["brief"]["seeds"])[:4]
            self._tell(s, b, "out", "First searches from the brief: " + "; ".join(c["queries"]))
        elif not c.get("direction") and s["round"] == 1 and c["ledger"] and grid(c["brief"]):
            c["queries"] = []                                # a run that starts from facts goes through the years first
        else:
            self.s_lead(s, b)
        more = [q for q in grid(c["brief"]) if q not in c.setdefault("asked", [])][:6]
        if more:                                             # what can be listed is listed by code. The model plans the rest
            c["queries"] = (c.get("queries") or []) + more
            c["asked"] = c["asked"] + more
            c.pop("dry", None)
            self._tell(s, b, "out", f"{len(more)} searches from the list of the brief, {sum(q not in c['asked'] for q in grid(c['brief']))} still to come.")
        return None

    def _join(self, s, new: list[dict]) -> tuple[int, int]:
        """Facts into the solution's own ledger, each one once. (joined, in the ledger now)"""
        sid = s["params"]["solution"]
        with self.lk:
            led = self._get(f"ledgers/{sid}.json", [])
            have = {_norm(f["fact"]) for f in led}
            add = [{**f, "flow": s["id"], "at": time.strftime("%Y-%m-%d")} for f in new if _norm(f["fact"]) not in have]
            self._put(f"ledgers/{sid}.json", led + add)
        return len(add), len(led) + len(add)

    def tables_join(self, s, b):
        """Facts from tables that prove themselves do not wait for the owner's answer about the others. The answer key is held against what is accepted so far."""
        led = s["ctx"].get("ledger") or []
        new = [f for f in led if f.get("by") == "table" and f.get("round") and f.get("ok", True)]
        if not new:
            return
        n, _ = self._join(s, new)
        self._tell(s, b, "out", f"{n} facts from tables that prove themselves joined the ledger.")
        self._key(s, b, new + [f for f in led if not f.get("round") and f.get("ok", True)])

    def solve_ledger(self, s, b):
        """Accepted facts join the solution's own ledger, so the next run starts ahead."""
        n, total = self._join(s, [f for f in s["ctx"].get("ledger") or [] if (f.get("round") or f.get("pending")) and f.get("ok", True)])
        self._tell(s, b, "out", f"{n} facts joined the ledger. It now holds {total}.")

    # ---- design: words in, a solution brief out
    def design_brief(self, s, b):
        c = s["ctx"]
        ex = {k: self.builtin[0][k] for k in ("name", "family", "goal", *LISTS)}
        r = self._ask_json(s, b, "worker", "You turn a request into a brief for an evidence search over a library of DoD financial documents: regulations, statutes, OMB and Treasury guidance, "
                           "budget justification books, acquisition reports, GAO, CRS and audit reports. The fleet that runs it can only search the library, copy exact quotes and compare values. "
                           "Reply with JSON only, with the same fields as this example:\n" + json.dumps(ex),
                           f"Request: {s['params']['ask']}{kh_owner.brief_text(s['params'].get('brief'))}" + (("\n\n" + self.atlas.text(self.atlas.orient(s["params"]["ask"], (), self.names_fn() if self.names_fn else None))) if self.atlas else "") + "".join(f"\n\nThe owner sent the last brief back: {n}" for n in c.get("notes") or []))
        try:
            x = clean_solution({**(r if isinstance(r, dict) else {}), "id": None})
        except Bad as e:
            raise Fail(f"the draft is not usable: {e}") from e
        taken = {y["id"] for y in self.solutions()}
        while x["id"] in taken:
            x["id"] = x["id"][:34] + "-" + uuid.uuid4().hex[:4]
        c["draft"] = x
        self._tell(s, b, "out", f"Brief drafted: {x['name']}.")

    def design_approve(self, s, b):
        k, note = self._wait_owner(s, b, "Is this the solution you want? Approve it to put it on the shelf, or say what to change.", brief_text(s["ctx"]["draft"]))
        if k == "send_back":
            s["ctx"].setdefault("notes", []).append(note)
            return "brief", "sent_back", note
        return None

    def design_solutions(self, s, b):
        x = s["ctx"]["draft"]
        self._put(f"solutions/{x['id']}.json", x)
        s["result"] = brief_text(x) + f"\nSaved as {x['id']}. Run it from the Solutions page."
        self._tell(s, b, "out", f"{x['name']} is on the shelf.")

    # ---- teach: rows and the sealed exam, from the library
    @staticmethod
    def bucket(ref: str) -> str:
        """The split goes by document, so no exam document ever reaches training."""
        n = int(hashlib.md5(ref.split("::")[0].encode()).hexdigest(), 16) % 10
        return "exam" if n == 0 else "valid" if n == 1 else "train"

    def rows(self) -> list[dict]:
        try:
            return [json.loads(x) for x in (self.home / "rows.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
        except (OSError, ValueError):
            return []

    def teach_lead(self, s, b):
        s["ctx"].setdefault("ledger", [])
        return self.s_lead(s, b)

    def teach_worker(self, s, b):
        calls = 0
        s["ctx"].setdefault("found", [])
        for fresh in self._batches(s, 14000):
            calls += 1
            for r in self._ask_parts(s, b, "worker", 'You write study questions from passages. Each question must stand alone, name the law, form, account or program it asks about, and have one right answer in the passage. '
                           'Never write "the passage" or "the text". The key is the shortest part of the answer that proves it right: a number, a section, an account or a term, copied from the quote. '
                           'Reply with JSON only: {"rows": [{"passage": "P1", "question": "...", "answer": "one or two sentences", "quote": "copied exactly from the passage", "key": "..."}]}. Two rows per passage at most. Skip a passage that states no clear fact.',
                           f"Topic: {s['params']['ask']}\n\nPassages:\n", fresh):
                s["ctx"]["found"] += [x for x in (r.get("rows") if isinstance(r, dict) else r) or [] if isinstance(x, dict)][:40]
        self._tell(s, b, "out", f"{len(s['ctx']['found'])} questions proposed from {calls} readings." if calls else "No new passages to write from.")
        return None

    def teach_reconcile(self, s, b):
        c = s["ctx"]
        got, text = c.setdefault("ledger", []), {p["id"]: p for p in c["passages"]}
        have = {_norm(r["question"]) for r in self.rows()} | {_norm(r["question"]) for r in got}
        new = bad = 0
        for x in c.get("found") or []:
            p, q, a, k = text.get(str(x.get("passage"))), str(x.get("question", "")).strip(), str(x.get("answer", "")).strip(), str(x.get("key", "")).strip()
            nk = _norm(k)
            why = ("no such passage" if not p else "quote not in the source" if not quote_ok(x.get("quote", ""), p["text"]) else "key not in the quote" if not nk or nk not in _norm(x["quote"])
                   else "key not in the answer" if nk not in _norm(a) else "the question gives the answer away" if f" {nk} " in f" {_norm(q)} " else "question leans on the passage" if re.search(r"\b(the|this) (passage|text|document|excerpt)\b", q, re.I)
                   else "question too short" if len(q) < 25 else "repeat" if _norm(q) in have else "")
            if why:
                bad += why != "repeat"
                if why != "repeat":
                    c.setdefault("rejects", []).append(f"{why}: {q[:120]}")
                continue
            have.add(_norm(q)); new += 1
            got.append({"id": f"F{len(got) + 1}", "fact": q[:400], "question": q[:500], "answer": a[:700], "quote": str(x["quote"])[:700], "key": k[:120], "ref": p["ref"], "set": self.bucket(p["ref"]), "round": s["round"], "ok": True})
        c["found"] = []
        n = {k: sum(1 for r in got if r["set"] == k) for k in ("train", "valid", "exam")}
        s["score"] = {"facts": len(got), "new": new, "dropped": bad, "breaks": n["exam"]}
        self._tell(s, b, "out", f"{new} new rows, {bad} dropped. {n['train']} train, {n['valid']} valid, {n['exam']} sealed for the exam.", score=s["score"])
        if c.pop("dry", False) or not new or s["round"] >= s["rounds"]:
            return None
        return "lead", "breaks", f"Round {s['round']} gave {new} rows. The lead looks for more."

    def teach_checker(self, s, b):
        led = s["ctx"].get("ledger") or []
        if not led:
            raise Fail("no row passed the checks for this topic. Try a narrower topic")
        r = self._ask_json(s, b, "checker", 'You review exam questions. List one only when its answer is wrong for its quote, or when the question could fairly be answered another way. Reply with JSON only: {"disputed": [{"id": "F1", "why": "..."}]}.',
                           "\n".join(f"{x['id']}: {x['question']}\n   answer: {x['answer']}\n   quote: \"{x['quote']}\"" for x in led[-60:]))
        bad = {str(x.get("id")): str(x.get("why", ""))[:200] for x in (r.get("disputed") if isinstance(r, dict) else r) or [] if isinstance(x, dict)}
        for x in led:
            if x["id"] in bad:
                x.update(ok=False, why=bad[x["id"]])
        self._tell(s, b, "out", f"{len(bad)} rows disputed and set aside.")

    def teach_approve(self, s, b):
        ok = [x for x in s["ctx"]["ledger"] if x["ok"]]
        k, note = self._wait_owner(s, b, f"{len(ok)} rows are ready. Keep them, or send the lead back with a direction.",
                                   "\n\n".join(f"Q: {x['question']}\nA: {x['answer']}\n   {x['ref']} ({x['set']})" for x in ok[:40]))
        if k == "send_back":
            s["ctx"]["direction"] = note
            return "lead", "sent_back", note
        picks = s["ctx"].pop("picks", None)
        if picks is not None:                                # each row was judged on its own
            for i, x in enumerate(ok[:60]):
                x["ok"] = picks.get(f"R{i}") is True
        return None

    def teach_dataset(self, s, b):
        ok = [x for x in s["ctx"]["ledger"] if x["ok"]]
        with self.lk, open(self.home / "rows.jsonl", "a", encoding="utf-8") as f:
            for x in ok:
                f.write(json.dumps({**{k: x[k] for k in ("question", "answer", "quote", "key", "ref", "set")}, "topic": s["params"]["ask"][:120], "flow": s["id"], "at": time.strftime("%Y-%m-%d")}) + "\n")
        t = self.tuning()["counts"]
        s["result"] = f"{len(ok)} rows kept. The bank now holds {t['train']} training rows, {t['valid']} validation rows and {t['exam']} sealed exam questions."
        self._tell(s, b, "out", s["result"])

    # ---- tune
    def tuning(self) -> dict:
        rs = self.rows()
        tp: dict = {}
        for r in rs:
            tp[r.get("topic", "")] = tp.get(r.get("topic", ""), 0) + 1
        return {"counts": {k: sum(1 for r in rs if r["set"] == k) for k in ("train", "valid", "exam")}, "need": {"train": MIN_TRAIN, "exam": MIN_EXAM},
                "topics": sorted(tp.items(), key=lambda x: -x[1])[:30], "suggest": [t for t in TOPICS if t not in tp][:8], "adapters": self._get("adapters.json", []), "serving": self._get("serving.json", {}).get("adapter", ""), "base": self.base_model}

    def tune_base(self, s, b):
        if not self.base_model:
            raise Fail("the harness contract names no specialist model")
        self._tell(s, b, "out", f"Base model: {self.base_model}.")

    def tune_dataset(self, s, b):
        rs = self.rows()
        n = {k: [r for r in rs if r["set"] == k] for k in ("train", "valid", "exam")}
        if len(n["train"]) < MIN_TRAIN or len(n["exam"]) < MIN_EXAM or len(n["valid"]) < 5:
            raise Fail(f"not enough rows yet: {len(n['train'])} of {MIN_TRAIN} to train, {len(n['valid'])} of 5 to validate, {len(n['exam'])} of {MIN_EXAM} for the exam. Run Write training rows on more topics")
        if {r["ref"].split("::")[0] for r in n["exam"]} & {r["ref"].split("::")[0] for r in n["train"] + n["valid"]}:
            raise Fail("an exam document is also in training. The split is broken, so the exam would mean nothing")
        d = self.home / "data" / s["id"]
        d.mkdir(parents=True, exist_ok=True)
        sysm = "You are a DoD financial management specialist. Answer plainly and name the rule, account or document that settles it."
        for k in ("train", "valid"):
            (d / f"{k}.jsonl").write_text("".join(json.dumps({"messages": [{"role": "system", "content": sysm}, {"role": "user", "content": r["question"]}, {"role": "assistant", "content": r["answer"]}]}) + "\n" for r in n[k]), encoding="utf-8")
        (d / "exam.json").write_text(json.dumps({"system": sysm, "rows": n["exam"]}), encoding="utf-8")
        s["ctx"]["n"] = {k: len(v) for k, v in n.items()}
        self._tell(s, b, "out", f"{len(n['train'])} training rows and {len(n['exam'])} sealed questions written.")

    def tune_approve(self, s, b):
        n = s["ctx"]["n"]
        k, note = self._wait_owner(s, b, "Start training on this Mac?", f"Base model: {self.base_model}\nTraining rows: {n['train']}\nValidation rows: {n['valid']}\nSealed exam: {n['exam']} questions\nIterations: {s['params']['iters']}\n\n"
                                   "Training uses the GPU and memory for a long time. The nightly learner starts at 3:15 am, so leave room before it.\nThe adapter is kept only if it beats the base model by at least 3 questions." + ("\n\nThis is a small set. Expect a pipeline test, not a better model." if n["train"] < 1000 else ""))
        if k == "send_back":
            m = re.search(r"\d{2,4}", note)
            if m:
                s["params"]["iters"] = max(50, min(3000, int(m.group())))
            return "dataset", "sent_back", note
        return None

    def tune_tune(self, s, b):
        v = self._job(s, b, "train.adapter", {"flow": s["id"], "iters": s["params"]["iters"]})
        if v.get("status") != "done":
            raise Fail("training failed: " + " ".join((v.get("tail") or [])[-4:])[:500])
        self._tell(s, b, "out", ((v.get("tail") or [""])[-1])[:300])

    def tune_exam(self, s, b):
        v = self._job(s, b, "train.exam", {"flow": s["id"]})
        r = self._get(f"data/{s['id']}/result.json", None)
        if v.get("status") != "done" or not r:
            raise Fail("the exam failed: " + " ".join((v.get("tail") or [])[-4:])[:500])
        s["ctx"]["exam"] = r
        self._tell(s, b, "out", f"Base {r['base']} of {r['n']}, adapter {r['adapter']} of {r['n']}.")

    def tune_serve(self, s, b):
        r = s["ctx"]["exam"]
        win = r["adapter"] - r["base"] >= 3
        with self.lk:
            self._put("adapters.json", self._get("adapters.json", []) + [{"id": s["id"], "at": time.strftime("%Y-%m-%d"), "base_model": self.base_model, "rows": s["ctx"]["n"]["train"], "iters": s["params"]["iters"],
                                                                         "base": r["base"], "adapter": r["adapter"], "n": r["n"], "verdict": "won" if win else "rejected"}])
        s["result"] = (f"The adapter {'won' if win else 'did not win'}: {r['adapter']} of {r['n']} against {r['base']} for the base model.\n"
                       + (f"It is in logs/hub-lab/adapters/{s['id']}. The specialist on port 8082 still serves the base model until you switch it: page Tuning, Put it to work." if win else "The base model stays. Add rows on the topics it missed, then train again.")
                       + "\n\nMissed by the adapter:\n" + "\n".join(f"- {q}" for q in r.get("missed", [])[:12]))
        self._tell(s, b, "out", s["result"].split("\n")[0])

    # ---- improve
    def playbook(self) -> dict:
        return self._get("playbook.json", {"version": 0, "rules": [], "tried": []})

    def rules(self, kind):
        return [r["rule"] for r in self.playbook()["rules"] if r["for"] == kind and r["on"]]

    def retire(self, body: dict) -> dict:
        with self.lk:
            p = self.playbook()
            r = next((r for r in p["rules"] if r["id"] == str(body.get("id"))), None)
            if not r:
                raise Bad("no such rule")
            r["on"] = bool(body.get("on")); p["version"] += 1
            self._put("playbook.json", p)
        return p

    def signals(self) -> list[str]:
        """What went wrong lately, from the record: no model involved."""
        out = []
        with self.cv:
            for s in sorted(self.mem.values(), key=lambda s: -s["started"])[:40]:
                if s["mission"] == "improve":
                    continue
                c = s["ctx"]
                if s.get("rating") and not s["rating"]["good"]:
                    out.append(f"{s['mission']}, the owner marked the result wrong: {s['rating']['note'][:200]}")
                if s["status"] == "failed":
                    out.append(f"{s['mission']} stopped at {s['at']}: {s['why'][:200]}")
                out += [f"{s['mission']}, the owner sent {e['block']} back: {e['text'][:200]}" for e in s["events"] if e["kind"] == "decision" and e["text"].startswith("Sent back")]
                out += [f"{s['mission']}, {x}" for x in (c.get("rejects") or [])[-6:]]
                out += [f"answer, the checker objected: {o[:200]}" for o in c.get("objections") or []]
                out += [f"{s['mission']}, {'the owner refused' if f.get('by') == 'owner' else 'the checker disputed'}: {f['fact'][:120]} ({f.get('why', '')[:120]})" for f in c.get("ledger") or [] if not f.get("ok", True) and f.get("fact")][:6]
        try:
            for line in reversed(self.runs_file.read_text(encoding="utf-8").splitlines()[-40:]):
                r = json.loads(line)
                if not str(r.get("status", "")).startswith("delivered") and r.get("reason"):
                    out.append(f"harness run {r['status']}: {r['reason'][:200]}")
        except (OSError, ValueError):
            pass
        return list(dict.fromkeys(out))[:60]

    def improve_harvest(self, s, b):
        c = s["ctx"]
        ex = [r for r in self.rows() if r["set"] == "exam"]
        if len(ex) < MIN_EXAM:
            raise Fail(f"a lesson needs a test, and the sealed exam holds {len(ex)} of {MIN_EXAM} questions. Run Write training rows first")
        c["signals"] = self.signals()
        if not s["params"]["ticket"] and len(c["signals"]) < 3:
            raise Fail(f"only {len(c['signals'])} failures on record. Run a few missions first, so there is something to learn from")
        self._tell(s, b, "out", f"{len(c['signals'])} failures, objections and send-backs collected.")

    def improve_lesson(self, s, b):
        c = s["ctx"]
        t = s["params"]["ticket"]
        if t and not c.get("tried"):
            r, src = self._get(f"coach/{t}.json", {})["reply"], "coach"
        else:
            src = "local"
            r = self._ask_json(s, b, "worker", "You improve a team of local models. Read what went wrong and write one short rule that would have prevented the most common failure. The rule goes into one member's instructions. "
                               "It must be general: no answer, number, section or name from a single case. Members: " + "; ".join(f"{k} = {v}" for k, v in WHO.items())
                               + '. Reply with JSON only: {"for": "lead|worker|expert", "rule": "one instruction, 300 characters at most", "why": "which failures it prevents"}.',
                               "What went wrong:\n" + "\n".join(f"- {x}" for x in c["signals"]) + "\n\nRules already in force:\n" + ("\n".join(f"- {r['for']}: {r['rule']}" for r in self.playbook()["rules"] if r["on"]) or "none")
                               + "\n\nRules that were tried and did not help:\n" + ("\n".join(f"- {x['for']}: {x['rule']}" for x in self.playbook()["tried"][-12:]) or "none"), rules=[])
        k, rule = str((r or {}).get("for", "")).strip(), " ".join(str((r or {}).get("rule", "")).split())[:300]
        if k not in WHO or len(rule) < 15:
            raise Fail("the lesson has no usable rule")
        keys = [_norm(x["key"]) for x in self.rows() if x["set"] == "exam"]
        if any(len(q) > 3 and f" {q} " in f" {_norm(rule)} " for q in keys):
            raise Fail("the rule contains an answer from the sealed exam, so it cannot be tested")
        c["rule"] = {"for": k, "rule": rule, "why": str(r.get("why", ""))[:300], "from": src}
        self._tell(s, b, "out", f"Rule for {WHO[k].split(',')[0]}: {rule}")

    def _one(self, s, b, kind, x, rules) -> bool:
        """One sealed question, one arm. Code does the grading."""
        key = _norm(x["key"])
        if kind == "lead":
            r = self._ask_json(s, b, "specialist", 'You plan searches in a DoD financial library. Reply with JSON only: {"queries": ["...", "..."]}. Two queries.', f"Find the passage that answers: {x['question']}", rules)
            for q in [str(q) for q in (r.get("queries") if isinstance(r, dict) else r) or []][:2]:
                if any(key in _norm(p.get("text", "")) and str(p.get("source")) == x["ref"].split("::")[0] for p in self.search_fn({"mode": "kb", "collection": "DOD-FM", "query": q[:480]}).get("results") or [] if len(q) > 2):
                    return True
            return False
        ps = s["ctx"].setdefault("pool", {}).get(x["question"])
        if ps is None:
            found = [str(p.get("text", ""))[:1200] for p in self.search_fn({"mode": "kb", "collection": "DOD-FM", "query": x["question"][:480]}).get("results") or []][:4]
            ps = s["ctx"]["pool"][x["question"]] = found + ([] if any(_norm(x["quote"]) in _norm(p) for p in found) else [x["quote"]])
        shown = "\n".join(f"[P{i + 1}] {p}" for i, p in enumerate(ps))
        if kind == "expert":
            t = self._ask_model(s, b, "specialist", "Answer from the passages. Put the passage id in square brackets after the statement. Two sentences at most.", f"Question: {x['question']}\n\nPassages:\n{shown}", rules)
            return key in _norm(t) and bool(re.search(r"\[P\d+\]", t))
        r = self._ask_json(s, b, "worker", 'Pull out the one fact that answers the question. The quote must be copied exactly from one passage. Reply with JSON only: {"facts": [{"passage": "P1", "fact": "...", "quote": "..."}]}.', f"Question: {x['question']}\n\nPassages:\n{shown}", rules)
        return any(isinstance(f, dict) and key in _norm(f.get("quote", "")) and any(quote_ok(f["quote"], p) for p in ps) for f in ((r.get("facts") if isinstance(r, dict) else r) or [])[:2])

    def improve_trial(self, s, b):
        c = s["ctx"]
        k, now = c["rule"]["for"], self.rules(c["rule"]["for"])
        ex = [r for r in self.rows() if r["set"] == "exam"]
        c.setdefault("seed", s["id"])
        qs = random.Random(c["seed"]).sample(ex, min(TRIAL_N, len(ex)))
        base = c.setdefault("base", {}).get(k)
        if base is None:
            base = c["base"][k] = [self._try(s, b, k, x, now) for x in qs]
            self._tell(s, b, "out", f"Without the rule: {sum(base)} of {len(qs)}.")
        new = [self._try(s, b, k, x, now + [c["rule"]["rule"]]) for x in qs]
        c["trial"] = {"n": len(qs), "before": sum(base), "after": sum(new), "won": sum(1 for a, z in zip(base, new) if z and not a), "lost": sum(1 for a, z in zip(base, new) if a and not z)}
        t = c["trial"]
        s["score"] = {"facts": t["n"], "new": t["after"], "dropped": t["lost"], "breaks": t["before"]}
        self._tell(s, b, "out", f"With the rule: {t['after']} of {t['n']}, against {t['before']} without it.")
        c["tried"] = c.get("tried", 0) + 1
        if lucky(t["won"], t["lost"]) <= 0.05:
            return None
        with self.lk:
            p = self.playbook()
            p["tried"] = (p["tried"] + [{**c["rule"], **t, "at": time.strftime("%Y-%m-%d")}])[-60:]
            self._put("playbook.json", p)
        if c["rule"]["from"] == "coach":           # tried and refused: the desk stops offering it
            tid = s["params"]["ticket"]
            self._put(f"coach/{tid}.json", {**self._get(f"coach/{tid}.json", {}), "status": "did not help"})
        if s["round"] < s["rounds"]:
            return "lesson", "trial", f"The rule did not help enough ({t['before']} to {t['after']}). Writing another."
        c["none"] = True
        return None

    def _try(self, s, b, k, x, rules):
        try:
            return bool(self._one(s, b, k, x, rules))
        except Fail as e:                      # an unusable reply is a wrong answer, a dead model is not
            if "JSON" in str(e) or isinstance(e, Cut):
                return False
            raise

    def improve_approve(self, s, b):
        c = s["ctx"]
        if c.get("none"):
            return self._tell(s, b, "out", "No rule passed the trial, so there is nothing to approve.")
        r, t = c["rule"], c["trial"]
        k, note = self._wait_owner(s, b, "This rule passed its trial. Add it to the playbook?", f"For: {WHO[r['for']]}\nRule: {r['rule']}\nWhy: {r['why']}\nWritten by: {'the coach, Claude Code' if r['from'] == 'coach' else 'the local worker model'}\n\n"
                                   f"Sealed questions right: {t['before']} of {t['n']} before, {t['after']} of {t['n']} after.\nGained {t['won']}, lost {t['lost']}.")
        if k == "send_back":
            c["signals"].insert(0, f"the owner refused the rule \"{r['rule']}\": {note}")
            return "lesson", "sent_back", note
        return None

    def improve_playbook(self, s, b):
        c = s["ctx"]
        if c.get("none"):
            t = self.open_ticket({"flow": s["id"], "note": f"{c['tried']} rules failed their trial"})
            s["result"] = f"No rule was added. {c['tried']} were tried and none gained more than luck gives.\nTicket {t['id']} is open for the coach."
            return self._tell(s, b, "out", f"The playbook is unchanged. Ticket {t['id']} asks the coach.")
        with self.lk:
            p = self.playbook()
            p["version"] += 1
            p["rules"].append({"id": f"r{p['version']}", "on": True, "at": time.strftime("%Y-%m-%d"), "flow": s["id"], **c["rule"], **c["trial"]})
            self._put("playbook.json", p)
        if s["params"]["ticket"]:
            tk = self._get(f"coach/{s['params']['ticket']}.json", {})
            self._put(f"coach/{s['params']['ticket']}.json", {**tk, "status": "used"})
        s["result"] = f"Playbook version {p['version']}. New rule for {WHO[c['rule']['for']].split(',')[0]}: {c['rule']['rule']}"
        self._tell(s, b, "out", s["result"])
        return None

    # ---- the coach's desk
    def open_ticket(self, body: dict) -> dict:
        fid, note = str(body.get("flow", "")), str(body.get("note", "")).strip()[:1500]
        with self.cv:
            s = self.mem.get(fid)
            if not s:
                raise Bad("open a ticket from a mission")
            c = s["ctx"]
            t = {"id": "c" + time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4], "at": time.strftime("%Y-%m-%d %H:%M"), "status": "open", "flow": fid, "mission": s["mission"], "ask": s["ask"] or s["title"], "note": note,
                 "stopped_at": s["at"], "why": s["why"], "events": [f"{e['block']}: {e['text'][:300]}" for e in s["events"][-30:]], "signals": (c.get("signals") or [])[:30],
                 "rules_in_force": [{"for": r["for"], "rule": r["rule"]} for r in self.playbook()["rules"] if r["on"]], "rules_that_failed": self.playbook()["tried"][-8:], "reply": None}
        self._put(f"coach/{t['id']}.json", t)
        return t

    def tickets(self) -> list[dict]:
        out = [self._get(f"coach/{f.name}", {}) for f in sorted((self.home / "coach").glob("c*.json"), reverse=True)[:40]]
        return [{k: t.get(k) for k in ("id", "at", "status", "flow", "mission", "ask", "note", "why", "reply")} for t in out if t.get("id")]

    # ---- one page for the front end
    def lab(self) -> dict:
        p = self.playbook()
        with self.cv:
            calls = sum(s.get("calls", 0) for s in self.mem.values())
        return {"solutions": self.solutions(), "tuning": self.tuning(), "playbook": p, "signals": self.signals()[:12], "tickets": self.tickets(), "autopilot": self._get("autopilot.json", {"on": False, "hour": 21}),
                "share": {"local_calls": calls, "coach_replies": sum(1 for t in self.tickets() if t.get("reply"))}, "margin": MARGIN, "trial": TRIAL_N}

    # ---- autopilot: one topic of rows, then one improvement run, each evening. Every gate still waits for the owner.
    def set_autopilot(self, body: dict) -> dict:
        try:
            h = int(body.get("hour", 21))
        except (TypeError, ValueError):
            raise Bad("the hour must be a number") from None
        a = {**self._get("autopilot.json", {}), "on": bool(body.get("on")), "hour": max(0, min(23, h))}
        self._put("autopilot.json", a)
        return a

    def tick(self, now=None) -> str:
        a, now = self._get("autopilot.json", {}), now or time.localtime()
        day = time.strftime("%Y-%m-%d", now)
        if not a.get("on") or now.tm_hour != a.get("hour") or a.get("last") == day:
            return ""
        if any(s["status"] in ("running", "paused") for s in list(self.mem.values())) or sum(1 for s in self.mem.values() if s["status"] == "waiting" and s["mission"] != "solve") >= 2:
            return "busy"
        t = self.tuning()
        learn = t["counts"]["exam"] >= MIN_EXAM and len(self.signals()) >= 3 and a.get("did") != "improve"
        self._put("autopilot.json", {**a, "last": day, "did": "improve" if learn else "teach"})
        topic = (t["suggest"] or TOPICS)[0]
        v = self.start({"mission": "improve", "rounds": 3} if learn else {"mission": "teach", "rounds": 3, "params": {"ask": topic}})
        self.mem[v["id"]]["auto"] = True
        return "improve" if learn else "teach"

    def _autopilot(self):
        while True:
            time.sleep(120)
            try:
                self.tick()
            except Exception:  # noqa: BLE001  (never let the evening run take the bridge down)
                pass
