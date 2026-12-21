# unity-NVIDIA-H100-80GB-HBM3: max preset notes (2026-12-03)

**Machine:** URI Unity cluster, node `uri-gpu012` (partition `uri-gpu`, Slurm job 2685794), **1x NVIDIA
H100 SXM5 80 GB (HBM3)** allocated (the node has 4), Intel Xeon Gold 6448Y (64 cores), 1081 GB RAM,
Linux 6.8, Ollama 0.40.19, Python 3.12.3.

**Result:** all 13 models that ran are **usable**, every one 100% on the GPU. It's the **fastest machine
so far on every model**. The biggest usable model is **llama3.3:70b** (40.2 tok/s). gpt-oss:120b and
qwen3:235b were **skipped as "not installed"**, so 70B is a lower bound on this machine's limit, as on
the A100.

## Run
| Folder | What | Merged by `analyze.py`? |
|---|---|---|
| `unity-NVIDIA-H100-80GB-HBM3_20261203-2054_max` | Max preset. 8 models got the full 15 prompts x 3 runs. **gemma3:12b, qwen3:14b, gemma3:27b, qwen3:32b and llama3.3:70b ran only as 5-prompt "limit checks"** (1 run) because of the estimator bugs below. Completed in 32.9 min. **No sweeps.** | Yes |

Same job setup as the A100 run (submitted right after it): no download step and no sweep section in
the log, which points to `--no-pull` and `--no-sweeps`.

**Why the big models got only 5 prompts:** this run predates the probe fix. The first probe read
qwen3:0.6b at **15.6 tok/s** (cold GPU; it really runs at 577). On top of that, the Linux VRAM detection
bug (see the A100 notes) reported 0 GB of VRAM, so the estimator assumed everything would run on the
CPU and predicted < 2 tok/s and ~480 min for the dense 12B+ models, which sends them to the limit check.
To get full data for them, rerun with the current `llm_bench.py`, which has the probe fix (the A100 run,
whose probe happened to be fine, ran every model in full):
`sbatch v3/unity/run_unity.sbatch --models gemma3:12b,qwen3:14b,gemma3:27b,qwen3:32b,llama3.3:70b`
(with the same GPU selection as this job).

## Per-model results
| Model | In memory | On GPU | Gen tok/s | Auto-match* | GPU W | GPU J / answer | Avg tokens out | GPU util | Cold load | Answers |
|---|---|---|---|---|---|---|---|---|---|---|
| qwen3:0.6b | 0.9 GB | 100% | 576.8 | 0.89 | 209 | 317 | 1002 | 69% | 4.6 s | 45 |
| qwen3:1.7b | 1.7 GB | 100% | 475.2 | 0.87 | 309 | 662 | 1235 | 76% | 4.9 s | 45 |
| llama3.2:3b | 2.6 GB | 100% | 382.3 | 0.67 | 333 | 62 | 73 | 73% | 17.5 s | 45 |
| qwen3:4b | 3.2 GB | 100% | 287.0 | 0.98 | 366 | 1363 | 1180 | 87% | 11.7 s | 45 |
| gemma3:4b | 2.9 GB | 100% | 271.6 | 0.93 | 324 | 82 | 240 | 82% | 26.6 s | 45 |
| qwen3:8b | 5.6 GB | 100% | 230.7 | 0.93 | 462 | 1918 | 1101 | 88% | 22.0 s | 45 |
| gemma3:12b | 8.1 GB | 100% | 149.7 | 1.00 | 322 | 81 | 98 | 73% | 28.0 s | 5 (limit check) |
| qwen3:14b | 9.7 GB | 100% | 145.9 | 0.80 | 492 | 2195 | 886 | 90% | 37.0 s | 5 (limit check) |
| gpt-oss:20b | 12.7 GB | 100% | 264.7 | 0.87 | 371 | 210 | 160 | 79% | 48.9 s | 45 |
| gemma3:27b | 17.5 GB | 100% | 83.7 | 1.00 | 458 | 150 | 117 | 62% | 57.6 s | 5 (limit check) |
| qwen3:30b | 18.9 GB | 100% | 266.1 | 0.98 | 309 | 865 | 829 | 88% | 52.9 s | 45 |
| qwen3:32b | 21.0 GB | 100% | 72.2 | 1.00 | 557 | 6282 | 883 | 95% | 58.3 s | 5 (limit check) |
| llama3.3:70b | 43.5 GB | 100% | 40.2 | 0.80 | 569 | 1443 | 125 | 95% | 229.9 s | 5 (limit check) |

\*Auto-match is the script's substring check, not the Claude grading; treat it as a rough signal only.
GPU W and J / answer are medians and count the GPU only (nvidia-smi), not the CPU or the rest of the
node. RAM never passed 4% (of 1081 GB), swap never grew and stutter stayed under +1.1 ms, so those
columns are left out. No answer hit the 8192-token cap.

## Observations
1. **The H100 is a uniform ~1.65x faster than the A100.** On all 13 models the ratio is 1.60-1.68x,
   from qwen3:0.6b (577 vs 357 tok/s) to llama3.3:70b (40.2 vs 24.8). That is the HBM bandwidth ratio
   (3.35 / 2.04 TB/s = 1.64x). Decode stays bandwidth-bound even on these cards.
