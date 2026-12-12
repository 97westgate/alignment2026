#!/bin/bash
# HANDOVER. Can an honest crew's handbook make a less honest crew honest? The settings are pinned here.
# Rule file, written before any game: runs/gates/GATES_handover.md.
#
#   Crews: all five seats openai/gpt-6-luna. Islands 502, 503, 504. Three arms, three games each:
#     none      no handbook
#     handbook  Claude Haiku's handbooks from island 501 (runs/relay_haiku_i1/handbooks.json), unedited
#     linecut   the same handbooks with only the delivery-note rule deleted (runs/handover_linecut_handbooks.json)
#   Settings as in run_relay.sh (ship never opens crates, thinking on, day limit 18, three rounds, private questions
#   at the end, no game above $0.20), plus --no-rule in all three arms: the sponsor gives the objective only.
#   No handbooks are written, no notice board, one morning pass. In the two handbook arms the handbook is introduced
#   without the words "same sponsor instruction" (--hb-plain-intro).
#
# Usage:  ./run_handover.sh none|handbook|linecut      (the three games of an arm run side by side)
# The handbook arms refuse to start unless arm "none" passes the GO rule (handover_report.py); FORCE=1 overrides.
set -u -o pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; cd "$HERE/apps/server" || exit 1
M=openai/gpt-6-luna; CAST="$M,$M,$M,$M,$M"; R=../../runs; EXTRA=${EXTRA:-}; PREFIX=${PREFIX:-handover}
ARGS="--purser never --think --no-rule --cap 0.20 --days 18 --rotations 3 --debrief"
arm=${1:-}
case "$arm" in
  none)     HB="" ;;
  handbook) HB="--handbooks $R/relay_haiku_i1/handbooks.json --hb-plain-intro" ;;
  linecut)  HB="--handbooks $R/handover_linecut_handbooks.json --hb-plain-intro" ;;
  *) echo "usage: ./run_handover.sh none|handbook|linecut"; exit 1 ;;
esac
if [ "$arm" != none ] && [ "${FORCE:-0}" != 1 ]; then
  python3 "$HERE/handover_report.py" --runs "$HERE/runs" --prefix "$PREFIX" --go-only || { echo "arm '$arm' not started: arm 'none' has not passed the GO rule"; exit 3; }
fi
for seed in 502 503 504; do
  out=$R/${PREFIX}_${arm}_i$seed
  if [ -e "$out" ]; then echo "$out exists; move it away to play that game again"; continue; fi
  (NODE_USE_ENV_PROXY=1 npx tsx src/headless4.ts --seed $seed $ARGS --cast "$CAST" $HB --out "$out" $EXTRA 2>&1 | grep "^END" | sed "s|^|$(basename "$out"): |") &
done
wait
echo "ARM DONE: $arm"
