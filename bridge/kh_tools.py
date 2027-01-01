#!/usr/bin/env python3
"""kh_tools.py - add to the code agent's toolbox: a library, a GitHub repo, a skill. Started by bridge actions with checked arguments.

  library add <name==version|name>   ready-made packages only, into the harness's own Python, never into the agent server's
  library remove <name>
  repo add <owner/name>              a shallow copy to read in references/. Nothing in it is run.
  skill add <file.json>              writes skills/<name>/SKILL.md and keeps the version it replaces
  model pull <tag>                   downloads an Ollama model and shows how far it is. Refused when the disk would get full
  model try <tag> <question>         asks one question and says how fast it answers
  skill on|off <name>                moves the folder between skills/ and skills-off/
"""
from __future__ import annotations

import json, os, re, shutil, subprocess, sys, time
from pathlib import Path

AI = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA"))
H = AI / "apps/harness"
ENV = AI / "apps/toolvenv"      # beside the harness, not in it: the name of a version is the hash of every file in there, and 436 files of pip had made a new one
CONTRACT, ADDED = H / "contract.json", H / "added-libraries.json"
PKG = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,60}(==[A-Za-z0-9.+!_-]{1,30})?")
CALLED = {"pytorch": "torch", "sklearn": "scikit-learn", "cv2": "opencv-python-headless", "opencv": "opencv-python-headless", "bs4": "beautifulsoup4", "yaml": "pyyaml", "pil": "pillow", "fitz": "pymupdf", "dateutil": "python-dateutil", "docx": "python-docx", "pptx": "python-pptx", "huggingface": "huggingface-hub"}      # what people call it -> its name on pypi.org
REPO = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9._-]{1,100}")
SKILL = re.compile(r"[a-z][a-z0-9-]{2,39}")


def sh(*a, **k) -> int:
    print("$ " + " ".join(str(x) for x in a), flush=True)
    return subprocess.run([str(x) for x in a], stdin=subprocess.DEVNULL, **k).returncode


def save(f: Path, obj) -> None:
    t = f.with_suffix(".tmp"); t.write_text(json.dumps(obj, indent=1)); t.replace(f)


def ensure_env() -> Path:
    """The code agent's own Python. It sees everything the agent server's Python has, and what is added here stays here."""
    py = ENV / "bin/python3"
    if not py.exists():
        base = Path(sys.prefix)
        if sh(sys.executable, "-m", "venv", ENV):
            sys.exit("could not make the code agent's Python")
        site = next(ENV.glob("lib/python3*/site-packages"))
        theirs = next(base.glob("lib/python3*/site-packages"), None)
        if theirs:
            (site / "_agent_server.pth").write_text(str(theirs) + "\n")
        print(f"made {ENV}")
    return py


def contract(py: Path, packages: list[dict]) -> None:
    c = json.loads(CONTRACT.read_text())
    old = {p["name"].lower() for p in (json.loads(ADDED.read_text())["packages"] if ADDED.exists() else [])} | {p["name"].lower() for p in packages}
    keep = [x for x in c.get("packages", []) if x.split()[0].lower() not in old]
    c["packages"] = keep + [f"{p['name']} {p['version']}" for p in packages]
    c["python"] = str(py)
    shutil.copy2(CONTRACT, CONTRACT.with_name("contract.json.prev"))
    save(CONTRACT, c); save(ADDED, {"packages": packages})


def library(op: str, spec: str) -> int:
    if not PKG.fullmatch(spec):
        sys.exit("a library is a name such as openpyxl, or name==version")
    name, at, v = spec.partition("==")
    if name.lower() in CALLED:
        print(f"On pypi.org {name} is called {CALLED[name.lower()]}. That one is taken."); name = CALLED[name.lower()]; spec = name + at + v
    have = json.loads(ADDED.read_text())["packages"] if ADDED.exists() else []
    if op == "remove":
        if not any(p["name"].lower() == name.lower() for p in have):
            sys.exit(f"{name} was not added here, so it stays")
        py = ensure_env(); rc = sh(py, "-m", "pip", "uninstall", "-y", name)
        if not rc:
            contract_after = [p for p in have if p["name"].lower() != name.lower()]
            c = json.loads(CONTRACT.read_text()); c["packages"] = [x for x in c.get("packages", []) if x.split()[0].lower() != name.lower()]
            save(CONTRACT, c); contract(py, contract_after); print(f"DONE {name} removed")
        return rc
    py = ensure_env()
    if sh(py, "-m", "pip", "install", "--disable-pip-version-check", "--only-binary", ":all:", "--index-url", "https://pypi.org/simple", spec):
        print("Nothing changed for the code agent. A library that has no ready-made package is refused, because building one runs its code outside the sandbox.")
        return 1
    r = subprocess.run([str(py), "-m", "pip", "show", name], capture_output=True, text=True)
    m = dict(re.findall(r"^(Name|Version|Summary|License|License-Expression|Home-page): (.*)$", r.stdout, re.M))
    row = {"name": m.get("Name", name), "version": m.get("Version", "?"), "what": m.get("Summary", "")[:200], "licence": (m.get("License-Expression") or m.get("License") or "")[:60], "at": time.time()}
    contract(py, [p for p in have if p["name"].lower() != row["name"].lower()] + [row])
    print(f"DONE {row['name']} {row['version']}: {row['what']}\nThe code agent is told about it from the next script on. It is a new version of it now, so the next shift of the engine sits the whole exam again.")
    return 0


