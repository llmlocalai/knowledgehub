#!/usr/bin/env python3
"""kh_fact.py - the gold fact table. A fact goes in only with its paragraph, its exact words and a yes from the owner.

  draft <paragraph ids, comma>   the specialist writes facts from those paragraphs, then six checks run (agent-server venv)
  redo                           every draft that still waits gets today's checks; one that fails is written again by the larger model, then checked and judged again
  recheck                        after a new master list: does every gold fact still rest on the same words?

Seven checks, six of them plain code:  quote  the copied words are in the paragraph      numbers  every number in the fact is in the paragraph
  edition  the paragraph is in the current edition     reading  the paragraph itself passed its reading checks
  limits  words such as must, may, only, except are not lost     alone  read without its paragraph, the fact still says what it is about     judge  a second AI from another family agrees the paragraph says it
quote or numbers fails -> thrown out.  Anything else fails -> look again.  All pass -> ready.

  settle                         every ready fact is read once more by the second AI, with a false copy of it beside it. Yes to the fact and no to the copy -> proved.
A proved fact is used in search, behind gold, and says who checked it. Only the owner makes gold, and only gold becomes a study or exam card. Since 2026-12-28 nobody has to: his yes is a bonus."""
from __future__ import annotations

import hashlib, json, os, re, sqlite3, subprocess, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kh_ref, kh_review  # noqa: E402

DB = kh_ref.OUT / "facts.sqlite"
ROWS = kh_ref.AI / "logs/hub-lab/rows.jsonl"
DDL = """CREATE TABLE IF NOT EXISTS facts(id INTEGER PRIMARY KEY, at REAL, fact TEXT, quote TEXT, question TEXT, key TEXT, ref TEXT, edition TEXT, vol TEXT, ch TEXT, part INT, num TEXT, page INT, para_sha TEXT,
  checks TEXT, state TEXT, why TEXT, writer TEXT, judge TEXT, decided REAL, note TEXT, taught INT DEFAULT 0, UNIQUE(fact, ref));"""
LIMITS = ("must", "shall", "may not", "not", "only", "except", "unless", "may", "should")


def connect():
    kh_ref.OUT.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB, timeout=20); c.executescript(DDL); c.row_factory = sqlite3.Row
    return c


def norm(t: str) -> str:
    t = t.lower().replace("’", "'").replace("“", '"').replace("”", '"').replace("\u2011", "-")
    return re.sub(r"[^a-z0-9$%.§'-]+", " ", t).strip()


def numbers(t: str) -> set[str]:
    return {x.strip(".,").replace(",", "") for x in re.findall(r"\d[\d,.]*", t)} - {""}


def has(word: str, t: str) -> bool:
    return bool(re.search(rf"\b{re.escape(word)}\b", t.lower()))


def model(role: str, system: str, user: str) -> tuple[object, str]:
    r = subprocess.run([sys.executable, str(Path(__file__).resolve().parent / "kh_model.py"), role], input=json.dumps([{"role": "system", "content": system}, {"role": "user", "content": user}]), capture_output=True, text=True, timeout=1000)
    v = json.loads(next((l for l in reversed(r.stdout.splitlines()) if l.startswith("@@KH@@")), '@@KH@@{"error": "the model helper failed"}')[6:])
    if v.get("error"):
        raise RuntimeError(v["error"])
    t = re.sub(r"<think>.*?</think>", "", v["text"], flags=re.S); m = re.search(r"\{.*\}|\[.*\]", t, re.S)
    try:
        return json.loads(m[0]) if m else {}, v.get("model", role)
    except ValueError:
        return {}, v.get("model", role)


PLAIN = set("requir genera policy polici proced other purpos overvi depart financ manage accoun additi specia respon scope roles introd backgr defini refere standa guidan inform applic".split())


def stems(t: str) -> set[str]:
    return {w[:6] for w in re.findall(r"[a-z][a-z-]{3,}", t.lower())}


def topic(p) -> str:
    """The title of the paragraph and of the headings above it: 9.0 Expired and closed accounts, 9.14 Other requirements, 9.14.2 Unliquidated obligations."""
    n = p["num"].split("."); above = {".".join(n[:i]) for i in range(1, len(n))} | {n[0] + ".0"}; c = kh_ref.connect(ro=True)
    try: t = [r["title"] for r in c.execute(f"SELECT num, title FROM paras WHERE edition=? AND vol=? AND ch=? AND part=? AND num IN ({','.join('?' * len(above))}) ORDER BY depth", (p["edition"], p["vol"], p["ch"], p["part"], *above)) if r["num"] != p["num"]]
    finally: c.close()
    return ". ".join(x.capitalize() if x.isupper() else x for x in [*t, p["title"]] if x)


