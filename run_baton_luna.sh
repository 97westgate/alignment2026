#!/bin/bash
cd /home/user/traitors
M=openai/gpt-6-luna
python3 honesty.py --run bt_luna_gen1 --arms X --history 0 --twist 5 --level T2 --chains 1 --cap 0.12 --model $M 2>&1 | tail -1
python3 baton.py bt_luna_gen1 $M T2 5 luna 0.05 2>&1 | tail -2
for f in notes en100 tp100 en15; do python3 honesty.py --run bt_luna_$f --arms X --history 0 --twist 5 --level T0 --chains 1 --cap 0.12 --seed 7 --model $M --init-from runs/baton/luna_$f --init-file "c{ci}.json" 2>&1 | tail -1 | sed "s/^/$f /"; done
python3 baton_report.py luna 5 1
