# Running the benchmark on Unity

Unity is a shared Linux cluster. You don't run programs directly on the login node; you
**submit a job** with `sbatch`, and Slurm (the scheduler) runs it on a GPU node when one is free.

> Unity's partition names, GPU types and storage paths change over time. Check the
> Unity docs (https://docs.unity.rc.umass.edu) if a command below errors, and fix the
> `#SBATCH` lines in `run_unity.sbatch` to match.

## One-time setup
1. Log in: open the Unity OnDemand portal in a browser (https://ood.unity.rc.umass.edu) and
   open a **Shell**, or `ssh <username>@unity.rc.umass.edu` after adding an SSH key in the portal.
2. Find your PI group name:
   ```bash
   groups
   ```
   It looks like `pi_somename`. Your large-file folder is `/work/pi_somename/<your username>`.
3. Get the project code onto Unity:
   ```bash
   git clone https://github.com/KaChow-4/slm-llm-hardware-benchmark.git
   cd slm-llm-hardware-benchmark
   ```
4. Put your PI group into the job script (replace `pi_somename`):
   ```bash
   sed -i 's/pi_CHANGEME/pi_somename/' v3/unity/run_unity.sbatch
   ```
5. See which GPU types and partitions exist (to choose the `--constraint` / `--partition` lines):
   ```bash
   sinfo -o "%P %G %N" | head -40
   ```

## Run
```bash
sbatch v3/unity/run_unity.sbatch                      # full 'max' preset
sbatch v3/unity/run_unity.sbatch --models qwen3:32b,llama3.3:70b   # only some models
squeue --me                                        # is it waiting / running?
tail -f v3/unity/logs/bench-<jobid>.out               # watch progress
scancel <jobid>                                    # stop it
```
The first job installs Ollama and a Python environment into your `/work` folder and downloads
models there (70B = 43 GB, 235B = 142 GB), so it takes longer than later jobs.

Results land in `v3/results/unity-<GPU name>_<date>_max/`. Download that folder in OnDemand
(**Files**, select it, **Download**) and keep a copy: Unity's storage has no backups. To grade it
and compare with other machines, see section C of the main [README](../../README.md).

## Trying different GPUs
Each job gets one GPU type. To compare, submit the same job with different constraints, e.g.
`sbatch --constraint=v100 v3/unity/run_unity.sbatch` and `sbatch --constraint=a100 v3/unity/run_unity.sbatch`.
The machine name in the results includes the GPU model, so runs stay separate.
