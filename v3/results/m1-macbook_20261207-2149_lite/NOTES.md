# m1-macbook: lite preset notes (2026-12-07)

**Machine:** MacBook Pro, **Apple M1** (8 cores: 4 performance + 4 efficiency, 8-core GPU),
**8 GB unified memory**, macOS 27.0.1, Ollama 0.40.16, Python 3.12.1. Power from `sudo powermetrics`.

**Result:** **no model is "usable"** by the script's rules. qwen3:0.6b, qwen3:1.7b and llama3.2:3b
are **sluggish** (RAM 89-93%, and swap for qwen3:1.7b), and qwen3:4b is **unusable** (RAM 98%,
swap +1.35 GB). The run stopped it after 3 answers, and gemma3:4b and qwen3:8b were skipped as
past the limit. In practice **qwen3:1.7b / llama3.2:3b are the largest that work on 8 GB**, and
qwen3:0.6b is the only model that didn't touch swap enough to matter (see observation 1).

## Run
| Folder | What | Merged by `analyze.py`? |
|---|---|---|
| `m1-macbook_20261207-2149_lite` | Lite preset, auto-selected, 15 prompts x 2 runs. qwen3:4b stopped early (3 answers, unusable). gemma3:4b (not downloaded) and qwen3:8b skipped as past the machine's limit. Took 23.0 min (estimate 76 min, before the skips). Has a GPU-offload sweep on qwen3:4b. | Yes |

## Per-model results
| Model | In memory | On GPU | Gen tok/s | Peak RAM | Swap growth | Stutter | Auto-match* | Avg tokens out | Thinking share | Hit cap | SoC W | SoC J / answer | Runs |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| qwen3:0.6b | 0.8 GB | 100% | 101.3 | 89% | 0.24 GB | +0 ms | 0.67 | 848 | 88% | 4/30 | 16.3 | 118 | 2 |
| qwen3:1.7b | 1.5 GB | 100% | 43.3 | 91% | **0.47 GB** | +0 ms | 0.77 | 1073 | 87% | 4/30 | 11.6 | 251 | 2 |
| llama3.2:3b | 2.6 GB | 100% | 28.1 | 93% | 0.07 GB | +4 ms | 0.70 | 72 | 0% | 0/30 | 10.4 | 32 | 2 |
| qwen3:4b | 3.2 GB | 100% | 16.4 | **98%** | **1.35 GB** | +15 ms | 1.00 (3 answers) | 661 | 100% | 0/3 | 12.4 | 466 | stopped after 3 |
| gemma3:4b | — | — | — | — | — | — | — | — | — | — | — | — | skipped |
| qwen3:8b | — | — | — | — | — | — | — | — | — | — | — | — | skipped |

\*Auto-match is the script's substring check, not the Claude grading; treat it as a rough signal only.
SoC W / J are medians from powermetrics for the whole chip (CPU + GPU + neural engine), so unlike
the NVIDIA machines they include the CPU. "Hit cap" = answers that used the whole 2048-token budget.

## Observations
1. **On an 8 GB Mac, memory is the whole story.** psutil reported **83% RAM in use at idle**
   (only 3.7 GB counted as "used"; macOS counts compressed and wired memory too). So the 85% "sluggish"
   line was nearly crossed before any model loaded, and every model looks sluggish on RAM alone.
   **Swap growth is the more meaningful signal on macOS:** qwen3:0.6b +0.24 GB (just under the
   0.25 GB line), llama3.2:3b +0.07 GB, qwen3:1.7b +0.47 GB, qwen3:4b +1.35 GB (unusable). For future
   Mac runs the RAM % threshold is probably too strict; swap and tok/s separate the models better.
2. **Unified memory = everything on the GPU, but it's shared.** Every model ran 100% on the GPU,
   because there's no separate VRAM to run out of. But the weights, KV cache, macOS and apps all share
   the same 8 GB, so the limit shows up as memory pressure and swap, not as CPU offload.
3. **Decode is memory-bandwidth bound, and the M1 uses its bandwidth well.** M1 has ~68 GB/s.
   tok/s x weight size: qwen3:1.7b 59 GB/s, llama3.2:3b 57 GB/s (83-86% of peak). qwen3:4b drops
   to 41 GB/s once the machine is swapping.
4. **Offload sweep on qwen3:4b:** CPU only (num_gpu 0) 3.3 tok/s, half the layers (18) 17.7 tok/s,
   all 36 layers 21.7 tok/s. The GPU is 6-7x faster than the CPU cores on the same memory. The
   sweep's 21.7 tok/s is higher than the 16.4 measured in the graded run, which was under heavier
   memory pressure.
5. **Lowest energy per answer of any machine so far.** The whole SoC drew 10-16 W during generation.
   Per answer: llama3.2:3b 32 J, qwen3:0.6b 118 J, qwen3:1.7b 251 J. The NVIDIA numbers count only
   the GPU and are still higher (rtx3050ti-laptop, RTX 3050 Ti: 81 / 230 / 564 J; A100: 101 / 372 / 867 J).
   It's slow but efficient.
6. **Thinking models hit the token cap often.** qwen3:0.6b and qwen3:1.7b each used all 2048 tokens on
   4/30 answers (word-04, word-01, reason-01), so they gave no final answer. At 43 tok/s a capped
   qwen3:1.7b answer takes ~47 s of thinking for nothing.
7. **Prefill (time to first token):** qwen3:0.6b 1.3-1.5k tok/s (1.6 s for a ~2k-token prompt),
   qwen3:1.7b ~520 tok/s (4.0 s), llama3.2:3b ~280 tok/s (7.6 s). That's roughly 4-6x slower than the
   rtx3050ti-laptop (RTX 3050 Ti), so long prompts feel slow here even for small models.

## Compared with the other small machines (gen tok/s)
| Model | Apple M1 8 GB | rtx3050ti-laptop (RTX 3050 Ti 4 GB) | rtx3070-desktop (RTX 3070 8 GB) |
|---|---|---|---|
| qwen3:0.6b | 101 | 190 | 334 |
| qwen3:1.7b | 43 | 102 | 222 |
| llama3.2:3b | 28 | 45 (80% GPU) | 159 |
| qwen3:4b | 16 (swapping) | 24 (66% GPU) | 117 |

rtx3050ti-laptop (3050 Ti) is ~2x faster on models that fit in its VRAM (192 vs 68 GB/s), but its
advantage shrinks to ~1.5x once models spill into its system RAM. The M1 never spills, since all
its memory is "GPU memory", but with 8 GB in total it runs out sooner.

## Notes on the run
- The auto-match misses on eq-02 / eq-03 are mostly correct answers in a form the substring check
  doesn't accept (e.g. `x = 7 and y = 3`, `\boxed{2}` and `\boxed{3}`). llama3.2:3b's trap-01 and
  math-02 misses look like real errors. Grading will settle it.
- Run with the newer probe (warm-up + best of two): 109 and 46 tok/s, so the estimate was sound.
- gemma3:4b was never downloaded, because the limit check skipped it before the download step.
- Idle baseline: CPU 8.3%, RAM 82.9%, stutter p99 7.9 ms, SoC 0.2 W.
- Responses have not been graded by Claude yet (v3/README.md, "Combining results and grading").
