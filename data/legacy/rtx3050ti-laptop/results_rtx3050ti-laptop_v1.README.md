# ELE548 LLM/SLM benchmark - rtx3050ti-laptop

Run `d406ced3`, collected 2026-10-27T18:38:43+00:00 (UTC) by `ollama_bench.py`.

## Origin
Collected for the ELE548 project at the University of Rhode Island, which evaluates small and large language models across different computers to compare speed, quality and resource use. All inference ran locally through Ollama; no cloud models were used.

## Hardware
- Computer: rtx3050ti-laptop
- OS: Microsoft Windows 11 Pro
- CPU: AMD Ryzen 7 5800H with Radeon Graphics (8 cores / 16 threads)
- RAM: 15.4 GB
- GPUs: AMD Radeon(TM) Graphics, NVIDIA GeForce RTX 3050 Ti Laptop GPU
- NVIDIA (name, VRAM, driver, compute capability): NVIDIA GeForce RTX 3050 Ti Laptop GPU, 4096 MiB, 581.57, 8.6

## Software
- Ollama server: 0.40.11
- Python: 3.12.10

## Models
| Model | Developer | License | Params | Quantization | Digest |
|---|---|---|---|---|---|
| qwen3:0.6b | Qwen Team, Alibaba Cloud | Apache-2.0 | 751.63M | Q4_K_M | `7df6b6e09427` |
| qwen3:1.7b | Qwen Team, Alibaba Cloud | Apache-2.0 | 2.0B | Q4_K_M | `8f68893c685c` |
| qwen3:4b | Qwen Team, Alibaba Cloud | Apache-2.0 | 4.0B | Q4_K_M | `359d7dd4bcda` |
| qwen3:8b | Qwen Team, Alibaba Cloud | Apache-2.0 | 8.2B | Q4_K_M | `500a1f067a9f` |

Model sources: https://ollama.com/library/qwen3

## Prompts
Hand-written by the ELE548 project team (custom smoke-test set, v1). 5 prompts, each run 3 times. Scored by case-insensitive substring match against the reference answer (first run only).

## Settings
- Generation options: `{"temperature": 0, "num_predict": 256, "seed": 42}`, thinking = False
- One warm-up request per model before timing, so load time isn't counted in the speed figures.

## Columns (CSV)
computer, run_id, model, digest, parameter_size, quantization, model_size_gb (in memory), gpu_pct (share of the model in VRAM), task_id, category, run, tokens_out, gen_tokens_per_s, ttft_s (approx: prompt eval + load), total_s, correct, response (truncated).

## Summary
| Model | Avg tok/s | Median TTFT (s) | Accuracy | % on GPU |
|---|---|---|---|---|
| qwen3:0.6b | 48.2 | 0.040 | 5/5 | 100% |
| qwen3:1.7b | 37.4 | 0.072 | 5/5 | 100% |
| qwen3:4b | 24.8 | 0.097 | 4/5 | 66% |
| qwen3:8b | 10.4 | 0.318 | 5/5 | 39% |

## Limitations
- Small custom prompt set; accuracy is a smoke test, not a benchmark score.
- Background apps, power mode and temperature affect speed; note them per run.
