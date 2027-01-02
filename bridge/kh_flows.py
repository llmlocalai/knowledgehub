"""kh_flows.py - the flow runner behind the command center. Stdlib only, loaded by knowledgehub_bridge.py.

A flow is one mission run on the Mac. It keeps its state in logs/hub-flows/<id>.json after every step, so a
closed browser changes nothing and a restarted bridge can resume it. Each mission is a fixed list of steps.
A step may finish, stop for the owner (a gate), or send the flow back to an earlier step (a loop, with a limit).

  script   ask -> spec -> approve -> build -> verify -> reflex -> report          repair loop inside the harness
  answer   search -> rerank -> claims -> expert -> checker -> report              checker sends a weak answer back
  source   sources -> raw -> approve -> promote -> extract..index -> search       gate before anything is promoted
  solve    sources -> raw -> brief -> lead -> search -> worker -> reconcile -> checker -> approve -> ledger -> report
           reconcile sends the lead back for another round until a round finds nothing new. The brief comes from a solution (kh_lab.py)
  design, teach, tune, improve: see kh_lab.py

Nothing here takes a shell string. Jobs go through the bridge's own whitelist (start_job). Models are called by
role through the harness. One flow at a time holds the large-model lease; the others wait and say so.
"""
from __future__ import annotations

import json, os, re, sqlite3, threading, time, uuid
from pathlib import Path

import kh_atlas, kh_case, kh_identity, kh_key, kh_owner, kh_review, kh_self, kh_tie

ID = re.compile(r"\d{8}-\d{6}-[a-f0-9]{6}")
dashed = lambda p: f"{p[:6]}-{p[6:8]}-{p[8]}-{p[9:]}" if len(p) == 13 else p      # N0002415C2114 as papers print it. An order number of four signs stays as it is
RUN = re.compile(r"\d{8}-\d{6}-[a-z0-9-]{1,80}")
MISSIONS = {
    "script": ["ask", "spec", "approve", "build", "verify", "reflex", "report"],
    "answer": ["search", "rerank", "claims", "expert", "checker", "report"],
    "source": ["sources", "raw", "approve", "promote", "extract", "chunk", "embed", "index", "search", "evals"],
    "solve": ["sources", "raw", "brief", "lead", "search", "worker", "reconcile", "checker", "approve", "ledger", "report"],
    "design": ["brief", "approve", "solutions"],
    "teach": ["lead", "search", "worker", "reconcile", "checker", "approve", "dataset"],
    "tune": ["base", "dataset", "approve", "tune", "exam", "serve"],
    "improve": ["harvest", "lesson", "trial", "approve", "playbook"],
}
LOOPS = {"answer": ("checker", "expert", "recheck", 3), "solve": ("reconcile", "lead", "breaks", 10), "script": ("verify", "build", "repair", 4), "teach": ("reconcile", "lead", "breaks", 10), "improve": ("trial", "lesson", "trial", 3)}
MODEL_STEPS = {"spec", "build", "expert", "checker", "lead", "worker", "second", "brief", "lesson", "trial", "tune", "exam"}
LIVE = ("running", "waiting", "paused")


class Bad(Exception):
    pass


class Fail(Exception):
    """The step ended badly. The flow stops here and can be resumed from this step."""


class Cut(Fail):
    """A model reply stopped at the length limit, so its end is missing."""
    text = ""


def whole_forms(text: str, key: str = "measure") -> list[dict]:
    """The complete forms of a reply that was cut off. On 2026-12-30 the small model wrote two good forms and then counted account numbers up until the limit, six times 200 seconds, and the good ones were thrown away with the rest."""
    out, d = [], json.JSONDecoder()
    for m in re.finditer(r"\{", text):
        try: x = d.raw_decode(text, m.start())[0]
        except ValueError: continue
        if isinstance(x, dict) and key in x and x not in out: out.append(x)
    return out


# How long a model may think, from the first try to the last. The first is the role's own setting, so a call that fits is the same as ever.
EFFORTS = {"worker": (None, "medium", "none"), "checker": (None, "medium", "none"), "specialist": (None, None)}


class Halt(Exception):
    """The owner stopped the flow."""


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9.%$]+", " ", str(s).lower()).strip()


def quote_ok(quote: str, passage: str) -> bool:
    """A quote counts only when its words stand together in the passage. No stitching with '...'.

    How a PDF breaks a line is no difference: "de - partment" is a word, and a row of dots between a name and its amount is empty space.
    Until 2026-12-29 three of four refused quotes were true ones that failed on that (89 of 121 in the missions on record)."""
    q, p = (re.sub(r"\.{4,}", " ", str(x)) for x in (quote, passage))
    if len(_norm(q)) < 12 or "..." in q or "\u2026" in q:
        return False
    if _norm(q) in _norm(p):
        return True
    one = lambda x: re.sub(r"[^a-z0-9%$_]+", "", re.sub(r"(?<=\d)[^a-z0-9%$]+(?=\d)", "_", x.lower()))       # numbers stay apart: 1 2 is never 12
    return one(q) in one(p)


def json_part(text: str):
    """The JSON object or list in a model reply."""
    t = re.sub(r"^```[a-z]*|```$", "", str(text).strip(), flags=re.M)
    for a, b in (("{", "}"), ("[", "]")):
        i, j = t.find(a), t.rfind(b)
        if 0 <= i < j and (a == "{" or t.find("{") < 0 or i < t.find("{")):
            try:
                return json.loads(t[i:j + 1])
            except ValueError:
                continue
    i, j = t.find("["), t.rfind("]")
    if 0 <= i < j:
        return json.loads(t[i:j + 1])
    raise ValueError("no JSON in the reply")