def alone(fact: str, about: str) -> bool:
    """Does the fact name what it is about? "Any amount not supported must be de-obligated" is true for unliquidated balances in expired accounts only."""
    if re.match(r"\s*(?:this|these|those|such|it|they)\b", fact.lower()): return False
    want = stems(about) - PLAIN; return not want or bool(want & stems(fact))


def rules(f: dict, p) -> dict:
    """The checks plain code can do. True is a pass."""
    text = f"{p['title']}. {p['text']}"; q, src = str(f.get("quote", "")), norm(text); fact = str(f.get("fact", ""))
    lost = [w for w in LIMITS if has(w, q) and not has(w, fact) and not (w == "may" and has("may not", q)) and not (w in ("must", "shall") and re.search(r"\b(must|shall|requires?|required|has to|have to|is to|are to)\b", fact.lower())) and not (w in ("not", "may not") and re.search(r"\b(not|never|no|cannot|prohibit\w*|without|neither)\b|n't", fact.lower()))
            and not (w == "may" and re.search(r"\b(can|allow\w*|permit\w*|authori[sz]\w*)\b", fact.lower()))]
    return {"quote": len(norm(q).split()) >= 5 and norm(q) in src, "numbers": numbers(fact) <= numbers(text) | numbers(p["num"]) | {p["vol"]}, "edition": p["edition"] == "current", "reading": bool(p["ok"]), "limits": not lost, "alone": alone(fact, topic(p)), "bare": not re.search(r"\bDo[DW] FMR\b|\bthis (?:regulation|volume|chapter)\b", fact),
            "key": not f.get("key") or norm(str(f["key"])) in norm(q)}


def decide(ck: dict) -> tuple[str, str]:
    """The decision tree, in the order the page draws it."""
    if not ck["quote"]: return "out", "the copied words are not in the paragraph"
    if not ck["numbers"]: return "out", "a number in the fact is not in the paragraph"
    if not ck["edition"]: return "look", "the paragraph is from an older edition"
    if not ck["reading"]: return "look", "the paragraph itself did not pass its reading checks"
    if not ck["limits"]: return "look", "a limit such as must, only or except may be lost"
    if not ck.get("alone", True): return "look", "read alone, it does not say what it is about"
    if not ck.get("bare", True): return "look", "it names its own regulation, which the reference beside it already does"
    if not ck.get("key", True): return "look", "its exam key is not in the exact words"
    if ck.get("judge") is None: return "look", "the second AI did not answer"
    if not ck["judge"]: return "look", "the second AI says the paragraph does not state this"
    return "ready", "passed all checks"


def dispute(p, rows: list[dict], ck: list[dict], ask: list[int]) -> str:
    """The second AI, from another family, tries to refuse each fact."""
    v, who = model("checker", 'You check facts against one paragraph. For each fact answer yes only if the paragraph alone states it, with nothing added, dropped or changed. Look hard for a lost condition or a wrong subject. Each fact is read alone, so also answer no when it sounds wider than the paragraph, because it does not name the kind of account, fund, person or case the paragraph is about. The title tells what the paragraph is about. Reply with JSON only: {"verdicts": [{"n": 1, "ok": true, "why": "..."}]}',
                   f"Paragraph {p['num']}. {topic(p)}:\n{p['text'][:6000]}\n\nFacts:\n" + "\n".join(f"{i + 1}. {rows[i]['fact']}" for i in ask))
    for x in (v.get("verdicts") if isinstance(v, dict) else []) or []:
        i = int(x.get("n", 0)) - 1
        if i in ask: ck[i]["judge"] = x.get("ok") is True; ck[i]["judge_why"] = str(x.get("why", ""))[:240]
    return who


