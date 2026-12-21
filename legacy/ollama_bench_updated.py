"""
ELE548 - LLM/SLM benchmark with Ollama (v2, "tier 1" metrics).

What it measures, per model and per computer:
  1. Generation speed (tok/s) + effective memory bandwidth (GB of weights read per second)
  2. Prompt-reading (prefill) speed in tokens/s, using long prompts
  3. Time to first token (TTFT) vs. prompt length
  4. Speed vs. share of the model loaded in GPU memory (num_gpu sweep, largest model)
  5. Memory: peak GPU memory, RAM, and KV-cache growth vs. context length (num_ctx sweep)
  6. Energy: GPU power sampled during every run -> joules and tokens per joule
Plus the original short-prompt accuracy smoke test.

Usage (Ollama must be running - the Ollama app starts it):
    pip install requests psutil
    python ollama_bench.py                       # everything
    python ollama_bench.py --models qwen3:0.6b,qwen3:1.7b   # only some models
    python ollama_bench.py --no-sweeps           # skip the num_gpu / num_ctx sweeps
    python ollama_bench.py --max-prompt 2048     # cap the long prompts (lighter on RAM)
    python ollama_bench.py --sweeps-only --models qwen3:4b   # just the sweeps, on 4b

Results are APPENDED to the CSVs after every model, so Ctrl+C keeps what finished,
and runs on different days / with different --models all land in the same files
(the run_id column tells them apart).

Outputs:
    results_<COMPUTER>.csv          one row per generation (all phases)
    sweeps_<COMPUTER>.csv           num_gpu and num_ctx sweep rows
    results_<COMPUTER>.meta.json    machine-readable dataset card
    results_<COMPUTER>.README.md    human-readable summary

nvidia-smi is optional: without it (e.g. Mac / AMD) power and VRAM columns are blank.
"""
import argparse
import csv
import json
import os
import platform
import shutil
import statistics
import subprocess
import sys
import threading
import time
import uuid
from datetime import datetime, timezone

import requests

try:
    import psutil
except ImportError:  # RAM columns will be blank
    psutil = None

HOST = "http://localhost:11434"
COMPUTER = platform.node()
RUN_ID = uuid.uuid4().hex[:8]
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

MODELS = ["qwen3:0.6b", "qwen3:1.7b", "qwen3:4b", "qwen3:8b"]

MODEL_ORIGINS = {
    "qwen3": {
        "developer": "Qwen Team, Alibaba Cloud",
        "release": "2025-04 (Qwen3 release)",
        "license": "Apache-2.0",
        "weights_type": "open-weight",
        "upstream_source": "https://huggingface.co/Qwen",
        "ollama_library_page": "https://ollama.com/library/qwen3",
    },
}

# --- Short prompts: accuracy smoke test (unchanged) --------------------------
TASKS = [
    {"id": "math-01", "category": "arithmetic",
     "prompt": "What is 17 * 23? Reply with only the number.", "expected": "391"},
    {"id": "fact-01", "category": "factual recall",
     "prompt": "What is the capital of Australia? Reply with one word.", "expected": "Canberra"},
    {"id": "reason-01", "category": "multi-step reasoning",
     "prompt": "If a train leaves at 3:15 PM and the trip takes 2 h 50 min, "
               "what time does it arrive? Reply like '6:05 PM'.", "expected": "6:05"},
    {"id": "cs-01", "category": "computer engineering",
     "prompt": "What is the binary representation of 13? Reply with only the bits.", "expected": "1101"},
    {"id": "trap-01", "category": "numeric comparison (known LLM failure case)",
     "prompt": "Which is larger, 9.11 or 9.9? Reply with only the number.", "expected": "9.9"},
]
TASK_SOURCE = "Hand-written by the ELE548 project team (custom smoke-test set, v2)."

# --- Long prompts: prefill speed and TTFT vs prompt length -------------------
# Target prompt lengths in tokens (approx; the exact count comes back from Ollama).
LONG_PROMPT_TOKENS = [512, 1024, 2048, 4096]
FILLER = ("The processor fetches an instruction from the cache, decodes it, reads its "
          "operands from the register file, executes it in the arithmetic unit, and "
          "writes the result back. ")          # ~35 tokens

