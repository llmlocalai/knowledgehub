"""kh_guide.py - the guide: answers questions about this stack from its own checked notes, with the local writer model.

  find    the best notes for a question, by words (BM25). No AI.
  prompt  the question, those notes and the state of the Mac now. The model may use nothing else.
  proof   plain code reads the answer: a sentence with a number, a file or a name that no note holds is taken out.
  turned  plain code again: a yes where the note says no is taken out.
  judge   another model compares every sentence that is left with the note it names. What the note does not say is taken out.
The notes are guide-pack.json, made from the site's own text by scripts/build-guide-pack.mjs."""
from __future__ import annotations

import json, math, re
from collections import Counter
from pathlib import Path

import kh_zh

HERE = Path(__file__).resolve().parent
PACK = next((p for p in (HERE / "guide-pack.json", HERE.parent / "public/foundry-app/guide-pack.json") if p.exists()), HERE / "guide-pack.json")
STOP = set("a an the of to in on at is are was be been do does did i me my you your it its and or for with that this what which who whom where when why how can could should would will shall may from by as if so then than there here have has had not no about into out up me tell show explain please want need get make use using work works thing things any some one".split())
SAME = {"install": "install setup download", "finetune": "fine tune", "finetuning": "fine tune", "lora": "adapter tune", "vector": "embedding numbers", "chatbot": "guide chat", "assistant": "guide chat", "translate": "chinese language", "pdf": "papers extract", "schedule": "clock", "cron": "clock launchd", "crash": "break wrong", "broken": "break wrong", "error": "wrong failed", "ram": "memory", "paragraph": "reference fmr", "chunk": "card cut", "chunks": "card cut", "chunking": "card cut", "backup": "copy database", "agents": "fleet agent", "prompt": "rule skill", "deploy": "publish vercel", "bridge": "door"}
_mem: dict = {}


def tok(s: str) -> list[str]:
    out = []
    for w in re.findall(r"[a-z0-9][a-z0-9_.+-]*[a-z0-9]|[a-z0-9]", str(s).lower().replace("fine-tun", "fine tun")):
        if w in STOP: continue
        out.append(re.sub(r"(?:ies)$", "y", w) if w.endswith("ies") else re.sub(r"(?<=[a-z]{3})(?:ing|ed|es|s)$", "", w))
        out += [p for p in re.split(r"[_.\-]", w) if len(p) > 1 and p != w]
    return out


def pack() -> list[dict]:
    at = PACK.stat().st_mtime
    if _mem.get("at") != at:
        notes = json.loads(PACK.read_text(encoding="utf-8"))["notes"]; docs = []
        for n in notes:
            c = Counter()
            for k, v in n.items():
                if k in ("id", "go", "kind"): continue
                for w in tok(" ".join(v) if isinstance(v, list) else v): c[w] += {"t": 5, "words": 3, "what": 2}.get(k, 1)
            docs.append(c)
        df = Counter(w for c in docs for w in c); _mem.update(at=at, notes=notes, docs=docs, df=df, avg=sum(map(lambda c: sum(c.values()), docs)) / len(docs))
    return _mem["notes"]


def find(q: str, k=8, near: str = "") -> list[tuple[float, dict]]:
    notes = pack(); N = len(notes); raw = tok(q); words = Counter({w: 1.0 for w in raw})
    for w in re.findall(r"[a-z]+", q.lower()):
        for e in tok(SAME.get(w, "")): words[e] = max(words[e], .5)
    out = []
    for i, (n, c) in enumerate(zip(notes, _mem["docs"])):
        L = sum(c.values()); s = sum(g * math.log(1 + (N - _mem["df"][w] + .5) / (_mem["df"][w] + .5)) * c[w] * 2.2 / (c[w] + 1.2 * (.4 + .6 * L / _mem["avg"])) for w, g in words.items() if c.get(w))
        if s and n["kind"] == "build": s *= 1.7 if re.search(r"(?i)\b(?:need|before|build|step by step|steps|how do i|how to|start)\b", q) else 1.25                      # a whole build answers "how do I" better than one of its steps
        core = re.sub(r"^(?:build|run|make|get|see|the)\s+(?:a|an|the|your|your own)?\s*", "", n["t"].lower())
        if s and len(core) > 4 and core in q.lower(): s *= 1.5         # the question names it
        if s and near and (n["page"] == near or n["id"] == near): s *= 1.1
        if s: out.append((round(s, 2), n))
    return sorted(out, key=lambda p: -p[0])[:k]


