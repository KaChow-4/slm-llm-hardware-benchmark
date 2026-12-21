#!/usr/bin/env bash
# ELE548 v3 benchmark launcher (macOS / Linux). Usage: ./run_v3.sh  (extra args go to llm_bench.py)
set -e
cd "$(dirname "$0")"

if ! command -v ollama >/dev/null 2>&1; then
  echo "Ollama was not found. Install it from https://ollama.com/download, open it, then run this again."
  exit 1
fi
PY=$(command -v python3 || command -v python)

echo "=== Installing Python packages ==="
"$PY" -m pip install -r requirements.txt

echo; echo "=== Time estimate (about 2 minutes) ==="
"$PY" v3/llm_bench.py --estimate "$@"
echo
read -r -p "Press Enter to start the full v3 run (Ctrl+C to cancel). Leave the computer alone while it runs. "

"$PY" v3/llm_bench.py "$@"
echo; echo "=== Done. Results are in v3/results/ ==="