2. **The same low bandwidth efficiency as the A100.** tok/s x weight size: qwen3:8b ~1.2 TB/s, qwen3:32b
   ~1.45, llama3.3:70b ~1.73 TB/s, i.e. 36-52% of the H100's 3.35 TB/s, the same fraction as the A100.
   Because the ratio to the A100 doesn't change with model size, the gap from peak doesn't look like a
   fixed per-token CPU cost (that would hurt the small models more). It looks more like the inference
   kernels reaching only about half of HBM bandwidth at batch size 1. This is a hypothesis, not tested.
   The L40S (GDDR6) reaches 74-88% of its peak.
3. **MoE is the sweet spot.** qwen3:30b (MoE, 266 tok/s) and gpt-oss:20b (265 tok/s) are as fast as
   qwen3:4b, and 3.7x faster than dense qwen3:32b (72 tok/s) at a similar size in memory.
4. **Energy per answer is lower than the A100 for the same model.** The H100 draws more power
   (209-569 W vs 170-433 W) but finishes sooner: qwen3:8b 1.92 kJ vs 2.25 kJ, qwen3:32b 6.3 vs 8.1 kJ,
   qwen3:30b 0.87 vs 0.96 kJ. The 5-answer models are rough (e.g. llama3.3:70b's median of 1.4 kJ comes
   from only 5 answers with longer replies than the A100's 45).
5. **Prefill is 1.4-1.9x the A100** (1.9x from 8B up) but not much better than the L40S. On ~4-8k-token prompts:
   qwen3:0.6b ~24k tok/s, gpt-oss:20b 11-13k, qwen3:30b ~11k, qwen3:8b ~9.1k, gemma3:12b 4.7-5.5k,
   qwen3:14b ~5.1k, gemma3:27b 2.4-2.7k, qwen3:32b ~2.4k, llama3.3:70b ~1.1k. Time to first token at
   8k: 0.9 s for qwen3:8b, 3.5 s for qwen3:32b, 7.5 s for llama3.3:70b (A100: 14.5 s). The L40S matches
   these numbers up to 32B, so prefill isn't getting the H100's much larger compute advantage.
6. **Cold loads are slow.** llama3.3:70b took 230 s to load (120 s on the L40S), and the small models
   took 5-27 s. Load time depends on the shared `/work` filesystem, not the GPU.
7. **The usability checks mean little here**, as on the A100: no user is at the node, and RAM, swap and
   stutter never moved. "Usable" here just means it loaded and ran at ≥ 5 tok/s.

## Compared with the other machines (gen tok/s)
| Model | H100 80 GB | A100 80 GB | L40S 48 GB | rtx5070ti-desktop (RTX 5070 Ti 16 GB) | H100 / A100 |
|---|---|---|---|---|---|
| qwen3:0.6b | 577 | 357 | 515 | 530 | 1.62x |
| qwen3:1.7b | 475 | 285 | 349 | 381 | 1.67x |
| llama3.2:3b | 382 | 229 | 258 | 243 | 1.67x |
| qwen3:4b | 287 | 177 | 200 | 217 | 1.62x |
| gemma3:4b | 272 | 168 | 192 | 194 | 1.62x |
| qwen3:8b | 231 | 139 | 122 | 140 | 1.66x |
| gemma3:12b | 150 | 94 | 80 | 91 | 1.60x |
| qwen3:14b | 146 | 87 | 72 | 83 | 1.68x |
| gpt-oss:20b | 265 | 159 | 153 | 167 | 1.67x |
| gemma3:27b | 84 | 50 | 40 | not run | 1.66x |
| qwen3:30b | 266 | 161 | 211 | 109 (76% GPU) | 1.65x |
| qwen3:32b | 72 | 44 | 34 | not run | 1.66x |
| llama3.3:70b | 40 | 25 | 18 | not run | 1.62x |

Unlike the A100, the H100 beats the RTX 5070 Ti on every model: 1.1-1.8x on models that fit both
cards, and 2.4x on qwen3:30b, which spills off the 16 GB card. It's the only Unity GPU so far that
is faster as well as bigger.

## Notes on the run
- **Script bug (Linux VRAM detection, also on the A100):** `hardware.dedicated_vram_gb` is 0.0, since
  `nvidia-smi` rejects the `memory.bandwidth` field and the fallback query never runs. Only the estimate
  is affected (and through it, the limit-check decisions above). The measurements are fine.
- `meta.json` lists all 4 H100s from `lspci`, but the job had one GPU (`SLURM_GPUS_ON_NODE=1`).
- Auto-match misses on eq-02 / eq-03 (all qwen3 models and gpt-oss:20b) are mostly correct answers in
  a format the substring check doesn't accept (`x = 7 and y = 3`, `x = 2 or x = 3`). gemma3:4b's 3
  math-02 misses are real (it answers 19 instead of 33). llama3.2:3b's trap-01 and math-02 misses look real.
- Idle baseline: CPU 5.1%, RAM 2.3% (24.6 GB in use by the node), GPU 71.9 W at 0% utilisation,
  stutter p99 0.1 ms.
- Responses have not been graded by Claude yet (v3/README.md, "Combining results and grading").
