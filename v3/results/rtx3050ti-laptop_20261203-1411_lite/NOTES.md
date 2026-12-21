# rtx3050ti-laptop: lite preset notes (2026-12-03)

**Machine:** laptop, AMD Ryzen 7 5800H (8C/16T) with Radeon integrated graphics, 16 GB RAM,
**NVIDIA RTX 3050 Ti Laptop GPU 4 GB**, Windows 11, Ollama 0.40.19, Python 3.12.

**Result:** all 6 lite-preset models ran. 4 are **usable**, while qwen3:4b and qwen3:8b are
**sluggish**, in both cases only because RAM passed 85%. The biggest usable model is **gemma3:4b**
(14.8 tok/s). qwen3:4b (24 tok/s, best auto-match) would probably also pass with fewer apps
open (see observation 2).

## Run
| Folder | What | Merged by `analyze.py`? |
|---|---|---|
| `rtx3050ti-laptop_20261203-1411_lite` | Lite preset, auto-selected, 15 prompts x 2 runs. qwen3:8b got **1 run** (time budget). Took 89.0 min against a 52 min estimate. **No sweeps** (run passed the 75 min budget x 1.1). | Yes |

To add the offload sweep on qwen3:8b (about 45 min: it re-runs the 15 prompts once first, then ~6 min of sweeps; close other apps):
`python v3/llm_bench.py --models qwen3:8b --runs 1 --no-long --time-budget 120`

## Per-model results
| Model | In memory | On GPU | Gen tok/s | Peak RAM | Stutter | Auto-match* | Avg tokens out | Thinking share | Hit cap | GPU W | GPU J / answer | Runs |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| qwen3:0.6b | 0.9 GB | 100% | 189.6 | 80% | +0 ms | 0.63 | 826 | 90% | 4/30 | 31 | 230 | 2 |
| qwen3:1.7b | 1.7 GB | 100% | 102.0 | 85% | +0 ms | 0.80 | 1135 | 88% | 5/30 | 40 | 564 | 2 |
| llama3.2:3b | 2.9 GB | 80% | 44.6 | 67% | +3 ms | 0.67 | 70 | 0% | 0/30 | 20 | 81 | 2 |
| qwen3:4b | 3.5 GB | 66% | 24.2 | **90%** | +5 ms | 0.97 | 1051 | 84% | 2/30 | 22 | 1035 | 2 |
| gemma3:4b | 3.5 GB | 46% | 14.8 | 72% | +16 ms | 0.93 | 217 | 0% | 0/30 | 14 | 274 | 2 |
| qwen3:8b | 6.0 GB | 39% | 7.3 | **87%** | +15 ms | 0.93 | 1025 | 87% | 1/15 | 15 | 2090 | 1 |

\*Auto-match is the script's substring check, not the Claude grading; treat it as a rough signal only.
GPU W and J / answer are means and count the GPU only (nvidia-smi). For the partly offloaded
models most of the work is on the CPU, so the true energy per answer is much higher than shown.
"Hit cap" = answers that used the whole 2048-token budget (runaway thinking, usually no final answer).

## Observations
1. **Only ~2.3-2.7 GB of the 4 GB card is ever used.** Every model that didn't fit stopped at
   about 2.35 GB in Ollama's split (nvidia-smi peak 2.6-2.8 GB, including the Windows desktop).
   So even llama3.2:3b (2.9 GB) was only 80% on the GPU. Ollama leaves headroom on small
   cards, and on a laptop the display and other apps use some VRAM too. In practice a 4 GB laptop
   GPU behaves like a ~2.5 GB one.
2. **RAM, not speed, is the limit on this laptop.** Before anything loaded, RAM was already at
   60.5% (Claude desktop app, WebView, Logitech G HUB, etc.). Each model adds its CPU-resident
   layers plus the Ollama runtime, which pushed qwen3:4b to 90% and qwen3:8b to 87% (sluggish
   ≥ 85%). On a fresh boot with nothing else open, both would likely stay under 85%. The swap
   never grew, and nothing crashed.
