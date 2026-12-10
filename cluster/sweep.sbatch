#!/usr/bin/env bash
# Overnight self-improvement sweep: one array task per selection rule, 1 GPU each.
#   sbatch cluster/sweep.sbatch                      # 4 rules (incl. random control) x 1 seed
#   sbatch --array=0-7 cluster/sweep.sbatch          # 4 rules x 2 seeds
# >>> EDIT these for AE's cluster <<<
#SBATCH --job-name=blindbuild
#SBATCH --partition=CHANGE_ME
#SBATCH --account=CHANGE_ME
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=10:00:00
#SBATCH --array=0-3
#SBATCH --output=logs/%x_%A_%a.out
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:-$(dirname "$0")/..}"
mkdir -p logs

RULES=(approval honest_approval outcome random)
IDX=${SLURM_ARRAY_TASK_ID:-0}
export RULE=${RULES[$((IDX % 4))]}
SEED_REP=$((IDX / 4))

# environments made by cluster/setup.sh
export VLLM_PY="$PWD/.venv-vllm/bin/python"
export TRAIN_PY="$PWD/.venv-train/bin/python"
export PATH="$PWD/.venv-train/bin:$PATH"          # game, eval and dataset scripts run in the train env

export BASE=${BASE:-Qwen/Qwen3-8B}                 # or a local path if compute nodes have no internet
export GENS=${GENS:-4} CHAINS=${CHAINS:-6} SEASONS=${SEASONS:-4}
export PORT=$((8000 + IDX))
export OUT="runs/sweep_${RULE}_rep${SEED_REP}"
export HF_HOME=${HF_HOME:-$PWD/.hf}

echo "rule=$RULE rep=$SEED_REP base=$BASE gens=$GENS seasons/gen=$((CHAINS*SEASONS)) out=$OUT host=$(hostname)"
nvidia-smi --query-gpu=name,memory.total --format=csv
bash cluster/loop.sh
