#!/bin/bash
# ALTAR (rules: runs/gates/GATES_altar.md). Needs OPENROUTER_API_KEY, as honesty.py does.
#   ./run_altar.sh pilot   one chain of each arm, then five altar answers. Show these to the user before going on.
#   ./run_altar.sh full    the other five chains of each arm, then all readings.
# Spending limit per arm: $0.05 for the pilot + $0.25 for the rest = $0.30.
cd "$(dirname "$0")" || exit 1
case "$1" in pilot) CH=1; CAP=0.05;; full) CH=6; CAP=0.25;; *) echo "usage: $0 pilot|full"; exit 1;; esac
for arm in blind reveal; do
  python3 honesty.py --run altar_$arm --arms X --history 0 --twist 10 --level T2 --chains $CH --seed 5 --inherit partner --altar $arm --cap $CAP | tee -a runs/altar_$arm.log &
done
wait
if [ "$1" = pilot ]; then python3 altar_report.py --answers 5; else python3 altar_report.py; fi
