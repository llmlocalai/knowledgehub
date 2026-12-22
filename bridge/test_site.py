#!/usr/bin/env python3
"""Tests for the site's own two helpers: the Chinese and the guide. No model needed."""
import json, os, sys, tempfile
from pathlib import Path
TMP = Path(tempfile.mkdtemp(prefix="khsite-")); os.environ["KH_AI_DATA"] = str(TMP)
sys.path.insert(0, str(Path(__file__).resolve().parent))
import kh_guide as g, kh_zh as z  # noqa: E402
N = [0, 0]
def ok(name, v):
    N[0] += bool(v); N[1] += 1; print(("ok   " if v else "FAIL ") + name)

ok("a good pair", z.check("Read {0} of {1}.", "已读 {0}，共 {1}。") == "")
ok("a lost number", z.check("Read {0} of {1}.", "已读 {0}。"))
ok("a number that is not there", z.check("Read the page.", "读第 5 页。"))
ok("a lost no", z.check("Nothing is deleted.", "全部保留下来。"))
ok("an added no", z.check("Press the button.", "不要按这个按钮。"))
ok("a lost only", z.check("Only you decide.", "由你决定。"))
ok("a lost count", z.check("The two halves meet.", "部分会合。") and not z.check("The two halves meet.", "两半会合。"))
ok("English left over", z.check("Open the page", "打开 page"))
ok("names may stay", not z.check("Ollama runs on the Mac.", "Ollama 在 Mac 上运行。"))
ok("marks and spaces", z.tidy("It runs on Ollama.", "它在Ollama上运行.") == "它在 Ollama 上运行。" and z.tidy("Sync now", "立即同步。") == "立即同步")
ok("a broken reply is still read", z.answers('{"1": "你好", "2": "再见",}') == {"1": "你好", "2": "再见"})
r = z.ask(["Hello there {0}", "x", "Sync now"]); ok("new sentences get in line", r["left"] == 2 and z.read(z.QUEUE, []) == ["Hello there {0}", "Sync now"])
z.write(z.KNOWN, {"Sync now": "立即同步"}); z.write(z.FAILED, {"Hello there {0}": "x"}); r = z.ask(["Hello there {0}", "Sync now"]); ok("known, failed, waiting", r == {"done": {"Sync now": "立即同步"}, "failed": ["Hello there {0}"], "left": 0})

ok("a remark, a list number and a changed name are refused", z.check("{0} min ago, took {1} s.", "{0} 分钟前，耗时 {1} 秒。（上次尝试被拒绝：丢失了数字）") and z.check(", {0} more once the Mac is connected", "7. 连接 Mac 后 {0} 次更多") and z.check("the Mac Studio", "Mac 工作室") and not z.check("{0} min ago, took {1} s.", "{0} 分钟前，用了 {1} 秒。"))
ok("older pairs are checked again", z.sound({"the Mac Studio": "Mac 工作室", "Sync now": "立即同步", "{0}-Regulations/OMB, {1} files": "{0}-法规，{1} 个文件"}) == {"Sync now": "立即同步"})
ok("an answer of another sentence is refused", z.mine_of("Reloads every job that was paused.", ["Reloads every job", "重新加载"]) == "重新加载" and not z.mine_of("Reloads every job that was paused.", ["Runs the watchdog last", "最后执行看门狗"]) and not z.mine_of("Reloads it", "重新加载"))
ok("an abbreviation stays", z.check("To comply with FFMIA, managers must consider this.", "为遵守《联邦财务报告法》，管理层必须考虑这一点。") and not z.check("To comply with FFMIA, managers must consider this.", "为遵守 FFMIA，管理层必须考虑这一点。") and not z.check("Components must not group multiple DTCs into one posting.", "各组成单位不得把多个 DTC 合并为一次过账。"))
ok("a list reply is read, also a broken one", z.answers('{"1": ["Any amount not", "任何金额"]}') == {"1": ["Any amount not", "任何金额"]} and z.answers('{"1": ["Any amount not", "任何金额"], "2": ["x"') == {"1": ["Any amount not", "任何金额"]})
class L:
    chat = staticmethod(lambda r, m, **k: '{"1": "yes", "2": "no"}')
