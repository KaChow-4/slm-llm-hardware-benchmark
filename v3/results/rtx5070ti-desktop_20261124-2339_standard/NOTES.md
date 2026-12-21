# rtx5070ti-desktop: standard preset notes (2026-11-24)

**Machine:** AMD Ryzen 7 9800X3D (8C/16T), 32 GB RAM, NVIDIA RTX 5070 Ti 16 GB (plus the CPU's Radeon iGPU, unused), Windows 11 (build 26300), Ollama 0.40.16, Python 3.15.2.

**Result:** all 10 standard-preset models are **usable**; the biggest usable model is **qwen3:30b** (MoE). Every model ran the full 15 prompts x 3 runs.

## Run
| Folder | What | Merged by `analyze.py`? |
|---|---|---|
| `rtx5070ti-desktop_20261124-2339_standard` | Full standard preset, no flags. Completed in 75.4 min including ~56 GB of downloads (6 new models); the model runs themselves add up to ~60 min. Has sweeps. | Yes |

## Per-model results
| Model | In memory | On GPU | Gen tok/s | Peak RAM | Stutter | Auto-match* | GPU W | GPU J / answer | Avg tokens out | Runs |
|---|---|---|---|---|---|---|---|---|---|---|
| qwen3:0.6b | 0.9 GB | 100% | 530.1 | 68% | +0 ms | 0.73 | 90 | 335 | 1285 | 3 |
| qwen3:1.7b | 1.7 GB | 100% | 381.2 | 71% | +0 ms | 0.84 | 143 | 700 | 1360 | 3 |
| llama3.2:3b | 2.6 GB | 100% | 242.5 | 53% | +0 ms | 0.76 | 74 | 160 | 71 | 3 |
| qwen3:4b | 3.2 GB | 100% | 217.4 | 73% | +0 ms | 0.91 | 181 | 1236 | 1147 | 3 |
| gemma3:4b | 2.9 GB | 100% | 194.4 | 56% | +0 ms | 0.93 | 103 | 263 | 214 | 3 |
| qwen3:8b | 5.6 GB | 100% | 140.0 | 73% | +0 ms | 0.91 | 217 | 2018 | 1090 | 3 |
| gemma3:12b | 8.1 GB | 100% | 90.5 | 66% | +0 ms | 0.91 | 120 | 297 | 205 | 3 |
| qwen3:14b | 9.7 GB | 100% | 83.0 | 76% | +0 ms | 0.89 | 238 | 3111 | 1073 | 3 |
| gpt-oss:20b | 12.7 GB | 100% | 166.8 | 56% | +0 ms | 0.87 | 102 | 286 | 179 | 3 |
| qwen3:30b | 19.2 GB | 76% | 108.8 | 79% | +0 ms | 0.98 | 103 | 1004 | 866 | 3 |

\*Auto-match is the script's substring check, not the Claude grading; treat it as a rough signal only. A first pass over the answers already found false positives (e.g. a final answer of 500 minutes on `word-04` counted as a match because "5" appears in it).
GPU W and J / answer are medians over that model's 45 graded answers and count the GPU only (nvidia-smi), not CPU or the rest of the system.

## Observations
1. **16 GB of VRAM holds every standard model except qwen3:30b.** Everything up to gpt-oss:20b (12.7 GB) runs 100% on the GPU. qwen3:30b (19.2 GB) is the only model that spills, and Ollama still keeps 76% on the GPU.
2. **Dense models are limited by memory bandwidth.** For the fully on-GPU dense models, tok/s x weight size is nearly constant: qwen3:8b 140 x 5.2 GB = 730 GB/s, gemma3:12b 90 x 8.2 GB = 740 GB/s, qwen3:14b 83 x 9.3 GB = 770 GB/s, i.e. ~82-86% of the card's 896 GB/s. The smallest models (0.6b, 1.7b) fall below that line because fixed per-token overhead dominates.
3. **MoE models beat bigger-looking dense models.** gpt-oss:20b (167 tok/s) is faster than qwen3:8b (140), and qwen3:30b (109 tok/s, with 24% of its weights in system RAM) is faster than qwen3:14b (83), because each token reads only the active experts (about 3-4B parameters).
4. **Forcing qwen3:30b fully onto the GPU makes it much slower.** Offload sweep (num_gpu = layers on GPU, of 48): 0 -> 27 tok/s, 12 -> 33, 24 -> 49, 36 -> 82, Ollama default (~76%) -> 109-112, 48 -> **16.9 tok/s**. At num_gpu=48 the card's memory peaks at 15.3 GB with 74% GPU utilisation, which points to the Windows driver spilling into shared system memory over PCIe. Ollama's default split was the fastest configuration tested.
5. **Context length costs speed on qwen3:30b.** num_ctx 2048: 112 tok/s, 77% on GPU; 8192: 101 tok/s, 74%; 32768: 79 tok/s, 22.1 GB in memory, 66% on GPU (the KV cache pushes more layers off the card). RAM peaked at 67% in the 32k test.
6. **Prefill** (steady state, ~4k-token prompts): ~41k tok/s for qwen3:0.6b, 24k for qwen3:1.7b, 15k for llama3.2:3b, 11-12k for the 4B models, 9.8k for gpt-oss:20b, 6.8k for qwen3:8b, 4.1k for qwen3:30b and ~3.7k for gemma3:12b and qwen3:14b. Time to first token on a 4k prompt is under 0.4 s up to 4B, 0.6 s for qwen3:8b and about 1.0-1.1 s for 12b / 14b / 30b. The first long prompt after each model load is slower (2-15 s to first token, cold start) and is not included above.
7. **Thinking dominates energy per answer.** qwen3:14b spends ~3.1 kJ of GPU energy per answer versus ~0.3 kJ for gemma3:12b at a similar size, because it writes ~1,070 tokens per answer (mostly hidden thinking) against ~200. gpt-oss:20b, which thinks briefly, uses ~0.29 kJ. GPU power ranged from ~74 W (llama3.2:3b) to ~238 W (qwen3:14b).
8. **Runaway thinking on the smallest models.** qwen3:0.6b hit the 4096-token cap on 5 answers and qwen3:1.7b on 3, returning an empty answer; no model from 3B up hit the cap.
9. **The computer stayed responsive** throughout: stutter was +0 ms over idle for every model, and swap never grew. Peak RAM was 79% (qwen3:30b), under the 85% sluggish threshold.

## Compared with rtx3070-desktop (RTX 3070 8 GB, i7-10700K, 32 GB)
| Model | rtx5070ti-desktop (RTX 5070 Ti 16 GB) | rtx3070-desktop (RTX 3070 8 GB) | Ratio | GPU J / answer (pc1 vs pc2) |
|---|---|---|---|---|
| qwen3:4b | 217 | 117 | 1.9x | 1236 vs 1933 |
| gemma3:4b | 194 | 116 | 1.7x | 263 vs 238 |
| qwen3:8b | 140 | 73 | 1.9x | 2018 vs 3091 |
| gemma3:12b | 90 (100% GPU) | 12.5 (61% GPU) | 7.3x | 297 vs 225* |
| qwen3:14b | 83 (100% GPU) | 9.2 (62% GPU) | 9.1x | 3111 vs 6026* |
| gpt-oss:20b | 167 (100% GPU) | 29 (44% GPU) | 5.8x | 286 vs 441* |
| qwen3:30b | 109 (76% GPU) | 31 (33% GPU) | 3.5x | 1004 vs 1629* |

When both cards hold the whole model the 5070 Ti is ~1.7-1.9x faster, roughly the memory-bandwidth ratio (896 vs 448 GB/s). Once a model fits in 16 GB but not 8 GB the gap grows to 6-9x, so VRAM capacity matters more than GPU generation for 12-20B models. The 5070 Ti also uses less GPU energy per answer on the thinking models (it finishes sooner).
\*The 3070's figures for partly offloaded models undercount energy, since part of the work runs on the CPU, which isn't metered.

## Notes on the run
- The estimator predicted ~58 min (probe: qwen3:0.6b 514 tok/s, qwen3:1.7b 366 tok/s). The real run took 75.4 min including ~56 GB of downloads; per-model times add up to ~60 min plus sweeps. The small thinking models took ~2x their estimate (they wrote more tokens than the estimator assumes), and the two MoE models took ~0.7x.
- Idle baseline: CPU 6.1%, RAM 56.7% (~19 GB already in use by other programs), GPU 20.9 W. So the peak-RAM column includes ~19 GB that isn't Ollama's; the models themselves added at most ~8 GB. The low idle GPU power confirms nothing else was using the GPU. An earlier v2 test on this PC was skewed by GPU use elsewhere (~90 W idle) and was discarded.
- Idle stutter p99 is 21.2 ms (Windows timer resolution), so the stutter column is reported relative to that baseline.
- `nvidia-smi` rejects the `memory.bandwidth` query field (logged in meta.json, harmless).
- Ollama 0.40.16 here vs 0.40.19 on rtx3070-desktop; worth keeping in mind for small speed differences.
- Responses have not been graded by Claude yet (v3/README.md, "Combining results and grading").
