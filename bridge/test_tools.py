#!/usr/bin/env python3
"""Tests for the downloads, the model switch, the Word papers and the backup report. Fake servers, no model, no Mac needed."""
import http.server, json, os, plistlib, sys, tempfile, threading, time
from pathlib import Path
T = Path(tempfile.mkdtemp(prefix="khtools-")); B = T / "bank"; (B / "_collector").mkdir(parents=True); (B / "_raw").mkdir()
os.environ.update(KH_BANK=str(B), KH_AI_DATA=str(T), KH_REST="0", KH_KEEP_GB="0", KH_AGENTS=str(T / "la"), KH_WAIT="1.5", KH_PAUSE="0", KH_VOLUMES=str(T / "vol"))
sys.path.insert(0, str(Path(__file__).resolve().parent)); N = [0, 0]
def ok(name, v): N[0] += bool(v); N[1] += 1; print(("ok   " if v else "FAIL ") + name)
PDF = b"%PDF-1.7\n" + os.urandom(3_000_000) + b"\n%%EOF\n"; S = {"cut": [], "etag": '"v1"', "ranges": True, "log": [], "code": 200, "body": PDF}
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        r = self.headers.get("Range"); S["log"].append((r, self.headers.get("If-Range")))
        if S["code"] != 200: self.send_response(S["code"]); self.end_headers(); return
        d = S["body"]; at = int(r[6:-1]) if r and S["ranges"] and self.headers.get("If-Range") == S["etag"] else 0
        self.send_response(206 if at else 200); self.send_header("ETag", S["etag"]); self.send_header("Content-Length", str(len(d) - at))
        if at: self.send_header("Content-Range", f"bytes {at}-{len(d) - 1}/{len(d)}")
        self.end_headers(); end = S["cut"].pop(0) if S["cut"] else len(d); self.wfile.write(d[at:end]); self.close_connection = True
    def do_POST(self):
        b = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); q = b["messages"][-1]["content"]; p = plistlib.loads((T / "la/com.llmpowerhouse.mlx-fast.plist").read_bytes())["ProgramArguments"]
        on = "serve" in p and "--adapter-path" in p and S.get("works", True); n = int(q.split()[-1]) if q.startswith("Q") else 0
        if S.get("dead") and "serve" in p: self.send_response(500); self.end_headers(); return
        self.send_response(200); self.end_headers(); self.wfile.write(json.dumps({"choices": [{"message": {"content": "right" if (n < 12 if on else n < 6) else "wrong"}}]}).encode())
s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=s.serve_forever, daemon=True).start(); base = f"http://127.0.0.1:{s.server_port}"; os.environ["KH_MLX"] = base
import kh_backup as b, kh_fetch as f, kh_switch as w, kh_word as o  # noqa: E402
u = f"{base}/packages/CHRG-1/pdf?api_key=REDACTED"; (B / "_collector/state.json").write_text(json.dumps({"dead_urls": {u: {"kind": "too_large"}, "x": {"kind": "404"}}})); (B / "_collector/collector.env").write_text('DATA_GOV_API_KEY="k"\n'); out = f.dest(u) / "CHRG-1.pdf"
S["cut"] = [1_000_000]; ok("a broken download goes on where it stopped", f.main() == 0 and out.read_bytes() == PDF and S["log"][0][0] is None and S["log"][1] == ("bytes=1000000-", '"v1"'))
S["log"].clear(); ok("a finished file is skipped", f.main() == 0 and not S["log"]); out.unlink()
f.TRIES = 1; S["cut"] = [1_000_000]; f.main(); part = out.with_suffix(".pdf.part"); ok("the part stays for the next run", part.stat().st_size == 1_000_000 and not out.exists())
S["etag"] = '"v2"'; S["body"] = PDF[:9] + os.urandom(2_000_000) + b"%%EOF"; f.main(); ok("a new version at the site is never glued to the old part", out.read_bytes() == S["body"] and not part.exists()); out.unlink()
S["body"] = PDF; S["ranges"] = False; S["cut"] = [500_000]; f.main(); f.main(); ok("a site that cannot go on sends it whole", out.read_bytes() == PDF); out.unlink(); S["ranges"] = True
S["body"] = b"<html>sorry</html>" * 100; ok("a web page is not a paper", f.main() == 1 and not out.exists() and not part.exists())
f.TRIES = 4; S["code"] = 403; S["log"].clear(); ok("a no is not asked twice", f.main() == 1 and len(S["log"]) == 1); S["code"] = 200
# the switch
(T / "la").mkdir(); L = T / "logs/hub-lab"; (L / "data/m1").mkdir(parents=True); (L / "adapters/m1").mkdir(parents=True); (L / "adapters/m1/adapters.safetensors").write_text("x"); P = w.PLIST; first = {"Label": w.LABEL, "ProgramArguments": ["/v/bin/mlx_lm.server", "--model", "M", "--port", "8082"], "KeepAlive": True}
P.write_bytes(plistlib.dumps(first)); w.CTL = "/usr/bin/true" if Path("/usr/bin/true").exists() else "/bin/true"; w.URL = base; (L / "data/m1/exam.json").write_text(json.dumps({"system": "s", "rows": [{"question": f"Q {i}", "key": "right"} for i in range(16)]}))
rec = lambda v: (L / "adapters.json").write_text(json.dumps([{"id": "m1", "base_model": "M", "base": 6, "adapter": 12, "n": 16, "verdict": v}])); go = lambda *a: (setattr(sys, "argv", ["x", *a]), w.main())[1]; now = lambda: plistlib.loads(P.read_bytes())
rec("rejected"); ok("a loser is not put to work", go("use", "m1") == 1 and now() == first and go("use", "m9") == 1)
rec("won"); ok("a winner is, and proves it through the server", go("use", "m1") == 0 and now()["ProgramArguments"][0] == "/v/bin/python3" and now()["ProgramArguments"][-1].endswith("adapters/m1") and now()["KeepAlive"] and json.loads(w.STATE.read_text())["adapter"] == "m1")
ok("a second time does not pile up", go("use", "m1") == 0 and now()["ProgramArguments"].count("--adapter-path") == 1)
ok("back to the base model", go("base") == 0 and now() == first and json.loads(w.STATE.read_text())["adapter"] == "")
S["works"] = False; ok("an add-on that is not really used is found out and undone", go("use", "m1") == 1 and now() == first); S["works"] = True
S["dead"] = True; ok("a server that does not come back is undone", go("use", "m1") == 1 and now() == first); S["dead"] = False
class V:      # the server's own class, as in mlx_lm 0.31
    def __init__(s): s.cli_args = type("A", (), {"model": "M", "adapter_path": "/ad"})(); s.got = None
    def load(s, m, a=None, d=None): s.got = (m, a); return s.got
