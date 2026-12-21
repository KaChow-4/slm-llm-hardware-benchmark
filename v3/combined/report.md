# ELE548 LLM/SLM benchmark report

11 machine runs, 2897 answers, 2897 graded by Claude (0 fall back to auto substring match).

## Machines
| Computer | Run folder | GPU | RAM GB | VRAM GB | Preset | Minutes | Biggest usable model |
|---|---|---|---|---|---|---|---|
| m1-macbook | m1-macbook_20261207-2149_lite | Apple M1 | 8.6 | unified | lite | 23.0 | **** |
| unity-NVIDIA-A100-SXM4-80GB | retested_large_model-unity-NVIDIA-A100-SXM4-80GB_20261210-1739_max | ASPEED Technology, Inc. ASPEED Graphics Family (rev 52); NVIDIA Corporation GA100 [A100 SXM4 80GB] (rev a1); NVIDIA Corporation GA100 [A100 SXM4 80GB] (rev a1); NVIDIA Corporation GA100 [A100 SXM4 80GB] (rev a1); NVIDIA Corporation GA100 [A100 SXM4 80GB] (rev a1) | 540.4 | 0.0 | max | 274.7 | **gpt-oss:120b** |
| unity-NVIDIA-H100-80GB-HBM3 | retested_large_model-unity-NVIDIA-H100-80GB-HBM3_20261215-1641_max | ASPEED Technology, Inc. ASPEED Graphics Family (rev 52); NVIDIA Corporation GH100 [H100 SXM5 80GB] (rev a1); NVIDIA Corporation GH100 [H100 SXM5 80GB] (rev a1); NVIDIA Corporation GH100 [H100 SXM5 80GB] (rev a1); NVIDIA Corporation GH100 [H100 SXM5 80GB] (rev a1) | 1081.9 | 0.0 | max | 90.9 | **gpt-oss:120b** |
| unity-NVIDIA-L40S | retested_large_model-unity-NVIDIA-L40S_20261210-2259_max | ASPEED Technology, Inc. ASPEED Graphics Family (rev 52); NVIDIA Corporation AD102GL [L40S] (rev a1); NVIDIA Corporation AD102GL [L40S] (rev a1); NVIDIA Corporation AD102GL [L40S] (rev a1); NVIDIA Corporation AD102GL [L40S] (rev a1) | 540.7 | 0.0 | max | 5.7 | **** |
| rtx3050ti-laptop | rtx3050ti-laptop_20261203-1411_lite | AMD Radeon(TM) Graphics; NVIDIA GeForce RTX 3050 Ti Laptop GPU | 16.5 | 4.3 | lite | 89.0 | **gemma3:4b** |
| rtx3070-desktop | rtx3070-desktop_20261203-1131_standard | NVIDIA GeForce RTX 3070 | 34.3 | 8.6 | standard | 134.8 | **qwen3:30b** |
| rtx5070ti-desktop | rtx5070ti-desktop_20261124-2339_standard | NVIDIA GeForce RTX 5070 Ti; AMD Radeon(TM) Graphics | 33.5 | 17.1 | standard | 75.4 | **qwen3:30b** |
| rx9070xt-desktop | rx9070xt-desktop_20261207-2255_standard | AMD Radeon RX 9070 XT; AMD Radeon(TM) Graphics | 33.5 | 17.1 | standard | 92.8 | **gpt-oss:20b** |
| unity-NVIDIA-A100-SXM4-80GB | unity-NVIDIA-A100-SXM4-80GB_20261203-1939_max | ASPEED Technology, Inc. ASPEED Graphics Family (rev 52); NVIDIA Corporation GA100 [A100 SXM4 80GB] (rev a1); NVIDIA Corporation GA100 [A100 SXM4 80GB] (rev a1); NVIDIA Corporation GA100 [A100 SXM4 80GB] (rev a1); NVIDIA Corporation GA100 [A100 SXM4 80GB] (rev a1) | 1081.4 | 0.0 | max | 68.7 | **llama3.3:70b** |
| unity-NVIDIA-H100-80GB-HBM3 | unity-NVIDIA-H100-80GB-HBM3_20261203-2054_max | ASPEED Technology, Inc. ASPEED Graphics Family (rev 52); NVIDIA Corporation GH100 [H100 SXM5 80GB] (rev a1); NVIDIA Corporation GH100 [H100 SXM5 80GB] (rev a1); NVIDIA Corporation GH100 [H100 SXM5 80GB] (rev a1); NVIDIA Corporation GH100 [H100 SXM5 80GB] (rev a1) | 1081.9 | 0.0 | max | 32.9 | **llama3.3:70b** |
| unity-NVIDIA-L40S | unity-NVIDIA-L40S_20261203-2121_max | ASPEED Technology, Inc. ASPEED Graphics Family (rev 52); NVIDIA Corporation AD102GL [L40S] (rev a1); NVIDIA Corporation AD102GL [L40S] (rev a1); NVIDIA Corporation AD102GL [L40S] (rev a1); NVIDIA Corporation AD102GL [L40S] (rev a1) | 540.7 | 0.0 | max | 43.3 | **llama3.3:70b** |

