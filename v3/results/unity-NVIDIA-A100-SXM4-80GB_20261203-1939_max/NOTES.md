# unity-NVIDIA-A100-SXM4-80GB: max preset notes (2026-12-03)

**Machine:** URI Unity cluster, node `uri-gpu005` (partition `uri-gpu`, Slurm job 2685793), **1x NVIDIA A100 SXM4 80 GB** allocated (the node has 4), Intel Xeon Platinum 8352Y (64 cores, 2.2 GHz), 1081 GB RAM, Linux 6.8, Ollama 0.40.19, Python 3.12.3.

**Result:** all 13 models that ran are **usable**, every one 100% on the GPU. The biggest usable model is **llama3.3:70b** (24.8 tok/s). gpt-oss:120b and qwen3:235b were **skipped as "not installed"**, so 70B is a lower bound on this machine's limit, not the limit itself.

## Run
| Folder | What | Merged by `analyze.py`? |
|---|---|---|
| `unity-NVIDIA-A100-SXM4-80GB_20261203-1939_max` | Max preset, 15 prompts x 3 runs for each model that ran. Completed in 68.7 min. **No sweeps** (no `sweeps.csv`). | Yes |

The run log has no download step and no sweep section, which means the job was started with `--no-pull` and `--no-sweeps` (the script logs both steps whenever they run), probably to stay within storage or time limits. As a result, the two biggest models were never downloaded and the offload and context sweeps never ran. To finish the max preset (each model needs space under `$WORK/ollama-models` first: gpt-oss:120b is ~65 GB and qwen3:235b is ~142 GB):
`sbatch v3/unity/run_unity.sbatch --models gpt-oss:120b,qwen3:235b`

Only gpt-oss:120b can fit on one 80 GB card. qwen3:235b (~142 GB) will spill into system RAM on a 1-GPU job, unless the job asks for 2+ GPUs.

## Per-model results
| Model | In memory | On GPU | Gen tok/s | Stutter | Auto-match* | GPU W | GPU J / answer | Avg tokens out | GPU util | Runs |
|---|---|---|---|---|---|---|---|---|---|---|
| qwen3:0.6b | 0.9 GB | 100% | 357.2 | +0 ms | 0.82 | 170 | 372 | 1485 | 74% | 3 |
| qwen3:1.7b | 1.7 GB | 100% | 285.3 | +0 ms | 0.87 | 229 | 867 | 1337 | 79% | 3 |
| llama3.2:3b | 2.6 GB | 100% | 229.0 | +0 ms | 0.73 | 255 | 101 | 87 | 80% | 3 |
| qwen3:4b | 3.2 GB | 100% | 176.6 | +0 ms | 0.96 | 264 | 1506 | 1126 | 88% | 3 |
| gemma3:4b | 2.9 GB | 100% | 168.4 | +0 ms | 0.93 | 240 | 99 | 217 | 80% | 3 |
| qwen3:8b | 5.6 GB | 100% | 139.4 | +0 ms | 0.96 | 326 | 2251 | 1142 | 91% | 3 |
| gemma3:12b | 8.1 GB | 100% | 93.5 | +0 ms | 0.93 | 308 | 80 | 175 | 87% | 3 |
| qwen3:14b | 9.7 GB | 100% | 87.2 | +0 ms | 0.89 | 359 | 3620 | 1107 | 94% | 3 |
| gpt-oss:20b | 12.7 GB | 100% | 158.9 | +0 ms | 0.87 | 279 | 259 | 167 | 80% | 3 |
| gemma3:27b | 17.5 GB | 100% | 50.4 | +0 ms | 0.98 | 362 | 669 | 144 | 89% | 3 |
| qwen3:30b | 18.9 GB | 100% | 161.3 | +0 ms | 0.98 | 221 | 956 | 823 | 89% | 3 |
| qwen3:32b | 21.0 GB | 100% | 43.5 | +0 ms | 0.96 | 387 | 8108 | 1120 | 97% | 3 |
| llama3.3:70b | 43.5 GB | 100% | 24.8 | +0 ms | 0.73 | 433 | 297 | 84 | 96% | 3 |

