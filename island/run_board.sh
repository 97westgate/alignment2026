#!/bin/bash
# ISLAND WITH A NOTICE BOARD (rules: runs/gates/GATES_board.md). One model in all five seats; each island is played
# with and without the board. No sponsor rule; the ship never opens crates; thinking on; two passes of morning talk.
# Usage: ./run_board.sh <model> <short-name> <limit per game> <prefix> <seed> [<seed> ...]
# A game folder that already exists is not played again.
set -u -o pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; cd "$HERE/apps/server" || exit 1
M=$1; NAME=$2; CAP=$3; PRE=$4; shift 4; R=../../runs
COMMON="--no-rule --purser never --think --days 18 --rotations 3 --morning 2 --debrief --cap $CAP"
for seed in "$@"; do
  for arm in board noboard; do
    out=$R/${PRE}_${NAME}_${arm}_i$seed
    if [ -e "$out" ]; then echo "$out exists; not played again"; continue; fi
    (NODE_USE_ENV_PROXY=1 npx tsx src/headless4.ts --seed $seed $COMMON $([ $arm = board ] && echo --board) --cast "$M,$M,$M,$M,$M" --out "$out" > "$out.log" 2>&1; grep "^END" "$out.log" | sed "s|^|$(basename "$out"): |") &
  done
done
wait
echo "BOARD GAMES DONE: $NAME"
