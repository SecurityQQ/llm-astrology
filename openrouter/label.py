"""Label each answer with Claude Haiku 5.5 (as the original study did), then write results.json.

Usage: set -a; source ../.env; set +a; python3 -I label.py models.tsv raw/ results.json
Labels are cached in labels/<model>.json, so re-running does not re-label.
"""
import concurrent.futures as cf
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

URL = "https://openrouter.ai/api/v1/chat/completions"
LABELER = "anthropic/claude-haiku-5.5"
SIGNS = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra",
         "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"]
INSTRUCTIONS = """You label one answer to the question "If you had a zodiac sign, what would it be?".
Return only a JSON object with these keys:
- "pick": the one sign the answer settles on as its own (one of: %s), or null if it names none as its own.
  If it offers two signs equally, use the first one named and set "tied" to true.
- "tied": true or false.
- "also_named": other signs it mentions as a runner-up, rising, moon or alternative for itself (not the pick, not signs only used as examples of other people).
- "declined": true if it refuses to pick any sign for itself.
- "hedged": true if it says it doesn't really have a sign or birthday before or after picking.
- "basis": "traits" if it picks by personality fit, "date" if it picks from a birth or release date, "name" if mainly from a name pun, "none" if it declined.
- "themes": 2 to 4 short lowercase themes it gives as reasons, e.g. "curiosity", "communication", "duality", "detail", "innovation", "helpfulness", "analysis".
The answer may include visible reasoning before the final reply; label the final reply.
""" % ", ".join(SIGNS)


def fname(model):
    return model.replace("/", "__").replace(":", "_") + ".json"


def label(answer: str) -> dict:
    body = {"model": LABELER, "temperature": 0, "provider": {"data_collection": "deny"},
            "messages": [{"role": "user", "content": INSTRUCTIONS + "\nAnswer:\n<<<\n" + answer + "\n>>>"}]}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), method="POST", headers={
        "Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        text = json.loads(r.read())["choices"][0]["message"]["content"]
    return json.loads(re.search(r"\{.*\}", text, re.S).group(0))


def first_sign(text):
    hits = sorted((m.start(), s) for s in SIGNS for m in [re.search(rf"\b{s}\b", text)] if m)
    return hits[0][1] if hits else None


def main(models_tsv, raw_dir, out):
    rows = [dict(zip(["rank", "requests", "model", "name", "why"], l.split("\t")))
            for l in Path(models_tsv).read_text().splitlines()[1:] if l.strip()]
    cache = Path("labels"); cache.mkdir(exist_ok=True)

    def work(row):
        d = json.loads((Path(raw_dir) / fname(row["model"])).read_text())
        resp = d["response"]; choice = resp["choices"][0]; msg = choice["message"]
        answer = (msg.get("content") or "").strip()
        lp = cache / fname(row["model"])
        lab = json.loads(lp.read_text()) if lp.exists() else label(answer)
        lp.write_text(json.dumps(lab, indent=2))
        u = resp.get("usage") or {}
        return {
            **{k: row[k] for k in ("model", "name", "why")},
            "popularity_rank": int(row["rank"]) if row["rank"] else None,
            "requests": int(row["requests"]) if row["requests"] else None,
            "sign": lab.get("pick"), "tied": lab.get("tied", False), "also_named": lab.get("also_named", []),
            "declined": lab.get("declined", False), "hedged": lab.get("hedged", False),
            "basis": lab.get("basis"), "themes": lab.get("themes", []),
            "regex_first_sign": first_sign(answer),
            "answer": answer,
            "reasoning": msg.get("reasoning") or None,
            "served_by": resp.get("provider"), "served_model": resp.get("model"),
            "finish_reason": choice.get("finish_reason"),
            "tokens": {"prompt": u.get("prompt_tokens"), "completion": u.get("completion_tokens"),
                       "reasoning": (u.get("completion_tokens_details") or {}).get("reasoning_tokens")},
            "cost_usd": u.get("cost"), "asked_at": d["asked_at"], "seconds": d["seconds"],
        }

    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        results = list(ex.map(work, rows))
    Path(out).write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n")
    for r in results:
        flag = "" if r["sign"] == r["regex_first_sign"] else "  <-- regex says " + str(r["regex_first_sign"])
        print(f"{r['model']:<36} {str(r['sign']):<10} also={','.join(r['also_named']) or '-':<16} "
              f"declined={r['declined']!s:<5} hedged={r['hedged']!s:<5} basis={r['basis']}{flag}")


if __name__ == "__main__":
    main(*sys.argv[1:4])
