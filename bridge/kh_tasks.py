"""kh_tasks.py - every task this Mac runs: how many a day and an hour, what kind, how long, the last run, the next run, and what does not work. Stdlib only.

A task is one piece of work that starts and ends. Health checks and calls to the models are counted apart.
The numbers come from the records the tasks write themselves. A log is read once, from the place where the last look ended, so a look
takes less than a second. A day that was counted once is never counted lower, because some records keep only their newest lines.
Keeps two weeks in logs/hub-lab/tasks.json. Asks no one and starts nothing.
"""
from __future__ import annotations

import gzip, json, os, re, sqlite3, subprocess, threading, time
from pathlib import Path

import kh_trace

DAYS, DAY = 14, 86400
LOCK = threading.Lock()
GROUPS = ["learner", "engine", "night", "wiki", "missions", "mind", "ideas", "follow", "loops", "watch", "site", "timed", "asks", "news", "scout"]
SEEN = ("asks", "news", "scout")                              # these keep only their last time: each new time is one more run
MODELS = re.compile(r'^\[GIN\] (\d{4})/(\d\d)/(\d\d) - (\d\d):[^"]*"?POST\s+"/(?:api/(?:chat|generate|embed|embeddings)|v1/)|^\S+ - - \[(\d\d)/(\w{3})/(\d{4}) (\d\d):\S+ "POST ')
MON = {m: i + 1 for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}


def day(t: float) -> str:
    return time.strftime("%Y-%m-%d", time.localtime(t))


def stamp(s: str) -> float:
    return time.mktime(time.strptime(s[:19].replace("T", " "), "%Y-%m-%d %H:%M:%S"))


