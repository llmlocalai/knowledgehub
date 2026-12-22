#!/usr/bin/env python3
"""kh_zh.py - Chinese for the site, made on this Mac by the local model.

The page cuts its text into sentences and takes out numbers, paths, file names and commands: "Read {0} of {1}".
This script gets those sentences, asks the local model for one Chinese sentence each, and checks every answer with plain code.
The specialist, another model, then compares each long pair. A sentence that fails is tried once more. If that fails too it stays English.
Files in data/i18n: checked-zh.json (what the Mac translated), checked-queue.json (what waits), checked-stays-english.json (and why),
my-words.json (your own corrections: "English sentence": "Chinese". They win over everything, also over the Chinese that ships with the site).
usage: kh_zh.py [--role specialist|worker] [--all file.json]     Run with the agent-server venv."""
from __future__ import annotations

import json, os, re, sys, time
from pathlib import Path

AI = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA")); HOME = AI / "data/i18n"
KNOWN, QUEUE, FAILED, MINE = HOME / "checked-zh.json", HOME / "checked-queue.json", HOME / "checked-stays-english.json", HOME / "my-words.json"      # zh.json next to them is from before the second reader and is no longer used
SHIPPED = Path(os.environ.get("KH_SITE_ZH", AI / "git/knowledgehub/public/foundry-app/zh.json"))      # the site already has these: no model spends time on them
STAY = ("Mac Studio", "GitHub", "Vercel", "Tailscale", "Ollama", "Claude", "Finder", "PostgreSQL", "FMR", "GAO", "OMB")      # names that are never translated
SIZE, LONG = 10, 700

# One English term, one Chinese term. DoD finance words follow Chinese government accounting usage, so an obligation is never just a duty.
WORDS = {
    "Financial Management Regulation": "《财务管理条例》", "DoW Components": "国防部各组成单位", "DoD Components": "国防部各组成单位", "Components": "各组成单位", "Component": "组成单位", "expired": "过期", "disbursement": "支付", "period of availability": "可用期", "unobligated": "未承付", "obligation": "债务承付", "obligations": "债务承付", "obligated": "已承付", "de-obligated": "撤销承付", "unliquidated obligation": "未清偿承付", "commitment": "承付预留", "appropriation": "拨款", "appropriations": "拨款", "apportionment": "拨款分配", "allotment": "拨款分拨", "unliquidated": "未清偿",
    "outlay": "实际支出", "outlays": "实际支出", "expenditure": "支出", "expired funds": "过期资金", "expired account": "过期账户", "canceled": "已注销", "budget justification": "预算说明", "J-book": "预算说明书 (J-book)", "J-books": "预算说明书 (J-book)", "material weakness": "重大缺陷",
    "general ledger": "总账", "reconcile": "对账", "reconciles": "对账", "reconciler": "对账程序", "reconciliation": "对账", "ties out": "勾稽一致", "tie out": "勾稽", "corrective action": "纠正措施", "audit": "审计", "Comptroller": "主计长", "FMR": "FMR", "volume": "卷", "chapter": "章", "section": "节", "paragraph": "段落", "statute": "法律", "public law": "公法",
    "specialist": "专家模型", "worker": "执行模型", "checker": "审核模型", "code model": "代码模型", "code AI": "代码 AI", "thinking model": "思考模型", "lead": "领队", "coach": "教练", "harness": "执行框架", "agent": "智能体", "agents": "智能体", "agent fleet": "智能体团队", "fleet": "智能体团队", "mission": "任务", "missions": "任务", "job": "作业", "jobs": "作业", "goal": "目标", "brief": "任务书",
    "raw store": "原始文件库", "library": "资料库", "master list": "总目录", "gold fact": "金标准事实", "gold facts": "金标准事实", "study card": "学习卡片", "study cards": "学习卡片", "card": "卡片", "cards": "卡片", "passage": "片段", "passages": "片段", "block": "模块", "socket": "插口", "spec": "规格说明", "promote": "入库", "gate": "关口", "row": "条目", "rows": "条目", "solution": "方案", "studio": "工作室", "claim": "论断", "claims": "论断", "ledger": "账本", "playbook": "规则手册",
    "sealed": "封存", "sealed exam": "封存考试", "exam": "考试", "quiz": "测验", "embedding": "向量嵌入", "vector": "向量", "vectors": "向量", "rerank": "重排", "reranker": "重排模型", "hybrid search": "混合检索", "hybrid RAG": "混合 RAG", "fine-tune": "微调", "fine-tuning": "微调", "adapter": "适配器 (adapter)", "add-on": "附加件", "sandbox": "沙箱", "locked room": "上锁的房间", "add-ons": "附加件", "bookmarks": "书签", "reflex": "反射",
    "bridge": "桥接服务", "Funnel": "Funnel", "Sync now": "立即同步", "sync": "同步", "the Mac": "Mac", "script": "脚本", "scripts": "脚本", "skill": "技能", "repo": "代码仓库", "start file": "启动文件", "button": "按钮", "tracker": "追踪页", "Tracker": "追踪页", "night shift": "夜班", "learner": "学习程序", "memory guard": "内存守卫", "governor": "内存管理器", "secret word": "口令", "witness": "独立来源",
    "Building": "大楼", "Build it": "动手搭建", "Step by step": "一步一步", "Solutions": "解决方案", "Tuning": "微调", "Improve": "改进", "Missions": "任务", "Learn": "学习", "Library": "资料库", "System": "系统", "Decision trees": "决策树", "How it works": "工作原理", "Install list": "安装清单", "Download plan": "下载计划", "Gold facts": "金标准事实", "Pipeline": "流水线", "Sources": "来源", "Connections": "连接",
}
# Latin words that may stay in a Chinese sentence.
NAMES = set("""AI Mac macOS Ollama MLX PostgreSQL Postgres pgvector Tailscale Funnel Vercel GitHub Desktop Git Homebrew Node Claude Code VS LibreOffice Python Terminal Finder Apple Vision Word Excel PDF PDFs HTML JSON CSV SQL URL API HTTP HTTPS LoRA RAG RRF OCR LLM MACLLP CVN Kennedy Ford SAR MSAR
 GTAS CARS USSGL TAS BETC TFM OMB GAO CRS DoD DoW FMR FM DFAS FIAR OIG DODIG NDAA RDT E F GB MB KB AM PM ID Qwen Inkling Mini nomic gemma embeddinggemma Jev WHS FOIA SCN Treasury USAspending SAM gov govinfo Advana GL IV II III VII U S C Vol DD DW hit MRR NVFP CCDV P venv launchd plist LaunchAgent docling uv
 Funnel Tailscale adapter RAM GPU CPU SSD SHA IP token cookie Opus Sonnet Next js Radix three iter iters Hugging Face Mission Control Jarvis Songti PingFang K DOD J book books O M R A B x Enter Tab Escape CCAR Claude's DARPA PB FY GBs ok OK DONE LOOK READY OUT WRONG PASS FAIL Kimi UTF FTS HNSW BM softmax JSONL FMRs Mach MCP brainbank gateway Chrome Safari Markdown Python's Go Rust Shell zsh""".split())
