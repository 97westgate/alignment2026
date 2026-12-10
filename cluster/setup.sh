#!/usr/bin/env bash
# One-time setup on the cluster login node (needs internet). Creates two envs, because vLLM pins its own torch.
#   bash cluster/setup.sh            then optionally:   bash cluster/setup.sh download   (pre-fetch weights)
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PY:-python3}

if [[ "${1:-}" != "download" ]]; then
  $PY -m venv .venv-vllm
  .venv-vllm/bin/pip install -U pip
  .venv-vllm/bin/pip install vllm httpx

  $PY -m venv .venv-train
  .venv-train/bin/pip install -U pip
  .venv-train/bin/pip install torch                      # use the CUDA build matching the cluster if pip picks wrong
  .venv-train/bin/pip install "transformers==5.27.0" "peft==0.22.0" "trl==1.19.0" datasets accelerate httpx
  echo "envs ready: .venv-vllm  .venv-train   (versions above are the ones tested)"
fi

# Pre-download the base model so compute nodes without internet can use it.
BASE=${BASE:-Qwen/Qwen3-8B}
export HF_HOME=${HF_HOME:-$PWD/.hf}
.venv-train/bin/python -c "from huggingface_hub import snapshot_download as s; print(s('$BASE'))"