def load(f: Path, d=None):
    try:
        return json.loads(Path(f).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return d


# ---------------------------------------------------------------- what each log says. A line gives (time, group, kind, seconds)
def _took(S, g, a, b):
    """A long piece of work writes its start and its end on two lines: the time goes to the day it started."""
    d = (S["day"].get(day(a)) or {}).get(g)
    if d and b > a:
        d["s"] += b - a


def _learner(l, S):
    m = re.match(r"\[scheduler (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\]\s+(.*)", l)
    if not m:
        return None
    u = re.match(r"(\w+): .*\bms=(\d+)", m[2])
    if u:
        return stamp(m[1]), "learner", u[1], int(u[2]) / 1000
    w = re.search(r"window CLOSE .*?wall=([\d.]+)s effective=([\d.]+)s", m[2])
    if w:
        S["windows"] = [*S.get("windows", []), [stamp(m[1]), float(w[1]), float(w[2])]][-400:]
    if "window OPEN" in m[2] or w or "PAUSED" in m[2] or "RESUME" in m[2]:
        S["learner"] = [stamp(m[1]), "stands aside" if "PAUSED" in m[2] else "between two hours" if w else "works"]


def _night(l, S):
    m = re.match(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)\S* \| (?:\[\d+/10\] (.*?) rc=(\d+)|=+ daily-cycle (start|end) \((?:mode=(\w+)|rc=(\d+))\))\s*", l)
    if not m:
        return None
    t = stamp(m[1])
    if m[4] == "start":
        S["cycle"] = {**S.get("cycle", {}), "mode": m[5], m[5]: {"start": t, "end": None, "rc": None}}
    elif m[4] == "end" and (c := S.get("cycle", {}).get(S.get("cycle", {}).get("mode"))):
        c.update(end=t, rc=int(m[6])); _took(S, "night", c["start"], t)
    if m[2] is not None:
        return t, "night", m[2], 0


def _wiki(l, S):
    m = re.match(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) (change detected — running|ingest run finished)", l)
    if m and m[2][0] == "c":
        S["wiki"] = [stamp(m[1]), None]
        return stamp(m[1]), "wiki", "drafts", 0
    if m and S.get("wiki"):
        if S["wiki"][1] is None:
            _took(S, "wiki", S["wiki"][0], stamp(m[1]))
        S["wiki"][1] = stamp(m[1])


def _timed(name, rx):
    def f(l, S):
        m = re.match(rx, l)
        if m:
            s = m[1]
            return stamp(s if "-" in s[:5] else f"{s[:4]}-{s[4:6]}-{s[6:8]} {s[9:11]}:{s[11:13]}:{s[13:15]}"), "timed", name, 0
    return f


def _refresh(l, S):
    m = re.match(r"\[(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\] (datamatter refresh: warehouse|FAILED (.*?)(?: — wrote .*)?$|done\. stamp updated)", l)
    if not m:
        return None
    t = stamp(m[1])
    if m[2].startswith("datamatter"):
        return t, "timed", "com.datamatter.refresh", 0
    d = S.setdefault("datamatter", {"good": None, "bad": 0})
    if m[3]:
        d.update(at=t, ok=False, why=m[3][:160], bad=d["bad"] + 1)
    else:
        d.update(at=t, ok=True, why="", good=t, bad=0)


def _watch(l, S):
    if '"what": "move"' in l:
        try:
            x = json.loads(l)
            return stamp(x["t"]), "watch", str(x.get("move") or "")[:40], 0
        except (ValueError, KeyError):
            pass


def _calls(l, S):
    m = MODELS.match(l)
    if m:
        d, h = (f"{m[1]}-{m[2]}-{m[3]}", int(m[4])) if m[1] else (f"{m[7]}-{MON.get(m[6], 1):02d}-{m[5]}", int(m[8]))
        S["calls"].setdefault(d, [0] * 24)[h] += 1


def logs(ai: Path) -> list:
    L = ai / "logs"
    return [(L / "scheduler.log", _learner), (L / "daily-cycle.log", _night), (L / "wiki-ingest.log", _wiki), (L / "conductor/events.jsonl", _watch), (L / "datamatter-refresh.log", _refresh),
            (L / "pg-backup.log", _timed("com.llmpowerhouse.pgbackup", r"=== pg_backup (\d{8}-\d{6})")), (L / "ollama.log", _calls), (L / "mlx-fast.log", _calls),
            (ai / kh_trace.BANK / "04-Reference-Data/USAspending/launchd.out.log", _timed("com.dodfm.usaspending-sync", r"\[(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\] === DONE in"))]


def _add(S, r, hand=0):
    t, g, k, sec = r
    d = S["day"].setdefault(day(t), {}).setdefault(g, {"h": [0] * 24, "s": 0, "hand": 0, "k": {}})
    d["h"][time.localtime(t).tm_hour] += 1; d["s"] += sec; d["hand"] += hand; d["k"][k] = d["k"].get(k, 0) + 1


def _read(h, f, S, cut):
    for b in h:
        r = f(b.decode("utf-8", "replace").rstrip("\n"), S)
        if r and r[0] >= cut:
            _add(S, r)


def _follow(p: Path, f, S, cut) -> None:
    """Read what is new in one log. When the Sunday clean-up has packed it, the rest is taken from the packed file first."""
    try:
        size = p.stat().st_size
    except OSError:
        return
    at = S["pos"].get(p.name if p.name != "launchd.out.log" else "usaspending-sync")
    packed = sorted(x for x in (p.parent / "archive").glob(p.name + ".2*.gz")) if at is None or size < at else []
    if at is None:
        packed = [x for x in packed if x.name.split(".")[-2][:8] >= time.strftime("%Y%m%d", time.localtime(cut))]
    elif packed:
        packed = packed[-1:]
    for x in packed:
        try:
            with gzip.open(x, "rb") as h:
                if at:
                    h.seek(at)
                _read(h, f, S, cut)
        except (OSError, EOFError):
            pass
    if at is None or size < at:
        at = 0
    with open(p, "rb") as h:
        h.seek(at)
        while at < size:
            b = h.readline()
            if not b.endswith(b"\n"):                          # the last line is still being written
                break
            at += len(b)
            r = f(b.decode("utf-8", "replace").rstrip("\n"), S)
            if r and r[0] >= cut:
                _add(S, r)
    S["pos"][p.name if p.name != "launchd.out.log" else "usaspending-sync"] = at


# ---------------------------------------------------------------- records that are read whole each time
def records(ai: Path, lab: Path, flows: list, cut: float):
    """(time, group, kind, seconds, started by hand)"""
    now = time.time()
    for s in flows:
        yield s["started"], "missions", str(s.get("mission")), (s.get("finished") or now) - s["started"], not s.get("auto")
    for f in (ai / "logs/hub-jobs").glob("2*.json"):
        j = load(f) or {}
        if j.get("action") and j["action"] != "evolve.shift":  # the shift is the engine's own line
            yield j.get("started") or 0, "site", j["action"], (j.get("finished") or now) - (j.get("started") or now), j["action"] not in ("site.translate", "raw.audit", "search.improve", "notes.trial")
    try:
        c = sqlite3.connect(f"file:{ai / 'logs/evolve/evolve.db'}?mode=ro", uri=True, timeout=3)
        try:
            yield from ((a, "engine", k, max(0, (b or a) - a), False) for k, a, b in c.execute("SELECT kind, started, finished FROM jobs WHERE started >= ?", (cut,)).fetchall())
        finally:
            c.close()
    except sqlite3.Error:
        pass
    seen = {}
    for x in rows(lab / "loops.jsonl"):
        seen[x.get("id")] = {**seen.get(x.get("id"), {}), **x}
    for x in seen.values():
        yield x.get("at") or 0, "loops", str(x.get("kind")), x.get("seconds") or 0, "itself" not in str(x.get("by"))
    for g, l in (("ideas", (load(lab / "ideas.json", {}) or {}).get("runs")), ("mind", (load(lab / "mind/mind.json", {}) or {}).get("log")), ("follow", rows(lab / "follow/rounds.jsonl"))):
        for x in l or []:
            yield x.get("at") or 0, g, "round", x.get("seconds") or 0, False


def rows(f: Path) -> list[dict]:
    out = []
    try:
        for l in f.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                x = json.loads(l)
            except ValueError:
                continue
            if isinstance(x, dict):
                out.append(x)
    except OSError:
        pass
    return out


# ---------------------------------------------------------------- the clock of macOS
def cal(p: dict) -> list[dict]:
    c = p.get("StartCalendarInterval")
    return c if isinstance(c, list) else [c] if c else []


def fires(p: dict, now: float, back=False):
    """The next time this program starts, or the last time it should have started."""
    best = None
    for c in cal(p):
        for n in range(0, 9):
            t = time.localtime(now + (-n if back else n) * DAY)
            if "Weekday" in c and c["Weekday"] % 7 != (t.tm_wday + 1) % 7:
                continue
            x = time.mktime((t.tm_year, t.tm_mon, t.tm_mday, c.get("Hour", 0), c.get("Minute", 0), 0, 0, 0, -1))
            if (x <= now) if back else (x > now):
                best = x if best is None else max(best, x) if back else min(best, x)
                break
    return best


def running() -> dict:
    """label -> (process number or None, last exit code). Empty where launchctl does not exist."""
    try:
        r = subprocess.run(["launchctl", "list"], capture_output=True, text=True, timeout=8)
        return {x[2]: (int(x[0]) if x[0].isdigit() else None, int(x[1]) if x[1].lstrip("-").isdigit() else None) for x in (l.split("\t") for l in r.stdout.splitlines()[1:]) if len(x) == 3}
    except (OSError, subprocess.SubprocessError):
        return {}


def often(label: str):
    """How many times macOS has started a program since it was loaded, and its last exit code. For programs that write nothing when all is well."""
    try:
        t = subprocess.run(["launchctl", "print", f"gui/{os.getuid()}/{label}"], capture_output=True, text=True, timeout=8).stdout
        n, c = re.search(r"^\s*runs = (\d+)", t, re.M), re.search(r"^\s*last exit code = (\d+)", t, re.M)
        return (int(n[1]), int(c[1]) if c else None) if n else None
    except (OSError, subprocess.SubprocessError):
        return None


def results(ai: Path, S: dict) -> dict:
    """label -> (time of the last run, did it work, what it says in English and Chinese, last time it worked)"""
    out, L = {}, ai / "logs"
    def put(k, f):
        try:
            out[k] = f()
        except Exception:  # noqa: BLE001  (a record that is missing is shown as missing)
            pass
    def mt(p):
        return p.stat().st_mtime
    def backup():
        d = load(L / "pg-backup.status.json"); gb, mi, same = d["bytes"] / 1e9, round(d["seconds"] / 60), d.get("off_disk") is False
        return kh_trace._ts(d["ts"]), d["rc"] == 0, [f"{gb:.1f} GB copied in {mi} minutes." + (" The copy lies on the same disk." if same else ""), f"{mi} 分钟复制了 {gb:.1f} GB。" + ("副本在同一块磁盘上。" if same else "")], None
    def embed():
        d = load(L / "embed-backfill.status.json"); p = [v for v in d.values() if isinstance(v, dict) and "total" in v]; n, m = sum(v["total"] for v in p), sum(v["total"] - v["filled"] for v in p)
        return kh_trace._ts(d["ts"]), all(v.get("complete") for v in p), [f"{m:,} of {n:,} cards have no numbers yet." if m else f"All {n:,} cards have their numbers.", f"{n:,} 张卡片里还有 {m:,} 张没有数字。" if m else f"{n:,} 张卡片都有数字。"], None
    def usa():
        m = re.findall(r"\[(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\] === DONE in (\d+)s: (\d+) downloaded, (\d+) unchanged, (\d+) failed", kh_trace._tail(ai / kh_trace.BANK / "04-Reference-Data/USAspending/launchd.out.log", 200_000))[-1]
        return stamp(m[0]), m[4] == "0", [f"{m[2]} files new, {m[3]} unchanged, {m[4]} failed.", f"新文件 {m[2]} 个，没变 {m[3]} 个，失败 {m[4]} 个。"], None
    def account():
        f = L / "account-pipeline.log"; no = "No matching files found" in kh_trace._tail(f, 6000)
        return mt(f), None, ["No new file was waiting in Downloads." if no else "It ran.", "下载文件夹里没有新文件。" if no else "已运行。"], None
    def dm():
        d = S["datamatter"]; why = d["why"]
        if d["ok"]:
            return d["at"], True, ["The site datamatter has the newest numbers.", "datamatter 网站已是最新数字。"], d["good"]
        part, _, err = why.partition(" — "); n = d["bad"]; mem = "out of memory" in err
        return d["at"], False, [f"It failed at the step {part}: {err}. {n} runs in a row did not finish.", f"在“{part}”这一步失败：{'内存不足' if mem else '数据库连接断开' if 'terminated' in err else err}。已连续 {n} 次没有完成。"], d["good"]
    def engine():
        c = sqlite3.connect(f"file:{L / 'evolve/evolve.db'}?mode=ro", uri=True, timeout=3)
        try:
            t = c.execute("SELECT max(at) FROM journal WHERE what = 'wake'").fetchone()[0]
        finally:
            c.close()
        return float(t), None, ["The engine began its last shift then. After a restart of the bridge it goes on by itself.", "引擎最近一次开始工作的时间。桥重启后它会自己继续。"], None
    def cycle(mode):
        def f():
            c = S["cycle"][mode]
            return c["end"] or c["start"], None if c["end"] is None else c["rc"] == 0, ["See the night shift below.", "见下面的夜班。"] if mode == "daily" else ["All sources were asked.", "已向所有来源询问。"], None
        return f
    put("com.llmpowerhouse.pgbackup", backup); put("com.llmpowerhouse.embed-backfill", embed); put("com.dodfm.usaspending-sync", usa); put("com.dodfm.usaspending-refresh", account); put("com.datamatter.refresh", dm); put("com.llmpowerhouse.evolve", engine)
    put("com.llmpowerhouse.collect-daily", cycle("daily")); put("com.llmpowerhouse.collect-weekly", cycle("full"))
    put("com.llmpowerhouse.logrotate", lambda: (mt(L / "logrotate.log"), "Done." in kh_trace._tail(L / "logrotate.log", 400), ["Logs over 20 MB are packed.", "超过 20 MB 的日志已打包。"], None))
    return out


# ---------------------------------------------------------------- count, and show
def update(ai, lab, flows, agents, tasks=()) -> dict:
    """Count what is new and keep it. Returns the whole count."""
    ai, lab = Path(ai), Path(lab); f = lab / "tasks.json"
    with LOCK:
        S = load(f) or {}
        if S.get("v") != 1:
            S = {"v": 1, "pos": {}, "day": {}, "calls": {}, "last": {}}
        now = time.time(); cut = stamp(day(now - (DAYS - 1) * DAY) + " 00:00:00")
        for p, g in logs(ai):
            try:
                _follow(p, g, S, cut)
            except OSError:
                continue
        T = {"day": {}}
        for t, g, k, sec, hand in records(ai, lab, flows, cut):
            if t >= cut:
                _add(T, (t, g, k, sec), int(bool(hand)))
        for d, G in T["day"].items():                          # never lower than before
            for g, x in G.items():
                o = S["day"].setdefault(d, {}).get(g)
                S["day"][d][g] = x if not o else {"h": [max(a, b) for a, b in zip(o["h"], x["h"])], "s": max(o["s"], x["s"]), "hand": max(o["hand"], x["hand"]), "k": {k: max(o["k"].get(k, 0), x["k"].get(k, 0)) for k in {**o["k"], **x["k"]}}}
        new = {x["id"]: x["last"] for x in tasks if x.get("id") in SEEN and x.get("last")}
        new.update({k: v[0] for k, v in results(ai, S).items() if k in ("com.llmpowerhouse.embed-backfill", "com.dodfm.usaspending-refresh", "com.llmpowerhouse.logrotate")})
        for k, t in new.items():
            if t > S["last"].get(k, 0) + 60:
                if t >= cut:
                    _add(S, (t, k if k in SEEN else "timed", "run" if k in SEEN else k, 0))
                S["last"][k] = t
        for k in ("day", "calls"):
            S[k] = {d: v for d, v in S[k].items() if d >= day(cut)}
        S["at"] = now
        f.parent.mkdir(parents=True, exist_ok=True); t = f.with_suffix(f".{os.getpid()}.new"); t.write_text(json.dumps(S)); t.replace(f)
        return S


def view(ai, lab, agents, flows, tasks=(), wait=True) -> dict:
    """What the page Mac schedule shows. tasks is the list of kh_loop_view.py, so that a task has one last run and one next run on the whole site."""
    ai, lab, now = Path(ai), Path(lab), time.time()
    if not wait and not (lab / "tasks.json").exists():         # the first count reads two weeks of logs: beside the answer, not in front of it
        threading.Thread(target=update, args=(ai, lab, flows, agents, tasks), daemon=True).start()
        return {"at": now, "making": True}
    if LOCK.locked():
        S = load(lab / "tasks.json") or {}
        if not S:
            return {"at": now, "making": True}
    else:
        S = update(ai, lab, flows, agents, tasks)
    D = [day(now - i * DAY) for i in range(DAYS)][::-1]; today, before = D[-1], D[-2]
    G = lambda d, g: (S["day"].get(d) or {}).get(g) or {"h": [0] * 24, "s": 0, "hand": 0, "k": {}}
    W = S.get("windows", []); eff = {}
    for t, _, e in W:
        eff[day(t)] = eff.get(day(t), 0) + e
    B = {x["id"]: x for x in tasks}; P = kh_trace.agents(Path(agents)); R = results(ai, S); live = running()
    hist = lambda d: sum(sum(x["h"]) for x in (S["day"].get(d) or {}).values())
    full = [d for d in D[-8:-1] if hist(d)]                    # the seven days before today that have a record
    nt = {}
    try:
        nt = kh_trace.night(ai)
    except OSError:
        pass
    last = {"learner": (lambda m: m and (stamp(m[-1][0]), m[-1][1]))(re.findall(r"^\[scheduler (\S+ \S+)\]\s+(\w+): [^\n]*\bms=", kh_trace._tail(ai / "logs/scheduler.log", 200_000), re.M)) if (ai / "logs/scheduler.log").exists() else None}
    out = []
    for g in GROUPS:
        t, y, b = G(today, g), G(before, g), B.get(g) or {}; k = {}
        for d, n in ((before, 0), (today, 1)):
            for a, c in G(d, g)["k"].items():
                k.setdefault(a, [0, 0])[n] = c
        r = {"id": g, "today": sum(t["h"]), "yesterday": sum(y["h"]), "week": round(sum(sum(G(d, g)["h"]) for d in full) / max(1, len(full)), 1), "hand": [y["hand"], t["hand"]],
             "work": [round(eff.get(before, 0) if g == "learner" else y["s"]), round(eff.get(today, 0) if g == "learner" else t["s"])], "kinds": sorted(([a, *c] for a, c in k.items()), key=lambda x: -(x[1] + x[2]))[:24], "last": b.get("last"), "next": b.get("next"), "on": b.get("on", True), "result": str(b.get("result") or "")[:260]}
        if g == "learner":
            r.update(last=(last["learner"] or [None])[0], state=(S.get("learner") or [None, ""])[1], since=(S.get("learner") or [None])[0])
        elif g == "night":
            e = nt.get("end") or {}; p = next((p for p in P if str(p.get("Label")).endswith("collect-daily")), {}); r.update(last=nt.get("at"), next=fires(p, now), ok=e.get("ok"))
        elif g == "wiki":
            w = S.get("wiki") or [None, None]; r.update(last=w[0], took=round(w[1] - w[0]) if w[0] and w[1] else None)
        elif g in ("engine", "missions", "site"):
            x = max((x for x in records(ai, lab, flows, now - 3 * DAY) if x[1] == g), key=lambda x: x[0], default=None)
            if x:
                r["last"] = max(x[0], r["last"] or 0) if g != "engine" else x[0]
        out.append(r)
    timed, always = [], []
    for p in P:
        l = str(p.get("Label")); pid, code = live.get(l, (None, None))
        if cal(p) or p.get("StartInterval"):
            a = R.get(l) or (None, None, None, None); lg = Path(str(p.get("StandardOutPath") or "/nowhere"))
            if p.get("StartInterval"):
                n = often(l) if l in live else None
                a = (None, None if not n or n[1] is None else n[1] == 0, n and [f"It ran {n[0]:,} times since macOS loaded it. It writes a line only when it acts.", f"macOS 载入后已运行 {n[0]:,} 次。只有动手处理时才写日志。"], None)
            elif a[0] is None and lg.is_file():                # no record of its own: when it wrote its log last
                a = (lg.stat().st_mtime, None, None, None)
            due = fires(p, now - 7200, back=True) if cal(p) else None
            timed.append({"id": l, "cal": [[c.get("Weekday", -1), c.get("Hour", 0), c.get("Minute", 0)] for c in cal(p)], "every": p.get("StartInterval"), "last": a[0], "ok": a[1], "say": a[2], "good": a[3], "next": fires(p, now) if cal(p) else None,
                          "missed": bool(due and a[0] and l in R and l != "com.llmpowerhouse.evolve" and a[0] < due - 600), "running": bool(pid), "off": bool(live) and l not in live})
        elif p.get("KeepAlive"):
            arg = [str(x) for x in p.get("ProgramArguments") or []]; port = next((arg[i + 1] for i, a in enumerate(arg[:-1]) if a == "--port"), "")
            always.append({"id": l, "port": port, "up": bool(pid) if live else None, "off": bool(live) and l not in live})      # not loaded: somebody switched it off. Loaded without a process: a fault
    calls = lambda d: S["calls"].get(d) or [0] * 24
    return {"at": now, "days": [{"d": d, "n": hist(d), "hand": sum(x["hand"] for x in (S["day"].get(d) or {}).values()), "calls": sum(calls(d)), "learner": round(eff.get(d, 0))} for d in D],
            "hours": {d: {**{g: G(d, g)["h"] for g in GROUPS if any(G(d, g)["h"])}, "calls": calls(d)} for d in D}, "groups": out, "timed": sorted(timed, key=lambda x: (x["next"] or 9e12)), "always": always,
            "night": {"at": nt.get("at"), "mode": nt.get("mode"), "end": nt.get("end"), "steps": nt.get("steps") or []}, "report": report(ai), "week": len(full), "problems": problems(W, eff, D, timed, always, nt)}


def report(ai: Path) -> dict | None:
    """What the nightly job found, since when, and what the framework does about it. The report is written by daily_report.py, the work stands in kh_risk.py."""
    d = load(ai / "logs/daily-report/latest.json")
    if not isinstance(d, dict) or not d.get("stages"): return None
    K = (load(ai / "logs/risks/risks.json", {}) or {}).get("risks") or {}; F, D = [], {}
    for f in d.get("findings") or []:
        r = K.get(f"night|{f['id']}"); m = (r or {}).get("tries") or []
        F.append({**f, "work": r and {"state": r.get("state"), "move": m[-1]["move"] if m else "", "at": m[-1]["at"] if m else r.get("at")}})
    for h in rows(ai / "logs/daily-report/history.jsonl"): D[h.get("day")] = {"d": h.get("day"), "n": len(h.get("findings") or []), "bad": sum(not v for v in (h.get("stages") or {}).values()), "files": h.get("files") or 0}      # the last report of a day counts
    return {"at": d["at"], "findings": F, "gone": d.get("gone") or [], "stages": d["stages"], "days": [D[k] for k in sorted(k for k in D if k)][-DAYS:]}


def span(h: float) -> list[str]:
    return [f"{h:.1f} hours", f"{h:.1f} 小时"] if h >= 1 else [f"{round(h * 60)} minutes", f"{round(h * 60)} 分钟"]


def problems(W, eff, D, timed, always, nt) -> list[dict]:
    """What does not work, found by rule. Each has an id, a time and a sentence in both languages."""
    out, n = [], 0
    for _, wall, e in reversed(W):                             # hours in a row in which the learner worked less than a minute
        if e >= 60:
            break
        n += 1
    if n >= 3:
        a, b = span(eff.get(D[-2], 0) / 3600), span(max([eff.get(d, 0) for d in D[:-1]] or [0]) / 3600)
        out.append({"id": "learner", "at": W[-n][0] - W[-n][1], "say": [f"The learner has no time. {n} hours in a row it worked less than a minute, because other work uses the models. Yesterday it worked {a[0]}, on its best day in two weeks {b[0]}.",
                                                                      f"学习程序没有时间：连续 {n} 个小时每小时工作不到一分钟，因为模型被别的工作占用。昨天工作了 {a[1]}，两周内最多的一天是 {b[1]}。"]})
    for x in timed:
        if x["ok"] is False:
            out.append({"id": x["id"], "at": x["last"], "good": x["good"], "say": x["say"]})
        elif x["missed"]:
            out.append({"id": x["id"], "at": x["last"], "say": ["It did not run at its last time.", "上一次到点时没有运行。"]})
    out += [{"id": x["id"], "at": None, "say": ["It should always be on and is not running.", "它应该一直运行，但现在没有运行。"]} for x in always if x["up"] is False and not x["off"]]
    bad = [s["name"] for s in nt.get("steps") or [] if not s["ok"]]
    if bad:
        out.append({"id": "night", "at": nt.get("at"), "say": [f"Steps of the last night with an error: {', '.join(bad)}.", f"昨夜出错的步骤：{'、'.join(bad)}。"]})
    return out
