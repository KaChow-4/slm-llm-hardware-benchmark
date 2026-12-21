# ELE548 LLM/SLM benchmark (v2) - rtx3050ti-laptop

Run `bac74375`, collected 2026-11-18T04:16:44+00:00 (UTC) by `ollama_bench_updated.py`.

## Hardware
- OS: Microsoft Windows 11 Pro
- CPU: AMD Ryzen 7 5800H with Radeon Graphics (8 cores / 16 threads)
- RAM: 15.4 GB
- GPUs: AMD Radeon(TM) Graphics, NVIDIA GeForce RTX 3050 Ti Laptop GPU
- NVIDIA (name, VRAM MiB, max mem clock MHz, power limit W): n/a

## Software
- Ollama 0.40.16, Python 3.12.10

## Models
| Model | Params | Quant | Weights (GB) | Layers | Digest |
|---|---|---|---|---|---|
| qwen3:0.6b | 751.63M | Q4_K_M | 0.52 | 28 | `7df6b6e09427` |
| qwen3:1.7b | 2.0B | Q4_K_M | 1.36 | 28 | `8f68893c685c` |
| qwen3:4b | 4.0B | Q4_K_M | 2.5 | 36 | `359d7dd4bcda` |
| qwen3:8b | 8.2B | Q4_K_M | 5.23 | 36 | `500a1f067a9f` |

## Tier-1 summary (short prompts, 3 runs x 5 tasks; long prompts, 3 runs each)
| Model | Gen tok/s | Weights GB/s | tok/J | Prefill tok/s (longest prompt) | TTFT s (longest) | % on GPU | Cold load s | Accuracy |
|---|---|---|---|---|---|---|---|---|
| qwen3:0.6b | 64.8 | 34 | 3.85 | 4867.3 | 0.893 | 100% | 7.912 | 4/5 |
| qwen3:1.7b | 33.2 | 45 | 1.68 | 2564.1 | 1.628 | 100% | 4.871 | 4/5 |
| qwen3:4b | 19.8 | 50 | 0.99 | 769.5 | 5.452 | 66% | 26.254 | 1/5 |
| qwen3:8b | 5.1 | 26 | 0.25 | 272.5 | 10.223 | 39% | 13.581 | 5/5 |

## GPU offload sweep (qwen3:8b)
| Layers on GPU | % in VRAM | Gen tok/s | GPU W | tok/J |
|---|---|---|---|---|
| 0/36 | 0% | 6.08 | 8.0 | 0.7 |
| 9/36 | 29% | 5.5 | 11.6 | 0.43 |
| 18/36 | 50% | 8.17 | 14.7 | 0.49 |
| 27/36 | 70% | 12.44 | 20.7 | 0.53 |
| 36/36 | 91% | 4.98 | 23.4 | 0.21 |

## Context-length sweep (qwen3:8b)
| num_ctx | Model in memory (GB) | In VRAM (GB) | Peak GPU mem (MiB) | Gen tok/s |
|---|---|---|---|---|
| 2048 | 5.68 | 2.34 | 2439.0 | 7.24 |
| 8192 | 6.6 | 2.36 | 2456.0 | 6.5 |
| 32768 | 10.33 | 2.29 | 2388.0 | 4.6 |

## How to read it
- Gen tok/s x weights GB = GB/s of weights read per second. If this is close to the GPU's memory bandwidth, decoding is memory-bound (expected).
- Prefill tok/s is compute-bound and only measurable with long prompts.
- The GPU offload sweep shows the slowdown when the model no longer fits in VRAM.
- The context sweep shows KV-cache memory growth with context length.
- tok/J = tokens generated per joule of GPU energy (nvidia-smi power x time).

## Limitations
- Accuracy is a 5-prompt smoke test, not a benchmark score.
- Energy covers the GPU only (CPU/system power not measured).
- Background apps, power mode and temperature affect speed; note them per run.