## Biggest *functional* model per machine (usable and accuracy >= 60%)
| Computer | Model | Accuracy | tok/s | Why bigger models weren't |
|---|---|---|---|---|
| m1-macbook | - | -% | - | - |
| rtx3050ti-laptop | gemma3:4b | 90% | 14.8 | qwen3:8b: sluggish (RAM 87%) |
| rtx3070-desktop | qwen3:30b | 100% | 31.0 | - |
| rtx5070ti-desktop | qwen3:30b | 100% | 108.8 | - |
| rx9070xt-desktop | gpt-oss:20b | 100% | 119.6 | qwen3:30b: unusable (RAM 95%) |
| unity-NVIDIA-A100-SXM4-80GB | gpt-oss:120b | 100% | 118.0 | qwen3:235b: unusable (0.3 tok/s) |
| unity-NVIDIA-H100-80GB-HBM3 | gpt-oss:120b | 100% | 191.9 | qwen3:235b: unusable (0.3 tok/s) |
| unity-NVIDIA-L40S | llama3.3:70b | 80% | 17.6 | gpt-oss:120b: unusable (1.4 tok/s); qwen3:235b: skipped (at/above this machine's limit (65.0 GB model failed or was u) |

## Every model on every machine
| Computer | Model | GB | % GPU | Verdict | tok/s | Accuracy | Avg tokens | Thinking share | Runaway | Tokens/correct | J/correct | Tokens on wrong answers |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| m1-macbook | qwen3:0.6b | 0.52 | 100% | sluggish | 101.3 | 77% | 848 | 88% | 13% | 1106 | 185 | 38.9% |
| m1-macbook | qwen3:1.7b | 1.36 | 100% | sluggish | 43.3 | 87% | 1073 | 87% | 13% | 1238 | 324 | 25.4% |
| m1-macbook | llama3.2:3b | 2.02 | 100% | sluggish | 28.1 | 77% | 72 | 0% | 0% | 94 | 38 | 9.6% |
| m1-macbook | qwen3:4b | 2.5 | 100% | unusable | 16.4 | 100% | 661 | 100% | 0% | 661 | 471 | 0.0% |
| rtx3050ti-laptop | qwen3:0.6b | 0.52 | 100% | usable | 189.6 | 73% | 826 | 90% | 13% | 1127 | 314 | 37.0% |
| rtx3050ti-laptop | qwen3:1.7b | 1.36 | 100% | usable | 102.0 | 87% | 1135 | 88% | 17% | 1310 | 651 | 24.1% |
| rtx3050ti-laptop | llama3.2:3b | 2.02 | 80% | usable | 44.6 | 73% | 70 | 0% | 0% | 96 | 110 | 12.2% |
| rtx3050ti-laptop | qwen3:4b | 2.5 | 66% | sluggish | 24.2 | 93% | 1050 | 84% | 7% | 1126 | 1109 | 13.0% |
| rtx3050ti-laptop | gemma3:4b | 3.35 | 46% | usable | 14.8 | 90% | 217 | 0% | 0% | 242 | 305 | 13.0% |
| rtx3050ti-laptop | qwen3:8b | 5.23 | 39% | sluggish | 7.3 | 93% | 1024 | 87% | 7% | 1098 | 2239 | 13.3% |
| rtx3070-desktop | qwen3:4b | 2.5 | 100% | usable | 117.3 | 100% | 1154 | 86% | 0% | 1154 | 2125 | 0.0% |
| rtx3070-desktop | gemma3:4b | 3.35 | 100% | usable | 116.4 | 93% | 225 | 0% | 0% | 241 | 514 | 0.1% |
| rtx3070-desktop | qwen3:8b | 5.23 | 100% | usable | 72.6 | 100% | 1164 | 86% | 0% | 1164 | 3651 | 0.0% |
| rtx3070-desktop | gemma3:12b | 8.16 | 61% | usable | 12.5 | 93% | 175 | 0% | 0% | 187 | 1239 | 0.1% |
| rtx3070-desktop | qwen3:14b | 9.28 | 62% | usable | 9.2 | 100% | 1102 | 85% | 0% | 1102 | 8296 | 0.0% |
| rtx3070-desktop | gpt-oss:20b | 13.79 | 44% | usable | 28.8 | 100% | 154 | 66% | 0% | 154 | 518 | 0.0% |
| rtx3070-desktop | qwen3:30b | 18.56 | 33% | usable | 31.0 | 100% | 848 | 79% | 0% | 848 | 1823 | 0.0% |
| rtx5070ti-desktop | qwen3:0.6b | 0.52 | 100% | usable | 530.1 | 78% | 1284 | 90% | 11% | 1652 | 631 | 44.0% |
| rtx5070ti-desktop | qwen3:1.7b | 1.36 | 100% | usable | 381.2 | 93% | 1360 | 87% | 7% | 1458 | 955 | 20.1% |
| rtx5070ti-desktop | llama3.2:3b | 2.02 | 100% | usable | 242.5 | 80% | 71 | 0% | 0% | 89 | 192 | 5.0% |
| rtx5070ti-desktop | qwen3:4b | 2.5 | 100% | usable | 217.4 | 100% | 1147 | 86% | 0% | 1147 | 1411 | 0.0% |
| rtx5070ti-desktop | gemma3:4b | 3.35 | 100% | usable | 194.4 | 93% | 214 | 0% | 0% | 229 | 349 | 0.1% |
| rtx5070ti-desktop | qwen3:8b | 5.23 | 100% | usable | 140.0 | 100% | 1090 | 86% | 0% | 1090 | 2217 | 0.0% |
| rtx5070ti-desktop | gemma3:12b | 8.16 | 100% | usable | 90.5 | 93% | 204 | 0% | 0% | 219 | 734 | 0.1% |
| rtx5070ti-desktop | qwen3:14b | 9.28 | 100% | usable | 83.0 | 100% | 1073 | 85% | 0% | 1073 | 3745 | 0.0% |
| rtx5070ti-desktop | gpt-oss:20b | 13.79 | 100% | usable | 166.8 | 100% | 179 | 74% | 0% | 179 | 366 | 0.0% |
| rtx5070ti-desktop | qwen3:30b | 18.56 | 76% | usable | 108.8 | 100% | 866 | 80% | 0% | 866 | 1087 | 0.0% |
| rx9070xt-desktop | qwen3:0.6b | 0.52 | 100% | usable | 346.4 | 80% | 1139 | 91% | 7% | 1424 | - | 32.0% |
| rx9070xt-desktop | qwen3:1.7b | 1.36 | 100% | usable | 256.6 | 93% | 1318 | 86% | 4% | 1412 | - | 17.1% |
| rx9070xt-desktop | llama3.2:3b | 2.02 | 100% | usable | 202.8 | 78% | 72 | 0% | 0% | 93 | - | 10.8% |
| rx9070xt-desktop | qwen3:4b | 2.5 | 100% | usable | 155.6 | 100% | 1155 | 85% | 0% | 1155 | - | 0.0% |
| rx9070xt-desktop | gemma3:4b | 3.35 | 100% | usable | 156.2 | 93% | 236 | 0% | 0% | 253 | - | 0.1% |
| rx9070xt-desktop | qwen3:8b | 5.23 | 100% | usable | 100.4 | 100% | 1047 | 86% | 0% | 1047 | - | 0.0% |
| rx9070xt-desktop | gemma3:12b | 8.16 | 100% | usable | 70.2 | 91% | 185 | 0% | 0% | 203 | - | 9.8% |
| rx9070xt-desktop | qwen3:14b | 9.28 | 100% | usable | 59.5 | 100% | 1033 | 86% | 0% | 1033 | - | 0.0% |
| rx9070xt-desktop | gpt-oss:20b | 13.79 | 100% | usable | 119.6 | 100% | 159 | 68% | 0% | 159 | - | 0.0% |
| rx9070xt-desktop | qwen3:30b | 18.56 | 99% | unusable | 55.9 | 100% | 832 | 79% | 0% | 832 | - | 0.0% |
| unity-NVIDIA-A100-SXM4-80GB | qwen3:0.6b | 0.52 | 100% | usable | 357.2 | 89% | 1485 | 93% | 9% | 1670 | 875 | 49.7% |
| unity-NVIDIA-A100-SXM4-80GB | qwen3:1.7b | 1.36 | 100% | usable | 285.3 | 98% | 1337 | 86% | 0% | 1368 | 1144 | 0.2% |
| unity-NVIDIA-A100-SXM4-80GB | llama3.2:3b | 2.02 | 100% | usable | 229.0 | 76% | 87 | 0% | 0% | 116 | 137 | 24.5% |
| unity-NVIDIA-A100-SXM4-80GB | qwen3:4b | 2.5 | 100% | usable | 176.6 | 100% | 1126 | 85% | 0% | 1126 | 1713 | 0.0% |
| unity-NVIDIA-A100-SXM4-80GB | gemma3:4b | 3.35 | 100% | usable | 168.4 | 93% | 217 | 0% | 0% | 233 | 353 | 0.1% |
| unity-NVIDIA-A100-SXM4-80GB | qwen3:8b | 5.23 | 100% | usable | 139.4 | 100% | 1142 | 87% | 0% | 1142 | 2717 | 0.0% |
| unity-NVIDIA-A100-SXM4-80GB | gemma3:12b | 8.16 | 100% | usable | 93.5 | 93% | 175 | 0% | 0% | 188 | 692 | 0.1% |
| unity-NVIDIA-A100-SXM4-80GB | qwen3:14b | 9.28 | 100% | usable | 87.2 | 100% | 1107 | 86% | 0% | 1107 | 4608 | 0.0% |
| unity-NVIDIA-A100-SXM4-80GB | gpt-oss:20b | 13.79 | 100% | usable | 158.9 | 100% | 167 | 70% | 0% | 167 | 312 | 0.0% |
| unity-NVIDIA-A100-SXM4-80GB | gemma3:27b | 17.41 | 100% | usable | 50.4 | 100% | 144 | 0% | 0% | 144 | 1104 | 0.0% |
| unity-NVIDIA-A100-SXM4-80GB | qwen3:30b | 18.56 | 100% | usable | 161.3 | 100% | 823 | 80% | 0% | 823 | 1150 | 0.0% |
| unity-NVIDIA-A100-SXM4-80GB | qwen3:32b | 20.2 | 100% | usable | 43.5 | 100% | 1120 | 86% | 0% | 1120 | 10107 | 0.0% |
| unity-NVIDIA-A100-SXM4-80GB | llama3.3:70b | 42.52 | 100% | usable | 24.8 | 80% | 84 | 0% | 0% | 105 | 1915 | 2.8% |
| unity-NVIDIA-A100-SXM4-80GB | gpt-oss:120b | 65.37 | 100% | usable | 118.0 | 100% | 142 | 48% | 0% | 142 | 318 | 0.0% |
| unity-NVIDIA-A100-SXM4-80GB | qwen3:235b | 142.15 | 100% | unusable | 0.3 | 100% | 460 | 100% | 0% | 460 | 149214 | 0.0% |
| unity-NVIDIA-H100-80GB-HBM3 | qwen3:0.6b | 0.52 | 100% | usable | 576.8 | 91% | 1002 | 86% | 0% | 1100 | 459 | 8.2% |
| unity-NVIDIA-H100-80GB-HBM3 | qwen3:1.7b | 1.36 | 100% | usable | 475.2 | 100% | 1235 | 85% | 0% | 1235 | 843 | 0.0% |
| unity-NVIDIA-H100-80GB-HBM3 | llama3.2:3b | 2.02 | 100% | usable | 382.3 | 71% | 73 | 0% | 0% | 102 | 95 | 11.8% |
| unity-NVIDIA-H100-80GB-HBM3 | qwen3:4b | 2.5 | 100% | usable | 287.0 | 100% | 1180 | 86% | 0% | 1180 | 1534 | 0.0% |
| unity-NVIDIA-H100-80GB-HBM3 | gemma3:4b | 3.35 | 100% | usable | 271.6 | 93% | 240 | 0% | 0% | 257 | 324 | 0.1% |
| unity-NVIDIA-H100-80GB-HBM3 | qwen3:8b | 5.23 | 100% | usable | 230.7 | 100% | 1101 | 86% | 0% | 1101 | 2268 | 0.0% |
| unity-NVIDIA-H100-80GB-HBM3 | gemma3:12b | 8.16 | 100% | usable | 149.7 | 100% | 98 | 0% | 0% | 98 | 272 | 0.0% |
| unity-NVIDIA-H100-80GB-HBM3 | qwen3:14b | 9.28 | 100% | usable | 145.9 | 100% | 886 | 87% | 0% | 886 | 3039 | 0.0% |
| unity-NVIDIA-H100-80GB-HBM3 | gpt-oss:20b | 13.79 | 100% | usable | 264.7 | 100% | 160 | 65% | 0% | 160 | 261 | 0.0% |
| unity-NVIDIA-H100-80GB-HBM3 | gemma3:27b | 17.41 | 100% | usable | 83.7 | 100% | 117 | 0% | 0% | 117 | 729 | 0.0% |
| unity-NVIDIA-H100-80GB-HBM3 | qwen3:30b | 18.56 | 100% | usable | 266.1 | 100% | 829 | 81% | 0% | 829 | 990 | 0.0% |
| unity-NVIDIA-H100-80GB-HBM3 | qwen3:32b | 20.2 | 100% | usable | 72.2 | 100% | 883 | 88% | 0% | 883 | 6837 | 0.0% |
| unity-NVIDIA-H100-80GB-HBM3 | llama3.3:70b | 42.52 | 100% | usable | 40.2 | 100% | 125 | 0% | 0% | 125 | 2170 | 0.0% |
| unity-NVIDIA-H100-80GB-HBM3 | gpt-oss:120b | 65.37 | 100% | usable | 191.9 | 100% | 136 | 44% | 0% | 136 | 294 | 0.0% |
| unity-NVIDIA-H100-80GB-HBM3 | qwen3:235b | 142.15 | 100% | unusable | 0.3 | 100% | 411 | 100% | 0% | 411 | 187142 | 0.0% |
| unity-NVIDIA-L40S | qwen3:0.6b | 0.52 | 100% | usable | 514.9 | 78% | 1322 | 92% | 4% | 1700 | 722 | 41.7% |
| unity-NVIDIA-L40S | qwen3:1.7b | 1.36 | 100% | usable | 349.1 | 100% | 1210 | 85% | 0% | 1210 | 922 | 0.0% |
| unity-NVIDIA-L40S | llama3.2:3b | 2.02 | 100% | usable | 258.1 | 69% | 73 | 0% | 0% | 106 | 114 | 8.9% |
| unity-NVIDIA-L40S | qwen3:4b | 2.5 | 100% | usable | 199.8 | 100% | 1134 | 86% | 0% | 1134 | 1671 | 0.0% |
| unity-NVIDIA-L40S | gemma3:4b | 3.35 | 100% | usable | 191.7 | 93% | 218 | 0% | 0% | 233 | 323 | 0.1% |
| unity-NVIDIA-L40S | qwen3:8b | 5.23 | 100% | usable | 122.1 | 100% | 1086 | 86% | 0% | 1086 | 2778 | 0.0% |
| unity-NVIDIA-L40S | gemma3:12b | 8.16 | 100% | usable | 80.3 | 100% | 113 | 0% | 0% | 113 | 406 | 0.0% |
| unity-NVIDIA-L40S | qwen3:14b | 9.28 | 100% | usable | 72.1 | 100% | 919 | 88% | 0% | 919 | 3907 | 0.0% |
| unity-NVIDIA-L40S | gpt-oss:20b | 13.79 | 100% | usable | 152.9 | 100% | 155 | 66% | 0% | 155 | 287 | 0.0% |
| unity-NVIDIA-L40S | gemma3:27b | 17.41 | 100% | usable | 39.5 | 100% | 98 | 0% | 0% | 98 | 750 | 0.0% |
| unity-NVIDIA-L40S | qwen3:30b | 18.56 | 100% | usable | 211.0 | 100% | 780 | 80% | 0% | 780 | 936 | 0.0% |
| unity-NVIDIA-L40S | qwen3:32b | 20.2 | 100% | usable | 33.6 | 100% | 983 | 89% | 0% | 983 | 9492 | 0.0% |
| unity-NVIDIA-L40S | llama3.3:70b | 42.52 | 100% | usable | 17.6 | 80% | 101 | 0% | 0% | 126 | 2664 | 3.0% |
| unity-NVIDIA-L40S | gpt-oss:120b | 65.37 | 97% | unusable | 1.4 | 100% | 52 | 94% | 0% | 52 | 3286 | 0.0% |

## Accuracy by difficulty (all machines pooled)
| Model | easy | medium | hard | overall | answers |
|---|---|---|---|---|---|
| qwen3:0.6b | 91% | 92% | 42% | 81.4% | 285 |
| qwen3:1.7b | 99% | 95% | 86% | 94.7% | 285 |
| llama3.2:3b | 79% | 75% | 67% | 74.7% | 285 |
| qwen3:4b | 100% | 99% | 98% | 99.3% | 303 |
| gemma3:4b | 80% | 100% | 98% | 93.0% | 300 |
| qwen3:8b | 100% | 100% | 98% | 99.6% | 285 |
| gemma3:12b | 81% | 99% | 100% | 93.2% | 190 |
| qwen3:14b | 100% | 100% | 100% | 100.0% | 160 |
| gpt-oss:20b | 100% | 100% | 100% | 100.0% | 270 |
| gemma3:27b | 100% | 100% | 100% | 100.0% | 55 |
| qwen3:30b | 100% | 100% | 100% | 100.0% | 270 |
| qwen3:32b | 100% | 100% | 100% | 100.0% | 55 |
| llama3.3:70b | 82% | 89% | 64% | 81.8% | 55 |
| gpt-oss:120b | 100% | 100% | 100% | 100.0% | 93 |
| qwen3:235b | 100% | 100% | - | 100.0% | 6 |

## Per prompt: share of correct answers
| Task | Expected | qwen3:0.6b | qwen3:1.7b | llama3.2:3b | qwen3:4b | gpt-oss:120b | qwen3:235b | gemma3:4b | qwen3:8b | gemma3:12b | qwen3:14b | gpt-oss:20b | qwen3:30b | gemma3:27b | qwen3:32b | llama3.3:70b |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| math-01 | 391 | 19/19 | 19/19 | 18/19 | 21/21 | 7/7 | 2/2 | 20/20 | 19/19 | 14/14 | 12/12 | 18/18 | 18/18 | 5/5 | 5/5 | 5/5 |
| fact-01 | Canberra | 16/19 | 18/19 | 19/19 | 21/21 | 7/7 | 2/2 | 20/20 | 19/19 | 12/12 | 10/10 | 18/18 | 18/18 | 3/3 | 3/3 | 3/3 |
| reason-01 | 6:05 PM | 15/19 | 17/19 | 13/19 | 21/21 | 7/7 | 2/2 | 20/20 | 19/19 | 14/14 | 12/12 | 18/18 | 18/18 | 5/5 | 5/5 | 5/5 |
| cs-01 | 1101 | 16/19 | 19/19 | 19/19 | 20/20 | 6/6 | - | 20/20 | 19/19 | 12/12 | 10/10 | 18/18 | 18/18 | 3/3 | 3/3 | 3/3 |
| trap-01 | 9.9 | 17/19 | 18/19 | 0/19 | 19/20 | 6/6 | - | 20/20 | 19/19 | 12/12 | 10/10 | 18/18 | 18/18 | 3/3 | 3/3 | 0/3 |
| math-02 | 33 | 17/19 | 19/19 | 0/19 | 20/20 | 6/6 | - | 0/20 | 19/19 | 0/12 | 10/10 | 18/18 | 18/18 | 3/3 | 3/3 | 0/3 |
| word-01 | $3.50 | 14/19 | 16/19 | 18/19 | 20/20 | 6/6 | - | 20/20 | 19/19 | 11/12 | 10/10 | 18/18 | 18/18 | 3/3 | 3/3 | 3/3 |
| word-02 | 18 | 19/19 | 19/19 | 19/19 | 20/20 | 6/6 | - | 20/20 | 19/19 | 14/14 | 12/12 | 18/18 | 18/18 | 5/5 | 5/5 | 5/5 |
| word-03 | $0.05 | 19/19 | 18/19 | 19/19 | 20/20 | 6/6 | - | 20/20 | 19/19 | 12/12 | 10/10 | 18/18 | 18/18 | 3/3 | 3/3 | 3/3 |
| word-04 | 5 | 2/19 | 13/19 | 9/19 | 19/20 | 6/6 | - | 19/20 | 18/19 | 12/12 | 10/10 | 18/18 | 18/18 | 3/3 | 3/3 | 3/3 |
| eq-01 | x = 12 | 18/19 | 19/19 | 19/19 | 20/20 | 6/6 | - | 20/20 | 19/19 | 12/12 | 10/10 | 18/18 | 18/18 | 3/3 | 3/3 | 3/3 |
| eq-02 | x = 7, y = 3 | 19/19 | 19/19 | 19/19 | 20/20 | 6/6 | - | 20/20 | 19/19 | 14/14 | 12/12 | 18/18 | 18/18 | 5/5 | 5/5 | 5/5 |
| eq-03 | x = 2 and x = 3 | 19/19 | 19/19 | 19/19 | 20/20 | 6/6 | - | 20/20 | 19/19 | 12/12 | 10/10 | 18/18 | 18/18 | 3/3 | 3/3 | 3/3 |
| logic-01 | yes | 19/19 | 19/19 | 12/19 | 20/20 | 6/6 | - | 20/20 | 19/19 | 12/12 | 10/10 | 18/18 | 18/18 | 3/3 | 3/3 | 3/3 |
| logic-02 | 3 | 3/19 | 18/19 | 10/19 | 20/20 | 6/6 | - | 20/20 | 19/19 | 14/14 | 12/12 | 18/18 | 18/18 | 5/5 | 5/5 | 1/5 |

## Anomalies
Results that need a second look. Every one is still counted in the accuracy above with the grade shown.

| Anomaly | Answers | Meaning |
|---|---|---|
| token_cap_no_answer | 38 | hit the output-token cap before giving any answer (graded no_answer) |
| token_cap_answered | 1 | hit the cap, but graded on an answer already stated in the text |
| empty_answer | 31 | no answer text at all (usually thinking used the whole token budget) |
| regraded | 3 | grade changed after review |
| judgment_call | 1 | borderline grade kept after review |

### Answers that hit the token cap
| Computer | Model | Cap (tokens) | Hit cap | of answers | Still correct | Wrong | No answer |
|---|---|---|---|---|---|---|---|
| rtx3050ti-laptop | qwen3:1.7b | 2048 | 5 | 30 | 1 | 0 | 4 |
| rtx5070ti-desktop | qwen3:0.6b | 4096 | 5 | 45 | 0 | 0 | 5 |
| m1-macbook | qwen3:0.6b | 2048 | 4 | 30 | 0 | 0 | 4 |
| m1-macbook | qwen3:1.7b | 2048 | 4 | 30 | 0 | 0 | 4 |
| rtx3050ti-laptop | qwen3:0.6b | 2048 | 4 | 30 | 0 | 0 | 4 |
| unity-NVIDIA-A100-SXM4-80GB | qwen3:0.6b | 8192 | 4 | 45 | 0 | 0 | 4 |
| rtx5070ti-desktop | qwen3:1.7b | 4096 | 3 | 45 | 0 | 0 | 3 |
| rx9070xt-desktop | qwen3:0.6b | 4096 | 3 | 45 | 0 | 0 | 3 |
| rtx3050ti-laptop | qwen3:4b | 2048 | 2 | 30 | 0 | 0 | 2 |
| rx9070xt-desktop | qwen3:1.7b | 4096 | 2 | 45 | 0 | 0 | 2 |
| unity-NVIDIA-L40S | qwen3:0.6b | 8192 | 2 | 45 | 0 | 0 | 2 |
| rtx3050ti-laptop | qwen3:8b | 2048 | 1 | 15 | 0 | 0 | 1 |

### Reviewed grades
| Computer | Model | Task | Grade | Flags | Review |
|---|---|---|---|---|---|
| rtx3050ti-laptop | qwen3:1.7b | reason-01 | correct | token_cap_answered;judgment_call | judgment call 2026-12-14: kept correct. The working states 6:05 PM; cut off while writing the boxed final answer. |
| rtx3050ti-laptop | qwen3:8b | word-04 | no_answer | token_cap_no_answer;regraded | regraded 2026-12-14: correct -> no_answer. Cut off mid-working with no final answer; found by reviewing every cut-off answer that was graded correct. |
| rtx5070ti-desktop | qwen3:1.7b | word-04 | no_answer | token_cap_no_answer;regraded | regraded 2026-12-14: correct -> no_answer. Cut off mid-working with no final answer; found by reviewing every cut-off answer that was graded correct. |
| rtx5070ti-desktop | qwen3:1.7b | word-04 | no_answer | token_cap_no_answer;regraded | regraded 2026-12-14: correct -> no_answer. Cut off mid-working with no final answer; found by reviewing every cut-off answer that was graded correct. |

### Cross-check of the Claude grades
check_grades.py re-graded all 1705 unique answers with fixed rules (no AI). It disagreed with the current grade on 39 (2.3%); each disagreement was read in full:

| Resolution | Unique answers |
|---|---|
| grade right: rules missed a correct answer | 25 |
| grade right: rules passed a wrong answer | 6 |
| same outcome: cut off, rules read the partial text as wrong | 4 |
| grade was wrong: regraded correct -> no_answer | 3 |
| judgment call: kept correct | 1 |

## How to read this
- **Verdict**: usable / sluggish / unusable from RAM use, swap growth, stutter probe and tok/s (thresholds in each run's meta.json). The biggest usable model is the practical limit of that machine.
- **Thinking share**: fraction of generated tokens spent on hidden reasoning.
- **Runaway**: answers that hit the token cap - usually thinking that never converged.
- **Tokens/correct, J/correct**: total cost divided by correct answers - the resource-waste metric.
- **Tokens on wrong answers**: share of all generated tokens that produced a wrong answer.
- Accuracy is pooled across machines per model: quantized weights are identical everywhere, so differences between machines are sampling noise.
- **Anomalies** are flagged automatically (`anomaly` column in to_grade.csv and responses_all.csv); see the analyze.py docstring for each flag.