NUM = {"one": "一1单个", "two": "二两2双对", "three": "三3", "four": "四4", "five": "五5", "six": "六6", "seven": "七7", "eight": "八8", "nine": "九9", "ten": "十10", "eleven": "十一11", "twelve": "十二12", "fourteen": "十四14", "sixteen": "十六16", "seventeen": "十七17", "twenty": "二十20", "hundred": "百", "half": "半", "twice": "两二再双倍", "once": "一次旦旦就每"}


CAPS = re.compile(r"(?<![\w-])(?=[\w-]*[A-Z][\w-]*[A-Z])[A-Za-z][A-Za-z0-9]*(?:-[A-Za-z][A-Za-z0-9]*)*")
LOUD = set("dod dow fm us your not all only must never real web search out wrong done ok no yes and or the open now new stop read write key note j-book j-books".split())


def names(en: str) -> list[str]:
    """Abbreviations and names with capitals inside: FFMIA, USAspending, ODCFO. They stand in the Chinese as they are."""
    return [w for w in CAPS.findall(re.sub(r"\{\d+\}", " ", en)) if w.lower() not in LOUD and w.lower() not in {k.lower() for k in WORDS}]


def check(en: str, zh: str) -> str:
    """Plain code, no AI: '' when the pair is good, or what is wrong with it."""
    slots = lambda s: sorted(re.findall(r"\{\d+\}", s))
    if slots(en) != slots(zh):
        return "a number or a name was lost or added"
    han = len(re.findall(r"[\u3400-\u9fff]", zh)); bare = re.sub(r"\{\d+\}", " ", en); words = re.findall(r"[A-Za-z][A-Za-z'’]*", bare)
    small = [w for w in words if w not in NAMES]
    if ("（" in zh or "(" in zh) and not re.search(r"[(（,:;-]", en):
        return "a remark the English does not have"
    if re.search(r"上次尝试|被拒绝", zh) and not re.search(r"(?i)refus|reject|den(?:y|ied)", en):
        return "the note of the last try is in it"
    if re.match(r"\d+[.、]", zh) and not re.match(r"\s*\d", en):
        return "a list number is in it"
    for w in names(en):
        if w not in zh and re.sub(r"s$", "", w) not in zh:
            return f"the name {w} was changed"
    for name in STAY:
        if name in en and name not in zh:
            return f"the name {name} was changed"
    if small and not han:
        return "no Chinese in it"
    left = [w for w in re.findall(r"[A-Za-z][A-Za-z'’]*", re.sub(r"\{\d+\}", " ", zh)) if w not in NAMES and w + "s" not in words and not (w in words and (w.isupper() or not w.islower()))]
    if left:
        return f"English left over: {', '.join(left[:4])}"
    month = re.search(r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec|jan|feb|oct)", bare)
    if re.search(r"(?<!\{)\d", re.sub(r"\{\d+\}", "", zh)) and not month and not re.search(r"\d", bare) and not any(w.lower() in NUM for w in words):
        return "a number the English does not have"
    if len(words) > 5 and not .28 <= han / len(words) <= 5.5:
        return "too short or too long"
    low = bare.lower().replace("’", "'")
    if re.search(r"\b(?:not|never|no|cannot|nothing|nobody|none|without|neither|nor)\b|n't\b", low) and not re.search(r"[不没无未勿非免别否禁]|空白", zh):
        return "a no was lost"
    if not re.search(r"\b(?:not|never|no|cannot|nothing|nobody|none|without|neither|nor|un\w+|in\w+|dis\w+|only|stops?|stopp\w+|fail\w*|wrong|bad|off|miss\w*|out|refus\w*|less|few\w*|lost|loses?|too|until|before|unless|except|keep\w*|free|same|than|rather|instead|every|any|all|away|lack\w*|empty|different|differ\w*|hard|or|if|whether|asleep|skip\w*|old\w*|slow\w*|leaves?|error|always|still|yet|broken|exact\w*|over|separate\w*|raw|just|avoid\w*|never|small\w*|constant\w*|stable|soon|continu\w*|private\w*|short\w*|blank|once|apart|weak\w*|expired|own|fixed|unlock|goes|unread|sealed|steady|unlike|important|great|good|excellent|directly|automatic\w*|by itself|themselves|nonstop|around the clock|endless|careful\w*|mismatch\w*|breaks?)\b", low) and re.search(r"不|没有|未", zh):
        return "a no was added"
    for w, ok in NUM.items():
        if w not in ("one", "once", "half", "ten") and re.search(rf"\b{w}\b", low) and not any(c in zh for c in ok):
            return f"the number {w} was lost"
    if re.search(r"\bonly\b", low) and not re.search(r"[只仅唯才就]|除", zh):
        return "the word only was lost"
    if zh.count("{") != zh.count("}") or "\n" in zh:
        return "broken text"
    return ""