3. **Speed falls off a cliff once a model leaves the GPU.** Fully on the GPU: 190 → 102 tok/s
   (0.6b → 1.7b). Partly offloaded: llama3.2:3b 45, qwen3:4b 24, gemma3:4b 15, qwen3:8b 7 tok/s.
   gemma3:4b is slower than the similar-size qwen3:4b because only 46% of it fits on the GPU (its
   vision projector also takes VRAM).
4. **Stutter appears only with CPU offload.** The fully-GPU models added +0 ms of lag. gemma3:4b
   (+16 ms) and qwen3:8b (+15 ms) push the CPU to 43-57% and the worst single timer delays reached
   170-280 ms. That's under the 33 ms p99 "sluggish" line but noticeable at times.
5. **Thinking models spend 84-90% of their tokens thinking.** qwen3 uses 826-1135 tokens per
   answer versus 70 (llama3.2:3b) and 217 (gemma3:4b). qwen3:1.7b hit the 2048-token cap on 5/30
   answers, qwen3:0.6b on 4/30, usually leaving no final answer. Most of qwen3:0.6b's misses are
   runaway thinking, not wrong answers. On energy: qwen3:8b used ~2.1 kJ of GPU energy per
   answer, 25x llama3.2:3b's 81 J.
6. **Prefill (time to first token)** on a ~2k-token prompt: qwen3:0.6b 5.1k tok/s (0.4 s), qwen3:1.7b
   2.7k (0.8 s), llama3.2:3b 1.5k (1.4 s), qwen3:4b 940 (2.2 s), gemma3:4b 820 (2.5 s), qwen3:8b
   450 (4.7 s).
7. **v2 vs v3 on the same laptop:** v2 measured qwen3:0.6b at 65 tok/s and qwen3:8b at 5.1. v3 gives
   190 and 7.3. The difference is v2 starting `nvidia-smi` 10x per second during generation, so
   the v2 speed numbers for this machine understate it.

## Compared with the other machines (gen tok/s)
| Model | rtx3050ti-laptop (RTX 3050 Ti 4 GB) | rtx3070-desktop (RTX 3070 8 GB) | rtx5070ti-desktop (RTX 5070 Ti 16 GB) | A100 80 GB |
|---|---|---|---|---|
| qwen3:0.6b | 190 | 334 | 530 | 357 |
| qwen3:1.7b | 102 | 222 | 381 | 285 |
| llama3.2:3b | 45 (80% GPU) | 159 | 243 | 229 |
| qwen3:4b | 24 (66% GPU) | 117 | 217 | 177 |
| gemma3:4b | 15 (46% GPU) | 116 | 194 | 168 |
| qwen3:8b | 7.3 (39% GPU) | 73 | 140 | 139 |

When the model is fully on the GPU, the laptop is ~1.8-2.2x slower than rtx3070-desktop (RTX 3070), which
roughly matches their memory bandwidth (192 vs 448 GB/s). Once it spills, the gap is 3.5-10x.
For 3-8B models, the laptop's small VRAM costs more than its slower GPU does.

## Notes on the run
- **Script fix, from this run:** the first attempt's speed probe read qwen3:0.6b at 12 tok/s (the
  first generation after the GPU wakes is slow; rtx3070-desktop saw the same, 13 tok/s). The
  estimator then planned 242 min and would have cut most models to 1 run or a 5-prompt limit
  check. That run was stopped after the probe. `llm_bench.py` now warms up, times two probe
  runs per model and keeps the faster one, and a bad calibration fit falls back to the faster point.
  The run in this folder used the fixed probe (172 and 99 tok/s).
- **Script fix:** sweeps were skipped silently when the run went past the budget. The script now
  logs that and prints the command to get them.
- Idle baseline: CPU 4.9%, RAM 60.5%, stutter p99 21.8 ms (Windows timer resolution), GPU 8 W.
- The laptop was left alone during the run, but the Claude desktop app stayed open.
- Responses have not been graded by Claude yet (v3/README.md, "Combining results and grading").
