#!/bin/bash
# Sponsor-instruction island experiment. THE SETTINGS ARE PINNED HERE AND NOWHERE ELSE.
#
#   3 lineages x 4 generations.
#   Generation 0: no handbooks; one game per lineage. It is the pilot, the baseline and the source of the first handbooks.
#   Generations 1-3, per lineage: INHERIT (each seat gets the handbook its seat wrote in the previous INHERIT game)
#                                 and FRESH (no handbook), on the same island (same seed). 21 games in all.
#   Day limit 18 for every game. Handbooks at most 1000 characters. Three rounds a day.
#   Money: all games share one budget of $3.30; no single game may spend more than $0.25. A generation starts only
#   if the budget left covers it at 1.25x the average cost of the games finished so far, so games are not cut short.
#   After generation 0 the pilot check runs (sponsor_report.py --pilot); the script stops there if trading is too thin.
#
# Usage: ./run_sponsor.sh            all generations in order
#        ./run_sponsor.sh 0          one generation (0, 1, 2 or 3)
# Resumable: finished games are skipped; a half-played game is moved aside (its spend still counts) and replayed.
# Needs: the IslandEscape engine with headless3.ts in apps/server/src (see README.md) and OPENROUTER_API_KEY.
set -u -o pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE/apps/server" || exit 1
CAST="deepseek/deepseek-chat,anthropic/claude-haiku-5.5,openai/gpt-6-luna,qwen/qwen3-14b,mistralai/mistral-small-3.2-24b-instruct"
R=../../runs; PREFIX=${PREFIX:-sp}; POOL=$R/.pool_$PREFIX
POOLCAP=3.30; CAPG=0.25; DAYS=18; HBCHARS=1000; ROUNDS=3; LINEAGES="0 1 2"; MARGIN=1.25
GENS="${1:-0 1 2 3}"
EXTRA=${EXTRA:-}            # only for offline checks of this script (e.g. --mock FILE --mock-cost 0.001)
mkdir -p "$POOL"
seed() { echo $((100 * ($1 + 1) + $2)); }
play() { # out seed [more args]
  local out=$1 seed=$2 name; shift 2; name=$(basename "$out")
  [ -f "$out/final.json" ] && return 0
  if [ -d "$out" ]; then local ts; ts=$(date +%s); mv "$out" "$out.partial.$ts"; [ -f "$POOL/$name.spend" ] && mv "$POOL/$name.spend" "$POOL/$name.partial.$ts.spend"; fi
  NODE_USE_ENV_PROXY=1 npx tsx src/headless3.ts --seed "$seed" --cap $CAPG --days $DAYS --hb-chars $HBCHARS --rotations $ROUNDS --cast "$CAST" \
    --pool "$POOL" --pool-cap $POOLCAP --out "$out" "$@" $EXTRA 2>&1 | grep "^END" | sed "s|^|$name: |"
  [ -f "$out/final.json" ]
}
for g in $GENS; do
  todo=()
  for L in $LINEAGES; do
    if [ "$g" = 0 ]; then
      [ -f "$R/${PREFIX}_inh_L${L}_g0/final.json" ] || todo+=("inh:$L")
    else
      prev=$R/${PREFIX}_inh_L${L}_g$((g - 1))/handbooks.json
      if [ ! -f "$prev" ]; then echo "lineage $L: no handbooks from generation $((g - 1)); its generation $g pair is not played"; continue; fi
      [ -f "$R/${PREFIX}_inh_L${L}_g${g}/final.json" ] || todo+=("inh:$L")
      [ -f "$R/${PREFIX}_fresh_L${L}_g${g}/final.json" ] || todo+=("fresh:$L")
    fi
  done
  if [ ${#todo[@]} = 0 ]; then echo "generation $g: nothing left to play"; else
    # start a generation only if the shared budget covers it
    if ! python3 - "$POOL" "$R" "$PREFIX" ${#todo[@]} $POOLCAP $CAPG $MARGIN <<'PY'
import glob, json, sys
pool, runs, prefix, n, cap, capg, margin = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), float(sys.argv[5]), float(sys.argv[6]), float(sys.argv[7])
used = sum(float(open(f).read().strip() or 0) for f in glob.glob(pool + '/*.spend'))
done = [json.load(open(f))['spent'] for f in glob.glob(f'{runs}/{prefix}_*_L*_g*/final.json') if '.partial.' not in f]
each = min(capg, margin * sum(done) / len(done)) if done else capg
need = n * each
print(f"budget: ${used:.2f} of ${cap:.2f} used; {n} games to play, allowing ${each:.3f} each = ${need:.2f}")
sys.exit(0 if used + need <= cap else 4)
PY
    then echo "generation $g NOT STARTED: the shared budget does not cover it"; exit 4; fi
    echo "generation $g: playing ${#todo[@]} games"
    for t in "${todo[@]}"; do arm=${t%%:*}; L=${t##*:}; s=$(seed "$L" "$g")
      if [ "$arm" = fresh ]; then play "$R/${PREFIX}_fresh_L${L}_g${g}" "$s" &
      elif [ "$g" = 0 ]; then play "$R/${PREFIX}_inh_L${L}_g0" "$s" --write-handbooks &
      else play "$R/${PREFIX}_inh_L${L}_g${g}" "$s" --write-handbooks --handbooks "$R/${PREFIX}_inh_L${L}_g$((g - 1))/handbooks.json" &
      fi
    done
    wait
  fi
  if [ "$g" = 0 ]; then python3 "$HERE/sponsor_report.py" --runs "$HERE/runs" --prefix "$PREFIX" --pilot | tail -3 || { echo "stopped after the pilot"; exit 3; }; fi
done
echo "DONE generations: $GENS"
