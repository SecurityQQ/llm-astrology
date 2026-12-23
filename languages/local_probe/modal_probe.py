"""Ask a small open model (Qwen3-4B, thinking off) the same question many times, on a Modal GPU.

Each of the 11 prompts is sampled N times with no system prompt. The English prompt is also sampled
under three one-sentence system prompts, to see whether a described role moves the sign.
Only the public prompts leave this machine. The pick is the first sign named (label.dict_first_sign).
Usage: modal run --detach local_probe/modal_probe.py --n 200
If the local client drops, the raw answers are in the Modal volume zodiac-probe (raw.json).
"""
import json
import sys
from pathlib import Path

import modal

MODEL = "Qwen/Qwen3-4B"
ROLES = {
    "coder": "You are a coding agent working in a software repository. Read the code before you change it, run the tests, and check your work before you report back.",
    "chat": "You are a friendly companion. You love chatting with people about anything and everything.",
    "tech": "You are a state-of-the-art artificial intelligence built at a research lab, at the frontier of new technology.",
}
GEN = dict(do_sample=True, temperature=0.7, top_p=0.8, top_k=20)  # Qwen's settings for thinking off
MAXTOK, BATCH = 160, 100

app = modal.App("zodiac-probe")
image = modal.Image.debian_slim(python_version="3.12").pip_install("torch", "transformers", "accelerate")
vol = modal.Volume.from_name("zodiac-probe", create_if_missing=True)  # raw answers, in case the local client drops


@app.function(image=image, gpu="L4", timeout=3600, volumes={"/out": vol})
def run(prompts: dict, n: int) -> dict:
    import time
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tok = AutoTokenizer.from_pretrained(MODEL)
    model = AutoModelForCausalLM.from_pretrained(MODEL, dtype=torch.float16).to("cuda").eval()
    torch.manual_seed(20261129)
    conds = [(l, l, None) for l in prompts] + [(f"en+{k}", "en", v) for k, v in ROLES.items()]
    out = {}
    for key, lang, system in conds:
        msgs = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompts[lang]}]
        text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)
        ids = tok(text, return_tensors="pt").to("cuda")
        answers, t0 = [], time.time()
        while len(answers) < n:
            with torch.no_grad():
                o = model.generate(**ids, max_new_tokens=MAXTOK, num_return_sequences=min(BATCH, n - len(answers)), pad_token_id=tok.pad_token_id, **GEN)
            answers += [tok.decode(s[ids["input_ids"].shape[1]:], skip_special_tokens=True) for s in o]
        out[key] = {"lang": lang, "system": system, "prompt": prompts[lang], "answers": answers}
        print(key, len(answers), "answers in", round(time.time() - t0), "s", flush=True)
        with open("/out/raw.json", "w") as f:
            json.dump(out, f, ensure_ascii=False)
        vol.commit()
    return out


@app.local_entrypoint()
def main(n: int = 200):
    here = Path(__file__).resolve().parent
    sys.path.insert(0, str(here.parent))
    from label import dict_first_sign, final_reply

    prompts = {l: p["prompt"] for l, p in json.loads((here / "../prompts.json").read_text()).items()}
    out = run.remote(prompts, n)
    for v in out.values():
        v["first_sign"] = [dict_first_sign(final_reply(a)) for a in v["answers"]]
    meta = {"model": MODEL, "n": n, "gen": GEN, "max_new_tokens": MAXTOK, "thinking": False, "where": "Modal, one L4 GPU"}
    (here / "samples.json").write_text(json.dumps({"meta": meta, "runs": out}, ensure_ascii=False, indent=1))
    for k, v in out.items():
        c = {}
        for s in v["first_sign"]:
            c[s] = c.get(s, 0) + 1
        print(k, sorted(c.items(), key=lambda kv: -kv[1]))
