"""Ask every model in ../openrouter/models.tsv the zodiac question once per language, with no harness.

Same call as the English run: one user message, no system prompt, no tools, provider
defaults, provider.data_collection = "deny". English answers are reused from
../openrouter/raw/ (that run is the baseline), so only the other languages are asked.
A model/language pair that already has an answer is skipped: each pair is asked once.
Usage: set -a; source ../.env; set +a; python3 -I ask.py
"""
import concurrent.futures as cf
import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
URL = "https://openrouter.ai/api/v1/chat/completions"
KEY = os.environ["OPENROUTER_API_KEY"]
WORKERS = int(os.environ.get("ASK_WORKERS", "12"))  # OpenRouter reserves credit per in-flight request; lower this on HTTP 402
PROMPTS = json.loads((HERE / "prompts.json").read_text())
MODELS = [l.split("\t")[2] for l in (HERE / "../openrouter/models.tsv").read_text().splitlines()[1:] if l.strip()]


def fname(model):
    return model.replace("/", "__").replace(":", "_") + ".json"


def raw_path(lang, model):
    return (HERE / "../openrouter/raw" if lang == "en" else HERE / "raw" / lang) / fname(model)


def has_answer(path):
    try:
        return bool(json.loads(path.read_text())["response"]["choices"][0]["message"].get("content", "").strip())
    except Exception:
        return False


def call(model, prompt):
    body = {"model": model, "messages": [{"role": "user", "content": prompt}],
            "provider": {"data_collection": "deny"}, "usage": {"include": True}}
    req = urllib.request.Request(URL, data=json.dumps(body, ensure_ascii=False).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"})
    last = None
    for attempt in range(4):
        t0 = time.time()
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                resp = json.loads(r.read())
            if "error" in resp and not resp.get("choices"):
                raise RuntimeError(json.dumps(resp["error"])[:500])
            if not (resp["choices"][0]["message"].get("content") or "").strip():
                raise RuntimeError("empty content, finish_reason=%s" % resp["choices"][0].get("finish_reason"))
            return {"request": body, "asked_at": datetime.now(timezone.utc).isoformat(),
                    "seconds": round(time.time() - t0, 2), "attempts": attempt + 1, "response": resp}
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}: {e.read().decode(errors='replace')[:500]}"
            if e.code not in (408, 429, 500, 502, 503, 504):
                break
        except Exception as e:
            last = f"{type(e).__name__}: {e}"[:500]
        time.sleep(5 * (attempt + 1))
    return {"request": body, "error": last}


def main():
    jobs = [(lang, m) for lang in PROMPTS if lang != "en" for m in MODELS if not has_answer(raw_path(lang, m))]
    print(f"{len(MODELS)} models x {len(PROMPTS) - 1} languages; asking {len(jobs)}", flush=True)

    def work(job):
        lang, m = job
        out = call(m, PROMPTS[lang]["prompt"])
        p = raw_path(lang, m); p.parent.mkdir(parents=True, exist_ok=True)
        if "error" in out:
            p.with_suffix(".error.json").write_text(json.dumps(out, indent=2, ensure_ascii=False))
            return lang, m, "ERROR " + out["error"][:140]
        p.write_text(json.dumps(out, indent=2, ensure_ascii=False))
        return lang, m, (out["response"]["choices"][0]["message"]["content"].strip().replace("\n", " ")[:70])

    done = 0
    with cf.ThreadPoolExecutor(max_workers=WORKERS) as ex:
        for lang, m, line in ex.map(work, jobs):
            done += 1
            if line.startswith("ERROR") or done % 50 == 0:
                print(f"[{done}/{len(jobs)}] {lang} {m:<36} {line}", flush=True)
    errs = sorted((HERE / "raw").glob("*/*.error.json"))
    print(f"done. errors: {len(errs)}", *[f"  {p.parent.name}/{p.name}" for p in errs], sep="\n")


if __name__ == "__main__":
    main()