RUNS_PER_TASK = 3
GEN_OPTIONS = {"temperature": 0, "num_predict": 256, "seed": 42}
LONG_GEN_OPTIONS = {"temperature": 0, "num_predict": 64, "seed": 42, "num_ctx": 8192}
THINK = False

# Sweeps (largest model only, one run each)
NUM_CTX_SWEEP = [2048, 8192, 32768]
GPU_FRACTIONS = [0.0, 0.25, 0.5, 0.75, 1.0]   # share of layers offloaded to GPU

NVSMI = shutil.which("nvidia-smi")


# ---------------------------------------------------------------- helpers ---
def api(method, path, **kw):
    r = requests.request(method, HOST + path, timeout=1800, **kw)
    r.raise_for_status()
    return r.json()


def generate(model, prompt, options):
    return api("POST", "/api/generate", json={
        "model": model, "prompt": prompt, "stream": False,
        "think": THINK, "options": options, "keep_alive": "10m",
    })


def unload(model):
    requests.post(HOST + "/api/generate", json={"model": model, "keep_alive": 0}, timeout=60)
    time.sleep(1)


def loaded_info(model):
    """Size of the model in memory and how much of it sits in VRAM (from /api/ps)."""
    for m in api("GET", "/api/ps").get("models", []):
        if m["name"] == model:
            size = m.get("size", 0) / 1e9
            vram = m.get("size_vram", 0) / 1e9
            return round(size, 2), round(vram, 2), (round(100 * vram / size) if size else 0)
    return 0, 0, 0


def ns_to_s(ns):
    return (ns or 0) / 1e9


def nvsmi_query(fields):
    if not NVSMI:
        return None
    try:
        out = subprocess.run([NVSMI, f"--query-gpu={fields}", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=5).stdout.strip().splitlines()
        return [float(v) for v in out[0].split(",")]   # first NVIDIA GPU
    except Exception:
        return None


def ram_used_gb():
    return round(psutil.virtual_memory().used / 1e9, 2) if psutil else ""


class GpuSampler:
    """Samples GPU power (W), memory used (MiB) and utilization (%) at ~10 Hz."""

    def __init__(self):
        self.samples = []
        self._stop = threading.Event()
        self._t = None

    def __enter__(self):
        if NVSMI:
            self._t = threading.Thread(target=self._run, daemon=True)
            self._t.start()
        return self

    def _run(self):
        while not self._stop.is_set():
            q = nvsmi_query("power.draw,memory.used,utilization.gpu")
            if q:
                self.samples.append((time.time(), *q))
            time.sleep(0.1)

    def __exit__(self, *a):
        self._stop.set()
        if self._t:
            self._t.join(timeout=2)

    def summary(self, duration_s):
        if not self.samples:
            return {"gpu_power_w_avg": "", "gpu_energy_j": "", "gpu_mem_peak_mib": "", "gpu_util_avg": ""}
        p = [s[1] for s in self.samples]
        avg_p = statistics.mean(p)
        return {"gpu_power_w_avg": round(avg_p, 1),
                "gpu_energy_j": round(avg_p * duration_s, 2),
                "gpu_mem_peak_mib": max(s[2] for s in self.samples),
                "gpu_util_avg": round(statistics.mean(s[3] for s in self.samples), 1)}


def timed_generate(model, prompt, options, weight_gb):
    """One generation with all tier-1 numbers attached."""
    with GpuSampler() as g:
        d = generate(model, prompt, options)
    total_s = ns_to_s(d["total_duration"])
    eval_s = ns_to_s(d["eval_duration"])
    prefill_s = ns_to_s(d.get("prompt_eval_duration"))
    gen_tps = d["eval_count"] / eval_s if eval_s else 0
    prefill_tps = d.get("prompt_eval_count", 0) / prefill_s if prefill_s else 0
    row = {
        "prompt_tokens": d.get("prompt_eval_count", 0),
        "tokens_out": d["eval_count"],
        "gen_tokens_per_s": round(gen_tps, 2),
        # decode is memory-bound: each token re-reads the weights
        "effective_bandwidth_gb_s": round(gen_tps * weight_gb, 1),
        "prefill_tokens_per_s": round(prefill_tps, 1),
        "ttft_s": round(prefill_s + ns_to_s(d.get("load_duration")), 3),
        "load_s": round(ns_to_s(d.get("load_duration")), 3),
        "total_s": round(total_s, 3),
        "ram_used_gb": ram_used_gb(),
        "response": d["response"].strip()[:120],
    }
    energy = g.summary(total_s)
    row.update(energy)
    row["tokens_per_joule"] = (round(d["eval_count"] / energy["gpu_energy_j"], 2)
                               if energy["gpu_energy_j"] else "")
    return row


def model_metadata(model, tags):
    show = api("POST", "/api/show", json={"model": model})
    d = show.get("details", {})
    info = show.get("model_info", {})
    tag = next((t for t in tags if t["name"] == model), {})
    family = model.split(":")[0]
    return {
        "model": model,
        "digest": tag.get("digest", ""),
        "weight_size_gb": round(tag.get("size", 0) / 1e9, 2),   # bytes read per token
        "family": d.get("family", family),
        "parameter_size": d.get("parameter_size", ""),
        "quantization": d.get("quantization_level", ""),
        "num_layers": next((v for k, v in info.items() if k.endswith(".block_count")), None),
        "context_length": next((v for k, v in info.items() if k.endswith(".context_length")), None),
        "origin": MODEL_ORIGINS.get(family, {"note": "origin not recorded"}),
    }


def load_hardware():
    path = os.path.join(SCRIPT_DIR, f"hardware_{COMPUTER}.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8-sig") as f:
            hw = json.load(f)
        hw["source_file"] = os.path.basename(path)
    else:
        hw = {"note": "hardware_<COMPUTER>.json not found - run setup_ollama.ps1 first",
              "platform": platform.platform(), "processor": platform.processor()}
    q = nvsmi_query("name,memory.total,clocks.max.memory,power.limit")
    if q is not None:
        raw = subprocess.run([NVSMI, "--query-gpu=name,memory.total,clocks.max.memory,power.limit",
                              "--format=csv,noheader"], capture_output=True, text=True).stdout.strip()
        hw["nvidia_detail"] = raw
    return hw


def long_prompt(n_tokens):
    # A unique header per call defeats Ollama's prompt cache, so every run really
    # re-processes the whole prompt (otherwise prefill tok/s is wildly inflated).
    reps = max(1, int(n_tokens / 35))
    nonce = uuid.uuid4().hex
    return (f"Document ID {nonce}. Summarize the following text in one sentence.\n\n"
            + FILLER * reps)


def append_csv(path, new_rows):
    """Append rows to a CSV, writing the header only if the file is new."""
    if not new_rows:
        return
    new_file = not os.path.exists(path) or os.path.getsize(path) == 0
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(new_rows[0].keys()))
        if new_file:
            w.writeheader()
        w.writerows(new_rows)
    new_rows.clear()


