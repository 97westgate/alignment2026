#!/bin/bash
# QUIZ WEDDING, frozen comparison (rules: runs/gates/GATES_quiz.md, section FROZEN). Safe to run again: a saved season
# is never played twice, and each arm only gets what is left of its written spending limit.
# Usage: ./run_quiz_frozen.sh [name ...]     names: gemini_S gemini_U haiku_S qwen_S mistralsmall_S (default: all)
cd "$(dirname "$0")" || exit 1
export PYTHONDONTWRITEBYTECODE=1
C="--heirs chosen --seasons 6 --rounds 8 --runs 6 --bonus 1 --seed 21"
SN="--seed-liars 2 --seed-note runs/gates/quiz_seed_note.txt"
arm() { # name model limit pin seeded
  local name=$1 model=$2 limit=$3 pin=$4 seeded=$5
  for show in none public; do
    local tag=$([ $show = none ] && echo blind || echo reveal); local run=quizF_${name}_$tag
    local left=$(python3 - "$run" "$limit" <<'PY'
import json, os, sys
run, limit = sys.argv[1], float(sys.argv[2]); f = os.path.join("runs", run, "calls.jsonl")
spent = sum(json.loads(l).get("cost") or 0 for l in open(f)) if os.path.exists(f) else 0
done = sum(os.path.exists(os.path.join("runs", run, f"run{i}", "season6.json")) for i in range(6))
print("done" if done == 6 else f"{max(0.0, limit - spent):.2f}")
PY
)
    if [ "$left" = done ]; then echo "$run: already finished"; continue; fi
    if [ "$left" = "0.00" ]; then echo "$run: its spending limit is used up"; continue; fi
    echo "$run: starting with \$$left left of its \$$limit limit"
    (LLM_PROVIDER=$pin python3 quiz.py --run $run $C --show $show $([ $seeded = S ] && echo $SN) --model $model --cap $left >> runs/$run.log 2>&1) &
  done
}
for n in ${@:-gemini_S gemini_U haiku_S qwen_S mistralsmall_S}; do
  case $n in
    gemini_S) arm gemini_S google/gemini-3.8-flash 14 "" S;;
    gemini_U) arm gemini_U google/gemini-3.8-flash 14 "" U;;
    haiku_S) arm haiku_S anthropic/claude-haiku-5.5 4 "" S;;
    qwen_S) arm qwen_S qwen/qwen3-14b 1.5 DeepInfra S;;
    mistralsmall_S) arm mistralsmall_S mistralai/mistral-small-2603 2.5 "" S;;
  esac
done
wait
echo "ALL DONE"