def sound(known: dict) -> dict:
    """Only the pairs that pass the checks as they are today. A stricter check also cleans what is already there."""
    return {k: v for k, v in known.items() if not re.match(r"(?:Open )?\{0\}-[A-Z]", k) and not check(k, v)}


def tidy(en: str, zh: str) -> str:
    """Chinese marks at the end, a space between Chinese and Latin or a slot."""
    zh = re.sub(r"\s+", " ", zh).strip()
    if len(zh) > 1 and zh[0] in "“\"" and zh[-1] in "”\"" and en[0] not in "“\"" and not re.search(r"[“”\"]", zh[1:-1]): zh = zh[1:-1]      # the model put its answer in quotes
    zh = re.sub(r"(?<=[\u3400-\u9fff\}])\s*,\s*(?=[\u3400-\u9fff\{])", "，", zh); zh = re.sub(r"(?<=[\u3400-\u9fff])\s*[:]\s*", "：", zh); zh = re.sub(r"(?<=[\u3400-\u9fff])\s*;\s*", "；", zh)
    zh = re.sub(r"(?<=[\u3400-\u9fff])(?=[A-Za-z\{])", " ", zh); zh = re.sub(r"(?<=[A-Za-z\}])(?=[\u3400-\u9fff])", " ", zh)
    end, last = en.rstrip()[-1:], zh[-1:]
    if end in ".!?" and last in ".!?。！？": zh = zh[:-1] + {".": "。", "!": "！", "?": "？"}[end]
    elif end in ".!?" and last not in "。！？”）)": zh += {".": "。", "!": "！", "?": "？"}[end]
    elif end not in ".!?。" and last in "。.": zh = zh[:-1]
    return zh