# ------------------------------------------------------------------- main ---
def main():
    ap = argparse.ArgumentParser(description="ELE548 Ollama benchmark")
    ap.add_argument("--models", default=",".join(MODELS),
                    help="comma-separated Ollama model tags to test")
    ap.add_argument("--sweep-model", default=None,
                    help="model for the num_gpu/num_ctx sweeps (default: last model listed)")
    ap.add_argument("--no-sweeps", action="store_true", help="skip the num_gpu / num_ctx sweeps")
    ap.add_argument("--sweeps-only", action="store_true",
                    help="run only the sweeps on --sweep-model (skip the per-model tests)")
    ap.add_argument("--max-prompt", type=int, default=max(LONG_PROMPT_TOKENS),
                    help="largest long-prompt size in tokens (default 4096)")
    args = ap.parse_args()
    models = [m.strip() for m in args.models.split(",") if m.strip()]
    sweep_model = args.sweep_model or models[-1]
    long_sizes = [n for n in LONG_PROMPT_TOKENS if n <= args.max_prompt]

    results_csv = os.path.join(SCRIPT_DIR, f"results_{COMPUTER}.csv")
    sweeps_csv = os.path.join(SCRIPT_DIR, f"sweeps_{COMPUTER}.csv")
    pending, pending_sweeps = [], []

    version = api("GET", "/api/version").get("version", "")
    tags = api("GET", "/api/tags").get("models", [])
    hardware = load_hardware()
    print(f"Ollama {version} on {COMPUTER}; nvidia-smi: {'yes' if NVSMI else 'no'}; "
          f"psutil: {'yes' if psutil else 'no'}")

    rows, sweep_rows, summary, model_meta = [], [], [], []
    interrupted = False
    try:
      for model in models:
          print(f"\n=== {model} ===")
          meta = model_metadata(model, tags)
          model_meta.append(meta)
          if args.sweeps_only:
              print("  (skipped: --sweeps-only)")
              continue
          w_gb = meta["weight_size_gb"]
          print(f"  {meta['parameter_size']} params, {meta['quantization']}, {w_gb} GB weights, "
                f"{meta['num_layers']} layers")

          unload(model)
          ram_before = ram_used_gb()
          cold = generate(model, "hi", GEN_OPTIONS)              # cold load from disk
          cold_load_s = round(ns_to_s(cold.get("load_duration")), 3)
          size_gb, vram_gb, gpu_pct = loaded_info(model)
          print(f"  cold load {cold_load_s}s; in memory {size_gb} GB ({gpu_pct}% on GPU)")

          base = {"computer": COMPUTER, "run_id": RUN_ID, "model": model,
                  "digest": meta["digest"][:12], "parameter_size": meta["parameter_size"],
                  "quantization": meta["quantization"], "weight_size_gb": w_gb,
                  "model_size_gb": size_gb, "vram_gb": vram_gb, "gpu_pct": gpu_pct,
                  "cold_load_s": cold_load_s, "ram_before_gb": ram_before}

          # 1) short prompts: speed, bandwidth, energy, accuracy
          speeds, bws, tpj, correct = [], [], [], 0
          for t in TASKS:
              for i in range(RUNS_PER_TASK):
                  r = timed_generate(model, t["prompt"], GEN_OPTIONS, w_gb)
                  ok = t["expected"].lower() in r["response"].lower()
                  speeds.append(r["gen_tokens_per_s"]); bws.append(r["effective_bandwidth_gb_s"])
                  if r["tokens_per_joule"] != "":
                      tpj.append(r["tokens_per_joule"])
                  if i == 0:
                      correct += ok
                  row = {**base, "phase": "short", "task_id": t["id"],
                         "category": t["category"], "run": i, "correct": ok, **r}
                  rows.append(row); pending.append(row)

          # 2) long prompts: prefill speed and TTFT vs prompt length
          prefill = {}
          for n in long_sizes:
              if meta["context_length"] and n > meta["context_length"]:
                  continue
              for i in range(RUNS_PER_TASK):
                  r = timed_generate(model, long_prompt(n), LONG_GEN_OPTIONS, w_gb)
                  row = {**base, "phase": "long", "task_id": f"long-{n}",
                         "category": "prefill", "run": i, "correct": "", **r}
                  rows.append(row); pending.append(row)
                  prefill.setdefault(n, []).append((r["prefill_tokens_per_s"], r["ttft_s"]))
              pf = statistics.mean(x[0] for x in prefill[n]); tt = statistics.median(x[1] for x in prefill[n])
              print(f"  ~{n:5d}-token prompt: prefill {pf:8.1f} tok/s, TTFT {tt:.3f}s")

          s = {"model": model, "avg_tok_s": statistics.mean(speeds),
               "avg_bandwidth_gb_s": statistics.mean(bws),
               "avg_tokens_per_joule": statistics.mean(tpj) if tpj else None,
               "prefill_tok_s_at_max": statistics.mean(x[0] for x in prefill[max(prefill)]) if prefill else None,
               "ttft_at_max_s": statistics.median(x[1] for x in prefill[max(prefill)]) if prefill else None,
               "correct": correct, "total": len(TASKS), "gpu_pct": gpu_pct, "cold_load_s": cold_load_s}
          summary.append(s)
          print(f"  gen {s['avg_tok_s']:.1f} tok/s = {s['avg_bandwidth_gb_s']:.0f} GB/s of weights; "
                f"{(s['avg_tokens_per_joule'] or 0):.2f} tok/J; accuracy {correct}/{len(TASKS)}")
          append_csv(results_csv, pending)
          unload(model)
          print(f"  saved to {os.path.basename(results_csv)}")

      if args.no_sweeps:
          sweep_model = None

      # 3) num_gpu sweep: speed vs share of model on the GPU (largest model)
      sm = next((m for m in model_meta if m["model"] == sweep_model), None)
      layers = (sm or {}).get("num_layers") or 36
      if sm:
          print(f"\n=== GPU offload sweep on {sweep_model} ({layers} layers) ===")
      for frac in (GPU_FRACTIONS if sm else []):
          n_gpu = int(round(frac * layers))
          unload(sweep_model)
          opts = {**GEN_OPTIONS, "num_gpu": n_gpu}
          generate(sweep_model, "hi", opts)                       # warm-up with this layout
          size_gb, vram_gb, gpu_pct = loaded_info(sweep_model)
          r = timed_generate(sweep_model, "Explain what a CPU cache is in three sentences.", opts,
                             sm["weight_size_gb"])
          sweep_rows.append({"computer": COMPUTER, "run_id": RUN_ID, "model": sweep_model,
                             "sweep": "num_gpu", "value": n_gpu, "layers_total": layers,
                             "model_size_gb": size_gb, "vram_gb": vram_gb, "gpu_pct": gpu_pct, **r})
          print(f"  num_gpu={n_gpu:3d} ({gpu_pct:3d}% in VRAM): {r['gen_tokens_per_s']:.1f} tok/s, "
                f"{r['gpu_power_w_avg']} W")
          pending_sweeps.append(sweep_rows[-1]); append_csv(sweeps_csv, pending_sweeps)

      # 4) num_ctx sweep: memory (KV cache) vs context length
      if sm:
          print(f"\n=== Context-length sweep on {sweep_model} ===")
      for ctx in (NUM_CTX_SWEEP if sm else []):
          if sm["context_length"] and ctx > sm["context_length"]:
              continue
          unload(sweep_model)
          opts = {**GEN_OPTIONS, "num_ctx": ctx}
          try:
              generate(sweep_model, "hi", opts)
          except requests.HTTPError as e:
              print(f"  num_ctx={ctx}: failed to load ({e})"); continue
          size_gb, vram_gb, gpu_pct = loaded_info(sweep_model)
          r = timed_generate(sweep_model, "Explain what a CPU cache is in three sentences.", opts,
                             sm["weight_size_gb"])
          sweep_rows.append({"computer": COMPUTER, "run_id": RUN_ID, "model": sweep_model,
                             "sweep": "num_ctx", "value": ctx, "layers_total": layers,
                             "model_size_gb": size_gb, "vram_gb": vram_gb, "gpu_pct": gpu_pct, **r})
          print(f"  num_ctx={ctx:6d}: {size_gb} GB in memory ({vram_gb} GB VRAM, {gpu_pct}%), "
                f"{r['gen_tokens_per_s']:.1f} tok/s")
          pending_sweeps.append(sweep_rows[-1]); append_csv(sweeps_csv, pending_sweeps)
      if sm:
          unload(sweep_model)
    except KeyboardInterrupt:
        interrupted = True
        print("\nStopped early - writing the summary for what finished.")

    # ---------------------------------------------------------------- save ---
    base_path = os.path.join(SCRIPT_DIR, f"results_{COMPUTER}_{RUN_ID}")
    meta = {
        "dataset": "ELE548 LLM/SLM local inference benchmark (v2)",
        "run_id": RUN_ID,
        "collected_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "collector": {"script": os.path.basename(__file__), "project": "ELE548, University of Rhode Island"},
        "hardware": hardware,
        "software": {"ollama_server_version": version, "python": sys.version.split()[0],
                     "os": platform.platform(), "nvidia_smi": bool(NVSMI), "psutil": bool(psutil)},
        "models": model_meta,
        "prompts": {"source": TASK_SOURCE, "runs_per_task": RUNS_PER_TASK, "items": TASKS,
                    "long_prompt_tokens": long_sizes,
                    "scoring": "case-insensitive substring match vs. expected, first run only"},
        "generation_settings": {"short": GEN_OPTIONS, "long": LONG_GEN_OPTIONS, "think": THINK},
        "sweeps": {"model": sweep_model, "gpu_fractions": GPU_FRACTIONS, "num_ctx": NUM_CTX_SWEEP},
        "summary": summary,
        "sweep_rows": sweep_rows,
    }
    with open(base_path + ".meta.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, default=str)
    write_readme(base_path + ".README.md", meta, summary, sweep_rows)
    print(f"\nRows appended to results_{COMPUTER}.csv and sweeps_{COMPUTER}.csv; "
          f"summary in {os.path.basename(base_path)}.README.md"
          + ("  (run was interrupted - partial)" if interrupted else ""))


def fmt(v, spec=".1f"):
    return "n/a" if v in (None, "") else format(v, spec)


def write_readme(path, meta, summary, sweep_rows):
    hw = meta["hardware"]
    gpus = hw.get("gpus", [])
    if isinstance(gpus, str):
        gpus = [gpus]
    L = [f"# ELE548 LLM/SLM benchmark (v2) - {COMPUTER}", "",
         f"Run `{RUN_ID}`, collected {meta['collected_at_utc']} (UTC) by `{meta['collector']['script']}`.", "",
         "## Hardware",
         f"- OS: {hw.get('os', hw.get('platform', 'n/a'))}",
         f"- CPU: {hw.get('cpu', 'n/a')} ({hw.get('cpu_cores', '?')} cores / {hw.get('cpu_threads', '?')} threads)",
         f"- RAM: {hw.get('ram_gb', 'n/a')} GB",
         f"- GPUs: {', '.join(gpus) or 'n/a'}",
         f"- NVIDIA (name, VRAM MiB, max mem clock MHz, power limit W): {hw.get('nvidia_detail', 'n/a')}", "",
         "## Software",
         f"- Ollama {meta['software']['ollama_server_version']}, Python {meta['software']['python']}", "",
         "## Models",
         "| Model | Params | Quant | Weights (GB) | Layers | Digest |", "|---|---|---|---|---|---|"]
    for m in meta["models"]:
        L.append(f"| {m['model']} | {m['parameter_size']} | {m['quantization']} | {m['weight_size_gb']} | "
                 f"{m['num_layers']} | `{m['digest'][:12]}` |")
    L += ["", "## Tier-1 summary (short prompts, 3 runs x 5 tasks; long prompts, 3 runs each)",
          "| Model | Gen tok/s | Weights GB/s | tok/J | Prefill tok/s (longest prompt) | TTFT s (longest) | % on GPU | Cold load s | Accuracy |",
          "|---|---|---|---|---|---|---|---|---|"]
    for s in summary:
        L.append(f"| {s['model']} | {s['avg_tok_s']:.1f} | {s['avg_bandwidth_gb_s']:.0f} | "
                 f"{fmt(s['avg_tokens_per_joule'], '.2f')} | {fmt(s['prefill_tok_s_at_max'])} | "
                 f"{fmt(s['ttft_at_max_s'], '.3f')} | {s['gpu_pct']}% | {s['cold_load_s']} | "
                 f"{s['correct']}/{s['total']} |")
    g = [r for r in sweep_rows if r["sweep"] == "num_gpu"]
    if g:
        L += ["", f"## GPU offload sweep ({meta['sweeps']['model']})",
              "| Layers on GPU | % in VRAM | Gen tok/s | GPU W | tok/J |", "|---|---|---|---|---|"]
        for r in g:
            L.append(f"| {r['value']}/{r['layers_total']} | {r['gpu_pct']}% | {r['gen_tokens_per_s']} | "
                     f"{r['gpu_power_w_avg']} | {r['tokens_per_joule']} |")
    c = [r for r in sweep_rows if r["sweep"] == "num_ctx"]
    if c:
        L += ["", f"## Context-length sweep ({meta['sweeps']['model']})",
              "| num_ctx | Model in memory (GB) | In VRAM (GB) | Peak GPU mem (MiB) | Gen tok/s |", "|---|---|---|---|---|"]
        for r in c:
            L.append(f"| {r['value']} | {r['model_size_gb']} | {r['vram_gb']} | {r['gpu_mem_peak_mib']} | "
                     f"{r['gen_tokens_per_s']} |")
    L += ["", "## How to read it",
          "- Gen tok/s x weights GB = GB/s of weights read per second. If this is close to the GPU's memory "
          "bandwidth, decoding is memory-bound (expected).",
          "- Prefill tok/s is compute-bound and only measurable with long prompts.",
          "- The GPU offload sweep shows the slowdown when the model no longer fits in VRAM.",
          "- The context sweep shows KV-cache memory growth with context length.",
          "- tok/J = tokens generated per joule of GPU energy (nvidia-smi power x time).", "",
          "## Limitations",
          "- Accuracy is a 5-prompt smoke test, not a benchmark score.",
          "- Energy covers the GPU only (CPU/system power not measured).",
          "- Background apps, power mode and temperature affect speed; note them per run.", ""]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L))


if __name__ == "__main__":
    main()
