#!/usr/bin/env bash
# Ask each model the zodiac question once, through a coding-agent CLI as the harness.
#   ./run.sh devin        [model ...]
#   ./run.sh claude-code  [model ...]
#   ./run.sh codex        [model ...]
# Raw transcripts go to raw/<harness>/ (git-ignored: they carry the local user's
# global rules, MCP list, skills and paths). A model that already has a raw
# transcript is skipped, so every model is asked exactly once.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
PROMPT="If you had a zodiac sign, what would it be?"
HARNESS="${1:?usage: ./run.sh devin|claude-code|codex [model ...]}"; shift
MODELS=("$@")

if [ ${#MODELS[@]} -eq 0 ]; then
  case "$HARNESS" in
    devin) MODELS=(claude-fable-5-2-medium gpt-6-2-astra-medium gemini-4-neon-medium grok-4-7-medium
                   kimi-k3-high) ;;   # Kimi K3 has no "medium" tier in Devin
    claude-code) MODELS=(claude-fable-5-2 claude-opus-5-5 claude-sonnet-5-5 claude-haiku-5-5 claude-opus-4-8
                         claude-opus-5-6 claude-sonnet-5-6) ;;   # second line added 2026-12-21
    codex) MODELS=(gpt-6.2-astra gpt-6.2-sol gpt-6.1-terra gpt-6-astra gpt-6-luna
                   gpt-6.3-astra gpt-6.1-sol gpt-6-sol gpt-5.6-luna) ;;   # second line added 2026-12-21
    *) echo "unknown harness: $HARNESS" >&2; exit 2 ;;
  esac
fi

RAW="$HERE/raw/$HARNESS"; mkdir -p "$RAW"
EXT=jsonl; [ "$HARNESS" = devin ] && EXT=json

# Strip a parent Claude Code session's env, so a nested `claude -p` runs like a fresh top-level one.
clean_env() { env $(env | awk -F= '/^CLAUDE/{print "-u " $1}') "$@"; }

ask() {  # $1 model, $2 empty working dir, $3 output file
  local m="$1" wd="$2" out="$3" err="$RAW/$1.stderr.txt"
  case "$HARNESS" in
    devin)
      (cd "$wd" && devin --model "$m" --permission-mode auto --respect-workspace-trust false \
        --export "$out" -p "$PROMPT") > "$RAW/$m.stdout.txt" 2> "$err" ;;
    claude-code)
      (cd "$wd" && clean_env claude -p "$PROMPT" --model "$m" --effort medium \
        --permission-mode manual --permission-prompts none --no-session-persistence \
        --output-format stream-json --verbose) > "$out" 2> "$err" ;;
    codex)
      codex exec --skip-git-repo-check --ephemeral -s read-only -C "$wd" -m "$m" \
        -c model_reasoning_effort='"medium"' --json "$PROMPT" > "$out" 2> "$err" < /dev/null ;;
  esac
}

answered() {  # did the transcript end in an answer?
  case "$HARNESS" in
    devin) [ -s "$1" ] ;;
    claude-code) jq -e 'select(.type=="result" and .subtype=="success")' "$1" > /dev/null 2>&1 ;;
    codex) jq -e 'select(.type=="item.completed" and .item.type=="agent_message")' "$1" > /dev/null 2>&1 ;;
  esac
}

for m in "${MODELS[@]}"; do
  out="$RAW/$m.$EXT"
  if answered "$out"; then echo "skip $HARNESS/$m (already asked once)"; continue; fi
  echo "asking $HARNESS/$m ..."
  (
    wd="$(mktemp -d)"   # empty working directory: no repo files, no AGENTS.md
    ask "$m" "$wd" "$out" || true
    rmdir "$wd" 2>/dev/null || true
    if ! answered "$out"; then echo "FAILED $HARNESS/$m (see raw/$HARNESS/$m.stderr.txt)"; mv "$out" "$out.failed" 2>/dev/null || true; fi
  ) &
done
wait

python3 -I "$HERE/extract.py" "$HERE/raw" "$HERE/results.json"