def redo() -> int:
    """The drafts that wait for the owner, held against today's checks. The owner's own yes and no are never touched."""
    c = connect(); m = kh_ref.connect(ro=True); wait = [dict(r) for r in c.execute("SELECT * FROM facts WHERE state IN ('ready','look') ORDER BY id")]; n = {"kept": 0, "written": 0, "look": 0}
    for r in wait:
        p = m.execute("SELECT * FROM paras WHERE edition=? AND vol=? AND ch=? AND part=? AND num=?", (r["edition"], r["vol"], r["ch"], r["part"], r["num"])).fetchone()
        if not p: print(f"{r['ref']}: the paragraph is gone"); continue
        old = json.loads(r["checks"] or "{}"); ck = {**{k: old[k] for k in ("judge", "judge_why") if k in old}, **rules(r, p)}; st, why = decide(ck); note = r["note"]; writer, judge = r["writer"], r["judge"]
        if st == "ready": n["kept"] += 1; print(f"KEEP  {r['ref']}: {r['fact'][:110]}", flush=True)
        else:
            print(f"WRITE {r['ref']}: {r['fact'][:110]}\n      {why}", flush=True)
            try:
                got, writer = model("worker", 'You repair one fact taken from a regulation. It is read alone, without its paragraph, so it must name what it is about and when it applies; the title tells you. Use only the paragraph. Change as little as you can. Do not name the regulation, the volume or the paragraph: the reference stands beside it. Keep every condition, limit and number, and keep must, may, only and except as written. The quote is copied exactly from the paragraph, long enough to prove the whole fact. The key is the shortest words copied exactly from that quote that prove an answer right. Reply with JSON only: {"fact": "...", "quote": "...", "question": "...", "key": "..."}',
                                    f"{r['ref']}\nTitle: {topic(p)}\n\n{p['text'][:6000]}\n\nThe fact: {r['fact']}\nIts quote: {r['quote']}\nIts question: {r['question']}\nIts key: {r['key']}\nWhat is wrong with it: {why}")
                f = {k: str(got.get(k, ""))[:900] for k in ("fact", "quote", "question", "key")} if isinstance(got, dict) else {}
                if f and all(ck[k] for k in ("quote", "numbers", "limits", "alone", "bare")) and ck.get("judge") and norm(f["key"]) in norm(r["quote"]): f.update(fact=r["fact"], quote=r["quote"])      # only the key was wrong, so only the key changes
                if f.get("fact") and f.get("quote"):
                    k2 = rules(f, p)
                    if k2["quote"] and k2["numbers"]: judge = dispute(p, [f], [k2], [0])
                    s2, w2 = decide(k2)
                    if s2 != "out": note = f"It was: {r['fact']}"[:400] if norm(f["fact"]) != norm(r["fact"]) else note; r.update(f); ck, st, why = k2, s2, w2
            except Exception as e:  # noqa: BLE001
                print(f"      the model did not answer: {str(e)[:120]}")
            n["written" if st == "ready" else "look"] += 1; print(f"      {'NOW   ' + r['fact'][:200] if st == 'ready' else 'LOOK  ' + why}", flush=True)
        try:
            with c: c.execute("UPDATE facts SET fact=?, quote=?, question=?, key=?, checks=?, state=?, why=?, writer=?, judge=?, note=? WHERE id=? AND state IN ('ready','look')", (r["fact"], r["quote"], r["question"], r["key"][:120], json.dumps(ck), st, why, writer, judge, note, r["id"]))
        except sqlite3.IntegrityError:
            with c: c.execute("UPDATE facts SET state='look', why='the same fact is already in the table' WHERE id=?", (r["id"],))
    c.close(); m.close(); print(f"DONE {n['kept']} kept, {n['written']} written again and ready for you, {n['look']} to look at"); return settle()