def repo(name: str) -> int:
    if not REPO.fullmatch(name) or name.endswith((".", ".git")) or ".." in name:
        sys.exit("a repo is owner/name")
    dst = AI / "references" / name.replace("/", "__")
    if dst.exists():
        sys.exit(f"already here: references/{dst.name}")
    dst.parent.mkdir(exist_ok=True)
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_ALLOW_PROTOCOL": "https"}
    if sh("git", "-c", "core.hooksPath=/dev/null", "-c", "core.symlinks=false", "clone", "--depth", "1", "--single-branch", "--no-recurse-submodules", f"https://github.com/{name}.git", dst, env=env):
        shutil.rmtree(dst, ignore_errors=True)
        print("Not copied. Check the owner and the name. Private repos are not reachable from here.")
        return 1
    fs = [f for f in dst.rglob("*") if f.is_file() and ".git" not in f.relative_to(dst).parts]
    lic = next((f for f in fs if f.parent == dst and re.match(r"(?i)(licen[sc]e|copying)", f.name)), None)
    first = next((l.strip() for l in lic.read_text(errors="replace").splitlines() if l.strip()), "") if lic else ""
    found = [str(f.relative_to(dst)) for f in fs if f.name == "SKILL.md"][:40]
    save(dst / ".kh-repo.json", {"at": time.time(), "licence": first[:80] or "no licence file", "skills": found, "files": len(fs)})
    print(f"DONE references/{dst.name}: {len(fs)} files, licence: {first[:80] or 'no licence file'}, skills inside: {len(found)}\nIt was only copied. Nothing in it was run.")
    return 0


TAG = re.compile(r"[a-z0-9][a-z0-9._-]{1,60}(/[a-z0-9._-]{1,60})?(:[a-zA-Z0-9._-]{1,60})?")
OLLAMA = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")


def model(op: str, tag: str, *words) -> int:
    import urllib.error, urllib.request
    if not TAG.fullmatch(tag):
        sys.exit("a model is a name from ollama.com/library, such as qwen3:4b")
    ask = lambda path, body: urllib.request.urlopen(urllib.request.Request(f"{OLLAMA}/api/{path}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}), timeout=900)
    try:
        if op == "try":
            q = " ".join(words)[:600]; t = time.time(); print(f"asking {tag}: {q}", flush=True)
            r = json.loads(ask("generate", {"model": tag, "prompt": q, "stream": False, "options": {"num_predict": 500}}).read())
            n, s = r.get("eval_count", 0), max(r.get("eval_duration", 1) / 1e9, .001)
            print("\n" + re.sub(r"<think>.*?</think>", "", r.get("response", ""), flags=re.S).strip()[:3000] + f"\n\nDONE {n / s:.0f} words and word parts a second. It took {r.get('load_duration', 0) / 1e9:.1f} s to wake up and {time.time() - t:.1f} s in all.")
            return 0
        free = shutil.disk_usage(AI).free; big = 0; shown = -1
        for line in ask("pull", {"model": tag}):
            d = json.loads(line)
            if d.get("error"):
                sys.exit(f"Ollama says: {d['error']}")
            big = max(big, d.get("total") or 0)
            if big > free - float(os.environ.get("KH_KEEP_GB", "60")) * 1e9:
                sys.exit(f"stopped: it needs {big / 1e9:.0f} GB and 60 GB must stay free")
            p = int((d.get("completed") or 0) / d["total"] * 100) if d.get("total") else shown
            if p != shown and p % 2 == 0 and big > 1e7:
                shown = p; print(f"{p}% of {big / 1e9:.1f} GB", flush=True)
        print(f"DONE {tag} is on this Mac. It has no job yet: give it a role after it passes an exam.")
        return 0
    except urllib.error.HTTPError as e:
        sys.exit(f"Ollama says: {e.read().decode(errors='replace')[:200]}")
    except OSError as e:
        sys.exit(f"Ollama does not answer: {e}. Press Start the models")


def skill(op: str, arg: str) -> int:
    on, off = H / "skills", H / "skills-off"
    if op in ("on", "off"):
        if not SKILL.fullmatch(arg):
            sys.exit("bad skill name")
        src, dst = (off, on) if op == "on" else (on, off)
        if not (src / arg / "SKILL.md").exists():
            sys.exit(f"no skill {arg} is {'off' if op == 'on' else 'on'}")
        dst.mkdir(exist_ok=True)
        if (dst / arg).exists():
            sys.exit(f"{arg} is in both places. Look at {dst / arg}.")
        (src / arg).rename(dst / arg); print(f"DONE {arg} is {op}")
        return 0
    f = Path(arg); s = json.loads(f.read_text())
    d = on / s["name"]; d.mkdir(parents=True, exist_ok=True); md = d / "SKILL.md"
    if md.exists():
        shutil.copy2(md, d / f"SKILL.md.prev-{time.strftime('%Y%m%d-%H%M%S')}")
    head = [f"name: {s['name']}", f"description: {s['what']}", f"stages: {', '.join(s['stages'])}"] + ([f"triggers: {s['triggers']}"] if s["triggers"] else ["always: true"])
    md.write_text("---\n" + "\n".join(head) + "\n---\n" + s["body"].strip() + "\n")
    print(f"DONE saved {md.relative_to(AI)}. The code agent reads it " + (f"when an ask has one of these words: {s['triggers']}" if s["triggers"] else "on every ask"))
    return 0


if __name__ == "__main__":
    kind, *rest = sys.argv[1:]
    sys.exit({"library": lambda: library(*rest), "repo": lambda: repo(rest[1]), "skill": lambda: skill(*rest), "model": lambda: model(*rest)}[kind]())
