# unity-NVIDIA-L40S: max preset notes (2026-12-03)

**Machine:** URI Unity cluster, node `uri-gpu010` (partition `uri-gpu`, Slurm job 2685795), **1x NVIDIA
L40S 48 GB (GDDR6)** allocated (the node has 4), Intel Xeon Gold 6526Y (32 cores), 541 GB RAM, Linux 6.8,
Ollama 0.40.19, Python 3.12.3.

**Result:** all 13 models that ran are **usable** and 100% on the GPU for the graded prompts. The
biggest usable model is **llama3.3:70b** (17.6 tok/s), which uses 43.5 of the 48 GB.
gpt-oss:120b (~65 GB) wouldn't fit on one L40S anyway, and it and qwen3:235b were **skipped as "not
installed"**. So 70B is effectively this card's limit for a single GPU, not just a lower bound.

## Run
| Folder | What | Merged by `analyze.py`? |
|---|---|---|
| `unity-NVIDIA-L40S_20261203-2121_max` | Max preset. 8 models got the full 15 prompts x 3 runs. **gemma3:12b, qwen3:14b, gemma3:27b, qwen3:32b and llama3.3:70b ran only as 5-prompt "limit checks"** (1 run) because of the estimator bugs below. Completed in 43.3 min. **No sweeps.** | Yes |

Same job setup as the A100 and H100 runs (submitted together): no download step and no sweep section
in the log, which points to `--no-pull` and `--no-sweeps`.

**Why the big models got only 5 prompts:** this run predates the probe fix. The first probe read
qwen3:0.6b at **14.1 tok/s** (cold GPU; it really runs at 515). The Linux VRAM detection bug also
reported 0 GB of VRAM, so the estimator predicted < 2 tok/s and ~485 min for the dense 12B+ models and
put them in the limit check. Rerun with the current `llm_bench.py` (probe fixed) to get full data:
`sbatch v3/unity/run_unity.sbatch --models gemma3:12b,qwen3:14b,gemma3:27b,qwen3:32b,llama3.3:70b`
(with the same GPU selection as this job).

## Per-model results
| Model | In memory | On GPU | Gen tok/s | Auto-match* | GPU W | GPU J / answer | Avg tokens out | GPU util | Hit cap | Answers |
|---|---|---|---|---|---|---|---|---|---|---|
| qwen3:0.6b | 0.9 GB | 100% | 514.9 | 0.71 | 183 | 314 | 1322 | 78% | 2/45 | 45 |
| qwen3:1.7b | 1.7 GB | 100% | 349.1 | 0.89 | 254 | 693 | 1210 | 84% | 0/45 | 45 |
| llama3.2:3b | 2.6 GB | 100% | 258.1 | 0.64 | 268 | 77 | 73 | 84% | 0/45 | 45 |
| qwen3:4b | 3.2 GB | 100% | 199.8 | 0.98 | 289 | 1582 | 1134 | 91% | 0/45 | 45 |
| gemma3:4b | 2.9 GB | 100% | 191.7 | 0.93 | 249 | 79 | 217 | 87% | 0/45 | 45 |
| qwen3:8b | 5.6 GB | 100% | 122.1 | 0.96 | 307 | 2411 | 1086 | 94% | 0/45 | 45 |
| gemma3:12b | 8.1 GB | 100% | 80.3 | 1.00 | 260 | 85 | 113 | 69% | 0/5 | 5 (limit check) |
| qwen3:14b | 9.7 GB | 100% | 72.1 | 0.80 | 302 | 3373 | 919 | 96% | 0/5 | 5 (limit check) |
| gpt-oss:20b | 12.7 GB | 100% | 152.9 | 0.87 | 259 | 249 | 155 | 87% | 0/45 | 45 |
| gemma3:27b | 17.5 GB | 100% | 39.5 | 1.00 | 285 | 356 | 98 | 88% | 0/5 | 5 (limit check) |
| qwen3:30b | 18.9 GB | 100% | 211.0 | 0.98 | 246 | 834 | 780 | 90% | 0/45 | 45 |
| qwen3:32b | 21.0 GB | 100% | 33.6 | 1.00 | 322 | 6954 | 983 | 99% | 0/5 | 5 (limit check) |
| llama3.3:70b | 43.5 GB | 100% | 17.6 | 0.60 | 313 | 952 | 101 | 94% | 0/5 | 5 (limit check) |

\*Auto-match is the script's substring check, not the Claude grading; treat it as a rough signal only.
GPU W and J / answer are medians and count the GPU only (nvidia-smi), not the CPU or the rest of the
node. RAM stayed at 25-28% (most of it other jobs on the node), swap never grew and stutter stayed
under +0.2 ms, so those columns are left out. "Hit cap" = answers that used all 8192 tokens.

## Observations
1. **The L40S behaves like a big consumer card.** It's the same AD102 chip as the RTX 4090, with GDDR6
   at 864 GB/s, and it uses that bandwidth like the desktop cards do. tok/s x weight size: qwen3:8b ~640
   GB/s, qwen3:14b ~670, gemma3:27b and qwen3:32b ~670-680, llama3.3:70b ~760 GB/s, i.e. **74-88% of
   peak**, compared with 36-52% on the A100 and H100 (HBM). Its speeds sit close to the RTX 5070 Ti
   (896 GB/s), at 0.87-1.06x on the models both ran fully on the GPU.