def settle() -> int:
    c = connect(); m = kh_ref.connect(ro=True); n = {"proved": 0, "look": 0}
    for r in [dict(r) for r in c.execute("SELECT * FROM facts WHERE state='ready' ORDER BY id")]:
        p = m.execute("SELECT * FROM paras WHERE edition=? AND vol=? AND ch=? AND part=? AND num=?", (r["edition"], r["vol"], r["ch"], r["part"], r["num"])).fetchone()
        if not p: continue
        text = f"{topic(p)}. {p['text']}"; lie = kh_review.false_copy({"fact": r["fact"]}, text); rows = [{"fact": r["fact"]}] + ([{"fact": lie}] if lie else []); ck = [{} for _ in rows]
        if r["id"] % 2 and lie: rows.reverse()                 # the place must not give it away
        try: who = dispute(p, rows, ck, list(range(len(rows))))
        except Exception as e: print(f"{r['ref']}: the second AI did not answer: {str(e)[:120]}"); continue  # noqa: BLE001
        i = next(i for i, x in enumerate(rows) if x["fact"] == r["fact"]); y, fooled = ck[i].get("judge") is True, any(k.get("judge") for j, k in enumerate(ck) if j != i); old = json.loads(r["checks"] or "{}")
        st, why = ("proved", "code and a second AI agree, and it refused a false copy" if lie else "code and a second AI agree") if y and not fooled else ("look", "the second AI also accepted a false copy of it" if fooled else "the second AI says the paragraph does not state this: " + str(ck[i].get("judge_why", "")))
        n[st] += 1; print(f"{st.upper():7}{r['ref']}: {r['fact'][:120]}\n       {why}", flush=True)
        with c: c.execute("UPDATE facts SET state=?, why=?, judge=?, checks=? WHERE id=? AND state='ready'", (st, why[:300], who, json.dumps({**old, "copy": not fooled if lie else None, **({"judge": y, "judge_why": ck[i].get("judge_why", "")})}), r["id"]))
    c.close(); m.close(); print(f"DONE {n['proved']} proved, {n['look']} to look at"); return 0


def draft(ids: list[int]) -> int:
    made = {"ready": 0, "look": 0, "out": 0}
    for pid in ids[:12]:
        p = kh_ref.one(pid)
        if not p:
            print(f"paragraph {pid} is not in the master list"); continue
        ref = kh_ref.ref(p); print(f"{ref}, page {p['page']}: {p['title'][:70]}", flush=True)
        got, writer = model("specialist", 'You turn one paragraph of a regulation into standalone facts. Use only this paragraph. Keep every condition, limit and number, and keep must, may, only and except as written. Each fact is read alone, without the paragraph: name what it is about and when it applies, never "this paragraph" or a bare "any amount" or "such funds". '
                            'Copy the exact words that prove each fact. Add one question the fact answers, and as key the shortest words of the quote, copied exactly, that prove an answer right. Reply with JSON only: {"facts": [{"fact": "...", "quote": "copied exactly", "question": "...", "key": "..."}]}. Three facts at most. If the paragraph states no rule, definition, amount or duty, reply {"facts": []}.',
                            f"{ref}\nTitle: {topic(p)}\n\n{p['text'][:6000]}")
        rows = [f for f in (got.get("facts") if isinstance(got, dict) else got) or [] if isinstance(f, dict) and f.get("fact")][:3]
        if not rows:
            print("  no fact in it"); continue
        ck = [rules(f, p) for f in rows]; ask = [i for i, c in enumerate(ck) if c["quote"] and c["numbers"]]; judge = ""
        if ask:
            try:
                judge = dispute(p, rows, ck, ask)
            except Exception as e:  # noqa: BLE001
                print(f"  the second AI did not answer: {str(e)[:120]}")
        c = connect()
        with c:
            for f, k in zip(rows, ck):
                st, why = decide(k); made[st] += 1
                c.execute("INSERT INTO facts(at,fact,quote,question,key,ref,edition,vol,ch,part,num,page,para_sha,checks,state,why,writer,judge) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(fact,ref) DO UPDATE SET checks=excluded.checks, why=excluded.why, state=CASE WHEN facts.state IN ('gold','no') THEN facts.state ELSE excluded.state END",
                          (time.time(), str(f["fact"])[:900], str(f.get("quote", ""))[:900], str(f.get("question", ""))[:400], str(f.get("key", ""))[:120], ref, p["edition"], p["vol"], p["ch"], p["part"], p["num"], p["page"], p["sha"], json.dumps(k), st, why, writer, judge))
                print(f"  {'READY ' if st == 'ready' else 'LOOK  ' if st == 'look' else 'OUT   '} {str(f['fact'])[:150]}\n         {why}", flush=True)
        c.close()
    print(f"DONE {made['ready']} ready for you, {made['look']} to look at again, {made['out']} thrown out")
    return settle() if made["ready"] else 0