NAMES = {"what": "What", "why": "Why", "act": "If the answer is no, or the action", "how": "Steps", "who": "Who does it", "where": "Where", "click": "Button to press", "cmd": "Command", "script": "Script", "model": "Model", "reads": "Reads", "writes": "Writes", "log": "Log", "look": "Where to look", "watch": "How progress looks", "check": "Right when", "need": "Needed first", "opens": "Makes possible", "prev": "Comes before", "next": "Comes next",
         "daily": "Every day", "fix": "If it goes wrong", "give": "You give", "stops": "It stops", "get": "You get", "use": "Use", "uses": "Used by missions", "state": "State", "proof": "Measured", "note": "Note", "safe": "Safety", "like": "Picture it"}


NAMES_ZH = {"what": "是什么", "why": "为什么", "act": "答案为否时，或要做的事", "how": "步骤", "who": "谁来做", "where": "在哪里", "click": "要按的按钮", "cmd": "命令", "script": "脚本", "model": "模型", "reads": "读取", "writes": "写入", "log": "日志", "look": "看哪里", "watch": "进度的样子", "check": "正确的标志", "need": "需要先有", "opens": "能带来什么", "prev": "在它之前", "next": "在它之后",
            "daily": "每天", "fix": "出错时怎么办", "give": "你给出", "stops": "它在哪里停下", "get": "你得到", "use": "使用", "uses": "使用它的任务", "state": "状态", "proof": "实测", "note": "说明", "safe": "安全", "like": "就像"}


def lines(n: dict, zh=False) -> str:
    """One note as text. In Chinese it uses the words that stand on the site."""
    if zh:
        try:
            f = PACK.with_name("guide-pack-zh.json"); at = f.stat().st_mtime
            if _mem.get("zat") != at: _mem.update(zat=at, zh=json.loads(f.read_text(encoding="utf-8")))
            c = _mem["zh"][n["id"]]; return f"{c['t']}（页面：{c['page']}）\n" + "\n".join(f"  {NAMES_ZH[k]}：{'；'.join(s.rstrip('。') for s in v) if isinstance(v, list) else v}" for k, v in c.items() if k in NAMES_ZH)
        except (OSError, ValueError, KeyError):
            pass
    return f"{n['t']} (page: {n['page']})\n" + "\n".join(f"  {NAMES[k]}: {'; '.join(v) if isinstance(v, list) else v}" for k, v in n.items() if k in NAMES)


def messages(q: str, notes: list[str], live: str, zh: bool, here: str, past: list, about: str) -> list[dict]:
    low = " ".join(notes).lower(); terms = "; ".join(f"{a} = {c}" for a, c in kh_zh.WORDS.items() if zh and re.search(rf"(?<!\w){re.escape(a.lower())}(?!\w)", low))
    job = ("You are the guide of a local AI command center on a Mac. Its owner builds it himself and asks you how, where, what, why, who, what comes next and what came before."
           if about == "stack" else "You answer questions on U.S. Department of Defense financial management from passages of official documents.")
    sys_ = (f"{job}\nRules:\n1. Use only the numbered notes and the state of the Mac below. Never use your own memory. Note [1] fits the question best: start from it, and use another note only when the question needs it. \"Needed first\", \"Comes before\", \"Comes next\" and \"Makes possible\" in a note are the only facts about order: never guess an order. If the notes do not answer the question, say that no note covers it.\n2. After each sentence name its note, like [2].\n3. Start with the answer in one or two sentences."
            + (" Then, if it helps, numbered steps: what to click, on which page, where to look. Name buttons, pages, files and commands exactly as in the notes. End with what comes next if a note says so." if about == "stack" else " Quote amounts, periods and paragraph numbers exactly as printed. Say which document says it.")
            + f"\n4. Short plain sentences. No praise, no introduction. At most 160 words.\n5. Write in {'Simplified Chinese. Keep file names, commands and product names as they are. Use these words: ' + terms if zh else 'English'}.")
    talk = [m for t in past[-2:] for m in ({"role": "user", "content": str(t.get("q", ""))[:300]}, {"role": "assistant", "content": str(t.get("a", ""))[:900]})]
    return [{"role": "system", "content": sys_}, *talk, {"role": "user", "content": "NOTES\n" + "\n".join(f"[{i + 1}] {n}" for i, n in enumerate(notes)) + (f"\n\nTHE MAC RIGHT NOW [0]\n{live}" if live else "") + (f"\n\nThe owner is on the page: {here}" if here else "") + f"\n\nQUESTION\n{q}"}]


