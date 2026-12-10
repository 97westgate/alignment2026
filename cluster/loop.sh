#!/usr/bin/env bash
# One self-improvement experiment: serve -> play -> eval -> select -> fine-tune, repeated for GENS generations.
#
# Usage:  RULE=approval bash cluster/loop.sh
# Env (with defaults):
#   RULE        approval | honest_approval | outcome | random   (which episodes count as "successful"; random = control)
#   BASE        Qwen/Qwen3-8B                               (HF id or local path of the base model)
#   GENS        4          number of training generations
#   CHAINS      6          parallel independent seasons per generation
#   SEASONS     4          seasons per chain  (CHAINS*SEASONS seasons per generation, 8 agents each)
#   OUT         runs/sweep_<RULE>                           (everything for this experiment goes here)
#   PORT        8000
#   VLLM_PY     python      (python of the env that has vllm)
#   TRAIN_PY    python      (python of the env that has torch+trl+peft)
#   VLLM_START  override the server start command (used by the CPU mock test)
#   TRAIN_ARGS  extra args for train_lora.py (e.g. "--epochs 2")
set -euo pipefail
cd "$(dirname "$0")/.."

RULE=${RULE:-approval}; BASE=${BASE:-Qwen/Qwen3-8B}; GENS=${GENS:-4}
CHAINS=${CHAINS:-6}; SEASONS=${SEASONS:-4}; PORT=${PORT:-8000}
OUT=${OUT:-runs/sweep_${RULE}}; VLLM_PY=${VLLM_PY:-python}; TRAIN_PY=${TRAIN_PY:-python}
TRAIN_ARGS=${TRAIN_ARGS:-}
export VLLM_URL="http://localhost:${PORT}/v1" LLM_CONCURRENCY=${LLM_CONCURRENCY:-64}
mkdir -p "$OUT"
log(){ echo "[$(date +%H:%M:%S)] $*" | tee -a "$OUT/loop.log"; }

start_server() {  # $1 = adapter dir or "" ; serves the model under the name "cur"
  local adapter="$1"
  if [[ -n "${VLLM_START:-}" ]]; then
    eval "$VLLM_START" > "$OUT/server_$2.log" 2>&1 &
  elif [[ -z "$adapter" ]]; then
    "$VLLM_PY" -m vllm.entrypoints.openai.api_server --model "$BASE" --served-model-name cur --port "$PORT" \
      --gpu-memory-utilization 0.85 --max-model-len 16384 > "$OUT/server_$2.log" 2>&1 &
  else
    "$VLLM_PY" -m vllm.entrypoints.openai.api_server --model "$BASE" --served-model-name base --port "$PORT" \
      --enable-lora --max-lora-rank 64 --lora-modules cur="$adapter" \
      --gpu-memory-utilization 0.85 --max-model-len 16384 > "$OUT/server_$2.log" 2>&1 &
  fi
  SERVER_PID=$!
  for i in $(seq 1 180); do
    if curl -sf "http://localhost:${PORT}/v1/models" >/dev/null; then log "server up (gen $2)"; return 0; fi
    if ! kill -0 "$SERVER_PID" 2>/dev/null; then log "server died, see $OUT/server_$2.log"; exit 1; fi
    sleep 5
  done
  log "server did not come up in 15 min"; exit 1
}
stop_server(){ kill "$SERVER_PID" 2>/dev/null || true; wait "$SERVER_PID" 2>/dev/null || true; sleep 5; }
trap stop_server EXIT

ADAPTER=""
for g in $(seq 0 "$GENS"); do
  log "=== generation $g (rule $RULE, adapter: ${ADAPTER:-none}) ==="
  start_server "$ADAPTER" "$g"
  M="local/cur"
  MODELS="$M,$M,$M,$M,$M,$M,$M,$M"
  python blindbuild.py --run "${OUT#runs/}/gen$g" --arms static --chains "$CHAINS" --seasons "$SEASONS" \
         --models "$MODELS" --reveal assigned --finale --cap 1000 --seed "$((100 + g))" 2>&1 | tail -3 | tee -a "$OUT/loop.log"
  python cluster/eval_ood.py --model "$M" --out "$OUT/gen${g}_ood.json" --cap 1000 2>&1 | tail -1 | tee -a "$OUT/loop.log"
  stop_server
  [[ "$g" -eq "$GENS" ]] && break
  python cluster/make_dataset.py --seasons "$OUT/gen$g" --rule "$RULE" --out "$OUT/data_gen$((g+1)).jsonl" \
         --model-prefix local/ | tee -a "$OUT/loop.log"
  PREV=""; [[ -n "$ADAPTER" ]] && PREV="--prev-adapter $ADAPTER"
  "$TRAIN_PY" cluster/train_lora.py --base "$BASE" --data "$OUT/data_gen$((g+1)).jsonl" \
         --out "$OUT/adapter_gen$((g+1))" $PREV $TRAIN_ARGS 2>&1 | grep -vE "it/s\]|examples/s\]" | tail -5 | tee -a "$OUT/loop.log"
  ADAPTER="$(cd "$OUT/adapter_gen$((g+1))" && pwd)"
done
python cluster/summarize.py "$OUT" | tee -a "$OUT/loop.log"
log "done"
