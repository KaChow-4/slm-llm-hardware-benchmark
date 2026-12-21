# RX 9070 XT 16 GB PC: standard preset notes (2026-12-07)

**Machine:** desktop, AMD Ryzen 7 7800X3D (8C/16T), 32 GB RAM, **AMD Radeon RX 9070 XT 16 GB**,
Windows 11, Ollama 0.40.21, Python 3.12.10. The machine name in the CSVs and `meta.json` is
`rx9070xt-desktop` (the folder was renamed by hand), so `analyze.py merge` will list it under that name.

**Result:** 9 of 10 models are **usable**, and **qwen3:30b is unusable** (RAM 95%) even though
Ollama reports it 99% on the GPU. The biggest usable model is **gpt-oss:20b** (MoE, 120 tok/s).
The biggest dense usable model is **qwen3:14b** (60 tok/s).

## Run
| Folder | What | Merged by `analyze.py`? |
|---|---|---|
| `rx9070xt-desktop_20261207-2255_standard` | Full standard preset, 15 prompts x 3 runs for every model. Took 92.8 min including ~65 GB of downloads (estimate 60 min). Has offload and context sweeps on qwen3:30b. | Yes |

## Per-model results
| Model | In memory | On GPU | Gen tok/s | Peak RAM | Stutter | Auto-match* | Avg tokens out | Thinking share | Hit cap | Runs |
|---|---|---|---|---|---|---|---|---|---|---|
| qwen3:0.6b | 0.9 GB | 100% | 346.4 | 49% | +14 ms | 0.69 | 1139 | 91% | 3/45 | 3 |
| qwen3:1.7b | 1.7 GB | 100% | 256.6 | 54% | +14 ms | 0.80 | 1318 | 86% | 2/45 | 3 |
| llama3.2:3b | 2.6 GB | 100% | 202.8 | 38% | +12 ms | 0.71 | 72 | 0% | 0/45 | 3 |
| qwen3:4b | 3.2 GB | 100% | 155.6 | 66% | +14 ms | 0.98 | 1155 | 85% | 0/45 | 3 |
| gemma3:4b | 2.9 GB | 100% | 156.2 | 48% | +14 ms | 0.93 | 236 | 0% | 0/45 | 3 |
| qwen3:8b | 5.6 GB | 100% | 100.4 | 68% | +14 ms | 0.91 | 1047 | 85% | 0/45 | 3 |
| gemma3:12b | 8.1 GB | 100% | 70.2 | 64% | +13 ms | 0.93 | 185 | 0% | 0/45 | 3 |
| qwen3:14b | 9.7 GB | 100% | 59.5 | 79% | +14 ms | 0.93 | 1033 | 86% | 0/45 | 3 |
| gpt-oss:20b | 12.7 GB | 100% | 119.6 | 68% | +14 ms | 0.87 | 159 | 68% | 0/45 | 3 |
| qwen3:30b | 16.0 GB | 99% | 55.9 | **95%** | +14 ms | 1.00 | 832 | 79% | 0/45 | 3 |

\*Auto-match is the script's substring check, not the Claude grading; treat it as a rough signal only.
No GPU power or energy: the script reads power only from `nvidia-smi` (NVIDIA) and `powermetrics`
(Mac), so AMD GPUs on Windows get none. "Hit cap" = answers that used the whole 4096-token budget.

## Observations
1. **Speed tracks memory bandwidth almost exactly.** On the 9 models that fit in VRAM, the 9070 XT
   runs at **0.65-0.83x the RTX 5070 Ti** (median ~0.72x). Their bandwidth ratio is 640 / 896 GB/s =
   0.71x. tok/s x weight size: qwen3:8b ~520 GB/s, qwen3:14b ~555, gemma3:12b ~570, i.e. 81-89% of
   the card's 640 GB/s, as efficient as the NVIDIA desktop cards. On Ollama 0.40.21 under Windows,
   AMD is not a handicap for decode.
2. **16 GB holds everything up to 20B.** qwen3:14b (9.7 GB) and gpt-oss:20b (12.7 GB) run fully on
   the GPU. Compare the RTX 3070 8 GB, where the same models were 44-62% on the GPU and 3-6x slower.
3. **qwen3:30b fits on paper and breaks the machine anyway.** Ollama put 15.8 GB of 16.0 GB on the GPU
   (99%), yet RAM hit 95% (swap +0.55 GB) and the CPU averaged 48%, compared with 3-9% for every
   other model. The likely cause (not tested) is the Windows AMD driver backing the
   overflow with shared system memory, plus Ollama's own copy of the weights in RAM. Either
   way a 19 GB model on a 16 GB card with 32 GB of RAM doesn't leave the machine usable.