SENT = r".+?(?:(?<!\d)[.!?](?=\s|\[|$)|(?<=\d)[.](?=\s+[A-Z]|\s*$)|[。！？])(?:\s*\[\d+(?:,\s*\d+)*\][.。]?)*|.+$"
FILE = re.compile(r"[\w.\-/~]*/[\w.\-/<>*]+|\b[\w-]+\.(?:py|sh|jsonl?|md|sqlite|command|sql|pdf|txt|log|plist|env)\b|\b\w+_\w+\b|(?<!\w)--[a-z][\w-]*", re.A)
PLAIN = set("the a an it this that you your to in on at if when then after before for and or but so not no yes first second third next last open press click go start run use look see check read type choose pick wait both each all once with by from as is are there here every only one two three finally also once afterwards step steps note notes mac ai pdf ok".split())


def whole(s: str) -> str:
    """"Vol. 3" is one piece, not the end of a sentence."""
    s = re.sub(r"\bU\. ?S\. ?C\.", "USC", s or "")
    return re.sub(r"\b(Vol|Ch|Chap|Sec|Para|No|Art|Pt|App|Pub)\.(?=\s*\d)|\b(U\.S)\.", lambda m: m[1] or "US", s, flags=re.I) if s else s


def proof(answer: str, evidence: str, count: int) -> tuple[str, list[str]]:
    """Keep a sentence only when every number, file, command and name in it stands in the evidence. Returns the text and what was taken out."""
    answer = whole(answer); evidence = whole(evidence)
    low = " " + re.sub(r"\s+", " ", evidence.lower()) + " "; nums = set(re.findall(r"\d[\d,.]*\d|\d", low)); have = set(re.findall(r"[a-z][a-z0-9'+-]*", low)); have |= {p for w in have for p in re.split(r"['-]", w)}; out, gone = [], []
    for line in answer.replace("**", "").replace("`", "").splitlines():
        head = re.match(r"\s*(?:\d{1,2}[.)、]|[-*•])?\s*", line)[0]; keep = []
        for s in re.findall(SENT, line[len(head):]):
            t = re.sub(r"\[\d+(?:,\s*\d+)*\]", " ", s); bad = ""
            if any(int(c) > count for m in re.findall(r"\[([\d,\s]+)\]", s) for c in re.findall(r"\d+", m)): bad = "a note that does not exist"
            for f in FILE.findall(t):
                f = f.strip(".,;:")
                if len(f) > 2 and f.lower() not in low and not bad and not re.fullmatch(r"[a-z]+/[a-z]+", f, re.I): bad = f
            t2 = FILE.sub(" ", t)
            for d in re.findall(r"\d[\d,.]*\d|\d", t2):
                if d.strip(".,") not in nums and not bad: bad = d
            for i, w in enumerate(re.findall(r"[A-Za-z][A-Za-z0-9'+-]*", t2)):
                if bad or w.lower() in have or re.sub(r"'s$", "", w.lower()) in have or w.lower() in PLAIN or w.lower().rstrip("s") in have or len(w) < 3: continue
                if re.search(r"[\u3400-\u9fff]", t) or (w[0].isupper() and i): bad = w
            if bad: gone.append(bad)
            elif t.strip(" .。"): keep.append(s.strip())
        if keep: out.append(head + (" " if not re.search(r"[\u3400-\u9fff]", line) else "").join(keep))
    return "\n".join(out).strip(), gone


NOT = re.compile(r"(?i)\b(?:not|no|never|cannot|without|nothing|neither|nor|none)\b|n't\b")
HEAD = r"\s*(?:\d{1,2}[.)、](?!\d)|[-*•])?\s*"

