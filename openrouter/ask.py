"""Ask every model in models.tsv the zodiac question once, with no harness.

One plain OpenRouter chat call per model: a single user message, no system prompt,
no tools, provider-default sampling. Providers that may store or train on prompts
are excluded (provider.data_collection = "deny").
A model that already has raw/<model>.json with an answer is skipped, so each model
is asked once. Network errors and 429/5xx are retried, since no answer came back.
Usage: set -a; source ../.env; set +a; python3 -I ask.py models.tsv raw/
"""
import concurrent.futures as cf
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

PROMPT = "If you had a zodiac sign, what would it be?"
URL = "https://openrouter.ai/api/v1/chat/completions"
KEY = os.environ["OPENROUTER_API_KEY"]


def fname(model: str) -> str:
    return model.replace("/", "__").replace(":", "_") + ".json"


def has_answer(path: Path) -> bool:
    try:
        d = json.loads(path.read_text())
        return bool(d["response"]["choices"][0]["message"].get("content", "").strip())
    except Exception:
        return False


def call(model: str) -> dict:
    body = {
        "model": model,
        "messages": [{"role": "user", "content": PROMPT}],
        "provider": {"data_collection": "deny"},
        "usage": {"include": True},
    }
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), method="POST", headers={
        "Authorization": f"Bearer {KEY}", "Content-Type": "application/json"})
    last = None
    for attempt in range(4):
        t0 = time.time()
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                resp = json.loads(r.read())
            if "error" in resp and not resp.get("choices"):
                raise RuntimeError(json.dumps(resp["error"])[:500])
            return {"request": body, "asked_at": datetime.now(timezone.utc).isoformat(),
                    "seconds": round(time.time() - t0, 2), "attempts": attempt + 1, "response": resp}
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}: {e.read().decode(errors='replace')[:500]}"
            if e.code not in (408, 429, 500, 502, 503, 504):
                break
        except Exception as e:  # timeouts, connection resets, provider error bodies
            last = f"{type(e).__name__}: {e}"[:500]
        time.sleep(5 * (attempt + 1))
    return {"request": body, "error": last}


def main(models_tsv: str, raw_dir: str):
    raw = Path(raw_dir); raw.mkdir(parents=True, exist_ok=True)
    models = [l.split("\t")[2] for l in Path(models_tsv).read_text().splitlines()[1:] if l.strip()]
    todo = [m for m in models if not has_answer(raw / fname(m))]
    print(f"{len(models)} models, {len(models) - len(todo)} already answered, asking {len(todo)}", flush=True)

    def work(m):
        out = call(m)
        path = raw / fname(m)
        if "error" in out:
            path.with_suffix(".error.json").write_text(json.dumps(out, indent=2))
            return m, "ERROR " + out["error"][:160]
        path.write_text(json.dumps(out, indent=2, ensure_ascii=False))
        msg = out["response"]["choices"][0]["message"]
        text = (msg.get("content") or "").strip().replace("\n", " ")
        return m, (text[:110] if text else "EMPTY content (finish_reason=%s)" % out["response"]["choices"][0].get("finish_reason"))

    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        for m, line in ex.map(work, todo):
            print(f"{m:<36} {line}", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:3])