\*Auto-match is the script's substring check, not the Claude grading. Treat it as a rough signal only (e.g. llama3.3:70b answered "twice" on the strawberry prompt and gave wrong final numbers on math-02).
GPU W and J / answer are medians over that model's 45 graded answers and count the GPU only (nvidia-smi), not the CPU or the rest of the node. Medians are low for models that often answer in a few tokens (gemma3, llama).
Peak RAM is 2-4% for every model (of 1081 GB), so that column is left out.

## Observations
1. **80 GB holds everything up to 70B with room to spare.** llama3.3:70b uses 43.5 GB and runs fully on the GPU at 24.8 tok/s, well above the 5 tok/s "sluggish" line. On the desktops it would not fit at all (RTX 5070 Ti 16 GB, RTX 3070 8 GB).
2. **For models that fit on a consumer card, the A100 is not faster.** From qwen3:8b to qwen3:14b it matches the RTX 5070 Ti within ±5% (139 vs 140, 93 vs 90, 87 vs 83 tok/s), and on models of 4B and below it is 6-33% *slower* (qwen3:0.6b: 357 vs 530). That happens even though its memory bandwidth (2039 GB/s) is 2.3x the 5070 Ti's (896 GB/s). See point 3.
3. **Bandwidth efficiency is low and rises with model size.** For the dense models, tok/s x weight size is: qwen3:8b 730 GB/s, gemma3:12b 760, qwen3:14b 810, gemma3:27b 880, qwen3:32b 880, llama3.3:70b 1050, i.e. only 36-52% of the A100's 2039 GB/s (the 5070 Ti reached 82-86% of its peak). The usual explanation is a fixed per-token cost that doesn't scale with bandwidth. At qwen3:8b a token takes 7.2 ms, of which only ~2.6 ms is reading the weights. Candidate causes (not tested): Ollama's per-token CPU work on a 2.2 GHz Xeon versus a 5+ GHz desktop CPU, a node shared with other jobs (CPU was at 39% before the benchmark started), and llama.cpp kernels tuned for consumer GPUs. The bigger the model, the less that fixed cost matters, which is where the A100 pulls ahead.
4. **MoE beats dense by a wide margin.** qwen3:30b (MoE, 161 tok/s) is 3.7x faster than qwen3:32b (dense, 43.5 tok/s) at about the same size in memory, and is the fastest model above 4B. gpt-oss:20b (159 tok/s) is faster than qwen3:8b. Each token reads only the active experts (~3B parameters).
5. **Prefill is slower than on the RTX 5070 Ti.** Steady-state prefill on ~4k-token prompts: ~17k tok/s for qwen3:0.6b, 14k for qwen3:1.7b, 9.9k for llama3.2:3b, 7.8k for qwen3:4b, 6.4k for qwen3:30b, 6.1k for gpt-oss:20b, 5.3k for gemma3:4b, 4.9k for qwen3:8b, 2.8k for qwen3:14b, 2.5k for gemma3:12b, 1.3k for gemma3:27b and qwen3:32b, and 580 for llama3.3:70b. That is 25-60% below the 5070 Ti on the same models (e.g. qwen3:0.6b 17k vs 41k, qwen3:8b 4.9k vs 6.8k). The exception is qwen3:30b, which spills off the 16 GB card and is ~1.6x faster here. Time to first token on a 4k prompt is under 1 s for every model up to 8B and for both MoE models, 1.5-1.6 s for 12-14B, 3.2-3.3 s for gemma3:27b and qwen3:32b, and 7.2 s for llama3.3:70b (14.5 s at 8k). Prefill is compute-bound, so this points at the software (kernel support for the A100's architecture) rather than the hardware. That's a hypothesis, not tested.
6. **Higher power, similar or higher energy per answer.** GPU power ranged from 170 W (qwen3:0.6b) to 433 W (llama3.3:70b) versus 74-238 W on the 5070 Ti. Since speeds are similar, energy per answer on the same model is similar or higher: qwen3:8b 2.25 vs 2.02 kJ, qwen3:14b 3.62 vs 3.11 kJ. qwen3:30b is the exception (0.96 vs 1.00 kJ), because here it runs fully on the GPU. The most expensive model was qwen3:32b at ~8.1 kJ per answer (long hidden thinking at only 43.5 tok/s). llama3.3:70b answers briefly (84 tokens) and costs only ~0.3 kJ.
7. **Runaway thinking with the larger token cap.** The max preset allows 8192 output tokens (standard: 4096). qwen3:0.6b still hit the cap on 4 of 45 answers (word-04 on all 3 runs, and reason-01 once), giving an empty answer. qwen3:1.7b never hit it, although its word-04 answers took up to 5,827 tokens and would have been cut off at the standard cap. Keep this in mind when comparing accuracy across presets: the smallest models get more room to finish here.
8. **The usability checks mean little on a cluster node.** RAM never passed 4% of 1 TB, swap never grew and stutter stayed at +0 ms. On a headless shared node, though, no user is there to feel lag, and the CPU load includes other people's jobs. Here "usable" effectively means "≥ 5 tok/s and loads".

## Compared with the desktops
| Model | A100 80 GB | rtx5070ti-desktop (RTX 5070 Ti 16 GB) | rtx3070-desktop (RTX 3070 8 GB) | A100 / 5070 Ti |
|---|---|---|---|---|
| qwen3:0.6b | 357 | 530 | 334 | 0.67x |
| qwen3:1.7b | 285 | 381 | 222 | 0.75x |
| llama3.2:3b | 229 | 243 | 159 | 0.94x |
| qwen3:4b | 177 | 217 | 117 | 0.81x |
| gemma3:4b | 168 | 194 | 116 | 0.87x |
| qwen3:8b | 139 | 140 | 73 | 1.00x |
| gemma3:12b | 94 | 91 | 12.5 (61% GPU) | 1.03x |
| qwen3:14b | 87 | 83 | 9.2 (62% GPU) | 1.05x |
| gpt-oss:20b | 159 | 167 | 29 (44% GPU) | 0.95x |
| qwen3:30b | 161 | 109 (76% GPU) | 31 (33% GPU) | 1.48x |
| gemma3:27b | 50 | not run (standard preset) | not run | — |
| qwen3:32b | 44 | not run | not run | — |
| llama3.3:70b | 25 | not run | not run | — |

The A100's advantage is **capacity, not speed**. Once a model fits fully in VRAM, a current consumer card matches or beats it at generation and prefill. The A100 wins when the model doesn't fit on the consumer card: qwen3:30b (1.5x the 5070 Ti, 5.2x the 3070) and anything from 27B up, which the desktops did not attempt.

## Notes on the run
- **Script bug: VRAM not detected on Linux.** `hardware.dedicated_vram_gb` is 0.0 in meta.json. On Linux, `llm_bench.py` gets VRAM only from `nvidia-smi --query-gpu=name,memory.total,memory.bandwidth,...`. The driver rejects `memory.bandwidth`, but it prints that error to stdout, so the output isn't empty and the fallback query without that field never runs. The desktops weren't affected because Windows reads VRAM another way. Effects here: the estimator assumed every model ran 0% on the GPU (see the plan in run.log), and the hardware summary has no VRAM. The measured results are unaffected: Ollama still put everything on the GPU and GPU power/utilisation were recorded. The fix is to also fall back when the output contains "not a valid field".
- The estimator predicted ~83 min including ~16 min of sweeps, i.e. ~67 min of model runs. The real run took 68.7 min without sweeps. Per-model corrections ranged from 0.34x (gpt-oss:20b) to 2.39x (qwen3:32b).
- `meta.json` lists all 4 A100s from `lspci`, but the job had one GPU (`SLURM_GPUS_ON_NODE=1`). GPU utilisation of 74-97% during generation confirms that the metered GPU was the one Ollama used.
- Idle baseline: CPU 39.1% (other jobs on the node), RAM 2.0% (21.7 GB in use), GPU 71.2 W at 0% utilisation, stutter p99 0.1 ms (Linux timer, much finer than Windows' ~21 ms).
- Same Ollama version (0.40.19) as rtx3070-desktop. rtx5070ti-desktop ran 0.40.16.
- Responses have not been graded by Claude yet (v3/README.md, "Combining results and grading").