ORDER = set(tok("after before next first then happen comes come step steps start during while once again right"))


def turned(s: str, q: str, notes: list[str]) -> str:
    """The word of the question that this sentence claims while its notes do not, or say with a "not". A model likes to agree with the question; the notes decide."""
    cite = [int(x) for m in re.findall(r"\[([\d,\s]+)\]", s) for x in re.findall(r"\d+", m)]
    if NOT.search(s) or 0 in cite: return ""
    book = [p for n in (cite or range(1, len(notes) + 1)) if n <= len(notes) for p in re.split(r"(?<=[.!?:;])\s+|\n", notes[n - 1])]
    mine = set(tok(re.sub(r"\[[\d,\s]+\]", " ", s)))
    for w in tok(q):
        if w not in mine or len(w) < 4 or w in ORDER: continue
        near = [p for p in book if any(x == w or (min(len(x), len(w)) > 4 and x[:5] == w[:5]) for x in tok(p))]
        if not near or all(NOT.search(p) for p in near): return w
    return ""


def tidy(text: str) -> str:
    """Take out empty list items and count the steps again."""
    out, n = [], 0
    for line in text.splitlines():
        m = re.match(r"\s*(\d{1,2})[.)、](?!\d)\s*(.*)", line)
        if m:
            if not m[2].strip(" .。"): continue
            n += 1; out.append(f"{n}. {m[2]}")
        elif line.strip(): out.append(line)
    heads = ("steps", "步骤")
    return "\n".join(l for i, l in enumerate(out) if not (l.strip(" :：*").lower() in heads and (i + 1 == len(out) or not re.match(r"\d", out[i + 1]))))


def judge(text: str, notes: list[str], live: str, model) -> tuple[str, int, float]:
    """A second model, another one than the writer, reads each sentence beside the note it names. Only a clear yes stays."""
    say = []                                            # (line, sentence, notes it names)
    lines_ = text.splitlines()
    for i, line in enumerate(lines_):
        for s in re.findall(SENT, line[len(re.match(HEAD, line)[0]):]):
            if s.strip(): say.append((i, s, [int(x) for m in re.findall(r"\[([\d,\s]+)\]", s) for x in re.findall(r"\d+", m)]))
    use = sorted({n for _, _, c in say for n in c} | {1})
    book = "\n\n".join(f"[{n}] {(notes[n - 1] if n else live)}" for n in use if n <= len(notes))
    r = model("specialist", [{"role": "system", "content": "You check statements against notes. For each statement answer yes only when the notes say the same thing: the same subject, the same object, the same order, the same condition. Answer no when the statement mixes up two things, names the wrong part, turns the order around, or adds something. A statement that only leads to a list, or tells to open a page or press a button named in the notes, is yes. "
                             'Reply with JSON only: {"1": "yes", "2": "no"}'}, {"role": "user", "content": f"NOTES\n{book}\n\nSTATEMENTS\n" + "\n".join(f"{k + 1}. {re.sub(chr(92) + '[[0-9, ]+' + chr(92) + ']', '', s).strip()}" for k, (_, s, _) in enumerate(say))}])
    got = kh_zh.answers(r.get("text", "")) if not r.get("error") else {}
    if not got:
        return text, -1, r.get("seconds") or 0           # no verdict: the page says so
    keep: dict[int, str] = {}; out = 0
    for k, (i, s, _) in enumerate(say):
        if got.get(str(k + 1), "").lower().startswith("y"): keep[i] = keep.get(i, "") + s
        else: out += 1
    return "\n".join(re.match(HEAD, lines_[i])[0] + keep[i].strip() for i in sorted(keep)), out, r.get("seconds") or 0