4. **Sweeps on qwen3:30b:** CPU only (num_gpu 0) 22.6 tok/s at 83% RAM. 12, 24 and 36 layers on the GPU give
   21.8, 26.3 and 43.7 tok/s. **All 48 layers: 74.0 tok/s, but RAM 93%**. That's faster than the
   default split (56 tok/s) and still unusable on RAM. Context length: 63.8 tok/s at num_ctx 2048,
   52.4 at 8192, 45.1 at 32768 (RAM 81-84%). The memory columns in this sweep look unreliable
   (num_gpu 12 reports 5.4 GB total for a 19 GB model, and memory doesn't grow with context), so
   use the speed column, not the memory one.
5. **MoE wins again.** gpt-oss:20b (MoE, 120 tok/s) is 2x faster than dense qwen3:14b (60 tok/s) and
   faster than qwen3:8b (100 tok/s), while also writing short answers (159 tokens vs ~1000 for qwen3).
6. **Prefill:** steady state ~27k tok/s for qwen3:0.6b, ~14.5k for qwen3:1.7b, ~9.5k for
   llama3.2:3b, ~7.5k for the 4B models, ~4k for qwen3:8b, ~3.4k for gpt-oss:20b, ~2.4k for gemma3:12b
   and ~2.2k for qwen3:14b. A 4k-token prompt reaches its first token in 1.0 s on qwen3:8b and 1.9 s on
   qwen3:14b. That's about 0.6x the RTX 5070 Ti's prefill (qwen3:0.6b 27k vs 41k, qwen3:8b 4k vs 6.8k),
   so compute-bound prefill favours NVIDIA more than decode does. The first 512-token prefill of
   each model took 2.6-14 s (cold reload at the larger context), so ignore those rows.
7. **The stutter numbers are a Windows timer artifact.** Every model, including qwen3:0.6b with 6% CPU,
   shows a flat +12-14 ms. It's the same for the lightest and heaviest models, so it most likely
   reflects Windows timer resolution changing once Ollama is active, not lag the user would feel. (rtx3050ti-laptop started at
   21.8 ms at idle and showed +0 ms.) Treat Windows stutter under ~+15 ms as noise.

## Compared with the other desktops (gen tok/s)
| Model | RX 9070 XT 16 GB | rtx5070ti-desktop (RTX 5070 Ti 16 GB) | rtx3070-desktop (RTX 3070 8 GB) | 9070 XT / 5070 Ti |
|---|---|---|---|---|
| qwen3:0.6b | 346 | 530 | 334 | 0.65x |
| qwen3:1.7b | 257 | 381 | 222 | 0.67x |
| llama3.2:3b | 203 | 243 | 159 | 0.83x |
| qwen3:4b | 156 | 217 | 117 | 0.72x |
| gemma3:4b | 156 | 194 | 116 | 0.80x |
| qwen3:8b | 100 | 140 | 73 | 0.72x |
| gemma3:12b | 70 | 91 | 12.5 (61% GPU) | 0.77x |
| qwen3:14b | 60 | 83 | 9.2 (62% GPU) | 0.72x |
| gpt-oss:20b | 120 | 167 | 29 (44% GPU) | 0.72x |
| qwen3:30b | 56 (99% GPU, RAM 95%) | 109 (76% GPU) | 31 (33% GPU) | 0.51x |

Same VRAM as the 5070 Ti, ~70% of its speed. Against the RTX 3070 it's 1.0-1.4x faster on models
that fit both cards, and 4-6.5x faster on gemma3:12b, qwen3:14b and gpt-oss:20b, which spill off
the 8 GB card. VRAM capacity matters more than GPU vendor here.

## Notes on the run
- Auto-match misses: gpt-oss:20b misses eq-02 and eq-03 on every run, and qwen3 models miss them often,
  but the answers are correct (`x = 7 and y = 3`, `x = 2 or x = 3`, `\boxed{2}` and `\boxed{3}`). The
  substring check doesn't accept those forms. gemma3:4b and gemma3:12b miss math-02 on every run
  with real errors (19 and 31 instead of 33): they answer "with only the number" without thinking
  and get the order of operations wrong.
- Probe with the warm-up fix: 348 and 266 tok/s. Estimate 60 min, actual 92.8 min, mostly downloads.
- Idle baseline: CPU 2.6%, RAM 30.8%, stutter p99 6.1 ms.
- Responses have not been graded by Claude yet (v3/README.md, "Combining results and grading").
