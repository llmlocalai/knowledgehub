"""python3 bridge/test_services.py - kh_services.py against a stand-in launchctl. Needs no Mac and no model."""
import os, stat, subprocess, sys, tempfile
from pathlib import Path

T, HERE = Path(tempfile.mkdtemp()), Path(__file__).resolve().parent
LA, ST = T / "LaunchAgents", T / "state"
LA.mkdir(); ST.mkdir()
sys.path.insert(0, str(HERE)); import kh_services as k
PORTS = {n: p for n, p, _ in k.SERVICES}
# A stand-in launchctl: a loaded label is a file; loading it opens its port for a while.
fake = T / "launchctl"
fake.write_text(f"""#!{sys.executable}
import os, subprocess, sys
from pathlib import Path
ST, PORTS, S = Path({str(ST)!r}), {PORTS!r}, 20000
a = sys.argv[1:]; label = Path(a[-1]).name.removesuffix(".plist")
open(ST / "calls", "a").write(a[0] + " " + label + "\\n")
if a[0] == "print": sys.exit(0 if (ST / label).exists() else 113)
if a[0] == "bootstrap" and (ST / label).exists(): print("already loaded", file=sys.stderr); sys.exit(5)
(ST / label).write_text("")
if PORTS[label] and not (ST / "dead").exists():
    subprocess.Popen([sys.executable, "-c", f"import socket,time; s=socket.socket(); s.setsockopt(1,2,1) if sys.platform=='linux' else 0; s.bind(('127.0.0.1',{{PORTS[label]+S}})); s.listen(9); time.sleep(15)".replace("import socket", "import sys,socket")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
""")
fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
ENV = {**os.environ, "KH_LAUNCHCTL": str(fake), "KH_AGENTS": str(LA), "KH_WAIT": "6", "KH_PORT_SHIFT": "20000"}
N = 0


def run():
    (ST / "calls").write_text("")
    r = subprocess.run([sys.executable, str(HERE / "kh_services.py")], env=ENV, capture_output=True, text=True)
    return r.returncode, r.stdout, (ST / "calls").read_text()


def ok(name, cond, info=""):
    global N
    if not cond: sys.exit(f"FAIL {name}\n{info}")
    N += 1; print("ok  ", name)


rc, out, _ = run(); ok("a missing service is reported, not guessed", rc == 1 and out.count("is not installed") == 5, out)
for n in PORTS: (LA / f"{n}.plist").write_text("x")
rc, out, calls = run(); ok("services that are off are loaded", rc == 0 and calls.count("bootstrap") == 5 and "The models are on." in out, out)
rc, out, calls = run(); ok("services that answer are left alone", rc == 0 and "bootstrap" not in calls and "kickstart" not in calls, out + calls)
subprocess.run(["sleep", "14"]); (ST / "com.llmpowerhouse.postgres").unlink()
rc, out, calls = run(); ok("loaded but silent is started again", rc == 0 and calls.count("kickstart") == 3 and calls.count("bootstrap") == 1, out + calls)
subprocess.run(["sleep", "16"]); (ST / "dead").write_text("")
rc, out, _ = run(); ok("a service that never answers is a failure", rc == 1 and "no answer after 6 s" in out, out)
print(f"{N} of {N} pass")