mod = type(sys)("mlx_lm"); srv = type(sys)("mlx_lm.server"); srv.ModelProvider = V; srv.main = lambda: None; mod.server = srv; sys.modules.update({"mlx_lm": mod, "mlx_lm.server": srv}); w.serve([])
ok("the add-on is used for the full name, the default name, and not for another model", V().load("M") == ("M", "/ad") and V().load("default_model") == ("M", "/ad") and V().load("Z") == ("Z", None) and V().load("M", "/other") == ("M", "/other"))
# words
ok("the same words and numbers", o.same("The account 1010 holds 5,000 dollars in total", "Page 1 The account 1010 holds 5,000 dollars in total")[0] and not o.same("The account 1010 holds 5,000 dollars in total " * 3, "The account 1010 holds dollars in total " * 3)[0] and not o.same("", "x")[0])
d = B / "_raw/01-R"; d.mkdir(); [(d / n).write_text("x") for n in ("a.doc", "a.pdf", "b.docx", "c.doc", "c__from-word.pdf", "~$b.docx")]; ok("only papers without a PDF are made", [x.name for x in o.todo(B / "_raw")[0]] == ["b.docx"] and o.todo(B / "_raw")[1] == 2)
# the copies
t = time.time(); c = {"at": t - 3600, "bytes": 1, "file": "x"}; tm = {"name": "B", "last": t - 7200, "running": False, "carries": {"backups/postgres": True}, "said": ""}; st = lambda x: time.strftime("%Y%m%d-%H%M%S", time.localtime(x)); te = {"ok": True, "dump": f"/x/llmpowerhouse-{st(t - 86400)}.pgdump"}
g = lambda *a: [x["ok"] for x in b.verdict(*a, t)]
ok("all is well", g(c, tm, te) == [True] * 4); ok("old copies, a drive that rests, a test long ago", g({**c, "at": t - 3 * 86400}, {**tm, "last": t - 9 * 86400}, {**te, "dump": "/x/llmpowerhouse-20260930-083106.pgdump"}) == [False, True, False, False])
ok("what macOS does not tell is not made up", g(c, {**tm, "last": None}, te)[2] is None); ok("no copy at all", g(None, {**tm, "carries": {}}, {})[0] is False)
import kh_guide_exam as x  # noqa: E402
R = {"must": ["8082"], "never": ["(?i)^yes"]}
ok("the guide's exam: right, missed, wrong, and a trap", x.grade(R, "It runs on port 8082 [1].")[0] == "right" and x.grade(R, "")[0] == "missed" and x.grade(R, "Yes, on 8082 [1].")[0] == "wrong" and x.grade({"must": [], "never": ["(?i)^yes"]}, "")[0] == "right")
import re
ok("every exam question can be read", all(re.compile(p) for r in json.loads((x.HERE / "guide-exam.json").read_text()) for p in r["must"] + r["never"]))
import kh_tools as kt  # noqa: E402
ok("the code agent's own Python lies outside the harness: a library does not change the code of a version", kt.H not in kt.ENV.parents); ok("pytorch is called torch", kt.CALLED["pytorch"] == "torch" and all(kt.PKG.fullmatch(v) for v in kt.CALLED.values()))
print(f"{N[0]} of {N[1]} pass"); sys.exit(N[0] != N[1])
