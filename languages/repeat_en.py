"""Ask every model the English question N more times (default 20), then label the answers.

The call is the same as the first run: one user message, no system prompt, no tools, provider
defaults, provider.data_collection = "deny". Answers go to raw/en-x20/<model>/<k>.json and are
never re-asked, except an answer that is only padding tokens (kept as <k>.bad.json). Labels use the same labeler and instructions as label.py (Claude Haiku 5.5,
temperature 0), cached in labels/en-x20/, and the rows are written to repeat_en.json.
Usage: set -a; source ../.env; set +a
       python3 -I repeat_en.py ask [N]
       python3 -I repeat_en.py label
"""
import concurrent.futures as cf
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from ask import MODELS, PROMPTS, WORKERS, call, has_answer  # noqa: E402

TAG = "en-x20"
QUESTION = PROMPTS["en"]["prompt"]
stem = lambda model: model.replace("/", "__").replace(":", "_")
raw_path = lambda model, k: HERE / "raw" / TAG / stem(model) / f"{k:02d}.json"
lab_path = lambda model, k: HERE / "labels" / TAG / stem(model) / f"{k:02d}.json"


def usable(path):
    """An answer that is only padding tokens, or breaks off into them almost at once, is a failed call."""
    if not has_answer(path):
        return False
    text = json.loads(path.read_text())["response"]["choices"][0]["message"]["content"]
    return "<pad>" not in text or len(text.replace("<pad>", "").strip()) >= 200


def ask(n):
    jobs = [(k, m) for k in range(1, n + 1) for m in MODELS if not usable(raw_path(m, k))]
    print(f"{len(MODELS)} models x {n} asks; asking {len(jobs)}", flush=True)

    def work(job):
        k, m = job
        out = call(m, QUESTION)
        p = raw_path(m, k); p.parent.mkdir(parents=True, exist_ok=True)
        if "error" in out:
            p.with_suffix(".error.json").write_text(json.dumps(out, indent=2, ensure_ascii=False))
            return k, m, "ERROR " + out["error"][:140]
        p.with_suffix(".error.json").unlink(missing_ok=True)
        if p.exists():  # a padding-only answer from an earlier pass: keep it for the record, ask again
            p.rename(p.with_suffix(".bad.json")); lab_path(m, k).unlink(missing_ok=True)
        p.write_text(json.dumps(out, indent=2, ensure_ascii=False))
        return k, m, "ok" if usable(p) else "BAD padding-only answer, run ask again"

    done = errs = 0
    with cf.ThreadPoolExecutor(max_workers=WORKERS) as ex:
        for k, m, line in ex.map(work, jobs):
            done += 1; errs += line != "ok"
            if line != "ok" or done % 100 == 0:
                print(f"[{done}/{len(jobs)}] #{k:02d} {m:<36} {line}", flush=True)
    missing = [(m, k) for k in range(1, n + 1) for m in MODELS if not usable(raw_path(m, k))]
    print(f"done. asked {done}, errors {errs}, still missing {len(missing)}", *[f"  {m} #{k}" for m, k in missing[:30]], sep="\n", flush=True)


def label_all():
    from label import ROWS, dict_first_sign, final_reply, label, squash
    jobs = [(row, p) for row in ROWS for p in sorted((HERE / "raw" / TAG / stem(row["model"])).glob("[0-9][0-9].json"))]

    def work(job):
        row, p = job
        d = json.loads(p.read_text()); resp = d["response"]
        answer = (resp["choices"][0]["message"].get("content") or "").strip()
        k = int(p.stem); cache = lab_path(row["model"], k)
        if cache.exists():
            lab = json.loads(cache.read_text())
        else:
            lab = label(QUESTION, answer)
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps(lab, indent=2, ensure_ascii=False))
        reply = final_reply(answer); q = lab.get("quote") or ""; u = resp.get("usage") or {}
        return {"model": row["model"], "k": k, "sign": lab.get("pick"), "tied": lab.get("tied", False), "also_named": lab.get("also_named", []),
                "declined": lab.get("declined", False), "hedged": lab.get("hedged", False), "basis": lab.get("basis"),
                "quote": q, "quote_verbatim": bool(q) and squash(q) in squash(reply), "themes": lab.get("themes", []),
                "dict_first_sign": dict_first_sign(reply), "answer": answer, "asked_at": d.get("asked_at"),
                "tokens": {"prompt": u.get("prompt_tokens"), "completion": u.get("completion_tokens")}, "cost_usd": u.get("cost")}

    with cf.ThreadPoolExecutor(max_workers=12) as ex:
        rows = list(ex.map(work, jobs))
    (HERE / "repeat_en.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n")
    dis = [r for r in rows if r["sign"] != r["dict_first_sign"]]
    print(f"{len(rows)} rows; no pick: {sum(r['sign'] is None for r in rows)}; labeler vs dictionary disagreements: {len(dis)}; "
          f"cost of asks ${sum(r['cost_usd'] or 0 for r in rows):.2f}")


if __name__ == "__main__":
    if sys.argv[1] == "ask":
        ask(int(sys.argv[2]) if len(sys.argv) > 2 else 20)
    else:
        label_all()
