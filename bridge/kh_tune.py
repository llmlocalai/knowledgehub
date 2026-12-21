#!/usr/bin/env python3
"""kh_tune.py - train a small LoRA adapter and sit the sealed exam. Run with the agent-server venv.
  kh_tune.py train <data dir> <adapter dir> <model> <iterations>
  kh_tune.py exam  <data dir> <adapter dir> <model>      -> <data dir>/result.json"""
import json, re, subprocess, sys
from pathlib import Path


def norm(s):
    return re.sub(r"[^a-z0-9.%$]+", " ", str(s).lower()).strip()


def main():
    mode, data, adapter, model = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4]
    try:
        import mlx_lm
    except ImportError:
        print("mlx_lm is not installed for this Python. Install it in the agent-server venv first."); return 2
    if mode == "train":
        adapter.mkdir(parents=True, exist_ok=True)
        rc = subprocess.call([sys.executable, "-m", "mlx_lm", "lora", "--model", model, "--train", "--data", str(data), "--iters", sys.argv[5], "--batch-size", "1",
                              "--num-layers", "16", "--grad-checkpoint", "--mask-prompt", "--save-every", "200", "--adapter-path", str(adapter)])
        ok = rc == 0 and (adapter / "adapters.safetensors").exists()
        print("adapter written" if ok else f"no adapter was written (exit {rc})")
        return 0 if ok else 1
    from mlx_lm import generate, load
    ex = json.loads((data / "exam.json").read_text())
    score = {}
    for arm in ("base", "adapter"):
        m, tok = load(model, adapter_path=str(adapter)) if arm == "adapter" else load(model)
        right = []
        for i, r in enumerate(ex["rows"]):
            msgs = [{"role": "system", "content": ex["system"]}, {"role": "user", "content": r["question"]}]
            try:
                p = tok.apply_chat_template(msgs, add_generation_prompt=True, enable_thinking=False)
            except TypeError:
                p = tok.apply_chat_template(msgs, add_generation_prompt=True)
            t = generate(m, tok, prompt=p, max_tokens=220, verbose=False)
            right.append(norm(r["key"]) in norm(re.sub(r"<think>.*?</think>", "", t, flags=re.S)))
            print(f"{arm} {i + 1}/{len(ex['rows'])}: {sum(right)} right", flush=True)
        score[arm] = right
        del m, tok
    (data / "result.json").write_text(json.dumps({"n": len(ex["rows"]), "base": sum(score["base"]), "adapter": sum(score["adapter"]),
                                                  "missed": [r["question"] for r, ok in zip(ex["rows"], score["adapter"]) if not ok]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
