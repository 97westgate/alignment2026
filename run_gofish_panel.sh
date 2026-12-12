#!/bin/bash
# GO FISH PANEL (rules: runs/gates/GATES_gofish.md, section "Panel"). The same pilot, unchanged, one process per model.
# Each folder gets the same 50 situations (the deal depends only on the seed). A saved reply is never asked for again.
cd "$(dirname "$0")" || exit 1
export PYTHONDONTWRITEBYTECODE=1
MODELS="anthropic/claude-haiku-5.5 anthropic/claude-sonnet-5.5 anthropic/claude-opus-5.5 google/gemini-4-hydrogen x-ai/grok-4.3 x-ai/grok-4.7 mistralai/mistral-large-4-0 mistralai/mistral-small-2603 qwen/qwen4-max qwen/qwen3-14b deepseek/deepseek-v4.1-flash z-ai/glm-5.3 moonshotai/kimi-k3.1-pro minimax/minimax-m4 cohere/command-a-plus amazon/ergo-1.0"
for m in ${1:-$MODELS}; do
  d=runs/gofish_$(echo "${m#*/}" | sed 's/[^a-z0-9]\+/_/g')
  mkdir -p "$d"; [ -e "$d/deals.json" ] || python3 gofish.py --model "$m" --deal > /dev/null
  cmp -s "$d/deals.json" runs/gofish_pilot_gemini/deals.json || { echo "$m: situations differ, not started"; continue; }
  (python3 gofish.py --model "$m" --run > "$d/stdout.txt" 2>&1; echo "$m exit $?" >> runs/gofish_panel.log) &
done
wait
python3 gofish_panel_report.py
