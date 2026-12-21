# v3 benchmark: same prompts, every model, every machine

Finds out **how different hardware runs small and large language models**: speed, memory,
power, whether the computer stays usable, and the **biggest model each machine can run well**.
Raw answers are graded for correctness and wasted effort afterwards, with any AI you like or by
hand (we used Claude Code).

## Run it on your machine (Windows, Mac, Linux)
**Shortcut:** open Ollama, then double-click `run_v3.bat` (Windows) or run `./run_v3.sh`
(Mac/Linux) in the repo folder. It does steps 2–4 for you and waits for a key press before the
full run. Options below can be added, e.g. `run_v3.bat --runs 1`.

1. Install [Ollama](https://ollama.com/download) and open it (it must be running).
2. Install Python 3.10+ and the two packages:
   ```bash
   pip install requests psutil
   ```
3. From this repo folder, check how long your machine will take (about 2 minutes, downloads ~2 GB of small models if missing):
   ```bash
   python v3/llm_bench.py --estimate
   ```
4. Run it (models download automatically after you confirm):
   ```bash
   python v3/llm_bench.py
   ```
   Leave the computer alone while it runs: the stutter/RAM checks measure the benchmark, not your browser.
   On a Mac you'll be asked for your password once (power readings need `sudo powermetrics`).
5. Your results are in the new folder `v3/results/<gpu name>_<date>_<preset>/` (named after your
   GPU, or `BENCH_MACHINE_NAME` if you set it). They stay on your computer. To grade them and
   compare with our machines, see [Grading and reports](#grading-and-reports) below.
   Each run gets its own folder, so repeated runs never overwrite each other.

Useful options:
| Option | What it does |
|---|---|
| `--preset lite\|standard\|max` | Override the automatic choice (see below) |
| `--time-budget 45` | Minutes to aim for; bigger models get shortened to fit |
| `--runs 1` | One run per prompt (fastest; use on slow / CPU-only machines) |
| `--models qwen3:4b,gemma3:4b` | Only these models |
| `--no-pull` | Never download; use what's installed |
| `--no-sweeps`, `--no-long` | Skip the GPU-offload / context sweeps, or the long-prompt test |
| `--yes` | Download without asking (batch jobs) |

Stop with **Ctrl+C** at any time; everything finished so far is saved.

## Presets and expected time
The preset is picked from your hardware unless you pass `--preset`.

| Preset | For | Models (tried smallest → largest) | Prompts × runs | Default budget |
|---|---|---|---|---|
| `lite` | laptops, Macs ≤ 16 GB, GPUs < 8 GB, CPU-only | qwen3 0.6b/1.7b/4b/8b, llama3.2:3b, gemma3:4b | 15 × 2 | 75 min |
| `standard` | 8–16 GB GPUs, Macs ≥ 32 GB | + gemma3:12b, qwen3:14b, gpt-oss:20b, qwen3:30b (MoE) | 15 × 3 | 150 min |
| `max` | 20 GB+ GPUs, Macs ≥ 64 GB, Unity | + gemma3:27b, qwen3:32b, llama3.3:70b, gpt-oss:120b, qwen3:235b | 15 × 3 | 360 min |

The four **qwen3 baseline models** run on every machine (we already have v1/v2 data for them).

Reference times from the built-in estimator (`--estimate` gives the number for *your* machine):

| Machine | Preset | Expected time | Largest model expected ≥ 5 tok/s |
|---|---|---|---|
| RTX 3050 Ti laptop 4 GB + 16 GB RAM *(measured)* | lite | ~60 min | qwen3:8b |
| Laptop, CPU-only or AMD/Intel integrated GPU, 16 GB | lite | ~2 h → use `--runs 1` (~1 h) | gemma3:4b |
| MacBook Air M2, 16 GB | lite | ~80 min | qwen3:8b |
| RTX 4060 laptop 8 GB + 16 GB RAM | standard | ~2.5 h | qwen3:30b (MoE) |
| MacBook Pro M3 Pro, 36 GB | standard | ~2.5 h | qwen3:30b (MoE) |
| RTX 5070 Ti 16 GB + 32 GB RAM | standard | ~75 min | qwen3:30b (MoE) |
| RTX 4090 24 GB + 64 GB RAM | max | ~3.5 h | gpt-oss:120b (MoE) |
| Unity A100 80 GB node | max | ~2.5 h | qwen3:235b (MoE) |

Except the first row these are **estimates** from memory bandwidth. Models that don't fit the time budget get a 5-prompt
"limit check" so the machine's limit is still found.

## What gets measured
For every answer (`responses.csv`, the raw datasheet):
- **Answer + hidden thinking** (full text; thinking in `thinking.jsonl`), tokens spent on each,
  whether it hit the token cap (runaway thinking)
- **Speed**: generation tok/s, prompt-processing tok/s, time to first token
- **Hardware use**: GB in memory, % of the model on the GPU, CPU %, RAM %, swap growth,
  GPU power/energy (NVIDIA) or CPU+GPU power (Apple Silicon)
- **Stutter**: how late a 10 ms timer fires while the model runs (p99 above the idle baseline),
  a proxy for lag the user would feel

Per model (`models.csv`): load time, verdict **usable / sluggish / unusable / failed** and why.
Once a model is unusable or fails, all bigger models are skipped: that's the machine's limit.

| Verdict | Any of |
|---|---|
| unusable | RAM ≥ 95%, swap grew ≥ 1 GB, stutter ≥ +100 ms, < 2 tok/s, or failed to load |
| sluggish | RAM ≥ 85%, swap grew ≥ 0.25 GB, stutter ≥ +33 ms, < 5 tok/s |

Also: long-prompt prefill speed vs. length (`prefill.csv`), and on the largest model that ran,
speed vs. layers on GPU and memory vs. context length (`sweeps.csv`).

Models run in their **default mode** (out-of-the-box experience): no temperature, seed or
thinking overrides on the graded prompts.

## Prompts
`v3/prompts.json`: 15 prompts with answer keys, easy → hard (arithmetic, word problems,
equations, logic, known LLM traps). The first 5 are the v1/v2 prompts, unchanged.

## Grading and reports
Grading is up to you: any AI, or by hand. We used Claude Code.

1. Put any result folders you want to compare in `v3/results/` (ours are already there).
2. ```bash
   python v3/analyze.py merge
   python v3/analyze.py to-grade
   ```
3. Fill in the empty `grade` cells of `v3/combined/to_grade.csv`, by hand or with an AI tool
   (we asked Claude Code: *"grade v3/combined/to_grade.csv"*). Each unique answer is graded once,
   and answers we already graded keep our grades. `grade` = correct / partial / wrong / no_answer,
   `verbosity` = concise / ok / verbose / runaway (optional).
4. ```bash
   python v3/check_grades.py
   python v3/analyze.py apply
   python v3/analyze.py report
   ```
   `check_grades.py` (optional, built-in prompts only) re-grades every graded answer with fixed rules (no AI) and writes the disagreements to
   `v3/combined/grade_check.csv`. Read each one and fill in `resolution`; if a grade was wrong, fix it in
   `to_grade.csv` and start its `review` note with "regraded" (or "judgment call" for a borderline grade
   you keep). Answers cut off at the token cap are `no_answer` unless a final answer is stated.
   → `v3/combined/report.md`: biggest functional model per machine, accuracy by difficulty,
   tokens / seconds / joules per correct answer, share of tokens wasted on wrong answers, and an
   **Anomalies** section (token-cap hits per machine and model, empty answers, reviewed grades, and the
   cross-check summary). Every answer's flags are in the `anomaly` column.

The graded comparison of all machines so far, with explanations, is in [RESULTS.md](RESULTS.md).

## Unity cluster
See [unity/README_unity.md](unity/README_unity.md).