2. **It's faster than the A100 on small models and slower on big dense ones.** It's 1.1-1.4x faster up
   to 4B (qwen3:0.6b 515 vs 357 tok/s), and 0.71-0.88x on the dense models from 8B up (llama3.3:70b 17.6
   vs 24.8). The A100's 2.4x bandwidth only shows once the weights are large; on small models its low
   efficiency dominates. The MoE models land in between: gpt-oss:20b 0.96x, qwen3:30b 1.31x.
3. **48 GB is just enough for 70B.** llama3.3:70b uses 43.5 GB at the default context and runs 100% on
   the GPU, at 17.6 tok/s, well above the 5 tok/s line. In the long-prompt test at num_ctx 16384 the
   extra KV cache pushed it to **95% on the GPU**, and prefill dropped to ~610-730 tok/s (time to first
   token 5.7 s at 4k, 11-13 s at 8k). So a 70B model plus long context is right at this card's limit.
4. **MoE again.** qwen3:30b (MoE, 211 tok/s) is the fastest model above 4B, 6.3x faster than dense
   qwen3:32b (33.6 tok/s) at a similar size in memory. That's a bigger gap than on the HBM cards,
   because the dense models suffer most from the lower bandwidth.
5. **Prefill matches the H100 up to 32B.** On ~4-8k-token prompts: qwen3:0.6b ~26-39k tok/s,
   qwen3:1.7b ~26-31k, llama3.2:3b ~18k, qwen3:4b ~13.5k, gemma3:4b 9-15k, gpt-oss:20b 11-12k, qwen3:30b
   ~11.5k, qwen3:8b ~9.3k, qwen3:14b ~5.2k, gemma3:12b 4.6-5.6k, gemma3:27b 2.4-2.8k, qwen3:32b ~2.2k.
   That's about 2x the A100 and on par with the H100, so the Ada tensor cores seem well supported by
   the prefill kernels.
6. **Energy per answer is the highest of the three Unity GPUs** for the long-thinking models: qwen3:8b
   2.41 kJ (A100 2.25, H100 1.92), qwen3:4b 1.58 kJ. It draws less power (183-322 W, 350 W TDP) but
   decodes more slowly. Short-answer models cost about the same everywhere (~80 J for
   gemma3:4b / llama3.2:3b).
7. **Thinking cap:** qwen3:0.6b still hit the 8192-token cap on 2/45 answers (word-01, word-04). No other
   model did.

## Compared with the other machines (gen tok/s)
| Model | L40S 48 GB | A100 80 GB | H100 80 GB | rtx5070ti-desktop (RTX 5070 Ti 16 GB) | L40S / A100 |
|---|---|---|---|---|---|
| qwen3:0.6b | 515 | 357 | 577 | 530 | 1.44x |
| qwen3:1.7b | 349 | 285 | 475 | 381 | 1.22x |
| llama3.2:3b | 258 | 229 | 382 | 243 | 1.13x |
| qwen3:4b | 200 | 177 | 287 | 217 | 1.13x |
| gemma3:4b | 192 | 168 | 272 | 194 | 1.14x |
| qwen3:8b | 122 | 139 | 231 | 140 | 0.88x |
| gemma3:12b | 80 | 94 | 150 | 91 | 0.86x |
| qwen3:14b | 72 | 87 | 146 | 83 | 0.83x |
| gpt-oss:20b | 153 | 159 | 265 | 167 | 0.96x |
| gemma3:27b | 40 | 50 | 84 | not run | 0.78x |
| qwen3:30b | 211 | 161 | 266 | 109 (76% GPU) | 1.31x |
| qwen3:32b | 34 | 44 | 72 | not run | 0.77x |
| llama3.3:70b | 18 | 25 | 40 | not run | 0.71x |

For models up to ~14B the L40S is roughly an RTX 5070 Ti. What its 48 GB buys is room for
27B-70B models that a 16 GB consumer card can't hold.

## Notes on the run
- **Script bug (Linux VRAM detection, also on the A100 and H100):** `hardware.dedicated_vram_gb` is 0.0,
  since `nvidia-smi` rejects the `memory.bandwidth` field and the fallback query never runs. Only the
  estimate (and the limit-check decisions above) is affected. The measurements are fine.
- `meta.json` lists all 4 L40S from `lspci`, but the job had one GPU (`SLURM_GPUS_ON_NODE=1`).
- Auto-match misses on eq-02 / eq-03 (qwen3 models, gpt-oss:20b, llama3.3:70b) are mostly correct
  answers in a format the substring check doesn't accept. Real misses include gemma3:4b on math-02 (19
  instead of 33) and llama3.3:70b and llama3.2:3b on logic-02 (the "r"s in strawberry). qwen3:0.6b
  also missed fact-01 and cs-01 once each.
- Idle baseline: CPU 17.5% and RAM 26.7% (144 GB in use by other jobs on the node), GPU 39.1 W at 0%
  utilisation, stutter p99 0.1 ms.
- Responses have not been graded by Claude yet (v3/README.md, "Combining results and grading").
