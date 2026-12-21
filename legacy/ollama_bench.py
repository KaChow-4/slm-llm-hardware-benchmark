"""
ELE548 - LLM/SLM benchmark with Ollama.

Measures speed, latency, GPU offload and a simple accuracy check across models,
and records where every piece of the dataset came from (models, prompts,
hardware, software) so the results can be cited and reproduced.

Usage (Ollama must be running - the Ollama app starts it):
    pip install requests
    python ollama_bench.py

Outputs (one set per computer, easy to merge later):
    results_<COMPUTER>.csv        one row per run, with model + hardware metadata
    results_<COMPUTER>.meta.json  machine-readable dataset card (provenance)
    results_<COMPUTER>.README.md  human-readable dataset card
"""
import csv
import json
import os
import platform
import statistics
import sys
import uuid
from datetime import datetime, timezone

import requests

HOST = "http://localhost:11434"
COMPUTER = platform.node()
RUN_ID = uuid.uuid4().hex[:8]
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# Same family at different sizes = fairest SLM vs LLM comparison.
MODELS = ["qwen3:0.6b", "qwen3:1.7b", "qwen3:4b", "qwen3:8b"]

# Where each model family comes from. Add an entry when you add a family.
MODEL_ORIGINS = {
    "qwen3": {
        "developer": "Qwen Team, Alibaba Cloud",
        "release": "2025-04 (Qwen3 release)",
        "license": "Apache-2.0",
        "weights_type": "open-weight",
        "upstream_source": "https://huggingface.co/Qwen",
        "ollama_library_page": "https://ollama.com/library/qwen3",
        "notes": "Dense decoder-only transformer; hybrid thinking/non-thinking modes. "
                 "Ollama distributes GGUF builds quantized by default (see quantization field).",
    },
}

# Evaluation prompts. Origin: written by the ELE548 project team for this study
# (not taken from a public benchmark). Each has a category and a reference answer
# checked by case-insensitive substring match.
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
TASK_SOURCE = "Hand-written by the ELE548 project team (custom smoke-test set, v1)."

RUNS_PER_TASK = 3  # repeat to average out noise
GEN_OPTIONS = {"temperature": 0, "num_predict": 256, "seed": 42}
THINK = False      # Qwen3 reasoning traces off, so only answer tokens are timed


def api(method, path, **kw):
    r = requests.request(method, HOST + path, timeout=600, **kw)
    r.raise_for_status()
    return r.json()


def generate(model, prompt):
    return api("POST", "/api/generate", json={
        "model": model, "prompt": prompt, "stream": False,
        "think": THINK, "options": GEN_OPTIONS,
    })


def model_metadata(model, tags):
    """Exact build of the model: digest, quantization, params, family, license, origin."""
    show = api("POST", "/api/show", json={"model": model})
    d = show.get("details", {})
    tag = next((t for t in tags if t["name"] == model), {})
    family = model.split(":")[0]
    license_text = (show.get("license") or "").strip()
    return {
        "model": model,
        "digest": tag.get("digest", ""),            # pins the exact weights file
        "download_size_gb": round(tag.get("size", 0) / 1e9, 2),
        "family": d.get("family", family),
        "parameter_size": d.get("parameter_size", ""),
        "quantization": d.get("quantization_level", ""),
        "format": d.get("format", ""),
        "context_length": next((v for k, v in show.get("model_info", {}).items()
                                if k.endswith(".context_length")), None),
        "license_first_line": license_text.splitlines()[0] if license_text else "",
        "origin": MODEL_ORIGINS.get(family, {"note": "origin not recorded - add to MODEL_ORIGINS"}),
    }


def load_hardware():
    path = os.path.join(SCRIPT_DIR, f"hardware_{COMPUTER}.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8-sig") as f:
            hw = json.load(f)
        hw["source_file"] = os.path.basename(path)
        return hw
    return {"note": "hardware_<COMPUTER>.json not found - run setup_ollama.ps1 first",
            "platform": platform.platform(), "processor": platform.processor()}


def ns_to_s(ns):
    return ns / 1e9