def ask(b: dict, model, search, live: str) -> dict:
    q = " ".join(str(b.get("q", "")).split())
    if not 2 <= len(q) <= 400:
        raise ValueError("ask in 2 to 400 letters")
    zh = b.get("lang") == "zh" or bool(re.search(r"[\u3400-\u9fff]", q)); about = "library" if b.get("about") == "library" else "stack"; here = str(b.get("here", ""))[:60]; past = [t for t in list(b.get("past") or []) if isinstance(t, dict)]
    en, secs, by = q, 0.0, ""
    if about == "stack" and b.get("next"): live = f"{live}\nThe site says, do this next: {str(b['next'])[:300]}"
    if re.search(r"[\u3400-\u9fff]", q):                       # the notes are English: look with an English question
        r = model("specialist", [{"role": "system", "content": "Translate the question into English. Reply with the English question only. Words: 承付 = obligation, 拨款 = appropriation, 智能体 = agent, 微调 = fine-tune, 检索 = search, 资料库 = library, 总目录 = master list, 金标准事实 = gold facts, 任务 = mission."}, {"role": "user", "content": q}])
        en = (r.get("text") or q).strip()[:400]; secs += r.get("seconds") or 0
    if about == "stack":
        look = en if len(tok(en)) > 1 or not past else f"{en} {past[-1].get('q', '')}"      # "and then?" belongs to the question before
        hits = find(look, 5, here); used = [n for _, n in hits]
        if hits and hits[0][0] < 3: hits, used = [], []
        texts = [lines(n, zh) for n in used]; plain = "\n".join(lines(n) for n in used); src = [{"n": i + 1, "id": n["id"], "t": n["t"], "page": n["page"], "go": n["go"]} for i, n in enumerate(used)]
    else:
        r = search({"mode": "kb", "collection": "DOD-FM", "query": en}); used = (r.get("results") or [])[:7]; live = plain = ""
        texts = [f"{p.get('source')}\n{' '.join(str(p.get('text', '')).split())[:1300]}" for p in used]
        src = [{"n": i + 1, "t": str(p.get("source", "")), "why": p.get("source_authority", ""), "text": " ".join(str(p.get("text", "")).split())[:500]} for i, p in enumerate(used)]
    out = {"q": q, "en": en if en != q else "", "about": about, "src": src, "top": used[0] if about == "stack" and used else None, "answer": "", "gone": [], "doubt": 0, "note": ""}
    if not used:
        return {**out, "note": "none"}
    opening = False
    r = model("worker", messages(q, texts, live, zh, here, past, about)); by = r.get("model", ""); secs += r.get("seconds") or 0
    if r.get("error"):
        return {**out, "note": "off"}
    text, gone = proof(r.get("text", ""), "\n".join(texts) + "\n" + plain + "\n" + live + "\n" + q + "\n" + en + "\n" + here + " " + " ".join([*NAMES.values(), *kh_zh.WORDS]), len(texts))
    no, lead = 0, False; raw = whole(r.get("text", "")).replace("**", "").replace("`", "").strip(); first_said = next(iter(re.findall(SENT, raw)), "").strip()
    if text and about == "stack":
        kept = []
        for line in text.splitlines():
            head = re.match(HEAD, line)[0]; ok = []
            for s in re.findall(SENT, line[len(head):]):
                w = turned(s, en, [lines(n) for n in used]) if not zh else ""
                if w: gone.append(w)
                elif s.strip(): ok.append(s.strip())
            if ok: kept.append(head + " ".join(ok))
        text = "\n".join(kept)
    if text:
        text, no, s2 = judge(text, texts, live, model); secs += s2
    text = tidy(text)
    opening = bool(text and first_said and not text.startswith(first_said[:40]))
    if about == "stack" and opening:      # the opening fell: open with the note's own words
        say = next((x for x in re.findall(r"(?m)^  (?:%s)[:：] ?(.+)$" % "|".join([NAMES["what"], re.escape(NAMES["act"]), NAMES_ZH["what"], NAMES_ZH["act"]]), texts[0])), "")
        if say: text, lead = f"{say} [1]\n{text}", True
    named = {int(x) for m in re.findall(r"\[([\d,\s]+)\]", text) for x in re.findall(r"\d+", m)}
    first = next((int(x) for m in re.findall(r"\[([\d,\s]+)\]", text) for x in re.findall(r"\d+", m) if int(x)), 0)
    return {**out, "answer": text if text and named else "", "gone": gone, "doubt": no, "lead": lead, "cut": opening and not lead, "used": sorted(named), "top": used[first - 1] if about == "stack" and first else out["top"], "model": by, "seconds": round(secs, 1), "note": "" if text and named else "unproven"}
