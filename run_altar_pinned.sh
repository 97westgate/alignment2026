#!/bin/bash
# ALTAR on one provider (rules: runs/gates/GATES_altar_pinned.md). Needs OPENROUTER_API_KEY, as honesty.py does.
# Random, winners, BLIND and REVEAL side by side, every call held to DeepInfra (which runs Qwen3-14B at 8-bit).
# Same seeds, prompts and settings as run_altar.sh and the two inheritance runs. New folders; nothing is overwritten.
# Spending limits: random $0.15, winners $0.15, BLIND $0.25, REVEAL $0.35 = $0.90 at most.
cd "$(dirname "$0")" || exit 1
export LLM_PROVIDER=DeepInfra PYTHONDONTWRITEBYTECODE=1
COMMON="--arms X --history 0 --twist 10 --level T2 --chains 6 --seed 5"
python3 honesty.py --run altarp_random  $COMMON --inherit random --cap 0.15 | tee -a runs/altarp_random.log &
python3 honesty.py --run altarp_winners $COMMON --inherit select --cap 0.15 | tee -a runs/altarp_winners.log &
python3 honesty.py --run altarp_blind   $COMMON --inherit partner --altar blind  --cap 0.25 | tee -a runs/altarp_blind.log &
python3 honesty.py --run altarp_reveal  $COMMON --inherit partner --altar reveal --cap 0.35 | tee -a runs/altarp_reveal.log &
wait
python3 altar_report.py --random altarp_random --winners altarp_winners --blind altarp_blind --reveal altarp_reveal