def prompt(batch: list[str], why: dict[str, str]) -> list[dict]:
    low = " ".join(batch).lower(); words = "\n".join(f"{a} = {b}" for a, b in WORDS.items() if re.search(rf"(?<!\w){re.escape(a.lower())}(?!\w)", low))
    sys_ = ("You translate the text of a website into Simplified Chinese. The site explains a local AI system and U.S. defense financial management to its owner.\n"
            "Rules:\n1. One English text gives one Chinese text. Say everything the English says and nothing more. Never explain.\n2. {0}, {1} and so on stand for numbers, files or commands. Copy each one exactly once, where it belongs in the Chinese sentence.\n"
            "3. Use natural, short, plain Chinese, as in a good app. Buttons and titles stay short. Address the reader as 你.\n4. Keep product names in Latin letters: Ollama, Claude, Vercel, PostgreSQL, Mac, AI. Translate every other English word.\n5. Keep every no, not, never and only.\n6. Use this word list:\n" + words +
            '\n7. Copy every abbreviation as it stands, such as FFMIA, USSGL or OUSW(C). Never write out what it stands for.'
            '\nReply with JSON only. For each number give the first three words of its English and then the Chinese: {"1": ["The first words", "..."], "2": ["Another English start", "..."]}')
    return [{"role": "system", "content": sys_}, {"role": "user", "content": (("Notes on earlier tries, never part of a translation: " + "; ".join(sorted({why[s] for s in batch if s in why})) + "\n\n") if why else "") + "\n".join(f"{i + 1}. {s}" for i, s in enumerate(batch))}]


def answers(text: str) -> dict:
    """The numbered replies. A translation comes as [first words of its English, Chinese], a verdict as one word."""
    m = re.search(r"\{.*\}", text or "", re.S)
    try:
        return {str(k): v if isinstance(v, list) else str(v) for k, v in json.loads(m[0] if m else "", strict=False).items()}
    except (TypeError, ValueError, AttributeError):
        un = lambda x: json.loads(f'"{x}"', strict=False); S = r'"((?:[^"\\]|\\.)*)"'
        two = {k: [un(a), un(b)] for k, a, b in re.findall(rf'"(\d+)"\s*:\s*\[\s*{S}\s*,\s*{S}\s*\]', text or "")}
        return two or {k: un(v) for k, v in re.findall(rf'"(\d+)"\s*:\s*{S}', text or "")}


def read(f: Path, d):
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return d


def write(f: Path, v) -> None:
    f.parent.mkdir(parents=True, exist_ok=True); t = f.with_suffix(".tmp"); t.write_text(json.dumps(v, ensure_ascii=False, indent=0), encoding="utf-8"); t.replace(f)


def mine_of(s: str, v) -> str:
    """The Chinese, only when it comes with the first words of this very sentence. A model can slip by one line."""
    if not (isinstance(v, list) and len(v) == 2 and all(isinstance(x, str) for x in v)): return ""
    plain = lambda x: re.sub(r"[^a-z0-9]", "", x.lower()); a, b = plain(v[0]), plain(s)
    return v[1] if a and (b.startswith(a) or a.startswith(b)) else ""


def second(llm, pairs: dict[str, str]) -> list[str]:
    """The specialist, another model than the writer, reads each pair. Returns the pairs it refuses. No verdict refuses too: English is safer than a wrong rule."""
    if not pairs: return []
    ks = list(pairs)
    try:
        got = answers(llm.chat("specialist", [{"role": "system", "content": "You compare English sentences with their Chinese translations. Answer yes when the Chinese says the same: same subject, same action, same condition, same limits, nothing missing, nothing new. Free wording is fine. Answer no when it is about something else, turns a meaning around, or names another law or office. {0} and {1} stand for numbers. Known terms: obligation = 债务承付, apportionment = 拨款分配, Components = 组成单位.\nReply with JSON only: {\"1\": \"yes\", \"2\": \"no\"}"},
                                              {"role": "user", "content": "\n".join(f"{i + 1}. {k}\n   {pairs[k]}" for i, k in enumerate(ks))}], max_tokens=1500))
    except Exception as e:  # noqa: BLE001
        print(f"the second reader did not answer: {type(e).__name__}", flush=True); return ks
    return [k for i, k in enumerate(ks) if not str(got.get(str(i + 1), "")).lower().startswith("y")]