def mark(fid: int, yes: bool, note: str) -> dict:
    """Only the owner's button reaches this. A yes also becomes a study card for the model, split by paragraph so an exam card never trains."""
    c = connect(); r = c.execute("SELECT * FROM facts WHERE id=?", (fid,)).fetchone()
    if not r:
        c.close(); raise ValueError("that fact is not in the table")
    if yes and r["state"] == "out":
        c.close(); raise ValueError("its words are not in the paragraph, so it cannot be gold")
    if yes and r["state"] == "look" and len(note.strip()) < 5:
        c.close(); raise ValueError("a check failed on this one. Say in the note why it is right anyway")
    taught = r["taught"]
    if yes and not taught and r["question"] and r["key"] and norm(r["key"]) in norm(r["quote"]):
        n = int(hashlib.md5(f"{r['vol']}|{r['ch']}|{r['num'].split('.')[0]}".encode()).hexdigest(), 16) % 10
        ROWS.parent.mkdir(parents=True, exist_ok=True)
        with open(ROWS, "a", encoding="utf-8") as f:
            f.write(json.dumps({"question": r["question"], "answer": r["fact"], "quote": r["quote"], "key": r["key"], "ref": r["ref"], "set": "exam" if n == 0 else "valid" if n == 1 else "train", "topic": "gold facts", "flow": f"fact-{fid}", "at": time.strftime("%Y-%m-%d")}) + "\n")
        taught = 1
    with c:
        c.execute("UPDATE facts SET state=?, decided=?, note=?, taught=? WHERE id=?", ("gold" if yes else "no", time.time(), note[:400], taught, fid))
    c.close()
    return {"id": fid, "state": "gold" if yes else "no"}


def recheck() -> int:
    c = connect(); m = kh_ref.connect(ro=True); n = bad = 0
    with c:
        for r in c.execute("SELECT * FROM facts WHERE state IN ('gold','proved')").fetchall():
            n += 1
            p = m.execute("SELECT * FROM paras WHERE edition=? AND vol=? AND ch=? AND part=? AND num=?", (r["edition"], r["vol"], r["ch"], r["part"], r["num"])).fetchone()
            if not p or (p["sha"] != r["para_sha"] and norm(r["quote"]) not in norm(f"{p['title']}. {p['text']}")):
                bad += 1; c.execute("UPDATE facts SET state='look', why=? WHERE id=?", ("the regulation changed under this fact", r["id"]))
                print(f"changed: {r['ref']}: {r['fact'][:120]}")
    print(f"DONE {n} gold facts checked, {bad} moved back to look again")
    return 0


def table(limit=150) -> dict:
    if not DB.exists():
        return {"counts": {}, "rows": []}
    c = connect()
    n = {r[0]: r[1] for r in c.execute("SELECT state, COUNT(*) FROM facts GROUP BY state")}
    rows = [{**{k: r[k] for k in ("id", "at", "fact", "quote", "question", "key", "ref", "page", "state", "why", "writer", "judge", "decided", "note", "taught")}, "checks": json.loads(r["checks"] or "{}")}
            for r in c.execute("SELECT * FROM facts ORDER BY CASE state WHEN 'ready' THEN 0 WHEN 'look' THEN 1 WHEN 'gold' THEN 2 WHEN 'proved' THEN 3 ELSE 4 END, id DESC LIMIT ?", (limit,))]
    c.close()
    return {"counts": n, "rows": rows}


def cards(q: str, n=2) -> list[dict]:
    """Gold facts that share most of a question's words. Search puts them first."""
    if not DB.exists():
        return []
    stop = set("the a an of for to in is are what how does do and or when can be on it with that this by from as at which who".split())
    w = {x for x in norm(q).split() if x not in stop and len(x) > 2}
    if len(w) < 2:
        return []
    c = connect(); got = []
    for r in c.execute("SELECT id, fact, quote, question, ref, page, state FROM facts WHERE state IN ('gold','proved')"):
        t = set(norm(f"{r['fact']} {r['question']}").split()); s = len(w & t) / len(w)
        if s >= .6: got.append((s + (.001 if r["state"] == "gold" else 0), r))
    c.close()
    return [{"source": f"{r['ref']}, page {r['page']}", "chunk": f"gold-{r['id']}", "text": f"{r['fact']} Exact words: \"{r['quote']}\"", "relevance": round(s, 2), "source_authority": "gold fact, approved by the owner" if r["state"] == "gold" else "proved fact, checked by code and a second AI"} for s, r in sorted(got, key=lambda x: -x[0])[:n]]


if __name__ == "__main__":
    cmd, *a = sys.argv[1:]
    sys.exit(draft([int(x) for x in a[0].split(",")]) if cmd == "draft" else redo() if cmd == "redo" else settle() if cmd == "settle" else recheck())