class Flows:
    def __init__(self, root: Path, workspace: Path, runs_file: Path, start_job, job_view, cancel_job, search, model, sources, inventory):
        self.root, self.ws, self.runs_file = Path(root), Path(workspace), Path(runs_file)
        self.start_job, self.job_view, self.cancel_job = start_job, job_view, cancel_job
        self.closing = False
        self.search_fn, self.model_fn, self.sources_fn, self.inventory_fn = search, model, sources, inventory
        self.names_fn = None                                 # the bridge gives the list of library files
        self.poll = 1.5
        self.atlas = None                                    # the bridge gives it (kh_atlas.py)
        self.tables_fn = None                                # the same (kh_tables.py)
        self.raw_fn = None                                   # papers of the raw store that no search finds yet (kh_raw.py)
        self.ledger_fn = None                                # Files A, B and C: any question (kh_ledger.py)
        self.follow_fn = None                                 # follows the subject from file to file (kh_follow.py)
        self.truth_fn = None                                 # gold facts of the program papers, the money files peeled against them, announcements and the graph (kh_gold.py, kh_peel.py, kh_graph.py)
        self.line_fn = None                                  # the line of accounting out of the papers, as a filter on the money files (kh_line.py)
        self.study_fn = None                                 # relations between the tables of the budget books (kh_case.py)
        self.held_fn = None                                  # sources on hold until their check passes (kh_risk.py)
        self.mem: dict[str, dict] = {}
        self.sig: dict[str, list] = {}
        self.cv = threading.Condition(threading.RLock())
        self.lease = threading.Lock()
        self.lease_by = ""; self.breath = float(os.environ.get("KH_BREATH", 1.5))      # the pause that lets the next mission have the models
        self.root.mkdir(parents=True, exist_ok=True)
        again = []
        for f in sorted(self.root.glob("*.json"))[-200:]:
            try:
                s = json.loads(f.read_text())
            except (OSError, ValueError):
                continue
            last = next((e["kind"] for e in reversed(s.get("events") or []) if e["kind"] != "note"), "")
            if s.get("status") == "waiting" or (s.get("status") == "interrupted" and last == "gate"):
                s.update(status="running", why="", gate=None)     # it only waited for the owner: it asks its question again, and no model works for it
                self._event(s, s.get("at") or "", "note", "The bridge restarted. The question is asked again.")
                again.append(s["id"])
                self._save(s)
            elif s.get("status") in LIVE:                    # the bridge stopped while this flow ran
                s["status"] = "interrupted"
                self._event(s, s.get("at") or "", "note", "The bridge restarted during this step. Press Resume to run the step again.")
                self._save(s)
            self.mem[s["id"]] = s
        for i in sorted(again, key=lambda i: self.mem[i]["started"]):
            new = [self.mem[j] for j in again if self._older(self.mem[j], self.mem[i])]
            if new:                                          # its questions stand in the newest run of the problem
                s, n = self.mem[i], max(new, key=lambda x: x["started"]); self._take_over(n, s); s.update(status="stopped", finished=time.time()); again = [j for j in again if j != i]; self._save(s); self._save(n)
        t = threading.Timer(1, lambda: self._wake(again))      # after everything else is set up
        t.daemon = True; t.start()
        t = threading.Timer(5, self._next)                   # a list that waited when the bridge stopped goes on
        t.daemon = True; t.start()

    # ---- state
    def _save(self, s: dict) -> None:
        if self.closing:                                     # the bridge goes down and takes its jobs along: that is an interruption, not a failure
            return
        f = self.root / f"{s['id']}.json"
        t = f.with_suffix(".tmp")
        t.write_text(json.dumps(s, default=str))
        t.replace(f)

    def _event(self, s: dict, block: str, kind: str, text: str, **kw) -> None:
        s["seq"] = s.get("seq", 0) + 1
        s["events"].append({"n": s["seq"], "t": time.time(), "block": block, "kind": kind, "text": str(text)[:600], **kw})
        s["events"] = s["events"][-400:]
        s["updated"] = time.time()

    def _tell(self, s, block, kind, text, **kw):
        with self.cv:
            self._event(s, block, kind, text, **kw)
            self._save(s)

    def view(self, fid: str, since: int = 0) -> dict | None:
        with self.cv:
            s = self.mem.get(fid)
            if not s:
                return None
            v = {k: x for k, x in s.items() if k != "ctx"}
            v["events"] = [e for e in s["events"] if e["n"] > since]
            v["ledger"] = (s["ctx"].get("ledger") or [])[-60:]
            v["lease"] = self.lease_by
            return json.loads(json.dumps(v, default=str))

    def list(self) -> list[dict]:
        with self.cv:
            keep = ("id", "mission", "title", "status", "at", "round", "rounds", "started", "finished", "why", "ask", "rating", "run", "auto")
            return [{k: s.get(k) for k in keep} for s in sorted(self.mem.values(), key=lambda s: -s["started"])][:60]

    # ---- commands from the front end
    def start(self, body: dict) -> dict:
        m = str(body.get("mission", ""))
        if m not in MISSIONS:
            raise Bad("unknown mission")
        p = dict(body.get("params") or {})
        ask = str(p.get("ask", "")).strip()
        low = {"script": 20, "answer": 10, "design": 20, "teach": 5}.get(m, 0)
        if not low <= len(ask) <= 2000:
            raise Bad(f"say what you need in {low} to 2000 characters")
        params = {"ask": ask, **self.extra_params(m, p)}
        try:
            own = kh_owner.brief(p)                          # what the owner wrote next to the ask: when it is right, an example, where to look
        except kh_owner.Bad as e:
            raise Bad(str(e)) from None
        if own:
            params["brief"] = own
        if m == "source":
            sid = str(p.get("source", ""))
            row = next((x for x in self.sources_fn() if x["id"] == sid), None)
            if not row:
                raise Bad("pick a registered source")
            if row["manual"]:
                raise Bad("that source is collected by hand")
            params.update(source=sid, dest=row["dest"], title=row["title"], query=str(p.get("query", "")).strip()[:300], quiz=bool(p.get("quiz")))
        try:
            rounds = int(body.get("rounds") or 2)
        except (TypeError, ValueError):
            raise Bad("rounds must be a number") from None
        rounds = max(1, min(LOOPS[m][3] if m in LOOPS else 1, rounds))
        plan = list(MISSIONS[m])
        for x in list(body.get("extra") or [])[:4]:          # blocks plugged into open sockets
            after, kind, sid = str(x.get("after", "")), str(x.get("kind", "")), str(x.get("id", ""))
            if kind not in ("gate", "second"):
                raise Bad(f"the {kind or 'plugged-in'} block is not built yet, so this mission cannot run with it")
            if after not in plan or not re.fullmatch(r"s\d", sid):
                raise Bad("bad socket")
            if kind == "second" and (m not in ("answer", "solve") or after != "checker"):
                raise Bad("the second checker goes after the checker, in an answer or a solution run")
            plan.insert(plan.index(after) + 1, f"{kind}:{sid}")
        rounds = max(rounds, self.least_rounds(m, params))
        with self.cv:
            line = bool(body.get("line"))                    # part of a list: it takes its turn, so the open-mission limit does not refuse it
            sol = params.get("solution") if m == "solve" else None   # the same problem twice at one time finds the same facts twice. One that waits for the owner's yes does not count: the next run goes on without it
            twin = next((x for x in self.mem.values() if sol and line and x["mission"] == m and x["params"].get("solution") == sol and (x["status"] in ("queued", "running", "paused") or x["status"] == "interrupted" and x.get("updated", 0) > time.time() - 3600)), None)   # a restart cut it off: the conductor takes it up again
            if twin:
                return {**self.view(twin["id"]), "twin": True}
            if line and sum(1 for s in self.mem.values() if s["status"] == "queued") >= 20:
                raise Bad("twenty missions wait in line already")
            if not line and self._open() >= 4:
                raise Bad("four missions are open already. Finish or stop one first")
            fid = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
            s = {"id": fid, "mission": m, "title": (params.get("title") or ask)[:120], "ask": ask, "params": params, "plan": plan, "i": 0,
                 "at": plan[0].split(":")[-1], "status": "running", "round": 1, "rounds": rounds, "done": [], "gate": None, "events": [], "seq": 0,
                 "started": time.time(), "finished": None, "why": "", "result": None, "ctx": {}}
            self.mem[fid] = s
            if line:
                s.update(line=True, status="queued", auto=bool(body.get("auto")))
            self._event(s, s["at"], "start", "Waiting in line." if line else "Mission started.")
            self._save(s)
        self._next() if line else self._go(fid)
        return self.view(fid)

    def signal(self, fid: str, body: dict) -> dict:
        k, note = str(body.get("signal", "")), str(body.get("note", "")).strip()[:2000]
        picks = {str(a)[:12]: bool(v) for a, v in list((body.get("picks") or {}).items())[:80] if v is not None} if isinstance(body.get("picks"), dict) else None
        if k not in ("approve", "send_back", "pause", "resume", "stop"):
            raise Bad("unknown signal")
        with self.cv:
            s = self.mem.get(fid)
            if not s:
                raise Bad("no such mission")
            if k in ("approve", "send_back") and s["status"] != "waiting":
                raise Bad("this mission is not waiting for you")
            if k == "send_back" and len(note) < 5:
                raise Bad("say what should change")
            if k == "approve" and picks is not None:         # the owner judged each fact or row on its own
                if not any(picks.values()):
                    raise Bad("none is marked right. Mark one, or send it back")
                s["ctx"]["picks"] = picks
            if k == "approve" and s["gate"] and s["gate"].get("needs_note") and len(note) < 5:
                raise Bad("this step needs your answer in the note")
            if k == "resume" and s["status"] in ("interrupted", "failed", "stopped"):
                s.update(status="running", why="", finished=None)
                self.sig[fid] = []
                self._event(s, s["at"], "note", "Resumed by you.")
                self._save(s)
                self._go(fid)
                return self.view(fid)
            if s["status"] == "queued" and k == "stop":
                self._end(s, "stopped", "Taken out of the line by you.")
                return self.view(fid)
            if k == "stop" and s["status"] == "interrupted":
                self._end(s, "stopped", "Ended by you.")
                return self.view(fid)
            if s["status"] not in LIVE:
                raise Bad(f"this mission is {s['status']}")
            self.sig.setdefault(fid, []).append((k, note))
            self.cv.notify_all()
        return self.view(fid)

    def rate(self, body: dict) -> dict:
        """The owner's verdict on finished work. A wrong one says why, and joins what the lab learns from."""
        good, note = body.get("good"), str(body.get("note", "")).strip()[:600]
        marks = [x if isinstance(x, bool) else None for x in list(body.get("marks") or [])[:6]]
        with self.cv:
            s = self.mem.get(str(body.get("flow", "")))
            if not s or s["status"] != "done":
                raise Bad("only finished work can be rated")
            if not isinstance(good, bool):
                raise Bad("say right or wrong")
            if not good and len(note) < 5:
                raise Bad("say what is wrong, so the lab can learn from it")
            s["rating"] = {"good": good, "note": note, "at": time.time(), **({"marks": marks} if marks else {})}
            self._event(s, s["at"], "rating", ("You marked this right." if good else "You marked this wrong.") + (f" {note}" if note else ""))
            self._save(s)
        return {"id": s["id"], "status": "right" if good else "wrong"}

    def _open(self) -> int:
        """Missions that count against the limit of four. A result of a problem that only waits for a person uses no model, so it holds nobody up, whoever started it."""
        return sum(1 for s in self.mem.values() if s["status"] in LIVE and not s.get("review") and not (s["mission"] == "solve" and s["status"] == "waiting" and (s.get("auto") or s.get("line") or s["params"].get("solution"))))

    @staticmethod
    def _older(s, o) -> bool:
        """An earlier run of the same problem."""
        return o is not s and s["mission"] == o["mission"] == "solve" and bool(s["params"].get("solution")) and o["params"].get("solution") == s["params"].get("solution") and o["started"] < s["started"]

    def _take_over(self, s, o) -> int:
        """One card for each problem. What the older one still asks and the newer one does not know goes along, so nothing is lost."""
        led = s["ctx"].setdefault("ledger", []); have = {(f["fact"], f["ref"]) for f in led}; n = max([int(re.sub(r"\D", "", f["id"]) or 0) for f in led] or [0]); got = 0
        for f in o["ctx"].get("ledger") or []:
            if (f.get("round") or f.get("pending")) and f.get("by") != "table" and (f["fact"], f["ref"]) not in have:
                have.add((f["fact"], f["ref"])); got += 1; led.append({**f, "id": f"F{n + got}", "round": 0, "pending": True})
        o["why"] = f"Its questions moved to {s['id']}."
        return got

    def _rejudge(self, s) -> int:
        """Facts that wait were kept by older rules. The rule about the part a page speaks of is applied before a person sees them."""
        a = self._aware(s); n = 0
        if not a:
            return 0
        text = {p["ref"]: p["text"] for o in list(self.mem.values()) if o is s or o["params"].get("solution") == s["params"].get("solution") for p in o["ctx"].get("passages") or []}
        for f in s["ctx"].get("ledger") or []:
            if (f.get("round") or f.get("pending")) and "scope" not in f and text.get(f["ref"]):
                n += kh_atlas.bound(f, text[f["ref"]], a["names"])
        return n

    def _next(self) -> None:
        """Start the next mission of the list: one at a time, and none while four missions are open."""
        with self.cv:
            if any(s.get("line") and s["status"] in ("running", "paused") and not s.get("review") for s in self.mem.values()) or self._open() >= 4:
                return
            s = min((s for s in self.mem.values() if s["status"] == "queued"), key=lambda s: (s["started"], s["id"]), default=None)
            if not s:
                return
            s.update(status="running", started=time.time())
            self._event(s, s["at"], "note", "Its turn. Mission started.")
            self._save(s)
        self._go(s["id"])

    def _go(self, fid):
        threading.Thread(target=self._run, args=(fid,), daemon=True, name=f"flow-{fid}").start()

    # ---- the loop
    def _check(self, s) -> None:
        """Between and inside steps: obey pause and stop."""
        with self.cv:
            q = self.sig.setdefault(s["id"], [])
            while True:
                ks = [k for k, _ in q]
                if "stop" in ks:
                    raise Halt()
                if "pause" in ks and "resume" not in ks[ks.index("pause"):]:
                    if s["status"] != "paused":
                        s["status"] = "paused"
                        self._event(s, s["at"], "note", "Paused by you.")
                        self._save(s)
                    self.cv.wait(2)
                    continue
                if s["status"] == "paused":
                    s["status"] = "running"
                    self._event(s, s["at"], "note", "Resumed by you.")
                    self._save(s)
                q[:] = [x for x in q if x[0] not in ("pause", "resume")]
                return

    def _wait_owner(self, s, block, title, body="", needs_note=False) -> tuple[str, str]:
        self._drop_lease(s)                                  # never hold the models while waiting for a person
        with self.cv:
            self.sig[s["id"]] = [x for x in self.sig.get(s["id"], []) if x[0] == "stop"]
            s.update(status="waiting", gate={"block": block, "title": title, "body": str(body)[:20000], "needs_note": needs_note})
            self._event(s, block, "gate", title)
            self._save(s)
            self._next()
            while True:
                for k, note in self.sig.get(s["id"], []):
                    if k == "stop":
                        raise Halt()
                    if k in ("approve", "send_back"):
                        self.sig[s["id"]] = []
                        s.update(status="running", gate=None)
                        self._event(s, block, "decision", ("Approved." if k == "approve" else "Sent back.") + (f" {note}" if note else ""))
                        self._save(s)
                        return k, note
                self.cv.wait(2)

    def _run(self, fid):
        s = self.mem[fid]
        try:
            while s["i"] < len(s["plan"]):
                self._check(s)
                name = s["plan"][s["i"]]
                kind, _, sid = name.partition(":")
                block = sid or kind
                with self.cv:                                # where it stands and the record of it change together: a restart in between must not find two answers
                    s["at"] = block
                    self._tell(s, block, "step", "Started.")
                if kind in MODEL_STEPS and self.lease_by != fid:
                    self._take_lease(s, block)
                back = (getattr(self, f"{s['mission']}_{kind}", None) or getattr(self, "s_" + kind))(s, block)
                with self.cv:
                    if back:
                        to, loop, why = back
                        j = next(n for n, x in enumerate(s["plan"]) if x.partition(":")[0] == to)
                        if loop != "sent_back":
                            s["round"] += 1
                        self._event(s, block, "loop", why, to=to, loop=loop, round=s["round"])
                        s["done"] = [d for d in s["done"] if d not in [x.split(":")[-1] for x in s["plan"][j:]]]
                        s["i"] = j
                    else:
                        s["done"].append(block)
                        s["i"] += 1
                    self._save(s)
            with self.cv:
                s.update(status="done", finished=time.time())
                self._event(s, s["at"], "done", "Mission finished.")
                self._save(s)
        except Halt:
            self._end(s, "stopped", s["why"] or "Stopped by you.")
        except Fail as e:
            self._end(s, "failed", str(e))
        except Exception as e:  # noqa: BLE001
            self._end(s, "failed", f"{type(e).__name__}: {e}")
        finally:
            self._drop_lease(s)
            with self.cv:
                self.sig.pop(fid, None)
            self._next()

    def _end(self, s, status, why):
        with self.cv:
            s.update(status=status, why=why[:600], finished=time.time(), gate=None)
            self._event(s, s["at"], status, why)
            self._save(s)

    def _take_lease(self, s, block) -> None:
        told = False
        while not self.lease.acquire(timeout=1):
            self._check(s)
            if not told:
                self._tell(s, block, "note", "Waiting for the large models. Another mission is using them.")
                told = True
        self.lease_by = s["id"]
        threading.Thread(target=self._hold_learner, args=(s["id"],), daemon=True).start()

    def _drop_lease(self, s):
        if self.lease_by == s["id"]:
            self.lease_by = ""
            self.lease.release()

    def _hold_learner(self, fid: str) -> None:
        """One queue for the models: while a mission has them, the learner gets the sign it already obeys for live requests
        (nightly/scheduler.py: BUSY). The sign is renewed, so after a crash it lapses by itself in five minutes."""
        d = Path(os.environ.get("AGENT_SENTINEL_DIR", "/tmp/llmpowerhouse"))
        try:
            d.mkdir(parents=True, exist_ok=True)
            while self.lease_by == fid:
                (d / "BUSY").touch()
                for _ in range(20):
                    if self.lease_by != fid:
                        break
                    time.sleep(1)
            if not self.lease_by:
                (d / "LAST_DONE").write_text(str(time.time()))
                (d / "BUSY").unlink(missing_ok=True)
        except OSError:
            pass

    # ---- helpers for steps
    def _job(self, s, block, action, params, watch=None) -> dict:
        try:
            j = self.start_job(action, params)
        except Exception as e:  # noqa: BLE001  (the bridge's own Bad)
            raise Fail(f"{action}: {e}") from e
        self._tell(s, block, "job", f"{action} started.", job=j["id"])
        try:
            while True:
                v = self.job_view(j["id"]) or {}
                if watch:
                    watch()
                if v.get("status") != "running":
                    return v
                self._check(s)
                time.sleep(self.poll)
        except Halt:
            self.cancel_job(j["id"])
            self._tell(s, block, "note", f"{action} was cancelled on the Mac.")
            raise

    def extra_params(self, m: str, p: dict) -> dict:
        return {}

    def least_rounds(self, m: str, params: dict) -> int:
        return 1

    def rules(self, kind: str) -> list[str]:
        """Lessons that passed a trial, for one kind of step."""
        return []

    def _ask_model(self, s, block, role, system, user, rules=None, effort=None) -> str:
        self._check(s)
        rs = self.rules(s["plan"][min(s["i"], len(s["plan"]) - 1)].partition(":")[0]) if rules is None else rules
        if rs:
            system += "\n\nRules learned on this Mac:\n" + "\n".join(f"- {x}" for x in rs)
        own = kh_owner.rules(s["plan"][min(s["i"], len(s["plan"]) - 1)].partition(":")[0])
        if own:                                              # the owner's own rules need no trial: they are part of what is asked
            system += "\n\nThe owner's standing rules. They come first:\n" + "\n".join(f"- {x}" for x in own)
        s["calls"] = s.get("calls", 0) + 1
        r = self.model_fn(role, [{"role": "system", "content": system}, {"role": "user", "content": user}], **({"effort": effort} if effort else {}))
        self._trace(s, block, role, system, user, {**r, "effort": effort})
        self._check(s)
        if r.get("cut_off"):                                 # first, because a model that spent all its room on thinking returns no text at all
            s["cuts"] = s.get("cuts", 0) + 1
            self._tell(s, block, "note", f"{r.get('model', role)} ran out of room while it was {'writing' if str(r.get('text', '')).strip() else 'thinking'}. That reply is not used. The same work is asked again.")
            e = Cut(f"the {role} model's reply was cut off at the length limit"); e.thinking = not str(r.get("text", "")).strip(); e.text = str(r.get("text", ""))
            raise e
        if r.get("error") or not str(r.get("text", "")).strip():
            raise Fail(f"{role} model: {r.get('error') or 'empty reply'}")
        self._tell(s, block, "model", f"{r.get('model', role)} answered in {r.get('seconds', 0)} s.")
        return r["text"]

    def _trace(self, s, block, role, system, user, r) -> None:
        """What the model saw and what it said, one line per call, next to the mission. Without it nobody can learn from a failure."""
        try:
            with open(self.root / f"{s['id']}.calls.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps({"t": time.strftime("%Y-%m-%d %H:%M:%S"), "block": block, "round": s["round"], "role": role, "model": r.get("model"), "seconds": r.get("seconds"), "cut_off": r.get("cut_off"), "effort": r.get("effort"), "limit": r.get("limit"), "window": r.get("window"),
                                    "system": system, "user": user, "reply": r.get("text", ""), "error": r.get("error", "")}, default=str) + "\n")
        except (OSError, AttributeError):
            pass

    def _ask_text(self, s, block, role, system, user, rules=None) -> str:
        for i, effort in enumerate(EFFORTS[role]):
            if i < s["ctx"].get("calm", 0):
                continue
            try:
                return self._ask_model(s, block, role, system, user + ("\n\nYour last reply was too long and was cut off. Use half as many words." if i and not effort else ""), rules, effort)
            except Cut:
                if i == len(EFFORTS[role]) - 1:
                    raise

    def _ask_json(self, s, block, role, system, user, rules=None, level=None):
        """With a level the caller handles a cut itself, so it hears of one at once. Without one, the thinking is shortened step by step."""
        err, bad, i = "", 0, s["ctx"].get("calm", 0) if level is None else level
        while True:
            try:
                return json_part(self._ask_model(s, block, role, system, user + (f"\n\nYour last reply was rejected: {err}. Reply with the JSON only." if err else ""), rules, EFFORTS[role][i]))
            except Cut:
                i += 1
                if level is not None or i == len(EFFORTS[role]):
                    raise
                err = "" if EFFORTS[role][i] else "it was too long and was cut off, so keep it short"      # only for a model that does not think: nothing else is left to shorten
            except ValueError as e:
                err, bad = str(e)[:160], bad + 1
                if bad == 2:
                    raise Fail(f"{role} model gave no usable JSON: {err}")

    def _ask_parts(self, s, block, role, system, head, parts, sep="\n", rules=None, level=None) -> list:
        """The replies for a group of parts. Nothing is ever left out to make a reply fit.
        Cut while writing: the answer is too long, so the group is halved and the thinking stays as it was. Cut while thinking: halving would only start
        the same long thinking twice, so the thinking is shortened. The old way told the model to give fewer items: facts were lost and nobody saw it."""
        level = s["ctx"].get("calm", 0) if level is None else level
        try:
            return [self._ask_json(s, block, role, system, head + sep.join(parts), rules, level)]
        except Cut as e:
            more = level + 1 < len(EFFORTS[role])
            if more and (e.thinking or level or len(parts) < 2):
                return self._ask_parts(s, block, role, system, head, parts, sep, rules, level + 1)
            if len(parts) < 2:
                raise
        h = (len(parts) + 1) // 2
        s["ctx"]["fit"] = h                                  # the next groups of this step start at a size that works
        self._tell(s, block, "note", f"The group of {len(parts)} is split in two, so nothing is left out.")
        return self._ask_parts(s, block, role, system, head, parts[:h], sep, rules, level) + self._ask_parts(s, block, role, system, head, parts[h:], sep, rules, level)

    # ---- awareness. It helps where it can and never stops the work
    def _aware(self, s) -> dict | None:
        """What an experienced person knows before starting: which records should exist, for whom, and which of them the library has."""
        c = s["ctx"]
        if not self.atlas or s["mission"] not in ("solve", "teach", "answer"):
            return None
        if "aware" not in c:
            b = c.get("brief") or {}
            try:
                a = self.atlas.orient(" ".join([b.get("name", ""), b.get("goal", ""), *(b.get("measures") or []), s["params"].get("ask", "")]), b.get("entities") or [], self.names_fn() if self.names_fn else None)
            except Exception as e:  # noqa: BLE001
                c["aware"] = None
                self._tell(s, s["at"], "note", f"The picture of this field could not be made: {e}")
                return None
            c["aware"] = a
            if s["mission"] == "solve":
                self.atlas.ask(a, lambda sy, u: self._ask_json(s, s["at"], "specialist", sy, u, rules=[]))
            n = {k: sum(r["state"] == k for r in a["records"]) for k in ("here", "missing", "tables")}
            if a["records"]:
                self._tell(s, s["at"], "out", f"{len(a['records'])} kinds of record should exist for this. In the library: {n['here']}. Not there: {n['missing']}. Held as tables: {n['tables']}.")
        return c["aware"]

    def _owed(self, s) -> list[str]:
        a = self._aware(s) if s["mission"] in ("solve", "teach") else None
        old = s["ctx"].get("asked") or []
        return self.atlas.open(a, old) + [q for q in s["ctx"].get("leads") or [] if q not in old] if a else []

    def _subject(self, a) -> dict:
        return next((x for x in self.atlas.worlds[a["world"]]["subjects"] if x["id"] == a["subject"]), {})

    def _case(self, s, b) -> None:
        """The goal behind the mission: a position every reader can decide with (kh_case.py). It is kept from run to run. What is still open becomes the next searches."""
        c, a = s["ctx"], self._aware(s); sol = s["params"].get("solution")
        br = c.get("brief") or {}; names = (a or {}).get("names") or br.get("entities") or [br.get("name", "")]; home = getattr(self, "home", None)
        if s["mission"] != "solve" or not sol or not home or not names[0]:
            return
        try:
            plan = self._plan(s, b, {**br, "id": sol})
            if not plan:
                return
            K = kh_case.Case(home / "case", sol, names, br.get("goal", ""), plan); st = None
            if self.study_fn and not c.get("studied"):
                c["studied"] = True
                try:
                    st = self.study_fn({"names": names})
                    if st.get("error"):
                        raise RuntimeError(st["error"])
                    self._tell(s, b, "out", f"{len(st['finds'])} relations between tables found by arithmetic in {len(st['books'])} books, {len(st['doubts'])} numbers in doubt.")
                except Exception as e:  # noqa: BLE001
                    st = None; self._tell(s, b, "note", f"The books could not be studied: {str(e)[:160]}")
            for w in K.s["wonder"]:                          # a question of an earlier look is settled when a fact names most of its words
                ws = set(re.findall(r"[a-z]{4,}", w["find"].lower())); w["hit"] = w.get("hit") or any(len(ws & set(re.findall(r"[a-z]{4,}", f["fact"].lower()))) >= max(3, .7 * len(ws)) for f in c.get("ledger") or [])
            r = K.round(c.get("ledger") or [], st, s["id"], go=s["round"] <= 1 or s["score"]["new"] > 0)      # a round that brought nothing asks for no more
        except Exception as e:  # noqa: BLE001  (without the case the work goes on)
            return self._tell(s, b, "note", f"The case could not be updated: {type(e).__name__}: {e}"[:200])
        c["case"] = {**(c.get("case") or {}), "share": r["share"], "text": r["text"], "open": [x["ask"] for x in r["answers"] if x["state"] == "open"]}
        c["leads"] = r["asks"] + (c.get("leads") or [])
        self._tell(s, b, "out", r["text"] + (f" Next: {'; '.join(r['asks'])[:240]}" if r["asks"] else ""))

    def _plan(self, s, b, sol) -> dict | None:
        """Who will read it and what they ask. Written once for a new problem. Questions that two runs could not answer get other words, once each run."""
        c, home = s["ctx"], self.home / "case"; p = kh_case.plan_of(home, sol)
        if c.get("planned"):
            return p
        c["planned"] = True
        try:
            if not p:
                sys_, user = kh_case.draft(sol)
                for go in range(2):                          # a plan that code refuses goes back once, with the reason
                    try:
                        p = kh_case.check_plan(self._ask_json(s, b, "worker", sys_, user)); break
                    except ValueError as e:
                        user += f"\n\nYour last plan was refused: {e}"
                if not p:
                    self._tell(s, b, "note", "No usable plan for this problem yet. The next run tries again."); return None
                kh_case.keep_plan(home, sol["id"], p); self._tell(s, b, "out", f"A plan for this problem: {len(p['roles'])} readers ({', '.join(r['name'] for r in p['roles'])}) and {len(p['questions'])} questions. It is done when they are answered.")
                return p
            K = kh_case.Case(home, sol["id"], sol.get("entities") or [sol.get("name", "")], plan=p); old = K.stuck()[:3]
            if old:
                r = self._ask_json(s, b, "worker", "These questions got no answer in two runs. Perhaps the words are wrong. Give other words that a sentence with the answer would contain in documents of this field, and another search. Reply with JSON only: " + '{"questions": [{"id": "q1", "words": ["..."], "find": "..."}]}', f"Problem: {sol.get('name')}\nGoal: {sol.get('goal')}\n\n" + "\n".join(f"{q['id']}: {q['ask']} Words so far: {q.get('words')}" for q in old))
                n = 0
                for x in (r.get("questions") if isinstance(r, dict) else r) or []:
                    q = next((q for q in old if isinstance(x, dict) and q["id"] == x.get("id")), None); w = [str(v).lower()[:40] for v in (x or {}).get("words") or [] if isinstance(v, str) and len(v.strip()) > 2][:8] if q else []
                    if q and w:                              # the old words stay, the new ones come on top
                        p["quantities"][q["of"][0]] += "|" + "|".join(re.escape(v) for v in w); q["words"] = [*q.get("words", []), w][-4:]; q["find"] = str(x.get("find") or q["find"])[:160]; K.s["blank"][q["id"]] = 0; n += 1
                if n:
                    kh_case.keep_plan(home, sol["id"], p); K.keep(); self._tell(s, b, "out", f"{n} questions that nobody could answer are asked in other words.")
        except Halt:                                         # the owner stopped the mission
            raise
        except Exception as e:  # noqa: BLE001  (without a plan the mission still collects facts)
            self._tell(s, b, "note", f"The plan could not be written: {type(e).__name__}: {e}"[:200])
        return p

    def _voices(self, s, b) -> str:
        """The position for each reader. A model words it and asks what a reader would also want to know. Code throws away a text with a number that is not in the lines."""
        c, a = s["ctx"], self._aware(s)
        br = c.get("brief") or {}; names = (a or {}).get("names") or br.get("entities") or [br.get("name", "")]
        if not c.get("case"):
            return ""
        try:
            K = kh_case.Case(self.home / "case", s["params"]["solution"], names); bad = [f for f in c.get("ledger") or [] if not f.get("ok", True)]
            if bad:                                          # what the checker disputes answers nobody
                K.drop(bad); c["case"].update(share=K.round([], None, s["id"], go=False)["share"])
            P, keys = K.pairs()                               # does each answer answer its question? Another model family says yes or no, and wrong pairs between them show what its yes is worth
            if P:
                r = self._ask_json(s, b, "checker", "You check answers. For each number you get a question and the lines that were given as its answer. Say yes only when the lines answer this very question, with the thing, the kind of number and the time it asks for. Lines about something near it are a no. Reply with JSON only: {\"1\": \"yes\", \"2\": \"no\"}", "\n\n".join(f"{i + 1}. Question: {q}\nLines:\n" + "\n".join(f"- {str(l)[:500]}" for l in L) for i, (q, L, _) in enumerate(P)))
                if isinstance(r, dict) and any(k in r for k in keys):
                    v = K.verdict(r, keys); self._tell(s, b, "out", f"A second AI read {sum(1 for k in keys.values() if k)} answers against their questions: " + (f"{v['yes']} hold, {v['no']} do not. It saw through {v['false'] - v['let']} of {v['false']} wrong pairs." if v["used"] else "its yes was worth nothing this time, it let wrong pairs through."))
                    if v["used"]: c["case"].update(share=K.round([], None, s["id"], go=False)["share"])
            A = K.s.get("answers") or []; roles = K.V["roles"]
            lines = "\n\n".join(f"{r['id']} ({r['name']}, decides {r['decides']}):\n" + ("\n".join(f"- {l}" for x in A if r["id"] in x["for"] for l in x["lines"][:4])[:2600] or "- nothing yet") for r in roles)
            r = self._ask_json(s, b, "worker", "You write the position on a problem for every reader who has to decide with it. For each reader two or three plain sentences: what the lines mean for the decision of that reader, and what that reader should not rely on yet. "
                               "Different readers get different conclusions. Use only numbers that stand in the lines, as they are printed. Say what is a doubt. Then name up to three questions a good reader would ask next that no line answers. Reply with JSON only: " + '{"' + '": "...", "'.join(r["id"] for r in roles) + '": "...", "wonder": ["..."]}', f"Problem: {br.get('name', names[0])}. {br.get('goal', '')}\n\n{lines}")
            r = r if isinstance(r, dict) else {}; words = {}
            for x in roles:
                mine = [l for y in A if x["id"] in y["for"] for l in y["lines"]]; t = str(r.get(x["id"]) or "")[:900]
                if t and mine and kh_case.fair(t, mine + [names[0], br.get("name", "")]):
                    words[x["id"]] = t
                elif t:
                    self._tell(s, b, "note", f"The text for {x['name']} was not used: it holds a number that is not in the facts.")
            for w in [str(w)[:200] for w in r.get("wonder") or []][:3]:
                if w not in {x["find"] for x in K.s["wonder"]}:
                    K.s["wonder"] = (K.s["wonder"] + [{"find": w, "at": time.time()}])[-12:]
            K.s["words"] = words; K.keep(); c["case"]["words"] = words
        except Halt:                                         # the owner stopped the mission
            raise
        except Exception as e:  # noqa: BLE001
            K, words = None, {}; self._tell(s, b, "note", f"The texts for the readers could not be written: {str(e)[:160]}")
        try:
            K = K or kh_case.Case(self.home / "case", s["params"]["solution"], names)
            if not c["case"].get("closed"):
                c["case"]["closed"] = True; K.finish()
            return K.report(words)
        except Exception:  # noqa: BLE001
            return ""

    def _follow(self, s, b) -> int:
        """No file gives the money of one weapon, so it is followed from key to key: paper, contract, award, account, whole account, and back. The lead proposes words, code tests them.
        A pass runs in the first round, and again when pages brought contract numbers since. What stays open is searched in the papers."""
        c, a = s["ctx"], self._aware(s)
        if not self.follow_fn or s["mission"] != "solve" or not a or not a["names"] or (self.held_fn and self.held_fn("tables")):
            return 0
        keys = (self.atlas.know(a["world"])["subjects"].get(a["subject"]) or {}).get("keys", {}).get("piid", {}); pages = {k: r for k, r in keys.items() if not r.startswith("USAspending/")}
        t = c.setdefault("followed", {"runs": 0, "pages": [], "words": None, "lines": []})
        if t["runs"] >= 4 or (t["runs"] and set(pages) <= set(t["pages"])):
            return 0
        try:
            if t["words"] is None:
                r = self._ask_json(s, b, "specialist", "Give words that stand in the texts of contracts for this subject when the text does not name the subject itself: engines, major parts, software, support systems, program offices. Real names only, no plain words. Plain code tests each word and drops the wrong ones. Reply with JSON only: " '{"words": ["..."]}. Ten at most.', f"Subject: {', '.join(a['names'])}\n\nMission: {self.mission_text(s)}")
                t["words"] = [str(w)[:30] for w in (r.get("words") if isinstance(r, dict) else r) or []][:10]
            r = self.follow_fn({"names": a["names"] if any(x["id"] == a["subject"] for x in self.atlas.worlds[a["world"]]["subjects"]) else a["names"][:1], "accounts": self._subject(a).get("accounts") or [], "pages": pages, "words": t["words"]})
        except Halt:                                         # the owner stopped the mission
            raise
        except Exception as e:  # noqa: BLE001  (without the trace the work goes on)
            r = {"error": str(e)[:200]}
        t["runs"] += 1; t["pages"] = sorted(pages)
        if r.get("error"):
            x = f"The subject could not be followed through the files: {r['error']}"; self._tell(s, b, "note", x)
            if "proper name" not in str(r["error"]): c.setdefault("holes", []).append(x)      # a mission about no single system has nothing to follow. That is no hole and no risk
            return 0
        seen, n = {p["ref"]: p for p in c.setdefault("passages", [])}, 0
        for k in r.get("cards") or []:
            old = seen.get(k["ref"])
            if old and old["text"] == k["text"]:
                continue
            n += 1; pid = old["id"] if old else f"P{len(seen) + 1}"
            if old:                                          # a later pass knows more: its card takes the place of the earlier one, and so do its facts
                old["text"] = k["text"]
                for x in ("found", "ledger"):
                    c[x] = [f for f in c.get(x) or [] if not (f.get("passage") == pid or f.get("ref") == k["ref"])]
            else:
                seen[k["ref"]] = {}; c["passages"].append({"id": pid, "ref": k["ref"], "text": k["text"], "kind": "table", "round": s["round"], "read": True})
            c.setdefault("found", []).extend({**f, "passage": pid} for f in k["facts"])
        c["leads"] = (r.get("asks") or [])[:6] + (c.get("leads") or [])
        t["lines"] = [r["text"], *[f["what"] for f in r.get("finds") or [] if f["kind"] not in ("no paper", "unproven")][:10]]
        for x in r.get("log") or []:
            self._tell(s, b, "note", x)
        self._tell(s, b, "out", r["text"])
        return n

    def _line(self, s, b) -> int:
        """The accounting elements in SAR, P-1, R-1 and budget book are what the papers and the money files have in common. They cut Files B and C and the contracts down, and the contracts on record judge the cut."""
        return self._cut(s, b, "lined", self.line_fn, "The line of accounting could not be used")

    def _truth(self, s, b) -> int:
        """Gold facts first: what the papers prove by their own sums. Then the onion: what the money files leave after every cut, and what in them does not fit."""
        return self._cut(s, b, "proved", self.truth_fn, "The gold facts could not be used")

    def _cut(self, s, b, once, fn, trouble) -> int:
        c, a = s["ctx"], self._aware(s)
        if not fn or c.get(once) or s["mission"] != "solve" or not a or not a["names"] or (self.held_fn and self.held_fn("tables")):
            return 0
        c[once] = True
        try:
            r = fn({"names": a["names"] if any(x["id"] == a["subject"] for x in self.atlas.worlds[a["world"]]["subjects"]) else a["names"][:1]})
        except Halt:                                         # the owner stopped the mission
            raise
        except Exception as e:  # noqa: BLE001  (without it the work goes on)
            r = {"error": str(e)[:200]}
        if r.get("error"):
            self._tell(s, b, "note", f"{trouble}: {r['error']}"); return 0
        have, n = {p["ref"] for p in c.setdefault("passages", [])}, 0
        for k in r.get("cards") or []:
            if k["ref"] not in have:
                n += 1; pid = f"P{len(c['passages']) + 1}"; c["passages"].append({"id": pid, "ref": k["ref"], "text": k["text"], "kind": "table", "round": s["round"], "read": True}); c.setdefault("found", []).extend({**f, "passage": pid} for f in k["facts"])
        c["leads"] = (r.get("asks") or [])[:4] + (c.get("leads") or []); self._tell(s, b, "out", r["text"])
        return n

    def _ledger(self, s, b) -> int:
        """The accounting files. The lead fills in forms, plain code answers them. In a mission about a subject the accounts behind it are also looked at without being asked."""
        c, ac = s["ctx"], []
        if not self.ledger_fn or (self.held_fn and self.held_fn("tables")) or s["mission"] not in ("solve", "answer"):
            return 0
        if s["mission"] == "answer" and not re.search(r"obligat|outlay|unobligated|undelivered|resources|budget|execut|expir|account|program year|reimburs|object class|\b\d{3}-\d{4}\b", s["params"].get("ask", ""), re.I):
            return 0
        try:
            k = c.get("ledger_card") or self.ledger_fn({"learn": True})
            if k.get("error"):
                raise RuntimeError(k["error"])
            c["ledger_card"] = {"brief": k["brief"][:6000], "form": k["form"]}
            a = self._aware(s); ac = list(dict.fromkeys([*(self._subject(a).get("accounts") or [] if a else []), *((c.get("tables") or {}).get("accounts") or [])]))[:8]; old = c.setdefault("forms", [])
            form = (s, b, "specialist", "You may ask the accounting files of the Defense Department. You fill in forms, plain code finds the numbers. Ask only what helps this mission and what these files can hold. Never repeat a form. Reply with JSON only: "
                               '{"ask": [{"measure": "...", "by": ["..."], "where": {"account": ["..."]}, "years": [2025]}]}. Three forms at most. An empty list is a good answer.\n\n' + c["ledger_card"]["form"] + "\n\n" + c["ledger_card"]["brief"],
                               f"Mission: {self.mission_text(s)}\n\nAccounts behind the subject: {', '.join(ac) or 'not known'}\n\nForms filled in before:\n" + ("\n".join(json.dumps(f) for f in old) or "none"))
            try: r = self._ask_json(*form, level=0)
            except Cut as e: r = whole_forms(e.text)          # the whole forms are kept, and nobody asks a second time for what was cut off once
            fs = [f for f in (r.get("ask") if isinstance(r, dict) else r) or [] if isinstance(f, dict) and f not in old][:3]; look = [] if c.get("noticed") or s["mission"] == "answer" else ac
            if not fs and not look:
                return 0
            old += fs; r = self.ledger_fn({"ask": fs, "accounts": look})
        except Halt:                                         # the owner stopped the mission
            raise
        except Exception as e:  # noqa: BLE001  (without these files the work goes on)
            r = {"error": str(e)[:200]}
        c["noticed"] = bool(c.get("noticed") or (ac and not r.get("error")))
        for x in [f"The accounting files could not be read: {r['error']}"] if r.get("error") else r.get("notes") or []:
            c.setdefault("holes", []).append(x); self._tell(s, b, "note", x)
        for x in r.get("answers") or []:
            if x.get("error"):
                self._tell(s, b, "note", f"A form was sent back: {x['error']}")
        seen, n = {p["ref"] for p in c.setdefault("passages", [])}, 0
        for k in r.get("cards") or []:
            if k["ref"] in seen:
                continue
            seen.add(k["ref"]); n += 1; pid = f"P{len(seen)}"
            c["passages"].append({"id": pid, "ref": k["ref"], "text": k["text"], "kind": "table", "round": s["round"], "read": True})
            c.setdefault("found", []).extend({**f, "passage": pid} for f in k["facts"])
        if s["mission"] == "solve":
            c["leads"] = (c.get("leads") or []) + (r.get("asks") or [])[:3]
        if n:
            self._tell(s, b, "out", f"{n} answers from Files A, B and C, added up by plain code. {(r.get('proof') or {}).get('text', '')}")
        return n

    def _papers(self, s, b) -> int:
        """Downloaded is not searchable. Once a mission: the budget lines from their workbooks, and the pages of raw papers that no search can find yet."""
        c, a = s["ctx"], self._aware(s)
        if not self.raw_fn or s["mission"] != "solve" or c.get("papers") or not a or not a["names"] or not a["records"]:
            return 0
        sub = self._subject(a); names = a["names"] if sub else a["names"][:1]
        try:
            r = self.raw_fn({"names": names, "short": sub.get("short") or [], "words": (c.get("brief") or {}).get("measures") or [], "kinds": sub.get("books") or {}})
        except Exception as e:  # noqa: BLE001
            r = {"error": str(e)[:200]}
        c["papers"] = {"asked": r.get("asked") or {}, "proof": (r.get("lines_proof") or {}).get("text", ""), **(r.get("raw") or {})}
        for x in [f"The raw store could not be read: {r['error']}"] if r.get("error") else r.get("notes") or []:
            c.setdefault("holes", []).append(x); self._tell(s, b, "note", x)
        seen, n = {p["ref"] for p in c.setdefault("passages", [])}, 0
        for k in (r.get("cards") or []) + (r.get("pages") or []):
            if k["ref"] in seen:
                continue
            seen.add(k["ref"]); n += 1; pid = f"P{len(seen)}"; done = "facts" in k
            c["passages"].append({"id": pid, "ref": k["ref"], "text": k["text"], "kind": "table" if done else "raw", "round": s["round"], **({"read": True} if done else {})})
            c.setdefault("found", []).extend({**f, "passage": pid} for f in k.get("facts") or [])
            x = self.atlas.kind(self.atlas.worlds[a["world"]], k["ref"])
            for y in a["records"]:
                if x and y["id"] == x["id"] and y["state"] == "missing":
                    y["state"] = "raw"
        if n:
            self._tell(s, b, "out", f"{len(r.get('cards') or [])} budget workbooks added up by plain code, {len(r.get('pages') or [])} pages taken from papers that are downloaded and not searchable yet.")
        return n

    def _tables(self, s, b) -> int:
        """Budget, contract and ledger in one place. The first round asks by name. Later rounds ask for the contract numbers that pages gave since. What the tables find is looked for in the pages."""
        c, a = s["ctx"], self._aware(s)
        if not self.tables_fn or not a or not a["names"] or not any(r["state"] == "tables" for r in a["records"]):
            return 0
        if s["mission"] == "answer" and not re.search(r"contract|award|obligat|account|vendor|supplier|solicit|compan|paid|spen[dt]", s["params"].get("ask", ""), re.I):
            return 0
        known = any(x["id"] == a["subject"] for x in self.atlas.worlds[a["world"]]["subjects"])
        names = a["names"] if known else a["names"][:1]       # names of a subject nobody described may be its neighbours
        if self.held_fn and self.held_fn("tables"):
            if not c.get("tables"):
                c["tables"] = {"tie": [], "notes": []}; x = "The contract tables are on hold until they prove themselves."
                c.setdefault("holes", []).append(x); self._tell(s, b, "note", x)
            return 0
        done, seen = c.setdefault("asked_tables", []), {p["ref"] for p in c.setdefault("passages", [])}
        keys = (self.atlas.know(a["world"])["subjects"].get(a["subject"]) or {}).get("keys", {}).get("piid", {})
        new = [k for k, ref in keys.items() if k not in done and not ref.startswith("USAspending/")][:60]
        if c.get("tables") and not new:
            return 0
        try:
            r = self.tables_fn({"names": names, "piids": new, "only": bool(c.get("tables")), "accounts": self._subject(a).get("accounts") or []})
        except Exception as e:  # noqa: BLE001  (without the tables the work goes on)
            r = {"error": str(e)[:200]}
        first = not c.get("tables"); t = c.setdefault("tables", {"tie": [], "notes": []}); done += new + (r.get("piids") or [])
        for x in [f"The tables could not be read: {r['error']}"] if r.get("error") else r.get("notes") or []:
            t["notes"].append(x); c.setdefault("holes", []).append(x); self._tell(s, b, "note", x)
        bad = (r.get("proof") or {}).get("state") == "failed"
        if bad:                                              # sums of a table that gets known totals wrong are not facts
            x = f"The contract tables get known totals wrong, so none of their sums is used. {r['proof'].get('text', '')}"
            c.setdefault("holes", []).append(x); self._tell(s, b, "note", x)
        for x in (r.get("learned") or []) + (r.get("unsure") or []):
            self._tell(s, b, "note", x)
        n = 0
        for k in [] if bad else r.get("cards") or []:
            if k["ref"] in seen:
                continue
            seen.add(k["ref"]); n += 1; pid = f"P{len(seen)}"
            c["passages"].append({"id": pid, "ref": k["ref"], "text": k["text"], "kind": "table", "round": s["round"], "read": True})
            c.setdefault("found", []).extend({**f, "passage": pid} for f in k["facts"])
        t["proof"] = (r.get("proof") or {}).get("text", "") or t.get("proof", "")
        for k in () if bad else ("signed", "ledger", "sf_tie", "accounts"):
            if r.get(k):
                t[k] = r[k]
        if r.get("tie") and not bad:
            t["tie"].append(r["tie"])
        if s["mission"] == "solve":
            c["leads"] = (c.get("leads") or []) + [f"contract {dashed(p)} {p} {names[0]}" for p in (r.get("piids") or [])[:4 if first else 2]]
        if n:
            self._tell(s, b, "out", f"{n} cards from the tables of contracts and accounts, {len(r.get('piids') or [])} contracts named, in {r.get('seconds')} s. Plain code added them up." + (f" {r['tie']['agree']} of {r['tie']['compared']} contracts agree with the ledger." if r.get("tie") else ""))
        return n

    def _knows(self, s, who) -> str:
        a = self._aware(s)
        x = self.atlas.text(a, who) if a else ""
        if who == "lead" and s["mission"] == "solve" and getattr(self, "home", None):      # what earlier runs of this problem and of its kind have taught
            try:
                x += "\n\n" + kh_self.Self(self.home).advice({"id": s["params"].get("solution"), "family": (s["ctx"].get("brief") or {}).get("family", "")})
            except Exception:  # noqa: BLE001
                pass
        return f"\n\n{x}" if x else ""

    def _kind(self, s, ref) -> str:
        a = s["ctx"].get("aware")
        return (self.atlas.label(a["world"], ref) if self.atlas and a else "") + kh_identity.tail(ref)      # 2027-01-01: and what this very paper is

    def _passages(self, s, block, queries, mode="kb") -> int:
        """Add what the searches return. A claim is a paraphrase, so its source passage is what the models read."""
        seen = {p["ref"] for p in s["ctx"].setdefault("passages", [])}
        new = down = 0
        for q in queries:
            self._check(s)
            try:
                r = self.search_fn({"mode": mode, "collection": "DOD-FM", "query": q[:480]})
            except Exception as e:  # noqa: BLE001  (a slow search must not end the mission)
                r = {"error": "no answer in time" if "timed out" in str(e) else str(e)[:200]}
            if r.get("error"):
                down += 1
                self._tell(s, block, "note", f"Search problem: {r['error']}")
                continue
            for p in r.get("results") or r.get("claims") or []:
                text = str(p.get("source_passage") or p.get("text") or (p.get("claim") and f"(Learned note. Its source text was not found.) {p['claim']}") or "")[:1600]
                src = str(p.get("source") or p.get("source_path") or "claim")
                ref = src if "::" in src else f"{src}::{p.get('chunk', p.get('id', ''))}"
                if text and ref not in seen:
                    seen.add(ref); new += 1
                    s["ctx"]["passages"].append({"id": f"P{len(seen)}", "ref": ref, "text": text, "kind": mode, "round": s["round"]})
        if down and down == len(queries) and not s["ctx"]["passages"]:
            raise Fail("the library did not answer. Check that the models and the knowledge store are on, then press Resume")
        return new

    def _batches(self, s, room):
        """Every passage no worker has read yet, in groups that fit one call. A group is marked read after its call returns."""
        s["ctx"]["fit"] = s["ctx"].get("most", 999)          # "most" and "calm" are set by the conductor, for a mission that needs a gentler way
        while True:
            self._check(s)
            part, n = [], 0
            for p in s["ctx"].get("passages", []):
                if p.get("read"):
                    continue
                t = f"[{p['id']}] {p['ref']}{self._kind(s, p['ref'])}\n{p['text']}\n"
                if part and (n + len(t) > room or len(part) >= s["ctx"].get("fit", 999)):
                    break
                part.append((p, t)); n += len(t)
            if not part:
                return
            yield [t for _, t in part]
            for p, _ in part:
                p["read"] = True

    def _show(self, s, room=14000) -> str:
        out, n = [], 0
        for p in s["ctx"].get("passages", []):
            t = f"[{p['id']}] {p['ref']}{self._kind(s, p['ref'])}\n{p['text']}\n"
            if n + len(t) > room:
                break
            out.append(t); n += len(t)
        return "\n".join(out)

    # ---- script mission: the ask-to-script harness
    def s_ask(self, s, b):
        self._tell(s, b, "out", s["params"]["ask"])

    def s_spec(self, s, b):
        c = s["ctx"]
        notes = c.get("notes") or []
        own = kh_owner.rules("script")
        ask = s["params"]["ask"] + kh_owner.brief_text(s["params"].get("brief")) + ("\n\nThe owner's standing rules:\n" + "\n".join(f"- {x}" for x in own) if own else "") + "".join(f"\n\nOwner's note on the last specification: {n[:1500]}" for n in notes[-3:])
        v = self._job(s, b, "harness.ask", {"ask": ask})
        tail = "\n".join(v.get("tail") or [])
        run, st = re.findall(r'"run":\s*"([^"]+)"', tail), re.findall(r'"status":\s*"([^"]+)"', tail)
        if not run or not RUN.fullmatch(run[-1]):
            raise Fail("the harness returned no run id. Read the job log")
        c["run"] = s["run"] = run[-1]
        if st[-1:] != ["awaiting_approval"]:
            why = re.findall(r'"reason":\s*"((?:[^"\\]|\\.)*)"', tail)
            raise Fail(f"spec {st[-1] if st else 'failed'}: {why[-1] if why else 'read the job log'}")
        spec = self._run_file("spec.json", c["run"])
        n = len((json.loads(spec) if spec else {}).get("acceptance") or [])
        self._tell(s, b, "out", f"Spec written with {n} acceptance checks.")

    def _run_file(self, rel, run) -> str:
        f = self.ws / run / rel
        try:
            return f.read_text(encoding="utf-8", errors="replace")[:60000]
        except OSError:
            return ""

    def s_approve(self, s, b):
        m, c = s["mission"], s["ctx"]
        if m == "script":
            k, note = self._wait_owner(s, b, "Read the spec. Approve it to build, or send it back with a note.", self._run_file("spec.md", c["run"]))
            if k == "send_back":
                c.setdefault("notes", []).append(note)
                return "spec", "sent_back", note
        elif m == "source":
            p = s["params"]
            if not p["dest"].startswith("_raw/"):
                self._tell(s, b, "note", "This source writes to the live tree, so there is nothing to promote.")
                return None
            k, note = self._wait_owner(s, b, f"Copy {p['dest'][5:]} into the live tree?", "The files are copied, never moved, and nothing is overwritten. The next step extracts and indexes them.")
            if k == "send_back":
                raise Halt()
        else:
            if m == "solve":                                 # one card for each problem: the newest run takes over what an older one of its own still asks
                for o in [o for o in list(self.mem.values()) if self._older(s, o) and o["status"] == "waiting"]:
                    with self.cv:
                        self._take_over(s, o); self.sig.setdefault(o["id"], []).append(("stop", "")); self.cv.notify_all()
                n = self._rejudge(s)
                if n:
                    self._tell(s, b, "out", f"{n} facts are disputed: their page is about a part, and they speak of the whole.")
            fresh = [f for f in c.get("ledger") or [] if f.get("round") or f.get("pending")]      # with what earlier runs found and nobody judged yet
            led = [f for f in fresh if f.get("by") != "table"]      # a person judges what a model read. A table that adds up needs nobody
            alone = m == "solve" and led and kh_owner.modes()["facts"] == "auto" and self._review(s, b, led)      # code and a second AI judge what a model read. The owner is asked only when they are not good enough
            if m == "solve" and c.get("case"):               # the owner sees what it means before he judges the facts
                c["case"]["report"] = self._voices(s, b)
            if m == "solve":
                self.tables_join(s, b)
            if m == "solve" and fresh and not led:
                self._tell(s, b, "out", f"{len(fresh)} new facts, all from tables that prove themselves. Nothing to judge.")
                return None
            if alone:
                return None
            body = "\n".join(f"- {f['fact']} ({f['ref']})" + ("" if f.get("ok", True) else "  DISPUTED: " + f.get("why", "")) for f in led)
            k, note = self._wait_owner(s, b, f"{len(led)} new facts in {s['round']} rounds. Accept them, or send the lead back with a direction." + (f" {len(fresh) - len(led)} more come from tables that prove themselves and have joined already." if len(fresh) > len(led) else ""), body)
            if k == "send_back":
                c["direction"] = note
                return "lead", "sent_back", note
            picks = c.pop("picks", None)
            if picks is not None:                            # a fact joins only when the owner marked it right, also one that the checker disputed
                for f in led:
                    y = picks.get(f["id"])
                    f.update(ok=y is True, by="owner", why="" if y else "the owner says it is wrong" if y is False else "the owner was not sure")
                self._tell(s, b, "out", f"You marked {sum(1 for f in led if f['ok'])} of {len(led)} right.")
                if c.get("case"):                            # what the owner calls wrong leaves the case too
                    K = kh_case.Case(self.home / "case", s["params"]["solution"], [s["params"].get("title", "")]); K.drop([f for f in led if f["why"] == "the owner says it is wrong"]); K.round([], None, go=False)
        return None

    def s_build(self, s, b):
        c, pos = s["ctx"], [0]
        steps = self.ws / c["run"] / "steps.jsonl"
        try:
            pos[0] = len(steps.read_text().splitlines())
        except OSError:
            pass

        def watch():                                        # turn the harness's own steps into events
            try:
                rows = steps.read_text(encoding="utf-8").splitlines()
            except OSError:
                return
            for line in rows[pos[0]:]:
                try:
                    r = json.loads(line)
                except ValueError:
                    return
                pos[0] += 1
                st = r.get("stage")
                if st == "build":
                    bad = r.get("failed") or []
                    ok = not bad and not r.get("error") and not r.get("dispute")
                    self._tell(s, "build", "out", f"Try {r.get('attempt')}: " + (f"{r.get('tests', 0)} tests pass." if ok else r.get("error") or r.get("dispute") or f"{len(bad)} of {r.get('tests', 0)} tests fail."))
                    if not ok:
                        self._tell(s, "verify", "loop", "The failing tests go back to the builder.", to="build", loop="repair", round=r.get("attempt", 1))
                elif st == "repair":
                    self._tell(s, "verify", "loop", "The checker's findings go back to the builder.", to="build", loop="repair", round=s["round"])
                elif st in ("tests", "verify"):
                    self._tell(s, "verify" if st == "verify" else "build", "out", f"{st}: {r.get('status') or 'written'}" + (f", {r.get('passed')} of {r.get('checks')} checks pass." if st == "verify" else "."))
        v = self._job(s, b, "harness.approve", {"run": c["run"]}, watch)
        tail = "\n".join(v.get("tail") or [])
        st = re.findall(r'"status":\s*"([^"]+)"', tail)
        c["status"] = st[-1] if st else "error"
        for x in re.findall(r'"sure":\s*"((?:[^"\\]|\\.)*)"', tail)[-1:]:      # what the separate tries said about it
            self._tell(s, "verify", "out", x)
        if c["status"] in ("needs_help", "error", "rejected"):
            why = re.findall(r'"reason":\s*"((?:[^"\\]|\\.)*)"', tail)
            raise Fail(f"{c['status']}: {(why[-1] if why else 'read the job log')[:500]}")

    def s_verify(self, s, b):
        c = s["ctx"]
        ev = json.loads(self._run_file("evidence.json", c["run"]) or "{}")
        rows = ev.get("evidence") or []
        self._tell(s, b, "out", f"{sum(1 for e in rows if e.get('pass'))} of {len(rows)} acceptance checks pass. Harness status: {c['status']}.")
        if c["status"] == "needs_answer":
            qs = (ev.get("open_questions") or []) + (ev.get("unsupported_rules") or [])
            k, note = self._wait_owner(s, b, "The harness will not guess these. Answer them and it writes the spec again.", "\n".join(f"- {q}" for q in qs), needs_note=True)
            c.setdefault("notes", []).append(note)
            return "spec", "sent_back", note
        return None

    def s_reflex(self, s, b):
        """Done needs proof: every check passes, and no blocking finding, or the flow does not say done."""
        ev = json.loads(self._run_file("evidence.json", s["ctx"]["run"]) or "{}")
        rows = ev.get("evidence") or []
        block = [f for f in ev.get("findings") or [] if f.get("level") == "block"]
        if not rows or not all(e.get("pass") for e in rows) or ev.get("other_failed") or block:
            raise Fail("the harness said done and the evidence does not support it")
        self._tell(s, b, "out", "The evidence supports done." + (" The checker left flags to read." if s["ctx"]["status"] == "delivered_flagged" else ""))

    # ---- answer mission
    def s_search(self, s, b):
        c = s["ctx"]
        if s["mission"] == "source":
            q = s["params"].get("query") or s["params"]["title"]
            r = self.search_fn({"mode": "kb", "collection": "DOD-FM", "query": q[:480]})
            rs = r.get("results") or []
            stem = s["params"]["dest"].replace("_raw/", "").strip("/")
            hit = [p for p in rs if stem.lower() in str(p.get("source", "")).lower()]
            c["hit"] = len(hit)
            self._tell(s, b, "out", f"\"{q}\" returned {len(rs)} passages, {len(hit)} from this source.")
            return
        owed = self._owed(s)[:6]
        if owed:                                             # a kind of record or a version nobody opened, and the guesses worth a look. The lead cannot forget them
            c["queries"] = (c.get("queries") or []) + owed; c["asked"] = (c.get("asked") or []) + owed
            c.pop("dry", None)
            self._tell(s, b, "out", f"{len(owed)} searches for what should exist and was not opened yet.")
        tab = self._papers(s, b) + self._tables(s, b) + self._ledger(s, b) + self._follow(s, b) + self._line(s, b) + self._truth(s, b)
        if c.get("dry"):
            return self._tell(s, b, "out", "Nothing new to search for in the pages.") if tab else self._tell(s, b, "out", "Nothing new to search for.")
        where = (s["params"].get("brief") or {}).get("where")
        qs = c.get("queries") or [s["params"]["ask"], *([f"{where}: {s['params']['ask']}"[:480]] if where else [])]
        n = self._passages(s, b, qs)
        c["new_passages"] = n
        self._tell(s, b, "out", f"{n} new passages from {len(qs)} searches.")
        if not c["passages"]:
            raise Fail("the library returned no passages for this. Collect a source that covers it first")
        if s["mission"] in ("solve", "teach") and not c.get("noted"):      # 2027-01-01: two million notes of the learner, and no mission looked at them. A note names the page it came from, and the workers read that page, not the note
            c["noted"] = True; k = self._passages(s, b, [s["params"]["ask"], *[q for q in qs if q != s["params"]["ask"]][:2]], "claims"); c["new_passages"] += k
            self._tell(s, b, "out", f"{k} more texts found through notes of the learner.")

    def s_rerank(self, s, b):
        self._tell(s, b, "out", "The search tool reranked the shortlist in the same call.")

    def s_claims(self, s, b):
        n = self._passages(s, b, [s["params"]["ask"]], "claims")
        self._tell(s, b, "out", f"{n} verified claims added.")

    def s_expert(self, s, b):
        c = s["ctx"]
        fix = c.get("objections") or []
        self._aware(s)
        c["answer"] = self._ask_text(s, b, "specialist",
            "You answer DoD financial management questions from the passages given. Use only what they say. Put the passage id in square brackets, "
            "like [P2], after every statement. If the passages do not answer it, say so plainly. Plain sentences, 250 words at most.",
            f"Question: {s['params']['ask']}{kh_owner.brief_text(s['params'].get('brief'))}\n\nPassages:\n{self._show(s)}" + (f"\n\nYour last answer:\n{c.get('answer', '')}\n\nA checker objected:\n" + "\n".join(f"- {o}" for o in fix) + "\nFix each point or drop the statement." if fix else ""))
        ids = {p["id"] for p in c["passages"]}
        c["cited"] = sorted({x for x in re.findall(r"P\d+", c["answer"]) if x in ids}, key=lambda x: int(x[1:]))
        c["fake"] = sorted({x for x in re.findall(r"\[(P\d+)\]", c["answer"])} - ids)
        self._tell(s, b, "out", f"Answer written with {len(c['cited'])} sources.")

    def _dispute(self, s, b, role):
        c = s["ctx"]
        if s["mission"] == "answer":
            use = [p for p in c["passages"] if p["id"] in c["cited"]] or c["passages"][:6]
            r = self._ask_json(s, b, role, 'You check an answer against its sources. List every statement the cited passages do not support. Reply with JSON only: {"objections": ["..."]}. An empty list means every statement is supported.' + (" Also object when the answer misses a point the owner set." if s["params"].get("brief") else ""),
                               f"Question: {s['params']['ask']}{kh_owner.brief_text(s['params'].get('brief'))}\n\nAnswer:\n{c['answer']}\n\nCited passages:\n" + "\n".join(f"[{p['id']}] {p['text']}" for p in use))
            obj = [str(o)[:300] for o in (r.get("objections") if isinstance(r, dict) else r) or []][:8]
            obj += [f"{f} is not one of the passages" for f in c.get("fake") or []]
            if not c["cited"]:
                obj.append("The answer cites no passage")
            c["objections"] = obj
            return obj
        led = [f for f in c.get("ledger") or [] if f.get("by") != "table" and role not in f.get("seen", [])]      # a table is proven by its own sums, and nothing is checked twice by one reader
        if not led:
            return []
        # The quote is one sentence of its passage. A checker that sees the quote alone disputes facts whose other half stands in the next
        # sentence (seen on 2026-12-22: the $12.936 billion cap and the 2015 awards), so it reads the passage. Facts of one passage go together.
        text, by, bad = {p["ref"]: p["text"] for p in c.get("passages") or []}, {}, {}
        for f in led:
            by.setdefault(f["ref"], []).append(f)
        part, n = [], 0
        def ask():
          for r in self._ask_parts(s, b, role, 'You check facts against the passage they were taken from. Reply with JSON only: {"disputed": [{"id": "F1", "why": "..."}]}. List a fact only when its passage contradicts it or does not say it. The quote shows where to look; the rest of the passage counts too.', "", part, "\n\n"):
            bad.update({str(x.get("id")): str(x.get("why", ""))[:200] for x in (r.get("disputed") if isinstance(r, dict) else r) or [] if isinstance(x, dict)})
        for ref, fs in by.items():
            t = f"Passage {ref}{self._kind(s, ref)}:\n{text.get(ref) or '(not loaded in this run, use the quote)'}\n\n" + "\n".join(f"{f['id']}: {f['fact']}\n   quote: \"{f['quote']}\"" for f in fs)
            if part and n + len(t) > 16000:
                ask(); part, n = [], 0
            part.append(t); n += len(t)
        if part:
            ask()
        for f in led:
            f.setdefault("seen", []).append(role)
        for f in led:
            if f["id"] in bad:
                f.update(ok=False, why=bad[f["id"]])
        return list(bad)

    def s_checker(self, s, b, role="checker"):
        bad = self._dispute(s, b, role)
        self._tell(s, b, "out", f"{len(bad)} {'objections' if s['mission'] == 'answer' else 'facts disputed'}.")
        if s["mission"] == "answer" and bad:
            if s["round"] < s["rounds"]:
                return "expert", "recheck", "; ".join(bad)[:400]
            self._tell(s, b, "note", "The round limit is reached. The report lists what stays unsupported.")
        return None

    def s_second(self, s, b):
        return self.s_checker(s, b, "worker")

    # ---- source mission
    def s_sources(self, s, b):
        if s["mission"] == "source":
            v = self._job(s, b, "collect.source", {"source": s["params"]["source"]})
            if v.get("status") != "done":
                raise Fail("the collector failed: " + " ".join((v.get("tail") or [])[-3:])[:400])
        rows = self.sources_fn()
        self._tell(s, b, "out", f"{len(rows)} sources registered, {sum(1 for r in rows if r.get('health') == 'ok')} healthy.")
        self._holes(s, b)

    def _holes(self, s, b):
        """The papers a brief prefers, looked for by name in the library. A run must not say it read everything when its main source is not there."""
        want = (self.solution(s["params"]["solution"]) or {}).get("sources") or [] if s["mission"] == "solve" else []
        names = [n.lower().replace("_", "-") for n in self.names_fn()] if want and self.names_fn else []
        if not names:
            return
        n = {w: sum(all(re.search(rf"(?<![a-z]){re.escape(x[:6])}", f) for x in re.findall(r"[a-z0-9]{2,}", w.lower()) if x not in ("class", "report", "reports", "the", "of", "and", "assessment")) for f in names) for w in want}
        s["ctx"]["holes"] = [f"{w}: no file in the library carries these words" for w in want if not n[w]]
        self._tell(s, b, "out", "The papers this brief prefers: " + "; ".join(f"{w}, {k} files" if k else f"{w}, NONE in the library" for w, k in n.items()) + ".")

    def s_raw(self, s, b):
        inv = self.inventory_fn()
        if s["mission"] == "source":
            rel = s["params"]["dest"].replace("_raw/", "")
            rows = [r for r in inv["raw"] + inv["live"] if r["path"] == rel or rel.startswith(r["path"] + "/") or r["path"].startswith(rel)]
            self._tell(s, b, "out", f"{sum(r['files'] for r in rows[:1])} files under {rel}.")
        else:
            self._tell(s, b, "out", f"{sum(r['files'] for r in inv['raw']):,} raw files on hand, {sum(r['files'] for r in inv['live']):,} live.")

    def s_promote(self, s, b):
        d = s["params"]["dest"]
        if not d.startswith("_raw/"):
            return
        v = self._job(s, b, "promote.raw", {"path": d[5:].strip("/")})
        if v.get("status") != "done":
            raise Fail("promote failed: " + " ".join((v.get("tail") or [])[-2:])[:400])
        self._tell(s, b, "out", ((v.get("tail") or [""])[-1])[:300])

    def s_extract(self, s, b):
        v = self._job(s, b, "kb.sync", {"minutes": 30})
        if v.get("status") != "done":
            raise Fail("kb_sync failed: " + " ".join((v.get("tail") or [])[-3:])[:400])
        self._tell(s, b, "out", ((v.get("tail") or [""])[-1])[:300] or "kb_sync finished.")

    def _covered(self, s, b):
        self._tell(s, b, "out", "Done inside the same kb_sync run.")

    s_chunk = s_embed = s_index = _covered

    def s_evals(self, s, b):
        if s["params"].get("quiz"):
            v = self._job(s, b, "eval.quiz", {})
            self._tell(s, b, "out", " ".join((v.get("tail") or [])[-2:])[:300])
        else:
            self._tell(s, b, "out", "This source is searchable." if s["ctx"].get("hit") else "The test search did not return this source. Look at Chunk and Embed next.")
        self._report(s)

    def mission_text(self, s) -> str:
        return s["params"]["ask"] + kh_owner.brief_text(s["params"].get("brief"))

    def _own_checks(self, s, b) -> None:
        """The points the owner set before the work began, answered one by one by the checker. The owner still decides."""
        right = (s["params"].get("brief") or {}).get("right") or []
        text = s["ctx"].get("answer") or "\n".join(f"- {f['fact']} ({f['ref']})" for f in s["ctx"].get("ledger") or [] if f.get("round") and f.get("ok", True))
        if not right or not text:
            return
        try:
            r = self._ask_json(s, b, "checker", 'You hold a result against the points its owner set. Reply with JSON only: {"points": [{"n": 1, "met": true, "why": "one short sentence"}]}. Say false when the result does not show it.',
                               "Points:\n" + "\n".join(f"{i + 1}. {x}" for i, x in enumerate(right)) + f"\n\nResult:\n{text[:12000]}")
            got = {int(x["n"]): x for x in r.get("points") or [] if isinstance(x, dict) and str(x.get("n", "")).isdigit()}
        except (Fail, AttributeError, TypeError):
            got = {}
        s["own"] = [{"text": x, "met": got[i + 1].get("met") if i + 1 in got and isinstance(got[i + 1].get("met"), bool) else None, "why": str(got.get(i + 1, {}).get("why") or "")[:240]} for i, x in enumerate(right)]
        self._tell(s, b, "out", f"The checker says {sum(1 for x in s['own'] if x['met'])} of your {len(right)} points are met.")

    # ---- evidence mission: lead, search, extract, reconcile, repeat
    def s_lead(self, s, b):
        c = s["ctx"]
        led = "\n".join(f"- {f['fact']}" for f in [f for f in c.get("ledger") or [] if f.get("by") != "table"][-40:]) or "none yet"
        old = c.setdefault("asked", [])
        r = self._ask_json(s, b, "specialist", 'You lead a search for evidence in a DoD financial library. Plan the next searches. Use the exact names, line items, appropriations and fiscal years a document would print. Never repeat a search. Reply with JSON only: {"queries": ["...", "..."], "why": "one sentence"}. Four queries at most.',
                           f"Mission: {self.mission_text(s)}{self._knows(s, 'lead')}\n\nRound {s['round']} of {s['rounds']}.\nFacts so far:\n{led}\n\nSearches already made:\n" + ("\n".join(f"- {q}" for q in old) or "none")
                           + (f"\n\nThe owner says: {c['direction']}" if c.get("direction") else ""))
        qs = [str(q).strip()[:300] for q in (r.get("queries") if isinstance(r, dict) else r) or [] if len(str(q).strip()) >= 3]
        c["queries"] = [q for q in dict.fromkeys(qs) if _norm(q) not in {_norm(o) for o in old}][:4] or ([s["params"]["ask"] or s["title"]] if not old else [])
        c.pop("direction", None)
        if not c["queries"]:
            self._tell(s, b, "out", "The lead has no new search to make.")
            c["queries"] = []
            s["ctx"]["dry"] = True
            return
        old += c["queries"]
        self._tell(s, b, "out", "Next searches: " + "; ".join(c["queries"]))

    def s_worker(self, s, b):
        c = s["ctx"]
        calls = 0
        c.setdefault("found", [])                            # kept when a step is resumed: read passages are not read twice
        tab = [p for p in c.get("passages", []) if not p.get("read") and ".cards.md::" in p["ref"]] if s["mission"] == "solve" else []
        if tab:                                              # plain code wrote these from a proven table, so plain code reads them back
            got = kh_tie.table_facts(tab, (c.get("brief") or {}).get("entities") or [])
            c["found"] += got
            for p in tab:
                p["read"] = True
            self._tell(s, b, "out", f"{len(got)} values read by plain code from {len(tab)} table cards. Their sheets add up, so no model reads them.")
        for fresh in self._batches(s, 16000):
            calls += 1
            for r in self._ask_parts(s, b, "worker", 'You read passages and pull out the facts that serve the mission. Behind each passage stands what kind of record it is: say in the fact whether an amount was requested, enacted, obligated or estimated, for which version and service, and in which dollars, when the passage tells it. Every fact needs a quote copied exactly from one passage, with no "..." and no joining of sentences. One fact holds one amount: make two facts of a sentence with two. Name in every fact the budget year, law or date it comes from. Reply with JSON only: {"facts": [{"passage": "P1", "fact": "one plain sentence", "subject": "what it measures", "period": "fiscal year or date", "value": "the number with its unit, or empty", "quote": "..."}]}. An empty list is a good answer when nothing fits.',
                                     f"Mission: {self.mission_text(s)}{self._knows(s, 'worker')}\n\nPassages:\n", fresh):
                got = [f for f in (r.get("facts") if isinstance(r, dict) else r) or [] if isinstance(f, dict)][:40]
                c["found"] += got
        self._tell(s, b, "out", f"{len(c['found'])} facts proposed from {calls} readings. Every passage found so far has been read." if calls else "No new passages to read this round.")

    def s_reconcile(self, s, b):
        """Plain code, no model: check each quote, drop repeats, find values that disagree."""
        c = s["ctx"]
        led, text = c.setdefault("ledger", []), {p["id"]: p for p in c["passages"]}
        have, new, dropped = {_norm(f["fact"]) for f in led} | {_norm(f["quote"]) for f in led}, 0, 0
        # a number is never given twice: repeats are taken out below, and a yes or no of the owner goes by the number
        top = c["top"] = max([c.get("top", 0), *(int(f["id"][1:]) for f in led if str(f.get("id", ""))[1:].isdigit())])
        for f in c.get("found") or []:
            p = text.get(str(f.get("passage")))
            if not p or not quote_ok(f.get("quote", ""), p["text"]) or not str(f.get("fact", "")).strip():
                dropped += 1
                c.setdefault("rejects", []).append(f"quote not in the source: {str(f.get('fact', ''))[:120]}")
                continue
            if _norm(f["fact"]) in have or _norm(f["quote"]) in have:
                continue
            nums = re.findall(r"\d[\d,.]*", str(f.get("value") or ""))
            if nums and not all(n.strip(".,").replace(",", "") in p["text"].replace(",", "") for n in nums):
                dropped += 1
                c.setdefault("rejects", []).append(f"number not in the source: {str(f.get('fact', ''))[:120]}")
                continue
            have |= {_norm(f["fact"]), _norm(f["quote"])}
            new += 1
            led.append({"id": f"F{top + new}", "fact": str(f["fact"])[:400], "subject": str(f.get("subject", ""))[:120], "period": str(f.get("period", ""))[:40],
                        "value": str(f.get("value") or "")[:80], "quote": str(f["quote"])[:600], "ref": p["ref"], "round": s["round"], "ok": True, **({"by": "table", "page": f.get("page")} if f.get("by") == "table" else {})})
        t = kh_tie.tie(led)
        c["top"] = top + new
        gone = [f for f in led if id(f) in t["repeats"]]
        led[:] = [f for f in led if id(f) not in t["repeats"]]
        new -= sum(f["round"] == s["round"] for f in gone)
        c["breaks"], c["history"] = t["breaks"], t["history"]
        c["found"] = []
        a = self._aware(s)
        if a:
            got = self.atlas.absorb(a, c["passages"])
            for f in led:
                if "rec" not in f and f.get("round"):
                    self.atlas.place(a, f, text.get(next((p["id"] for p in c["passages"] if p["ref"] == f["ref"]), "")))
            if got["terms"] or got["keys"]:
                self._tell(s, b, "out", f"Learned about the field: {got['terms']} short forms and {got['keys']} keys, each with its page." + (f" {len(a['surprises'])} facts do not fit the picture." if a["surprises"] else ""))
        s["score"] = {"facts": len(led), "new": new, "dropped": dropped, "breaks": len(c["breaks"])}
        self._case(s, b)
        self._tell(s, b, "out", f"{new} new facts, {dropped} dropped for a bad quote. {t['placed']} of {len(led) + len(gone)} name a measure and a source, so they can be compared: {t['agree']} say the same as another source, {len(c['breaks'])} disagree.", score=s["score"])
        for x in (h for h in kh_tie.holes(led) if h not in c.setdefault("holes", [])):
            c["holes"].append(x); self._tell(s, b, "note", x + ".")
        todo = self.still_listed(s)
        owed = len(self._owed(s))
        if (c.pop("dry", False) or not new) and not todo and not owed:
            self._tell(s, b, "note", "This round found nothing new, so the loop ends.")
        elif s["round"] < s["rounds"]:
            return "lead", "breaks", f"Round {s['round']} added {new} facts. The lead looks again."
        elif todo:
            c.setdefault("holes", []).append(f"{todo} searches of the brief's list were not made: the round limit came first")
        return None

    def still_listed(self, s) -> int:
        """How many searches of the brief's own list are still to be made."""
        return 0

    def _wake(self, again) -> None:
        for s in list(self.mem.values()):
            try: self._recheck(s)
            except Exception as e: self._event(s, s.get("at") or "", "note", f"The accepted facts were not read again: {type(e).__name__}: {str(e)[:120]}")      # noqa: BLE001  (one odd record does not hold up the missions)
        for fid in again: self._go(fid)

    def _restage(self, s) -> int:
        """Until 2027-01-01 every paper of the Congress shelf counted as enacted. A committee report proposes. The stamp of each such fact is set again, and the table in a finished answer says so too."""
        c = s.get("ctx") or {}; a = c.get("aware"); n = 0
        if c.get("staged") or not a or not self.atlas or not self.atlas.card: return 0
        w = self.atlas.worlds.get(a.get("world")) or {}; swap = {}
        for f in c.get("ledger") or []:
            r = self.atlas.kind(w, f.get("ref", "")) if w.get("records") and f.get("stage") == "enacted" else None
            if not r or r["stage"] != "proposed": continue
            new = self.atlas.stage(f, r)
            if new != "enacted": f["stage"], f["rec"] = new, r["name"]; swap[f["ref"]] = new; n += 1
        c["staged"] = 1
        if n:
            if isinstance(s.get("result"), str): s["result"] = "\n".join(re.sub(r"\| enacted(?=[,| ])", f"| {next(v for k, v in swap.items() if k in l)}", l) if l.startswith("|") and "| enacted" in l and any(k in l for k in swap) and re.search(r"\bF\d+\b", l) else l for l in s["result"].split("\n"))
            self._event(s, s.get("at") or "", "note", f"{n} facts rest on a committee report or a bill and were stamped enacted. They are proposals, and now say so."); self._save(s)
        return n

    def _recheck(self, s) -> int:
        """Plain code learned something new: it reads the facts that were accepted before once more. In an open mission they are judged and written again, in a finished one they are taken out."""
        c = s.get("ctx") or {}; self._restage(s); L = [f for f in c.get("ledger") or [] if f.get("ok") and str((f.get("review") or {}).get("by", "")).startswith("code and")]
        if not L or c.get("rechecked") == kh_review.RULES or not getattr(self, "home", None): return 0
        page = {p["ref"]: p["text"] for o in list(self.mem.values()) if o is s or s["params"].get("solution") and o["params"].get("solution") == s["params"].get("solution") for p in o["ctx"].get("passages") or []}; names = (c.get("aware") or {}).get("names") or []; bad = []
        for f in L:
            t = page.get(f["ref"], ""); g = {**f, "ok": True}; w = t and (kh_review.unit(f, t) or kh_identity.refuse(f) or (g["why"] if names and kh_atlas.bound(g, t, names) else ""))
            if w: bad.append(f); f.update(ok=False, why=w, scope=g.get("scope", f.get("scope", "")), review={"by": "code", "at": time.time()})
        c["rechecked"] = kh_review.RULES
        if bad:
            if c.get("case") and s["params"].get("solution"): K = kh_case.Case(self.home / "case", s["params"]["solution"], names or [s["title"]]); K.drop(bad); K.round([], None, go=False)
            if s["status"] not in ("done", "stopped", "failed"):
                for f in bad: f.pop("review")                # the two AIs write it again from its page
            self._event(s, s.get("at") or "", "note", f"Code has a new rule and read {len(L)} accepted facts again. {len(bad)} do not hold: {bad[0]['why'][:200]}")
        self._save(s); return len(bad)

    def _review(self, s, b, led) -> bool:
        """Code and a second AI from another family judge each new fact (kh_review.py). True when their word is good enough to go on without the owner."""
        c, todo = s["ctx"], [f for f in led if not f.get("review")]
        if not todo:
            return kh_review.trusted()
        if not kh_review.trusted():
            self._tell(s, b, "note", "The second AI let too many false copies through lately, so the facts wait for you."); return False
        page = {p["ref"]: p["text"] for o in list(self.mem.values()) if o is s or s["params"].get("solution") and o["params"].get("solution") == s["params"].get("solution") for p in o["ctx"].get("passages") or []}
        a = self._aware(s); names = [s["title"], *((a or {}).get("names") or [])]; by = {f["id"]: f for f in c.get("ledger") or []}
        clash = {i for x in c.get("breaks") or [] for v in x["values"].values() for i in v if any(by.get(j, {}).get("by") == "table" for w in x["values"].values() if w is not v for j in w)}
        def rule(f, text):                                   # a number of a part given as one of the whole
            g = {**f, "ok": True}; return g["why"] if a and kh_atlas.bound(g, text, a["names"]) else ""
        def turn(role, system):
            def go(parts):
                if self.lease_by != s["id"]: self._take_lease(s, b)      # one group at a time, so a mission of the owner gets the models in between
                try: return self._ask_parts(s, b, role, system, "", parts, "\n\n", rules=[])
                except Fail as e: self._tell(s, b, "note", f"One group was not read: {str(e)[:160]}"); return []
                finally: self._drop_lease(s); time.sleep(self.breath)
            return go
        with self.cv:
            s["review"] = True; self._save(s)
        self._tell(s, b, "note", f"Code and a second AI from another family now judge {len(todo)} facts. Nobody has to.")
        def saved():
            with self.cv: self._save(s)
        try:
            book = kh_review.review(todo, page, turn("checker", kh_review.ASK), turn("worker", kh_review.AGAIN), names, lambda t: self._tell(s, b, "note", t), saved, rule, clash)
        finally:
            with self.cv: s.pop("review", None); self._save(s)
        out = [f for f in todo if not f["ok"]]; who = kh_review.keep(book, s["title"], s["id"], out, "a second AI of another family"); s["reviewed"] = {k: book[k] for k in ("n", "yes", "no", "again", "false", "caught")}
        if c.get("case") and s["params"].get("solution"):    # a fact that was refused or worded again leaves the case as it was
            K = kh_case.Case(self.home / "case", s["params"]["solution"], names[1:] or names); K.drop(out + [{**f, "fact": f["was"]} for f in todo if f.get("was")]); K.round([], None, go=False)
        self._tell(s, b, "out", f"{book['yes']} of {book['n']} facts accepted, {book['again']} of them were written again first. {book['no']} left out. The second AI caught {book['caught']} of {book['false']} false copies hidden in its work.")
        return kh_review.trusted(who) and not (len(todo) >= 8 and book["yes"] == 0)

    # ---- report
    def _report(self, s):
        c, L = s["ctx"], [f"# {s['title'] or s['mission']}", "", f"Mission `{s['mission']}`, flow `{s['id']}`, {s['round']} round(s), {time.strftime('%Y-%m-%d %H:%M')}.", ""]
        by = {p["id"]: p for p in c.get("passages") or []}
        if s["mission"] == "script":
            L += [self._run_file("delivery/README.md", c["run"]) or "The delivery has no README.", "", f"Files: `workspace/{c['run']}/delivery/`"]
        elif s["mission"] == "answer":
            L += [c["answer"], "", "## Sources", ""] + [f"- [{i}] {by[i]['ref']}" for i in c["cited"]]
            if c.get("objections"):
                L += ["", "## Still unsupported", ""] + [f"- {o}" for o in c["objections"]]
        elif s["mission"] == "solve":
            led = [f for f in c.get("ledger") or [] if f.get("round")]
            L += ["## New facts", "", "| Id | Fact | Value | Period | What it is | Source | Check |", "|---|---|---|---|---|---|---|"]
            L += [f"| {f['id']} | {f['fact']} | {f['value']} | {f['period']} | {', '.join(str(f[k]) for k in ('stage', 'part', 'who', 'dollars') if f.get(k))} | {f['ref']} | {'ok' if f['ok'] else 'disputed: ' + f.get('why', '')} |".replace("\n", " ") for f in led]
            if c.get("breaks"):
                L += ["", "## Values that disagree", ""] + [f"- {x['subject']} {x['period']}: " + "; ".join(f"{v} ({', '.join(i)})" for v, i in x["values"].items()) for x in c["breaks"]]
            if c.get("history"):
                L += ["", "## The same measure over time", ""] + [f"- {x['what']}: " + ", then ".join(f"${v:,.3f} million ({t})" for t, v in x["steps"]) for x in c["history"]]
            asked, tb = (c.get("papers") or {}).get("asked") or {}, c.get("tables") or {}
            ys = sorted({int(y) for y in [*asked, *(tb.get("signed") or {}), *(tb.get("ledger") or {})]})
            if ys:                                           # one line a year: asked for, signed, in the ledger
                m = lambda v: f"${v / 1e6:,.1f} million" if v else "none found"; g = lambda d, y: d.get(str(y), d.get(y))
                L += ["", "## From budget to contract to ledger", "", "| FY | Procurement in the budget | Development in the budget | Signed contracts that carry the program | The same contracts in File C |", "|---|---|---|---|---|"]
                L += [f"| FY{y} | {m((g(asked, y) or {}).get('p1'))} | {m((g(asked, y) or {}).get('r1'))} | {m(g(tb.get('signed') or {}, y))} | {m(g(tb.get('ledger') or {}, y))} |" for y in ys]
                L += ["", "The columns do not have to be equal. Money of one year is signed over several years, contracts also carry operation money and money of other countries, and File C leaves out most large contracts. " + (c.get("papers") or {}).get("proof", "")]
            if (c.get("case") or {}).get("report"):
                L += ["", "## What it means, for each reader", "", c["case"]["text"], c["case"]["report"]]
            if (c.get("followed") or {}).get("lines"):
                L += ["", "## How far the money could be followed", "", c["followed"]["lines"][0], "", *[f"- {x}" for x in c["followed"]["lines"][1:]]]
            if tb.get("sf_tie"):
                L += ["", "## SF 133 against File A", "", f"{tb['sf_tie']['agree']} of {tb['sf_tie']['compared']} account years agree within 1 percent."] + [f"- {y}" for y in tb["sf_tie"]["open"]]
            for x in (c.get("tables") or {}).get("tie") or []:
                L += ["", "## Contract file against ledger", "", f"{x['agree']} of {x['compared']} contracts agree within 1 percent in every year both files have. {x.get('share', '')} {c['tables'].get('proof', '')}"] + ([""] + [f"- {y}" for y in x["open"]] if x["open"] else [])
            if c.get("holes"):
                L += ["", "## Not in the library", ""] + [f"- {x}" for x in c["holes"]]
            L += ["", "## Searches made", ""] + [f"- {q}" for q in c.get("asked") or []]
        else:
            L += [f"- {e['block']}: {e['text']}" for e in s["events"] if e["kind"] == "out"]
        if c.get("aware") and s["mission"] in ("solve", "teach"):
            L += self.atlas.report(c["aware"])
            self.atlas.close(c["aware"])
        text = "\n".join(L) + "\n"
        (self.root / f"{s['id']}.md").write_text(text, encoding="utf-8")
        s["result"] = text[:40000]

    def _key(self, s, b, facts):
        """The answer key: values plain code or a person read from the page. No model saw it."""
        k = kh_key.score(facts, s["id"]) if s["params"].get("solution") == kh_key.SOLUTION else None
        if k:
            s["key"] = {x: k[x] for x in ("n", "right", "wrong_accepted", "missing")}
            self._tell(s, b, "out", f"Against your answer key: {k['right']} of {k['n']} right, {k['wrong_accepted']} wrong, {k['missing']} not found.")

    def s_report(self, s, b):
        if s["mission"] in ("answer", "solve"):
            self._own_checks(s, b)
        self._report(s)
        self._key(s, b, [f for f in s["ctx"].get("ledger") or [] if f.get("ok", True)])
        self._tell(s, b, "out", "Report written.")

    # ---- reads for the approval inbox and the scoreboard
    def runs(self) -> list[dict]:
        """Harness runs, newest first, with the ones that wait for the owner marked."""
        out = []
        try:
            ds = sorted((d for d in self.ws.iterdir() if RUN.fullmatch(d.name)), key=lambda d: d.name, reverse=True)[:60]
        except OSError:
            return out
        mine = {s["ctx"].get("run"): s["id"] for s in self.mem.values()}
        for d in ds:
            try:
                st = json.loads((d / "state.json").read_text())
                ask = (d / "ask.md").read_text(encoding="utf-8")[:240]
            except (OSError, ValueError):
                continue
            out.append({"run": d.name, "status": st.get("status"), "created": st.get("created"), "ask": ask, "flow": mine.get(d.name)})
        return out

    def run_detail(self, run: str) -> dict | None:
        if not RUN.fullmatch(run) or not (self.ws / run / "ask.md").exists():
            return None
        return {"run": run, "ask": self._run_file("ask.md", run), "spec": self._run_file("spec.md", run), "readme": self._run_file("delivery/README.md", run),
                "steps": self._run_file("steps.jsonl", run).splitlines()[-40:]}

    def _exams(self) -> tuple[list, str]:
        """(days, error). The engine files its runs in its own record. The scoreboard did not read it and stood still from 2026-12-21 to 2027-01-01, while 711 runs were scored."""
        f = self.root.parent / "evolve/evolve.db"; c = None
        if not f.exists():
            return [], ""
        try:
            c = sqlite3.connect(f"file:{f}?mode=ro", uri=True, timeout=3)
            return c.execute("SELECT date(at,'unixepoch','localtime'), count(*), sum(status LIKE 'delivered%'), sum(ok), sum(false_done), sum(seconds), datetime(max(at),'unixepoch','localtime') FROM runs GROUP BY 1").fetchall(), ""
        except sqlite3.Error as e:
            return [], str(e)[:200]
        finally:
            if c: c.close()

    def scores(self) -> dict:
        days: dict = {}; asked = newest = ""
        try:
            for line in self.runs_file.read_text(encoding="utf-8").splitlines():
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                d = days.setdefault(str(r.get("ts", ""))[:10], {"day": str(r.get("ts", ""))[:10], "runs": 0, "delivered": 0, "stopped": 0, "seconds": 0})
                d["runs"] += 1
                d["delivered" if str(r.get("status", "")).startswith("delivered") else "stopped"] += 1
                d["seconds"] += r.get("seconds") or 0
                asked = max(asked, str(r.get("ts", "")))
        except OSError:
            pass
        newest = asked; exams, unread = self._exams()
        for day, n, done, right, false, sec, at in exams:      # counts only. The sealed half of the exam stays sealed
            d = days.setdefault(day, {"day": day, "runs": 0, "delivered": 0, "stopped": 0, "seconds": 0})
            d["runs"] += n; d["delivered"] += done; d["stopped"] += n - done; d["seconds"] += sec or 0
            d["exam"], d["right"], d["false"] = n, right, false; newest = max(newest, at)
        with self.cv:
            fl = [{"day": time.strftime("%Y-%m-%d", time.localtime(s["started"])), "mission": s["mission"], "status": s["status"], "rounds": s["round"],
                   "calls": s.get("calls", 0), "minutes": round(((s["finished"] or time.time()) - s["started"]) / 60, 1), "score": s.get("score")} for s in self.mem.values()]
        return {"harness": sorted(days.values(), key=lambda d: d["day"]), "asked": asked, "newest": newest, "unread": unread, "flows": fl[-100:]}


def _gate(self, s, b):
    k, note = self._wait_owner(s, b, "Your gate. Approve to go on, or send it back with a note.", (s["ctx"].get("answer") or "")[:6000] or "\n".join(e["text"] for e in s["events"] if e["kind"] == "out")[-3000:])
    if k == "send_back":
        prev = s["plan"][max(0, s["i"] - 1)].partition(":")[0]
        if s["mission"] == "script":
            s["ctx"].setdefault("notes", []).append(note); prev = "spec"
        elif s["mission"] == "answer":
            s["ctx"]["objections"] = [f"The owner says: {note}"]; prev = "expert" if "expert" in s["done"] else prev
        elif s["mission"] == "solve":
            s["ctx"]["direction"] = note; prev = "lead" if "lead" in s["done"] else prev
        return prev, "sent_back", note
    return None


Flows.s_gate = _gate