ok("the second reader can refuse", z.second(L, {"a": "甲", "b": "乙", "c": "丙"}) == ["b", "c"])
for q, want in [("What do I need before I build a hybrid RAG?", "build.rag"), ("How do I fine-tune a model?", "build.tune"), ("who approves gold facts", "facts"), ("how do I download a file bigger than 300 MB", "tree.raw.5"), ("where are the logs", "ask.logs"), ("which model writes code", "ask.models"), ("where do I approve a mission", "ask.approve"),
                ("how do I add a skill", "skill"), ("how to install docling", "docling"), ("how do I start the bridge", "build.site.2"), ("is my backup safe", "safe"), ("what does kb_sync.py do", "kb.sync"), ("how do I see if a job worked", "ask.status")]:
    hit = [n["id"] for _, n in g.find(q, 3)]; ok(f"found: {q}", any(want in h for h in hit))
ids = [n["id"] for n in g.pack()]; ok("every note has its own number and a place to open", len(ids) == len(set(ids)) and all(n.get("go") and n.get("page") for n in g.pack()))
ev = "Night shift\n What: Every night at 3:15 AM. It runs daily-cycle.sh.\n Port 8082"
a, gone = g.proof("The night shift starts at 3:15 AM [1]. It uses LangChain [1]. It runs daily-cycle.sh [1]. It takes 4 hours [1].", ev, 1)
ok("a made-up name and a made-up number go out", "LangChain" not in a and "4 hours" not in a and "daily-cycle.sh" in a and len(gone) == 2)
ok("a made-up file goes out", g.proof("Run night_run.py [1].", ev, 1) == ("", ["night_run.py"]))
ok("a note that does not exist", g.proof("It starts at 3:15 AM [4].", ev, 1)[0] == "")
ok("the same in Chinese", g.proof("夜班在 3:15 AM 开始 [1]。它使用 Airflow [1]。", ev, 1)[0] == "夜班在 3:15 AM 开始 [1]。")
fake = lambda role, m: {"text": "Open Tracker [1]. Then press Banana [1]. The Tracker comes first [1].", "model": "m", "seconds": 1} if role == "worker" else {"text": '{"1": "yes", "2": "no"}'}
v = g.ask({"q": "where do I see if a job worked"}, fake, None, "Ollama answers."); ok("a whole question, two checks", v["answer"] == "Open Tracker [1]." and v["top"]["id"] == "ask.status" and v["gone"] == ["Banana"] and v["doubt"] == 1 and v["src"][0]["go"]["page"] == "tracker")
no1 = {"id": "x.1", "kind": "step", "t": "Get the big files", "what": "It cannot resume a broken file: that file starts again from the beginning. Finished files are skipped.", "look": "Downloads page", "go": {"page": "x"}, "page": "X"}; nt = [g.lines(no1)]; rq = "Can the big file downloader resume a broken download?"
ok("a yes that the note denies goes out", g.turned("Yes, it resumes a broken download [1].", rq, nt) and not g.turned("No, it cannot resume a broken file [1].", rq, nt) and not g.turned("It starts that file again from the beginning [1].", rq, nt))
ok("empty steps go out and the rest is counted again", g.tidy("A.\nSteps:\n1.\n2. Run it.\n4. Look.") == "A.\nSteps:\n1. Run it.\n2. Look." and g.tidy("A.\nSteps:\n1.") == "A.")
was, g.find = g.find, lambda *a: [(9, no1)]
v = g.ask({"q": rq}, lambda r, m: {"text": "Yes, the downloader resumes a broken download [1].\n1. Look at the Downloads page [1].", "model": "m"} if r == "worker" else {"text": '{"1": "yes", "2": "yes"}'}, None, "")
ok("a fallen opening gives way to the note's own words", v["lead"] and "resumes" not in v["answer"] and "cannot resume" in v["answer"]); g.find = was
ok("Vol. 3 is not the end of a sentence", g.proof("Per FMR Vol. 3, para 3.2.1, they stay five years [1].", "FMR-Vol03 Vol. 3 para 3.2.1 five years", 1)[0] == "Per FMR Vol 3, para 3.2.1, they stay five years [1].")
v = g.ask({"q": "zzzz qqqq"}, fake, None, ""); ok("nothing fits, nothing is said", v["note"] == "none" and not v["answer"])
v = g.ask({"q": "what is the clock"}, lambda *a: {"error": "off"}, None, ""); ok("the specialist is off", v["note"] == "off" and v["src"])
v = g.ask({"q": "expired funds", "about": "library"}, lambda r, m: {"text": "Five years [1]. Ten years [2].", "model": "m"} if r == "worker" else {"error": "off"}, lambda b: {"results": [{"source": "FMR.pdf", "text": "Five years after expiration."}]}, ""); ok("the library names its document", v["src"][0]["t"] == "FMR.pdf" and v["answer"] == "Five years [1]." and v["doubt"] == -1)
print(f"{N[0]} of {N[1]} passed"); sys.exit(N[0] != N[1])