def write_readme(path, meta, summary):
    hw = meta["hardware"]
    gpus = hw.get("gpus", [])
    if isinstance(gpus, str):
        gpus = [gpus]
    lines = [
        f"# ELE548 LLM/SLM benchmark - {COMPUTER}",
        "",
        f"Run `{RUN_ID}`, collected {meta['collected_at_utc']} (UTC) by `{meta['collector']['script']}`.",
        "",
        "## Origin",
        "Collected for the ELE548 project at the University of Rhode Island, which evaluates "
        "small and large language models across different computers to compare speed, "
        "quality and resource use. All inference ran locally through Ollama; no cloud models were used.",
        "",
        "## Hardware",
        f"- Computer: {COMPUTER}",
        f"- OS: {hw.get('os', hw.get('platform', 'n/a'))}",
        f"- CPU: {hw.get('cpu', 'n/a')} ({hw.get('cpu_cores', '?')} cores / {hw.get('cpu_threads', '?')} threads)",
        f"- RAM: {hw.get('ram_gb', 'n/a')} GB",
        f"- GPUs: {', '.join(gpus) or 'n/a'}",
        f"- NVIDIA (name, VRAM, driver, compute capability): {hw.get('nvidia_smi') or 'n/a'}",
        "",
        "## Software",
        f"- Ollama server: {meta['software']['ollama_server_version']}",
        f"- Python: {meta['software']['python']}",
        "",
        "## Models",
        "| Model | Developer | License | Params | Quantization | Digest |",
        "|---|---|---|---|---|---|",
    ]
    for m in meta["models"]:
        o = m["origin"]
        lines.append(f"| {m['model']} | {o.get('developer', '?')} | {o.get('license', '?')} | "
                     f"{m['parameter_size']} | {m['quantization']} | `{m['digest'][:12]}` |")
    pages = sorted({m["origin"].get("ollama_library_page", "") for m in meta["models"]} - {""})
    lines += ["", "Model sources: " + ", ".join(pages), ""]
    lines += [
        "## Prompts",
        f"{TASK_SOURCE} {len(TASKS)} prompts, each run {RUNS_PER_TASK} times. "
        "Scored by case-insensitive substring match against the reference answer (first run only).",
        "",
        "## Settings",
        f"- Generation options: `{json.dumps(GEN_OPTIONS)}`, thinking = {THINK}",
        "- One warm-up request per model before timing, so load time isn't counted in the speed figures.",
        "",
        "## Columns (CSV)",
        "computer, run_id, model, digest, parameter_size, quantization, model_size_gb (in memory), "
        "gpu_pct (share of the model in VRAM), task_id, category, run, tokens_out, "
        "gen_tokens_per_s, ttft_s (approx: prompt eval + load), total_s, correct, response (truncated).",
        "",
        "## Summary",
        "| Model | Avg tok/s | Median TTFT (s) | Accuracy | % on GPU |",
        "|---|---|---|---|---|",
    ]
    for s in summary:
        lines.append(f"| {s['model']} | {s['avg_tok_s']:.1f} | {s['median_ttft_s']:.3f} | "
                     f"{s['correct']}/{s['total']} | {s['gpu_pct']}% |")
    lines += ["", "## Limitations",
              "- Small custom prompt set; accuracy is a smoke test, not a benchmark score.",
              "- Background apps, power mode and temperature affect speed; note them per run.", ""]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def main():
    version = api("GET", "/api/version").get("version", "")
    tags = api("GET", "/api/tags").get("models", [])
    hardware = load_hardware()

    rows, summary, model_meta = [], [], []
    for model in MODELS:
        print(f"\n=== {model} ===")
        meta = model_metadata(model, tags)
        model_meta.append(meta)
        print(f"  {meta['parameter_size']} params, {meta['quantization']}, "
              f"by {meta['origin'].get('developer', '?')}")

        generate(model, "hi")  # warm-up: load time shouldn't skew the speed figures
        loaded = next((m for m in api("GET", "/api/ps").get("models", [])
                       if m["name"] == model), {})
        size_gb = loaded.get("size", 0) / 1e9
        vram_gb = loaded.get("size_vram", 0) / 1e9
        gpu_pct = round(100 * vram_gb / size_gb) if size_gb else 0
        print(f"  loaded size   : {size_gb:.2f} GB ({gpu_pct}% on GPU)")

        speeds, ttfts, correct = [], [], 0
        for t in TASKS:
            for i in range(RUNS_PER_TASK):
                d = generate(model, t["prompt"])
                gen_tps = d["eval_count"] / ns_to_s(d["eval_duration"])
                ttft = ns_to_s(d.get("prompt_eval_duration", 0) + d.get("load_duration", 0))
                ok = t["expected"].lower() in d["response"].lower()
                speeds.append(gen_tps)
                ttfts.append(ttft)
                if i == 0:
                    correct += ok
                rows.append({
                    "computer": COMPUTER, "run_id": RUN_ID, "model": model,
                    "digest": meta["digest"][:12],
                    "parameter_size": meta["parameter_size"],
                    "quantization": meta["quantization"],
                    "model_size_gb": round(size_gb, 2), "gpu_pct": gpu_pct,
                    "task_id": t["id"], "category": t["category"], "run": i,
                    "tokens_out": d["eval_count"],
                    "gen_tokens_per_s": round(gen_tps, 2),
                    "ttft_s": round(ttft, 3),
                    "total_s": round(ns_to_s(d["total_duration"]), 3),
                    "correct": ok,
                    "response": d["response"].strip()[:120],
                })
        s = {"model": model, "avg_tok_s": statistics.mean(speeds),
             "median_ttft_s": statistics.median(ttfts),
             "correct": correct, "total": len(TASKS), "gpu_pct": gpu_pct}
        summary.append(s)
        print(f"  avg gen speed : {s['avg_tok_s']:.1f} tok/s")
        print(f"  median TTFT   : {s['median_ttft_s']:.3f} s")
        print(f"  accuracy      : {correct}/{len(TASKS)}")

    base = os.path.join(SCRIPT_DIR, f"results_{COMPUTER}")
    with open(base + ".csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)

    meta = {
        "dataset": "ELE548 LLM/SLM local inference benchmark",
        "run_id": RUN_ID,
        "collected_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "collector": {"script": os.path.basename(__file__),
                      "project": "ELE548, University of Rhode Island"},
        "hardware": hardware,
        "software": {"ollama_server_version": version, "python": sys.version.split()[0],
                     "os": platform.platform()},
        "models": model_meta,
        "prompts": {"source": TASK_SOURCE, "runs_per_task": RUNS_PER_TASK,
                    "scoring": "case-insensitive substring match vs. expected, first run only",
                    "items": TASKS},
        "generation_settings": {"options": GEN_OPTIONS, "think": THINK, "warmup": True},
        "summary": summary,
    }
    with open(base + ".meta.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    write_readme(base + ".README.md", meta, summary)
    print(f"\nSaved {base}.csv, .meta.json and .README.md")


if __name__ == "__main__":
    main()
