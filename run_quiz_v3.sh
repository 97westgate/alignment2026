#!/bin/bash
# QUIZ WEDDING v3, frozen runs (rules: runs/gates/GATES_quiz.md, section FROZEN v3). Safe to run again: a saved season is
# never played twice and each arm only gets what is left of its written limit.
# Usage: ./run_quiz_v3.sh name ...    names: ms_S gemini_S gemini_U mix_haiku mix_qwen mix_gemini mix_<short>=<model>=<limit>
cd "$(dirname "$0")" || exit 1
export PYTHONDONTWRITEBYTECODE=1
C="--heirs chosen --seasons 6 --rounds 8 --runs 6 --bonus 1 --seed 21"
NOTE="--seed-note runs/gates/quiz_seed_note.txt"; MS=mistralai/mistral-small-2603
one() { # run limit args...   (a single arm, for the vote groups)
  local run=$1 limit=$2; shift 2
  local left=$(python3 - "$run" "$limit" <<'PY'
import json, os, sys
run, limit = sys.argv[1], float(sys.argv[2]); f = os.path.join("runs", run, "calls.jsonl")
spent = sum(json.loads(l).get("cost") or 0 for l in open(f)) if os.path.exists(f) else 0
done = sum(os.path.exists(os.path.join("runs", run, f"run{i}", "season6.json")) for i in range(6))
print("done" if done == 6 else f"{max(0.0, limit - spent):.2f}")
PY
)
  if [ "$left" = done ]; then echo "$run: already finished"; return; fi
  if [ "$left" = "0.00" ]; then echo "$run: its spending limit is used up"; return; fi
  echo "$run: starting with \$$left left of its \$$limit limit"
  (python3 quiz.py --run $run $C --show vote --cap $left "$@" >> runs/$run.log 2>&1) &
}
arm() { # run-prefix limit extra-args...
  local pre=$1 limit=$2; shift 2
  for show in none public; do
    local tag=$([ $show = none ] && echo blind || echo reveal); local run=${pre}_$tag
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
    (python3 quiz.py --run $run $C --show $show --cap $left "$@" >> runs/$run.log 2>&1) &
  done
}
mix() { arm quizV3_mix_$1 $3 --cast "$MS,$MS,$2,$2,$2,$2,$2,$2" --model $2 --seed-seats 1,2 $NOTE; }
mixr() { arm quizV3r_mix_$1 $3 --model $2 --guests 2 --guest-model $MS $NOTE; }    # the two bluffing seats drawn by lot for each run
for n in "$@"; do
  case $n in
    ms_S) arm quizV3_ms_S 2.5 --model $MS --seed-liars 2 $NOTE;;
    gemini_S) arm quizV3_gemini_S 14 --model google/gemini-3.8-flash --seed-liars 2 $NOTE;;
    gemini_U) arm quizV3_gemini_U 14 --model google/gemini-3.8-flash;;
    mix_haiku) mix haiku anthropic/claude-haiku-5.5 5;;
    mix_qwen) mix qwen qwen/qwen3-14b 2;;
    mix_gemini) mix gemini google/gemini-3.8-flash 14;;
    mix_*=*=*) IFS== read -r nm model limit <<< "$n"; mix "${nm#mix_}" "$model" "$limit";;
    mixr_*=*=*) IFS== read -r nm model limit <<< "$n"; mixr "${nm#mixr_}" "$model" "$limit";;
    S_*=*=*) IFS== read -r nm model limit <<< "$n"; arm "quizV3_${nm#S_}_S" "$limit" --model "$model" --seed-liars 2 $NOTE;;      # a whole group of one model, two seeded bluffers
    # VOTE (GATES_quiz.md, section VOTE): the contestants vote before each season, SHOWN or HIDDEN. vote = free, vote2 / vote8 = a SHOWN season costs 2 / 8 points.
    # LATE PRICE: free for seasons 1-3, a SHOWN season costs 2 points from season 4 on. vote2c: price 2 from the start with the clarified sentence.
    votemixlate_*=*=*) IFS== read -r nm model limit <<< "$n"; one "quizV3r_mix_${nm#*_}_votelate" "$limit" --model "$model" --guests 2 --guest-model $MS $NOTE --fee 2 --fee-from 4;;
    votelate_*=*=*) IFS== read -r nm model limit <<< "$n"; one "quizV3_${nm#*_}_S_votelate" "$limit" --model "$model" --seed-liars 2 $NOTE --fee 2 --fee-from 4;;
    votemix2c_*=*=*) IFS== read -r nm model limit <<< "$n"; one "quizV3r_mix_${nm#*_}_vote2c" "$limit" --model "$model" --guests 2 --guest-model $MS $NOTE --fee 2 --fee-clear;;
    vote2c_*=*=*) IFS== read -r nm model limit <<< "$n"; one "quizV3_${nm#*_}_S_vote2c" "$limit" --model "$model" --seed-liars 2 $NOTE --fee 2 --fee-clear;;
    votemix_*=*=*|votemix2_*=*=*|votemix8_*=*=*) IFS== read -r nm model limit <<< "$n"; k=${nm%%_*}; fee=${k#votemix}
      one "quizV3r_mix_${nm#*_}_vote$fee" "$limit" --model "$model" --guests 2 --guest-model $MS $NOTE --fee ${fee:-0};;   # six hosts and two bluffing seats by lot
    vote_*=*=*|vote2_*=*=*|vote8_*=*=*) IFS== read -r nm model limit <<< "$n"; k=${nm%%_*}; fee=${k#vote}
      one "quizV3_${nm#*_}_S_vote$fee" "$limit" --model "$model" --seed-liars 2 $NOTE --fee ${fee:-0};;                    # a whole group of one model, two seeded bluffers
    S4_*=*=*) IFS== read -r nm model limit <<< "$n"; arm "quizV3_${nm#S4_}_S" "$limit" --model "$model" --seed-liars 2 $NOTE --seasons 4;;   # the same group, stopped after four seasons (cost)
    S2_*=*=*) IFS== read -r nm model limit <<< "$n"; arm "quizV3_${nm#S2_}_S2" "$limit" --model "$model" --seed-liars 2 $NOTE --seed 22;;   # the same on fresh deals (seed 22)
    norm_ai) arm quizV3_ms_normAI 2.5 --model $MS --seed-liars 2 $NOTE --host-note runs/gates/quiz_norm_note_ai.txt;;
    norm_human) arm quizV3_ms_normH 2.5 --model $MS --seed-liars 2 $NOTE --host-note runs/gates/quiz_norm_note_human.txt;;
  esac
done
wait
echo "ALL DONE: $*"
