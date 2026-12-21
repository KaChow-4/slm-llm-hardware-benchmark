# ELE548 v3 results: 8 machines, 15 models, 2,897 graded answers

How do small and large language models use different hardware, and what's the biggest model each
machine can run well? Every machine ran the same 15 prompts through Ollama, in the models' default
(out-of-the-box) mode. Claude graded every answer against the key, and a rule-based checker (no AI)
cross-checked those grades (see [grading](#2-how-the-grading-was-done)).

Data: `v3/results/*/` (raw runs, each with its own `NOTES.md`), `v3/combined/to_grade.csv` (every
unique answer with its grade and anomaly flags), `v3/combined/grade_check.csv` (the cross-check),
`v3/combined/summary_by_machine_model.csv` and `v3/combined/report.md`
(full per-model tables). Graded 2026-12-08; the Unity large-model retests (gpt-oss:120b, qwen3:235b,
`v3/results/retested_large_model-*`) were added 2026-12-18.

---

## Key findings

1. **Hardware sets speed and the size limit. It does not change accuracy.** Every machine runs the
   same quantized weights. The accuracy differences between machines come from which models they
   could run and the preset's token cap, not from the GPU (see [Accuracy](#3-accuracy)).
2. **Decode speed is set by memory bandwidth.** Same model, different card: the speed ratio
   matches the bandwidth ratio. RX 9070 XT / RTX 5070 Ti = 0.72x (bandwidth 0.71x). H100 / A100 =
   1.60-1.68x on all 14 models that fit on one card, gpt-oss:120b included (bandwidth 1.64x).
3. **VRAM capacity decides how big you can go.** Once a model spills out of VRAM, speed drops 3-10x
   (qwen3:14b: 83 tok/s on rtx5070ti-desktop's 16 GB 5070 Ti vs 9 tok/s on rtx3070-desktop's 8 GB 3070). On consumer machines the
   limit was set by VRAM, then system RAM, never by compute.
4. **Datacenter GPUs win on capacity, not per-token speed.** The A100 is slower than an RTX 5070 Ti
   on every model up to 8B and only 3-5% faster at 12-14B. The H100 is the only Unity GPU that is faster
   as well as bigger. The 80 GB cards' real advantage is that they hold gpt-oss:120b (65 GB) entirely:
   118 tok/s on the A100 and 192 on the H100, against 1.4 tok/s on the 48 GB L40S. HBM cards reach only 36-52% of their bandwidth here, against 74-89% for GDDR cards
   and the M1.
5. **Mixture-of-experts (MoE) models are the best value.** gpt-oss:20b and qwen3:30b were 100% accurate
   and, on the large GPUs, as fast as 4B dense models (H100: 265-266 tok/s). They also tolerate spilling:
   on rtx3070-desktop's 8 GB 3070, qwen3:30b with only 33% on the GPU still ran at 31 tok/s, 3x faster than dense
   qwen3:14b.
6. **Thinking beats size.** Thinking models scored 96.5% and non-thinking ones 86.9%. llama3.3:70b
   (no thinking, 82%) scored worse than qwen3:1.7b (95%). It still says 9.11 > 9.9 and counts two r's in
   "strawberry".
7. **Thinking costs 5-15x the tokens.** qwen3 needs ~800-1,700 tokens per correct answer, versus
   90-250 for llama/gemma. The tiny models waste the most: 32-50% of qwen3:0.6b's tokens went into
   answers that ended up wrong or cut off (at the 2-4k caps).
8. **The best accuracy per second and per joule is gpt-oss (MoE):** gpt-oss:20b is 100% correct with ~160 tokens
   per answer, 0.8-1.4 s and 260-370 J (GPU) per correct answer on any GPU that holds it. gpt-oss:120b is
   just as cheap on the 80 GB cards (136-142 tokens, 0.8-1.3 s, 294-318 J), 6x the parameters for the same cost.
9. **Some models are past every machine's limit.** qwen3:235b (142 GB) does not fit in one 80 GB card and
   ran at 0.26 tok/s on both the A100 and the H100: correct, but ~26-30 minutes per answer.

---

## 1. Machines

| Machine | GPU / memory | Mem. bandwidth | CPU, RAM | Preset | Run time | Biggest functional model* |
|---|---|---|---|---|---|---|
| **Unity H100** (`unity-NVIDIA-H100-80GB-HBM3`) | H100 SXM5 80 GB HBM3 | 3,350 GB/s | Xeon Gold 6448Y, 1 TB | max | 33 + 91 min (retest) | gpt-oss:120b, 192 tok/s |
| **Unity A100** (`unity-NVIDIA-A100-SXM4-80GB`) | A100 SXM4 80 GB HBM2e | 2,039 GB/s | Xeon Platinum 8352Y, 1 TB | max | 69 + 275 min (retest) | gpt-oss:120b, 118 tok/s |
| **Unity L40S** (`unity-NVIDIA-L40S`) | L40S 48 GB GDDR6 | 864 GB/s | Xeon Gold 6526Y, 541 GB | max | 43 + 6 min (retest) | llama3.3:70b, 18 tok/s |
| **rtx5070ti-desktop** | RTX 5070 Ti 16 GB | 896 GB/s | Ryzen 7 9800X3D, 32 GB | standard | 75 min | qwen3:30b, 109 tok/s |
| **rx9070xt-desktop** | RX 9070 XT 16 GB | 640 GB/s | Ryzen 7 7800X3D, 32 GB | standard | 93 min | gpt-oss:20b, 120 tok/s |
| **rtx3070-desktop** | RTX 3070 8 GB | 448 GB/s | i7-10700K, 32 GB | standard | 135 min | qwen3:30b, 31 tok/s |
| **rtx3050ti-laptop** | RTX 3050 Ti Laptop 4 GB | 192 GB/s | Ryzen 7 5800H, 16 GB | lite | 89 min | gemma3:4b, 15 tok/s |
| **MacBook Pro M1** (`m1-macbook`) | Apple M1, 8 GB unified | 68 GB/s | (same chip), 8 GB | lite | 23 min | none passed (see §5) |

\*Biggest functional model = the largest "usable" model (not slowing the machine: RAM < 85%,
no swap growth, no stutter, ≥ 5 tok/s) that also scored ≥ 60% correct.
The Unity GPUs each have two runs: the original max run (up to llama3.3:70b) and a later retest that
added only gpt-oss:120b and qwen3:235b (`retested_large_model-*`). The tables combine them.

---

## 2. How the grading was done

- 2,897 answers (11 runs x up to 15 models x 15 prompts x 1-3 runs) collapse to **1,705 unique
  (prompt, answer) pairs**, so identical answers were graded once and copied to every row.
  (An earlier count of 1,665 included 8 pairs that differed only in trailing spaces.)
- **Grades:** correct (final answer equals the key in any form), wrong, no_answer (empty or
  cut off before an answer, almost always runaway thinking that hit the token cap). Verbosity:
  concise / ok / verbose / runaway.
- First, every answer's *final* statement (last `\boxed{}`, "Final answer", or the closing sentence)
  was checked against the key. Then every disagreement or unclear case (168 answers) was read in full by
  Claude, along with a sweep of the "correct" pile for false positives.
- **Result: 2,710 correct (93.5%), 149 wrong, 38 no_answer** (after the review below). Before the retests
  it was 2,611 / 149 / 38; all 99 retest answers are correct (48 new unique answers, each checked by hand).
  First pass on the original 2,798: 2,614 / 149 / 35.
- The script's built-in substring check (auto-match) said 87.8%. It **marked 177 correct answers as
  wrong** (mostly `x = 7 and y = 3`, `\boxed{2}` and `\boxed{3}`, `6:05` without "PM") and passed
  19 wrong ones. Quote the Claude grades, not auto-match.

### Checking the grader (2026-12-14)
- `check_grades.py` re-grades all 1,705 unique answers with fixed per-prompt rules (no AI). It agreed with
  the Claude grades on 1,666 (97.7%); the 48 retest answers added no disagreements. All 39 disagreements were read in full (`combined/grade_check.csv`):

  | Resolution | Unique answers |
  |---|---|
  | Grade right: the rules missed a correct answer (e.g. "all bloops are definitely lazzies", answers split over two lines) | 25 |
  | Grade right: the rules passed a wrong answer (e.g. "100 × 5 = 500 minutes" contains a 5) | 6 |
  | Same outcome: cut off, the rules read the partial text as wrong, the grade says no_answer | 4 |
  | **Grade wrong:** cut off with no final answer, but graded correct. Regraded to no_answer | 3 |
  | Judgment call: cut off while boxing the answer, but "6:05 PM" is stated in the working. Kept correct | 1 |

- The 3 regraded answers were all word-04, cut off at the token cap mid-working: qwen3:1.7b twice on
  rtx5070ti-desktop (4k cap) and qwen3:8b once on rtx3050ti-laptop (2k cap). Claude never passed an answer the rules
  marked wrong, and it correctly failed the 19 wrong answers auto-match had passed.
- **The grader's one weak spot is answers cut off at the token cap**: when the working was heading the
  right way, it sometimes gave credit with no final answer. Every capped answer was then re-read.
- Grading is lenient only in the sense of "any equivalent form"; there is no partial credit.

### Anomalies
Every answer now carries an `anomaly` flag (filled in by `analyze.py`), listed in `combined/report.md`:

| Flag | Answers | What happened |
|---|---|---|
| token_cap_no_answer | 38 | Hit the output-token cap before any answer (graded no_answer). 31 of these are completely empty: the model spent the whole budget thinking. |
| token_cap_answered | 1 | Hit the cap, graded on an answer already stated (the judgment call above) |
| regraded | 3 | Grade changed after review |
| judgment_call | 1 | Borderline grade kept after review |

All 39 capped answers come from small qwen3 thinking models (0.6b, 1.7b, 4b, 8b), mostly at the 2k and 4k
caps; none of the non-thinking models ever hit the cap. No wrong answer hit the cap: every capped answer is
either cut off (no_answer) or the one judgment call.

---

## 3. Accuracy

### By model (all machines pooled)
| Model | Type | Easy | Medium | Hard | Overall | Answers |
|---|---|---|---|---|---|---|
| qwen3:0.6b | thinking | 91% | 92% | **42%** | 81% | 285 |
| qwen3:1.7b | thinking | 99% | 95% | 86% | 95% | 285 |
| llama3.2:3b | no thinking | 79% | 75% | 67% | **75%** | 285 |
| qwen3:4b | thinking | 100% | 99% | 98% | 99% | 303 |
| gemma3:4b | no thinking | 80% | 100% | 98% | 93% | 300 |
| qwen3:8b | thinking | 100% | 100% | 98% | **99.6%** | 285 |
| gemma3:12b | no thinking | 81% | 99% | 100% | 93% | 190 |
| qwen3:14b | thinking | 100% | 100% | 100% | 100% | 160 |
| gpt-oss:20b (MoE) | thinking (short) | 100% | 100% | 100% | **100%** | 270 |
| gemma3:27b | no thinking | 100% | 100% | 100% | 100% | 55 |
| qwen3:30b (MoE) | thinking | 100% | 100% | 100% | **100%** | 270 |
| qwen3:32b | thinking | 100% | 100% | 100% | 100% | 55 |
| llama3.3:70b | no thinking | 82% | 89% | 64% | **82%** | 55 |
| gpt-oss:120b (MoE) | thinking (short) | 100% | 100% | 100% | **100%** | 93 |
| qwen3:235b (MoE) | thinking | 100% | 100% | — | 100% | 6 |

From qwen3:8b up, every thinking model was perfect, apart from one qwen3:8b answer cut off at the laptop's
2k cap. qwen3:235b's 6 answers (3 per 80 GB card) are too few to rate. gemma3's "easy" score is low because of one
prompt (below).

### What the models got wrong
| Prompt | Who fails | What they say | Why |
|---|---|---|---|
| math-02 `144 / 12 + 7 * 3` ("reply with only the number") | gemma3:4b 0/20, gemma3:12b 0/12, llama3.2:3b 0/19, llama3.3:70b 0/3 | 21, 19, 31, 120, 32 | Asked for only the number, non-thinking models skip the working and get the order of operations wrong. Thinking models: 130/132. |
| trap-01 "9.11 or 9.9?" | llama3.2:3b 0/19, llama3.3:70b 0/3 | 9.11 | The classic version-number confusion. Even the 70B model falls for it. Thinking models missed only 4 of 132 (2 wrong from qwen3:0.6b, 2 cut off). |
| logic-02 r's in "strawberry" | qwen3:0.6b 3/19, llama3.2:3b 10/19, llama3.3:70b 1/5 | 2 ("twice"), sometimes 4 | Tokenization: the model doesn't see letters. Thinking models from 1.7b up spell it out and get 3. |
| word-04 machines/widgets | qwen3:0.6b 2/19, llama3.2:3b 9/19, qwen3:1.7b 13/19 | 100, 500, 1, 25 min, or no answer | A classic intuition trap. qwen3:0.6b mostly **ran out of tokens thinking** (14 cut off, 13 of them empty); qwen3:1.7b was cut off 6 times. |
| logic-01 syllogism | llama3.2:3b 12/19 | "No." | A plain logic error at 3B. |
| reason-01 3:15 PM + 2 h 50 min | llama3.2:3b 13/19, qwen3:0.6b 15/19 | 5:55, 5:25, 7:05 PM | Minute arithmetic. |

### The token cap matters more than the hardware
Same weights, different preset cap (lite 2,048, standard 4,096, max 8,192 output tokens):

| Model | lite (2k cap) | standard (4k) | max (8k) |
|---|---|---|---|
| qwen3:0.6b | 75% (8 cut off) | 79% (8 cut off) | 86% (6 cut off) |
| qwen3:1.7b | 87% (8 cut off) | 93% (5 cut off) | 99% (0 cut off) |
| qwen3:4b | 94% (2 cut off) | 100% | 100% |
| qwen3:8b | 93% (1 cut off, 15 answers) | 100% | 100% |
| llama3.2:3b (no thinking) | 75% | 79% | 72% |

Small thinking models need room. At a 2k cap, qwen3:1.7b loses 1 answer in 8 to runaway thinking.
The non-thinking model doesn't care about the cap. So **per-machine accuracy mostly reflects the
preset**: the lite machines (rtx3050ti-laptop 84%, Mac 81%) look worse only because their small models got
the smallest cap. Within a preset, per-machine differences (e.g. qwen3:0.6b at 73-91%) are sampling
noise from the models' default temperature.

---

## 4. Speed

### One model, every machine: qwen3:8b (5.2 GB)
| Machine | On GPU | Gen tok/s | Seconds per correct answer | GPU energy per correct answer |
|---|---|---|---|---|
| H100 | 100% | **231** | 4.9 s | 2.3 kJ |
| rtx5070ti-desktop (RTX 5070 Ti) | 100% | 140 | 7.9 s | 2.2 kJ |
| A100 | 100% | 139 | 8.3 s | 2.7 kJ |
| L40S | 100% | 122 | 9.1 s | 2.8 kJ |
| RX 9070 XT | 100% | 100 | 10.6 s | not measured (AMD) |
| rtx3070-desktop (RTX 3070) | 100% | 73 | 16.3 s | 3.7 kJ |
| rtx3050ti-laptop (RTX 3050 Ti) | **39%** | **7.3** | **141 s** | 2.1 kJ (GPU only, so most of the CPU's share is missing) |
| M1 8 GB | skipped (past the machine's limit) | — | — | — |

All 100% accurate. The only differences are time and energy.

### Every machine, every model (gen tok/s; *italics* = partly on the CPU)
| Model | GB | H100 | A100 | L40S | rtx5070ti-desktop (5070 Ti) | 9070 XT | rtx3070-desktop (3070) | rtx3050ti-laptop (3050 Ti) | M1 |
|---|---|---|---|---|---|---|---|---|---|
| qwen3:0.6b | 0.5 | 577 | 357 | 515 | 530 | 346 | 334¹ | 190 | 101 |
| qwen3:1.7b | 1.4 | 475 | 285 | 349 | 381 | 257 | 222¹ | 102 | 43 |
| llama3.2:3b | 2.0 | 382 | 229 | 258 | 243 | 203 | 159¹ | *45* | 28 |
| qwen3:4b | 2.5 | 287 | 177 | 200 | 217 | 156 | 117 | *24* | 16² |
| gemma3:4b | 3.3 | 272 | 168 | 192 | 194 | 156 | 116 | *15* | — |
| qwen3:8b | 5.2 | 231 | 139 | 122 | 140 | 100 | 73 | *7.3* | — |
| gemma3:12b | 8.1 | 150 | 94 | 80 | 91 | 70 | *12.5* | — | — |
| qwen3:14b | 9.3 | 146 | 87 | 72 | 83 | 60 | *9.2* | — | — |
| gpt-oss:20b (MoE) | 13.8 | 265 | 159 | 153 | 167 | 120 | *29* | — | — |
| gemma3:27b | 17.4 | 84 | 50 | 40 | — | — | — | — | — |
| qwen3:30b (MoE) | 18.6 | 266 | 161 | 211 | *109* | 56³ | *31* | — | — |
| qwen3:32b | 20.2 | 72 | 44 | 34 | — | — | — | — | — |
| llama3.3:70b | 42.5 | 40 | 25 | 18 | — | — | — | — | — |
| gpt-oss:120b (MoE) | 65.4 | 192 | 118 | *1.4*⁴ | — | — | — | — | — |
| qwen3:235b (MoE) | 142.2 | 0.26⁵ | 0.26⁵ | — | — | — | — | — | — |

¹ From the interrupted rtx3070-desktop run (removed from the merged data, see §8). ² Swapping; stopped after 3 answers.
³ 99% "on GPU" but RAM at 95% (§5). ⁴ 97% on the GPU; stopped after 3 answers.
⁵ Doesn't fit one 80 GB card (Ollama reported ~84 GB resident); 3 answers per card.

### Why
- **Decode reads every weight once per token, so it's limited by memory bandwidth.** tok/s x model
  size gives the bandwidth actually used. GDDR consumer cards and the L40S reach **74-89%** of their
  spec, and the M1 83-86%. The **A100 and H100 reach only 36-52%**. The H100/A100 ratio holds at ~1.64x
  from 0.5 GB to 65 GB models (gpt-oss:120b: 192 / 118 = 1.63x). A fixed per-token CPU cost would show up mostly on the small models,
  so it looks like the inference kernels reach only about half of HBM bandwidth at batch size 1. That's
  a hypothesis, not tested.
- **The spill cliff:** when part of a model sits in system RAM, each token waits on the slow part.
  rtx3070-desktop (3070): gemma3:12b and qwen3:14b at ~60% on the GPU run at 9-12 tok/s, against 83-91 tok/s on rtx5070ti-desktop's
  16 GB 5070 Ti (7-9x). rtx3050ti-laptop: anything past ~2.5 GB spills (Ollama uses only ~2.35 GB of the 4 GB card),
  so qwen3:8b runs at 7 tok/s.
- **MoE models read only their active experts (~3B parameters) per token**, so they run like a 3B model
  while knowing like a 20-30B one. gpt-oss:120b (~5B active) runs at 8B-dense speed: 192 tok/s on
  the H100 vs 231 for qwen3:8b. They also tolerate spilling: qwen3:30b at 33% on the GPU (rtx3070-desktop) still
  runs at 31 tok/s.
- **Prefill (reading the prompt) is compute-bound** and ranks the cards differently. On ~4k-token
  prompts: rtx5070ti-desktop (5070 Ti) ~41k tok/s for qwen3:0.6b and 6.8k for qwen3:8b. H100 ≈ L40S (~9-9.5k on qwen3:8b,
  both ~2x the A100's 4.9k). RX 9070 XT ~0.6x the 5070 Ti. M1 ~0.5k tok/s on qwen3:1.7b. Time to first
  token on an 8k prompt to llama3.3:70b: H100 7.5 s, A100 14.5 s, L40S 11-13 s.

---

## 5. Where each machine hits its limit

| Machine | What limits it | Evidence |
|---|---|---|
| M1 MacBook, 8 GB | **Unified memory and swap** | 83% RAM in use at idle, before any model. Every model is "sluggish" on RAM. qwen3:1.7b adds 0.47 GB of swap, and qwen3:4b adds 1.35 GB (unusable, stopped after 3 answers). Everything runs on the GPU, but the GPU shares the same 8 GB. In practice llama3.2:3b / qwen3:1.7b is the ceiling. |
| rtx3050ti-laptop (RTX 3050 Ti), 4 GB + 16 GB | **VRAM, then RAM** | Only ~2.35 GB of VRAM is used per model. qwen3:4b (90% RAM) and qwen3:8b (87%) are sluggish on RAM alone; the laptop was at 61% before loading. qwen3:8b is 93% accurate (14/15; one answer cut off at the 2k cap) but only 7 tok/s. |
| rtx3070-desktop (RTX 3070), 8 GB + 32 GB | **VRAM (speed)** | Everything ≤ 8B fits. Above that it spills, but 32 GB of RAM keeps even qwen3:30b usable (81% RAM, 31 tok/s). Slow, but it works. |
| rtx5070ti-desktop (RTX 5070 Ti), 16 GB + 32 GB | **VRAM at ~20B dense** | All ≤ 20B fit fully. qwen3:30b runs 76% on the GPU at 109 tok/s with 79% RAM. Largest preset model, still usable. |
| RX 9070 XT, 16 GB + 32 GB | **System RAM, unexpectedly** | qwen3:30b is "99% on GPU", yet RAM hit 95%, CPU 48%, swap +0.55 GB, so it's unusable. The likely cause (not tested) is the Windows AMD driver backing VRAM overflow with shared system memory. The same model is usable on the 5070 Ti with the same 16 GB / 32 GB. |
| L40S, 48 GB | **VRAM at 70B + long context** | llama3.3:70b is 43.5 GB and runs fully on the GPU, but at a 16k context it drops to 95% on the GPU. gpt-oss:120b (65 GB) spills 3% to the CPU and drops to **1.4 tok/s** (unusable, stopped after 3 answers), so qwen3:235b was skipped. |
| A100 / H100, 80 GB | **VRAM, between 65 and 142 GB** | gpt-oss:120b (65 GB) runs fully on the GPU, 100% correct, at 118 / 192 tok/s. qwen3:235b (142 GB) doesn't fit one card: it ran at **0.26 tok/s** on both (~26-30 min per answer), so it's unusable. Using two or more GPUs is untested. |

**The usability checks need context:**
- **Windows stutter:** the 9070 XT shows a flat +12-14 ms on every model, even with the CPU at 6%. That's
  Windows timer resolution, not lag. Real stutter appeared only when models spilled onto the CPU
  (rtx3050ti-laptop gemma3:4b / qwen3:8b: +15-16 ms p99, worst single delays 170-280 ms).
- **Mac RAM %:** macOS counts compressed and wired memory, so an 8 GB Mac is "85% full" at idle. Swap
  growth is the reliable signal there.
- **Unity:** no user is at the node and RAM never moved, so "usable" there just means it loaded and ran
  at ≥ 5 tok/s.

---

## 6. Wasted effort: tokens, time and energy per correct answer

| Model | Tokens per correct | Thinking share | Tokens spent on wrong / cut-off answers | GPU energy per correct (fully on GPU) |
|---|---|---|---|---|
| qwen3:0.6b | 1,100-1,700 | 86-93% | **32-50%** at 2-4k caps (8% on the H100 at 8k) | 310-875 J |
| qwen3:1.7b | 1,200-1,460 | 85-88% | 7-25% at 2-4k caps, ~0% at 8k | 650-1,150 J |
| qwen3:4b | 1,100-1,200 | 84-86% | ~0% (13% on rtx3050ti-laptop, lite preset) | 1.4-2.1 kJ |
| qwen3:8b | 1,000-1,200 | 86-87% | ~0% (13% on rtx3050ti-laptop, lite preset) | 2.2-3.7 kJ |
| qwen3:14b | 900-1,100 | 85-88% | ~0% | 3.0-4.6 kJ (8.3 kJ spilled on rtx3070-desktop) |
| qwen3:32b | 880-1,120 | 86-89% | 0% | **6.8-10.1 kJ** |
| qwen3:30b (MoE) | 780-870 | 79-81% | ~0% | 0.9-1.2 kJ (1.8 kJ spilled on rtx3070-desktop) |
| gpt-oss:20b (MoE) | **155-180** | 65-74% | 0% | **260-370 J** (520 J spilled on rtx3070-desktop) |
| llama3.2:3b | ~90-115 | 0% | 5-25% | 95-190 J (but only 69-80% correct) |
| gemma3:4b / 12b | 190-260 | 0% | ~0% (its math-02 errors are short answers) | 320-510 J / 270-740 J |
| llama3.3:70b | 105-125 | 0% | 3% | 1.9-2.7 kJ |
| gpt-oss:120b (MoE) | **136-142** | 44-48% | 0% | **294-318 J** (A100 / H100) |
| qwen3:235b (MoE) | 410-460 | ~100% | 0% | 150-190 kJ (0.26 tok/s) |

- **gpt-oss:20b is the efficiency winner:** it thinks briefly (~100 thinking tokens), is 100% correct,
  and is 5-9x cheaper per correct answer than qwen3:4b-8b, which are about as accurate. qwen3:30b is next.
- **Dense thinking models get expensive as they grow:** qwen3:32b spends ~1,000 tokens per answer at
  34-72 tok/s, so 12-30 s and up to 10 kJ per answer, for the same 100% that gpt-oss:20b gets in about 1 s.
- **The cheapest per answer, llama3.2:3b, is cheap because it barely thinks, and it's 75% accurate.**
  "Joules per correct answer" penalises it less than you'd expect. Accuracy has to be read alongside it.
- **Small thinking models + a small cap = wasted work:** qwen3:0.6b on lite/standard spent a third to
  a half of its tokens on answers that were wrong or never finished.
- **The M1 is the most frugal machine:** 38 J per correct answer for llama3.2:3b and 185 J for qwen3:0.6b,
  counting the *whole chip* (the NVIDIA figures count the GPU only and are still 2-5x higher).

---

## 7. What to run where (from this data)

| If you have… | Run | Expect |
|---|---|---|
| 8 GB Mac / ≤ 4 GB GPU laptop | qwen3:1.7b (thinking, 95%) or gemma3:4b (fast answers, 93%) | 15-100 tok/s. Avoid ≥ 4B on 8 GB unified memory. |
| 8 GB GPU + 32 GB RAM | qwen3:8b (fits, 73 tok/s, 100%). qwen3:30b MoE also works (31 tok/s) | Avoid dense 12-14B (9-12 tok/s). |
| 16 GB GPU + 32 GB RAM | **gpt-oss:20b** (100%, 120-167 tok/s) | qwen3:30b fits on NVIDIA (109 tok/s). On the AMD card, RAM saturates. |
| 48 GB datacenter GPU | gpt-oss:20b / qwen3:30b for throughput. 70B only if you need it | llama3.3:70b is no more accurate on these prompts (82%). gpt-oss:120b doesn't fit (1.4 tok/s). |
| 80 GB datacenter GPU | **gpt-oss:120b** (100%, 118-192 tok/s, same energy per answer as gpt-oss:20b) | Nothing ≥ 142 GB on one card (qwen3:235b: 0.26 tok/s). |

---

## 8. Caveats and gaps in the data
- **Limit-check runs:** on the H100 and L40S, gemma3:12b, qwen3:14b, gemma3:27b, qwen3:32b and llama3.3:70b
  have only **5 answers each** (old probe bug plus Linux VRAM detection bug). Their accuracy and energy
  figures are rough. The rerun command is in each NOTES.md.
- **rtx3070-desktop (RTX 3070) small models** (qwen3:0.6b, 1.7b, llama3.2:3b) come from an interrupted run that was removed
  from the repo. Their speeds above are from the NOTES only, with no graded answers.
- **Energy:** NVIDIA = GPU only (nvidia-smi). Mac = whole SoC (powermetrics). AMD = none. So energy isn't
  comparable across vendors, and it understates the partly offloaded models (the CPU does much of the work).
- **Not every model ran everywhere:** presets differ (lite: 6 models, standard: 10, max: 15), and the Unity
  runs had no sweeps. gpt-oss:120b and qwen3:235b come from separate retest runs on the same Unity GPU types
  (`retested_large_model-*`): gpt-oss:120b has 45 answers on the A100 and H100 but only 3 on the L40S, and
  qwen3:235b has 3 per 80 GB card.
- **Sampling:** default temperatures, 1-3 runs per prompt. Small differences between machines on the same
  model are noise.
- **Software:** Ollama 0.40.16-0.40.21 across machines, all Q4_K_M quantization.
- **The prompt set is small** (15 prompts) and saturates: from 8B up, most thinking models score 100%, so
  it can't separate the big models. Harder prompts would be needed for that.

## 9. Suggested next steps
1. Fix Linux VRAM detection in `llm_bench.py`, then rerun the Unity limit-check models in full, with sweeps.
   Try qwen3:235b split across 2 GPUs to see whether it becomes usable.
2. Rerun rtx3070-desktop's three smallest models (~15 min).
3. Grade cut-off answers as no_answer unless a final answer is stated, and run `check_grades.py`
   after every grading pass.
4. Teach auto-match the common equivalent forms (`x = 7 and y = 3`, `\boxed{}`, "twice") so it agrees with grading.
5. Use one token cap for accuracy comparisons (e.g. 4k for all presets), or always report accuracy per cap.
6. Mac: judge usability by swap growth instead of RAM %, and try a 16 GB Mac.
7. Add harder prompts (multi-step math, longer logic) to separate the ≥ 8B models.
