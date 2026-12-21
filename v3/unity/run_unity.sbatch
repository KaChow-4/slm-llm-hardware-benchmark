#!/bin/bash
# ELE548 benchmark on the Unity cluster (Slurm). Submit from the repo folder:
#     sbatch v3/unity/run_unity.sbatch
# Check it:   squeue --me        Output log:  unity/logs/bench-<jobid>.out
#
# EDIT THESE before the first run (see unity/README_unity.md):
#   - PI_GROUP: your PI group's name (run `groups` on Unity; it looks like pi_<name>)
#   - partition / GPU type lines below
#
#SBATCH --job-name=ele548-bench
#SBATCH --partition=gpu-preempt          # or "gpu"; preempt queues start sooner but can be interrupted
#SBATCH --gpus=1
#SBATCH --constraint=a100                # pick a GPU type; remove this line to take any GPU
#SBATCH --cpus-per-task=16
#SBATCH --mem=128G                       # system RAM; 70B+ models need lots of it
#SBATCH --time=08:00:00
#SBATCH --output=v3/unity/logs/bench-%j.out

set -euo pipefail
PI_GROUP="${PI_GROUP:-pi_CHANGEME}"

# Big model files go in the PI work space, not $HOME (small quota)
WORK="/work/${PI_GROUP}/${USER}"
export OLLAMA_MODELS="${WORK}/ollama-models"
export OLLAMA_HOST="127.0.0.1:$((11434 + SLURM_JOB_ID % 1000))"   # own port: nodes can be shared
export BENCH_MACHINE_NAME="unity-$(nvidia-smi --query-gpu=name --format=csv,noheader | head -1 | tr ' ' '-')"
mkdir -p "$OLLAMA_MODELS" "${WORK}/bin" v3/unity/logs

# 1) Ollama, installed once into your work folder (no sudo needed)
if [ ! -x "${WORK}/bin/ollama/bin/ollama" ]; then
  echo "Installing Ollama into ${WORK}/bin/ollama ..."
  mkdir -p "${WORK}/bin/ollama"
  cd "${WORK}/bin/ollama"
  if curl -fL -o ollama.tar.zst https://ollama.com/download/ollama-linux-amd64.tar.zst; then
    tar --use-compress-program=unzstd -xf ollama.tar.zst && rm ollama.tar.zst
  else
    curl -fL -o ollama.tgz https://ollama.com/download/ollama-linux-amd64.tgz
    tar -xzf ollama.tgz && rm ollama.tgz
  fi
  cd - >/dev/null
fi
OLLAMA="${WORK}/bin/ollama/bin/ollama"

# 2) Python env with the two dependencies
module load python/3.12 2>/dev/null || module load python 2>/dev/null || true
if [ ! -d "${WORK}/ele548-venv" ]; then
  python3 -m venv "${WORK}/ele548-venv"
  "${WORK}/ele548-venv/bin/pip" install -q requests psutil
fi
PY="${WORK}/ele548-venv/bin/python"

# 3) Start the Ollama server for this job and wait until it answers
"$OLLAMA" serve > "v3/unity/logs/ollama-${SLURM_JOB_ID}.log" 2>&1 &
OLLAMA_PID=$!
trap 'kill $OLLAMA_PID 2>/dev/null' EXIT
for i in $(seq 1 60); do
  curl -sf "http://${OLLAMA_HOST}/api/version" >/dev/null && break
  sleep 2
done

nvidia-smi
# 4) Run the benchmark. --yes downloads models without asking (batch job).
#    Add e.g. --models qwen3:32b,llama3.3:70b to run only some.
"$PY" v3/llm_bench.py --preset max --yes --time-budget 420 "$@"