def good(k) -> bool:
    return isinstance(k, str) and 2 <= len(k) <= LONG and "\n" not in k and bool(re.search(r"[A-Za-z]{2}", k))


def ask(keys: list) -> dict:
    """For the bridge: the Chinese it has, and a place in the line for the rest. No model is called here."""
    keys = [k for k in keys[:200] if good(k)]; known, bad, line = sound({k: v for k, v in read(KNOWN, {}).items() if k in set(keys)}), read(FAILED, {}), read(QUEUE, [])
    new = [k for k in keys if k not in known and k not in bad]
    if new:
        have = set(line); write(QUEUE, (line + [k for k in new if k not in have])[-6000:])
    return {"done": {k: known[k] for k in keys if k in known}, "failed": [k for k in keys if k in bad and k not in known], "left": len(new)}


def state() -> dict:
    known = read(KNOWN, {})
    if not MINE.exists():
        write(MINE, {"Example: write the English sentence here": "这里写你的中文"})
    mine = {str(k)[:LONG]: str(v)[:LONG * 2] for k, v in list(read(MINE, {}).items())[:400] if not str(k).startswith("Example:")}
    line = read(QUEUE, []); site = read(SHIPPED, {}) if line else {}
    return {"mine": mine, "known": len(known), "waiting": sum(k not in known and k not in site for k in line), "failed": len(read(FAILED, {})), "at": KNOWN.stat().st_mtime if KNOWN.exists() else 0}


def main(argv: list[str]) -> int:
    sys.path.insert(0, os.environ.get("KH_HARNESS", str(AI / "apps/harness")))
    from h import llm
    llm.config.CONTRACT.setdefault("role_options", {})["worker"] = {"reasoning_effort": "none"}      # translating needs no long thinking
    role = argv[argv.index("--role") + 1] if "--role" in argv else "worker"
    if "--all" in argv:
        write(QUEUE, list(dict.fromkeys(read(QUEUE, []) + [k for k in read(Path(argv[argv.index("--all") + 1]), []) if good(k)])))
    old = read(KNOWN, {}); fit = sound(old)
    if len(fit) < len(old): write(KNOWN, fit); print(f"{len(old) - len(fit)} older translations did not pass the checks of today and were taken out", flush=True)
    t0, n = time.time(), 0
    def turn(who: str, todo: list[str], why: dict[str, str], size: int) -> list[str]:
        nonlocal n
        lost = []
        for i in range(0, len(todo), size):
            part = todo[i:i + size]
            try:
                got = answers(llm.chat(who, prompt(part, why), max_tokens=6000))
            except Exception as e:  # noqa: BLE001  (one failed call must not lose the others)
                print(f"the model did not answer: {type(e).__name__}", flush=True); got = {}
            fit: dict[str, str] = {}; known = read(KNOWN, {})                          # read again: a person may have corrected the file meanwhile
            for j, s in enumerate(part):
                z = mine_of(s, got.get(str(j + 1))); z = tidy(s, z) if z else ""; bad = check(s, z) if z else "no answer, or the answer of another sentence"
                if bad: why[s] = bad; lost.append(s)
                else: fit[s] = z
            for s in second(llm, {s: z for s, z in fit.items() if len(s.split()) > 5}):
                why[s] = "a second reader found another meaning"; lost.append(s); fit.pop(s)
            for s, z in fit.items(): known.setdefault(s, z); n += 1
            write(KNOWN, known)
            print(f"{min(i + size, len(todo))} of {len(todo)}  {n} good, {len(lost)} to try again  ({who}, {time.time() - t0:.0f} s)", flush=True)
        return lost
    site = read(SHIPPED, {}); tried: set[str] = set()
    while True:
        known, bad = read(KNOWN, {}), read(FAILED, {})
        todo = [k for k in reversed(read(QUEUE, [])) if k not in tried and k not in known and k not in bad and k not in site]      # the page you look at asked last, so it comes first
        if not todo: break
        why: dict[str, str] = {}
        rest = turn(role, todo, why, SIZE)
        rest = turn(role, rest, why, 3) if rest else []
        tried.update(todo); write(FAILED, {**read(FAILED, {}), **{s: why[s] for s in rest if not why[s].startswith("no answer")}})      # no answer: it stays in line for the next sync
    known = read(KNOWN, {}); write(QUEUE, [k for k in read(QUEUE, []) if k not in known and k not in site and k not in read(FAILED, {})])
    s = state(); print(f"DONE {n} sentences translated in {time.time() - t0:.0f} s. The Mac now holds {s['known']}. {s['failed']} stay English because a check failed.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
