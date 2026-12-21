# slm-llm-hardware-benchmark

ELE 548 Computer Architecture (University of Rhode Island, Fall 2026) project by Alex Lupo and
Ryan Chhay: **how do small and large language models use different hardware, and what's the
biggest model each machine can run well?**

The same 15 graded prompts run through [Ollama](https://ollama.com) on every model and every
machine. For each answer we record speed, memory and GPU use, power, whether the computer stays
usable, and the full answer. Claude grades every answer for correctness and wasted effort, and a
rule-based checker (no AI) cross-checks those grades. You can grade your own runs with any AI
you like, or by hand; we used Claude Code.

**What we tested:** 15 models (0.6B to 235B parameters) on 8 machines, from an 8 GB MacBook to
an 80 GB NVIDIA H100, for 2,897 graded answers.

## Key findings
1. **GPU memory size decides whether a model runs.** If it doesn't fit, speed drops 3–10×.
2. **Memory bandwidth decides how fast it runs.** 2× the bandwidth gave about 2× the speed;
   2× the compute did not help. The CPU was only 6–10% busy.
3. **The model decides accuracy, not the hardware.** The same model got the same score on every
   machine that could run it. Models that think before answering scored 96.5%, against 86.9% for
   models that answer directly.
4. **Mixture-of-experts (MoE) models are the best value.** They read only part of their weights
   per token, so they run several times faster than a normal model of the same size.

Full results: **[v3/RESULTS.md](v3/RESULTS.md)**.

---

## How to run it

These steps assume no experience with the command line. Text in a gray box is a command: type
it exactly as shown (or copy and paste it), then press **Enter**. Run one line at a time.

### A. On your own computer (Windows, Mac or Linux)

**What you need:** at least 8 GB of RAM, an internet connection, and free disk space for the
models: about 15 GB for the lite test and 65 GB for the standard test. The script picks the test
that fits your computer. A run takes about 1 to 2.5 hours.

**How to open a terminal:** on Windows, click Start, type PowerShell and open it. On a Mac, press
Command + Space, type Terminal and press Enter. On a Mac, type `python3` and `pip3` wherever
these steps say `python` and `pip`.

**Step 1. Install Ollama.** Go to [ollama.com/download](https://ollama.com/download), install
it, and open it. It runs in the background and must stay open during the test. Check it worked:
```bash
ollama --version
```

**Step 2. Install Python.** Go to [python.org/downloads](https://www.python.org/downloads/) and
install version 3.10 or newer. On Windows, tick **Add python.exe to PATH** on the first screen of
the installer. Close and reopen the terminal, then check:
```bash
python --version
```

**Step 3. Download the code.** On this page, click the green **Code** button, then
**Download ZIP**. Unzip it (Windows: right-click › Extract All; Mac: double-click). This gives a
folder named `slm-llm-hardware-benchmark-main`.

**Step 4. Open a terminal inside that folder.** On Windows, open the folder in File Explorer,
click the address bar, type `powershell` and press Enter. On a Mac, type `cd ` (with a space) in
Terminal, drag the folder onto the window, and press Enter.

**Step 5. Install the two Python packages the script needs.**
```bash
pip install -r requirements.txt
```

**Step 6. Check how long the test will take.** About 2 minutes; downloads about 2 GB of small models.
```bash
python v3/llm_bench.py --estimate
```

**Step 7. Run the test.** When it asks `Download them now? [y/N]`, type `y` and press Enter.
Leave the computer alone until it finishes, because other programs affect the measurements. On a
Mac, it asks for your password once, to read power use. Press **Ctrl + C** to stop early;
everything finished so far is saved.
```bash
python v3/llm_bench.py
```

> **Shortcut:** with Ollama open, double-click `run_v3.bat` (Windows) or run `./run_v3.sh`
> (Mac/Linux) in the folder. It does Steps 5 to 7 for you.

**Step 8. Find your results.** They are in a new folder,
`v3/results/<gpu name>_<date>_<preset>/`, named after your GPU (for example `rtx-5070-ti`), never
your computer's name. Set `BENCH_MACHINE_NAME` before running to choose your own label. Nothing is
uploaded anywhere; the results stay on your computer.

| File | What's in it |
|---|---|
| `run.log` | The whole run as it appeared on screen, ending with the biggest usable model |
| `models.csv` | One row per model: verdict (usable, sluggish or unusable) and why, speed, % on the GPU, RAM, swap |
| `responses.csv` | One row per answer: the full answer, tokens, speed, time to first token, memory, power |
| `thinking.jsonl` | The hidden "thinking" text of models that reason before answering |
| `prefill.csv`, `sweeps.csv` | Long-prompt speed, and speed as more layers are forced onto the GPU |
| `meta.json` | Your hardware, software versions and the settings used |

`models.csv` answers the main question (how big and how fast). To check whether the answers were
right, grade them (section C below).

More options (presets, time budget, single models): [v3/README.md](v3/README.md).

### B. On the Unity GPU cluster

**What you need:** a Unity account in a PI (research) group, which your professor or advisor
sets up at [unityhpc.org](https://unityhpc.org), and a web browser. A run takes about 1 to 6 hours
depending on the GPU. The first run takes longer because the job also installs Ollama and Python
into your group's `/work` folder and downloads the models; you never install anything yourself.

**Step 1. Sign in.** Sign in to the Unity account portal with your school account, then click
**Open OnDemand**.

**Step 2. Download the code to your own computer.** On this page, click **Code**, then
**Download ZIP**. Do not unzip it.

**Step 3. Upload the zip to Unity.** In OnDemand, open **Files › Home Directory**, click
**Upload**, and choose the zip.

**Step 4. Open a shell.** In OnDemand, open the **Shell** menu and choose
**Unity Shell Access**. It closes after 15 minutes without typing, but submitted jobs keep running.

**Step 5. Unzip the code and go into its folder.**
```bash
cd ~
unzip slm-llm-hardware-benchmark-main.zip
mv slm-llm-hardware-benchmark-main slm-llm-hardware-benchmark
cd slm-llm-hardware-benchmark
```

**Step 6. Tell the job script your PI group (once).** `groups` lists your groups; find the one
that starts with `pi_` (ours is `pi_sendag_uri_edu`). Replace `pi_yourgroup` below with it:
```bash
groups
sed -i 's/pi_CHANGEME/pi_yourgroup/' v3/unity/run_unity.sbatch
```

**Step 7. Submit the job.** It prints `Submitted batch job` and a number: write that number down.
Replace `h100` with `a100` or `l40s` to test another GPU. `uri-gpu` is the queue for URI users;
ask your group which queue to use if you are elsewhere.
```bash
sbatch --partition=uri-gpu --constraint=h100 v3/unity/run_unity.sbatch
```

**Step 8. Check on the job.** `PD` means it is waiting for a GPU, `R` means it is running. When
it no longer appears in the list, it has finished. You can close the browser while it runs.
```bash
squeue --me
```
To watch its progress (Ctrl + C stops watching, not the job):
```bash
tail -f v3/unity/logs/bench-<job number>.out
```
To cancel it: `scancel <job number>`.

**Step 9. Download the results.** In OnDemand **Files**, open `slm-llm-hardware-benchmark › v3 ›
results`. The new folder is `unity-<GPU>_<date>_max`. Select it and click **Download**. Unity
keeps no backups, so save a copy on your own computer.

More detail: [v3/unity/README_unity.md](v3/unity/README_unity.md).

### C. Grade the answers and build a report (optional)

Grading is up to you: use any AI you like, or do it by hand. We used **Claude Code**. The steps
below put your run next to ours, so you only grade answers that are new; answers identical to ones
we already graded reuse our grades.

**Step 1. Merge every run in `v3/results/` (yours and ours) and list the answers to grade.**
```bash
python v3/analyze.py merge
python v3/analyze.py to-grade
```
It prints how many unique answers still need a grade.

**Step 2. Grade them.** Open `v3/combined/to_grade.csv` and fill in the `grade` column for rows
where it is empty: `correct` (the final answer matches `expected` in any equivalent form), `wrong`,
or `no_answer` (empty, or cut off before an answer). Optionally fill in `verbosity` (`concise`,
`ok`, `verbose`, `runaway`) and a short `grade_notes`. With an AI coding tool, open the folder and
ask, for example: *"Grade the empty rows of v3/combined/to_grade.csv against the expected answers,
filling in grade, verbosity and grade_notes."* That is what we did with Claude Code.

**Step 3. Apply the grades and build the report.**
```bash
python v3/analyze.py apply
python v3/analyze.py report
```
Open `v3/combined/report.md`: accuracy per machine and model, the biggest functional model per
machine, tokens, seconds and energy per correct answer, and any anomalies. Answers you leave
ungraded fall back to a simple text match, which is less accurate (see [v3/RESULTS.md](v3/RESULTS.md)).

**Optional: double-check the grades without AI.** For the 15 built-in prompts,
`python v3/check_grades.py` re-grades every graded answer with fixed rules and writes the
disagreements to `v3/combined/grade_check.csv` for you to read. It does not know custom prompts.

### Troubleshooting

| Problem | Fix |
|---|---|
| `Can't reach Ollama` | Open the Ollama app (or run `ollama serve`) and try again. It must stay open during the test. |
| `python` or `pip` is not recognized | Reinstall Python with **Add python.exe to PATH** ticked, then reopen the terminal. On a Mac, use `python3` and `pip3`. |
| The run stops at a model, or skips the bigger ones | That's expected: the first unusable model marks your computer's limit, so larger ones are skipped. `run.log` says why. |
| It will take too long | Add `--runs 1` or `--time-budget 45` (minutes), or test fewer models with `--models qwen3:4b,gemma3:4b`. |
| Running out of disk space | Use `--preset lite`, or delete models you no longer need with `ollama rm <model>` (`ollama list` shows them). |
| Mac asks for a password | That's `powermetrics`, which reads power use. To skip power readings, add `--no-mac-power`. |
| The computer lags during the test | Normal for models near your limit; the test records it as "stutter". Press Ctrl + C to stop; finished results are kept. |

---

## Layout
| Path | What |
|---|---|
| `run_v3.bat`, `run_v3.sh` | One-click launchers: install packages → estimate → full run (extra args pass through) |
| `v3/llm_bench.py` | The benchmark (presets lite / standard / max, usability verdicts, time estimate) |
| `v3/prompts.json` | The 15 graded prompts and answer keys |
| `v3/analyze.py` | Merges every machine's results, lists the answers to grade, builds the report |
| `v3/check_grades.py` | Rule-based grade checker (no AI) that cross-checks the grades |
| `v3/results/` | One folder of raw results per machine and run |
| `v3/combined/` | Merged and graded data: `to_grade.csv`, `grade_check.csv`, `summary_by_machine_model.csv`, `report.md` |
| `v3/RESULTS.md` | Results write-up for all 8 machines |
| `v3/unity/` | Slurm job script and guide for the Unity cluster |
| `legacy/` | v1 (`ollama_bench.py`) and v2 (`ollama_bench_updated.py`) scripts, kept for reference |
| `data/legacy/` | Baseline v1/v2 results for the four qwen3 models (rtx3050ti-laptop, RTX 3050 Ti) |
| `LICENSE` | MIT: free to use, change and share, with the copyright notice kept |

## Notes on the legacy data
- v1 and v2 score accuracy by substring match on responses **cut to 120 characters**, so some
  correct answers (qwen3:4b, and `reason-01` on the small models) are counted wrong. v3 keeps
  full answers and grades them properly.
- v2 sampled `nvidia-smi` by launching it 10× per second during generation, which slowed the
  models it measured (qwen3:0.6b: 65 tok/s in v2 vs ~120 tok/s in v3 on rtx3050ti-laptop).

## License
[MIT](LICENSE). The code, prompts and results may be reused freely; please keep the
copyright notice. The models themselves keep their own licenses (Qwen3, Gemma, Llama, gpt-oss).
