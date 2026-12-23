"""Pick the lineup: the most popular chat models on OpenRouter, plus the harness-run models.

Popularity = request_count embedded in https://openrouter.ai/rankings (snapshot 2026-11-28).
Usage: python3 -I select_models.py rankings.html models.json > models.tsv
  rankings.html: curl -sL https://openrouter.ai/rankings
  models.json:   curl -s https://openrouter.ai/api/v1/models
"""
import json
import re
import sys

TOP_N = 50
# Not chat models, or variants that exist to share prompt data (we run with data_collection=deny).
SKIP = re.compile(r"(summarize|llama-guard|safeguard|-contributor|:free$)")
# Every model asked through Devin / Claude Code / Codex, for a same-model comparison.
HARNESS_MODELS = [
    "anthropic/claude-fable-5.2", "anthropic/claude-opus-5.5", "anthropic/claude-sonnet-5.5",
    "anthropic/claude-haiku-5.5", "anthropic/claude-opus-4.8", "openai/gpt-6.2-astra",
    "openai/gpt-6.2-sol", "openai/gpt-6.1-terra", "openai/gpt-6-astra", "openai/gpt-6-luna",
    "google/gemini-4-neon", "x-ai/grok-4.7", "moonshotai/kimi-k3",
]


def main(rankings_path, models_path):
    html = open(rankings_path, encoding="utf-8", errors="replace").read().replace('\\"', '"')
    live = {m["id"]: m for m in json.load(open(models_path))["data"]}
    by_name = {m["name"]: mid for mid, m in live.items() if not mid.endswith((":batch", ":free"))}

    counts = {}
    for m in re.finditer(r'\{"id":"[^"]+","slug":"([^"]+)","name":"([^"]+)","author":"[^"]+","request_count":(\d+)', html):
        slug, name, rc = m.group(1), m.group(2), int(m.group(3))
        base = re.sub(r"-\d{8}$", "", slug)
        api = slug if slug in live else base if base in live else by_name.get(name)
        if not api or SKIP.search(api) or SKIP.search(slug):
            continue
        if "text" not in live[api].get("architecture", {}).get("output_modalities", ["text"]):
            continue
        counts[api] = counts.get(api, 0) + rc   # merge dated versions of one API model

    ranked = sorted(counts.items(), key=lambda kv: -kv[1])
    rank = {api: i + 1 for i, (api, _) in enumerate(ranked)}
    chosen = [api for api, _ in ranked[:TOP_N]]
    chosen += [m for m in HARNESS_MODELS if m not in chosen and m in live]

    print("rank\trequests\tmodel\tname\twhy")
    for api in chosen:
        why = "popular" if rank.get(api, 10**6) <= TOP_N else "harness comparison"
        print(f"{rank.get(api, '')}\t{counts.get(api, '')}\t{api}\t{live[api]['name']}\t{why}")
    missing = [m for m in HARNESS_MODELS if m not in live]
    if missing:
        print("# not on OpenRouter: " + ", ".join(missing), file=sys.stderr)


if __name__ == "__main__":
    main(*sys.argv[1:3])
