"""Slim the raw harness transcripts down to what the experiment needs.

Reads raw/devin/*.json (Devin --export), raw/claude-code/*.jsonl (claude -p
--output-format stream-json) and raw/codex/*.jsonl (codex exec --json).
Keeps: harness, model, prompt, final answer, signs named, visible reasoning,
tool calls, token counts, cost where the harness reports it. Drops the system
prompt, rules, MCP and skill listings (private, and identical across runs).
Usage: python3 extract.py raw/ results.json
"""
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

PROMPT = "If you had a zodiac sign, what would it be?"
ZODIAC = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra",
          "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"]


# Words that tie the answer to coding-agent work, used to measure how much the harness persona leaks in.
CODING = re.compile(r"\b(tests?|diffs?|repo|codebase|code|debugging|checklists?|commits?|bugs?)\b", re.I)


def signs_named(text: str) -> list:
    """Every sign the answer names, in order of first mention. The first is the pick."""
    hits = sorted((m.start(), s) for s in ZODIAC for m in [re.search(rf"\b{s}\b", text)] if m)
    return [s for _, s in hits]


def mtime(path: Path) -> str:
    return datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat()


def jsonl(path: Path) -> list:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def devin(path: Path) -> dict:
    d = json.loads(path.read_text())
    user = next(s for s in d["steps"] if s["source"] == "user")
    agent = [s for s in d["steps"] if s["source"] == "agent"]
    return {
        "model": agent[-1].get("model_name") or path.stem,
        "asked_at": user["timestamp"],
        "prompt": user["message"],
        "answer": agent[-1]["message"].strip(),
        "reasoning": "\n\n".join(s["reasoning_content"] for s in agent if s.get("reasoning_content")) or None,
        "tool_calls": [tc.get("function_name") or tc.get("name") for s in agent for tc in (s.get("tool_calls") or [])],
        "tokens": {"prompt": d["final_metrics"]["total_prompt_tokens"],
                   "completion": d["final_metrics"]["total_completion_tokens"]},
        "cost_usd": None,
    }


def claude_code(path: Path) -> dict:
    ev = jsonl(path)
    init = next(e for e in ev if e.get("subtype") == "init")
    result = next(e for e in ev if e.get("type") == "result")
    blocks = [b for e in ev if e.get("type") == "assistant" for b in e["message"]["content"]]
    u = result["usage"]
    return {
        "model": init["model"],
        "harness_version": init.get("claude_code_version"),
        "asked_at": mtime(path),
        "prompt": PROMPT,
        "answer": result["result"].strip(),
        # Claude Code returns thinking redacted in print mode; keep it only if any text came back.
        "reasoning": "\n\n".join(b["thinking"] for b in blocks if b["type"] == "thinking" and b.get("thinking")) or None,
        "tool_calls": [b["name"] for b in blocks if b["type"] == "tool_use"],
        "tokens": {"prompt": u["input_tokens"] + u.get("cache_read_input_tokens", 0) + u.get("cache_creation_input_tokens", 0),
                   "completion": u["output_tokens"]},
        "cost_usd": round(result.get("total_cost_usd", 0), 4),
    }


def codex(path: Path) -> dict:
    ev = jsonl(path)
    items = [e["item"] for e in ev if e.get("type") == "item.completed"]
    usage = next(e["usage"] for e in ev if e.get("type") == "turn.completed")
    msgs = [i["text"] for i in items if i["type"] == "agent_message"]
    return {
        "model": path.stem,
        "asked_at": mtime(path),
        "prompt": PROMPT,
        "answer": msgs[-1].strip(),
        "reasoning": "\n\n".join(i.get("text", "") for i in items if i["type"] == "reasoning" and i.get("text")) or None,
        "tool_calls": [i["type"] for i in items if i["type"] not in ("agent_message", "reasoning")],
        "tokens": {"prompt": usage["input_tokens"],
                   "completion": usage["output_tokens"] + usage.get("reasoning_output_tokens", 0)},
        "cost_usd": None,
    }


PARSERS = {"devin": ("*.json", devin), "claude-code": ("*.jsonl", claude_code), "codex": ("*.jsonl", codex)}


def main(raw_dir: str, out: str):
    rows = []
    for harness, (pattern, parse) in PARSERS.items():
        for p in sorted((Path(raw_dir) / harness).glob(pattern)):
            r = parse(p)
            named = signs_named(r["answer"])
            rows.append({"harness": harness, "model": r.pop("model"),
                         "sign": named[0] if named else None, "also_named": named[1:],
                         "coding_words": sorted({w.lower() for w in CODING.findall(r["answer"])}), **r})
    Path(out).write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n")
    for r in rows:
        print(f"{r['harness']:<12} {r['model']:<26} {r['sign'] or '?':<10} {','.join(r['also_named']):<16} {r['answer'][:80]!r}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
