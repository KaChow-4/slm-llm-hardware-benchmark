# rtx3070-desktop: standard preset notes (2026-12-03)

**Machine:** Intel i7-10700K (8C/16T), 32 GB RAM, NVIDIA RTX 3070 8 GB, Windows 11, Ollama 0.40.19, Python 3.14.7.

**Result:** all 10 standard-preset models are **usable**; the biggest usable model is **qwen3:30b** (MoE).

## Runs
| Folder | What | Merged by `analyze.py`? |
|---|---|---|
| `rtx3070-desktop_20261203-1029_standard` | Full preset, stopped by hand partway through qwen3:4b. Complete: qwen3:0.6b, qwen3:1.7b, llama3.2:3b. qwen3:4b rows are partial (run 0 and most of run 1). | **No**: the process was killed, so no `meta.json` was written. |
| `rtx3070-desktop_20261203-1131_standard` | `--models qwen3:4b,gemma3:4b,qwen3:8b,gemma3:12b,qwen3:14b,gpt-oss:20b,qwen3:30b`, completed in 134.8 min (incl. ~59 GB of downloads). Has sweeps. | Yes |

To get the three smallest models into the merged report, rerun them (about 15 min):
`python v3/llm_bench.py --preset standard --models qwen3:0.6b,qwen3:1.7b,llama3.2:3b --no-sweeps`

## Per-model results
| Model | In memory | On GPU | Gen tok/s | Peak RAM | Stutter | Auto-match* | Runs | Folder |
|---|---|---|---|---|---|---|---|---|
| qwen3:0.6b | 0.9 GB | 100% | 334.3 | 58% | +0 ms | 0.78 | 3 | 1029 |
| qwen3:1.7b | 1.7 GB | 100% | 221.7 | 57% | +0 ms | 0.78 | 3 | 1029 |
| llama3.2:3b | 2.6 GB | 100% | 158.7 | 42% | +0 ms | 0.71 | 3 | 1029 |
| qwen3:4b | 3.2 GB | 100% | 117.3 | 61% | +0 ms | 1.00 | 3 | 1131 |
| gemma3:4b | 2.9 GB | 100% | 116.4 | 44% | +0 ms | 0.93 | 3 | 1131 |
| qwen3:8b | 5.6 GB | 100% | 72.6 | 59% | +0 ms | 0.96 | 3 | 1131 |
| gemma3:12b | 8.9 GB | 61% | 12.5 | 56% | +2 ms | 0.91 | 3 | 1131 |
| qwen3:14b | 10.2 GB | 62% | 9.2 | 52% | +2 ms | 0.93 | 1 (time budget) | 1131 |
| gpt-oss:20b | 14.0 GB | 44% | 28.8 | 57% | +1 ms | 0.87 | 3 | 1131 |
| qwen3:30b | 19.2 GB | 33% | 31.0 | 81% | +1 ms | 0.98 | 3 | 1131 |

\*Auto-match is the script's substring check, not the Claude grading; treat it as a rough signal only.

## Observations
1. **8 GB of VRAM is the dividing line.** Everything up to qwen3:8b fits fully on the GPU and decodes at 70-330 tok/s. Dense models that spill into system RAM (gemma3:12b, qwen3:14b, about 60% on GPU) fall to 9-12 tok/s, a 6-8x drop, because each token has to read the CPU-resident weights over the slower memory bus.
2. **MoE models beat bigger-looking dense models.** gpt-oss:20b (29 tok/s) and qwen3:30b (31 tok/s) are about 3x faster than qwen3:14b (9 tok/s) with only 33-44% on the GPU, because each token reads only the active experts (about 3B parameters), not the whole model.
3. **qwen3:30b is near the RAM ceiling.** Peak RAM was 81% (the sluggish threshold is 85%). In the context sweep, num_ctx 32768 takes it to 22.1 GB and 79% RAM, at 27.8 tok/s. A larger model or longer context would likely go sluggish.
4. **Forcing more layers onto the GPU hurts here.** In the qwen3:30b offload sweep, speed peaks at num_gpu=12 (25% on GPU, 22.4 tok/s) and falls to 10.3 tok/s at num_gpu=48. From num_gpu=36 up, the reported VRAM use (13.9-18.6 GB) exceeds the card's 8 GB while nvidia-smi peaks at about 7.8 GB. That points to the Windows driver spilling into shared system memory over PCIe. Ollama's default split (33% on GPU, about 31 tok/s) was the fastest configuration tested.
5. **Prefill:** about 20k tok/s for qwen3:0.6b, 11k for qwen3:1.7b, 6.7k for llama3.2:3b, 5k for 4B models, 3k for qwen3:8b. The partly offloaded models manage 450-1100 tok/s, so a 4k-token prompt takes 4-5 s to first token on gemma3:12b, qwen3:14b and qwen3:30b, versus about 1.4 s on qwen3:8b.
6. **The computer stayed responsive** throughout: worst stutter was +2 ms over idle, and swap never grew.

## Compared with rtx5070ti-desktop (RTX 5070 Ti 16 GB, Ryzen 7 9800X3D, 32 GB)
| Model | rtx3070-desktop (RTX 3070 8 GB) | rtx5070ti-desktop (RTX 5070 Ti 16 GB) | Ratio |
|---|---|---|---|
| qwen3:0.6b | 334 | 530 | 1.6x |
| qwen3:8b | 73 | 140 | 1.9x |
| gemma3:12b | 12.5 (61% GPU) | 90 (100% GPU) | 7.3x |
| qwen3:14b | 9.2 (62% GPU) | 83 (100% GPU) | 9.0x |
| gpt-oss:20b | 29 (44% GPU) | 167 (100% GPU) | 5.8x |
| qwen3:30b | 31 (33% GPU) | 109 (76% GPU) | 3.5x |

When both cards hold the whole model, the gap (1.6-1.9x) roughly tracks memory bandwidth (448 vs 896 GB/s). Once a model fits in 16 GB but not 8 GB, the gap grows to 6-9x. VRAM capacity matters more than GPU generation for 12-20B models.

## Notes on the run
- On a fresh Ollama install, the first `--estimate` probe read 13 tok/s for qwen3:0.6b (one-time CUDA warm-up) and predicted about 389 min. Re-running gave 327 tok/s and about 161 min. Run `--estimate` twice on a new install.
- `nvidia-smi` on driver 610.47 rejects the `memory.bandwidth` query field (logged in meta.json, harmless).
- Responses have not been graded by Claude yet (v3/README.md, "Combining results and grading").
