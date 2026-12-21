"""
ELE548 - LLM/SLM hardware benchmark, v3.

Same prompts on every model and every machine. For each model it records
  * speed: generation tok/s, prefill tok/s, time to first token, load time
  * hardware use: % of the model on the GPU, RAM/VRAM, CPU load, power (NVIDIA / Apple Silicon)
  * "is the computer still usable?": RAM headroom, swap growth, and a stutter probe
    (how late a 10 ms timer fires while the model runs - lag the user would feel)
  * full raw answers + the model's hidden "thinking", for grading by Claude afterwards

Models run smallest -> largest. When a model fails to load or makes the machine
unusable, every bigger model is skipped: that boundary is the machine's limit.
Models run in their default (out-of-the-box) mode: no temperature/seed/thinking changes.

Presets (pick with --preset; default = auto from your hardware):
    lite      laptops, Macs <= 16 GB, GPUs <= 6 GB, CPU-only     ~45-90 min
    standard  8-16 GB GPUs, Macs >= 32 GB                        ~1-2 h
    max       24 GB+ GPUs, workstations, Unity cluster          ~2-6 h

Usage (Ollama must be running):
    pip install requests psutil
    python llm_bench.py --estimate              # ~2 min probe, prints expected run time, runs nothing big
    python llm_bench.py                         # full run with the auto preset
    python llm_bench.py --preset lite --time-budget 45
    python llm_bench.py --models qwen3:0.6b,qwen3:4b --runs 1   # quick custom run
    python llm_bench.py --yes                   # don't ask before downloading models (batch jobs)

Output: results/<COMPUTER>_<date>_<preset>/
    responses.csv   one row per answer (the raw datasheet Claude grades)
    thinking.jsonl  full thinking text per answer (row_id links it to responses.csv)
    models.csv      one row per model: loaded?, % on GPU, usability verdict, skip reason
    prefill.csv     long-prompt rows: prefill speed / TTFT vs prompt length
    sweeps.csv      GPU-offload and context-length sweeps
    meta.json       hardware, software, settings, prompt set (dataset card)
    run.log         console output
"""
import argparse
import csv
import json
import os
import platform
import re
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
except ImportError:
    sys.exit("psutil is required:  pip install requests psutil")

VERSION = "v3.0"
HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
if not HOST.startswith("http"):
    HOST = "http://" + HOST
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
# Runs are named after the GPU (e.g. "rtx-5070-ti"), never the computer's hostname, so shared
# results don't reveal personal PC names. Set BENCH_MACHINE_NAME to choose your own label.
COMPUTER = os.environ.get("BENCH_MACHINE_NAME", "").strip() or None


def machine_label(hw):
    """Short, anonymous label for this machine, built from its main GPU."""
    gpus = hw.get("gpus") or []
    pick = next((g for g in gpus if re.search(r"NVIDIA|GeForce|RTX|GTX|Quadro|Tesla|Radeon RX|Radeon Pro|Arc|Apple", g, re.I)),
                gpus[0] if gpus else "")
    name = re.sub(r"\(.*?\)|NVIDIA|GeForce|Corporation|AMD|Intel|Graphics|Laptop GPU", "", pick, flags=re.I)
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if not slug:
        slug = "cpu-only"
    if re.search(r"Laptop", pick, re.I):
        slug += "-laptop"
    return slug
RUN_ID = uuid.uuid4().hex[:8]
IS_MAC = platform.system() == "Darwin"
NVSMI = shutil.which("nvidia-smi")

# ---------------------------------------------------------------- models ---
# weight_gb = approximate download size (Ollama library, default quantization).
# thinks = model reasons before answering by default (more tokens per answer).
# active = for mixture-of-experts models, share of weights read per token (speed estimate only).
BASELINE = ["qwen3:0.6b", "qwen3:1.7b", "qwen3:4b", "qwen3:8b"]
CATALOG = {
    "qwen3:0.6b":    {"weight_gb": 0.52, "thinks": True,  "note": "baseline"},
    "qwen3:1.7b":    {"weight_gb": 1.36, "thinks": True,  "note": "baseline"},
    "llama3.2:3b":   {"weight_gb": 2.0,  "thinks": False, "note": "Meta, small non-thinking model"},
    "qwen3:4b":      {"weight_gb": 2.5,  "thinks": True,  "note": "baseline"},
    "gemma3:4b":     {"weight_gb": 3.3,  "thinks": False, "note": "Google, small non-thinking model"},
    "qwen3:8b":      {"weight_gb": 5.23, "thinks": True,  "note": "baseline"},
    "gemma3:12b":    {"weight_gb": 8.1,  "thinks": False, "note": "Google, mid size"},
    "qwen3:14b":     {"weight_gb": 9.3,  "thinks": True,  "note": "Qwen ladder"},
    "gpt-oss:20b":   {"weight_gb": 14.0, "thinks": True,  "active": 0.17, "note": "OpenAI open-weight MoE (3.6B active)"},
    "gemma3:27b":    {"weight_gb": 17.0, "thinks": False, "note": "Google, large"},
    "qwen3:30b":     {"weight_gb": 19.0, "thinks": True,  "active": 0.11, "note": "MoE, 3B active - big but fast"},
    "qwen3:32b":     {"weight_gb": 20.0, "thinks": True,  "note": "Qwen ladder, dense"},
    "llama3.3:70b":  {"weight_gb": 43.0, "thinks": False, "note": "Meta, 70B dense"},
    "gpt-oss:120b":  {"weight_gb": 65.0, "thinks": True,  "active": 0.045, "note": "OpenAI open-weight MoE (5.1B active)"},
    "qwen3:235b":    {"weight_gb": 142.0, "thinks": True, "active": 0.094, "note": "MoE, 22B active - cluster only"},
}

PRESETS = {
    "lite": {
        "models": BASELINE + ["llama3.2:3b", "gemma3:4b"],
        "runs": 2, "num_predict": 2048, "time_budget_min": 75,
        "long_prompts": [512, 2048], "long_runs": 1, "long_num_ctx": 4096,
        "gpu_fractions": [0.0, 0.5, 1.0], "ctx_sweep": [],
    },
    "standard": {
        "models": BASELINE + ["llama3.2:3b", "gemma3:4b", "gemma3:12b", "qwen3:14b",
                              "gpt-oss:20b", "qwen3:30b"],
        "runs": 3, "num_predict": 4096, "time_budget_min": 150,
        "long_prompts": [512, 1024, 2048, 4096], "long_runs": 2, "long_num_ctx": 8192,
        "gpu_fractions": [0.0, 0.25, 0.5, 0.75, 1.0], "ctx_sweep": [2048, 8192, 32768],
    },
    "max": {
        "models": BASELINE + ["llama3.2:3b", "gemma3:4b", "gemma3:12b", "qwen3:14b", "gpt-oss:20b",
                              "gemma3:27b", "qwen3:30b", "qwen3:32b", "llama3.3:70b", "gpt-oss:120b",
                              "qwen3:235b"],
        "runs": 3, "num_predict": 8192, "time_budget_min": 360,
        "long_prompts": [512, 1024, 2048, 4096, 8192], "long_runs": 2, "long_num_ctx": 16384,
        "gpu_fractions": [0.0, 0.25, 0.5, 0.75, 1.0], "ctx_sweep": [2048, 8192, 32768],
    },
}

# Usability thresholds (raw numbers are saved, so these can be re-tuned in analysis).
UNUSABLE = {"ram_pct": 95, "swap_gb": 1.0, "stutter_ms": 100, "tok_s": 2}
SLUGGISH = {"ram_pct": 85, "swap_gb": 0.25, "stutter_ms": 33, "tok_s": 5}

# Prompts used when a model only gets a short "limit check" (one per difficulty band + traps)
LIMIT_CHECK_IDS = ["math-01", "reason-01", "word-02", "eq-02", "logic-02"]

FILLER = ("The processor fetches an instruction from the cache, decodes it, reads its "
          "operands from the register file, executes it in the arithmetic unit, and "
          "writes the result back. ")  # ~35 tokens
SWEEP_PROMPT = "Explain what a CPU cache is in three sentences."


# --------------------------------------------------------------- logging ---
class Tee:
    def __init__(self, path):
        self.f = open(path, "a", encoding="utf-8")

    def write(self, s):
        sys.__stdout__.write(s)
        self.f.write(s)
        self.f.flush()

    def flush(self):
        sys.__stdout__.flush()


def log(*a):
    print(*a, flush=True)


# ---------------------------------------------------------------- ollama ---
class OllamaDown(Exception):
    pass


def api(method, path, timeout=3600, **kw):
    try:
        r = requests.request(method, HOST + path, timeout=timeout, **kw)
    except requests.ConnectionError:
        raise OllamaDown(f"Can't reach Ollama at {HOST}. Open the Ollama app or run `ollama serve`, then retry.")
    if r.status_code >= 400:
        raise RuntimeError(f"Ollama {r.status_code}: {r.text[:300]}")
    return r.json()


def chat(model, prompt, options):
    return api("POST", "/api/chat", json={
        "model": model, "messages": [{"role": "user", "content": prompt}],
        "stream": False, "options": options, "keep_alive": "15m"})


def unload_all():
    for m in api("GET", "/api/ps").get("models", []):
        requests.post(HOST + "/api/generate", json={"model": m["name"], "keep_alive": 0}, timeout=120)
    time.sleep(2)


def loaded_info(model):
    for m in api("GET", "/api/ps").get("models", []):
        if m["name"] == model:
            size, vram = m.get("size", 0) / 1e9, m.get("size_vram", 0) / 1e9
            return {"mem_gb": round(size, 2), "vram_gb": round(vram, 2),
                    "gpu_pct": round(100 * vram / size) if size else 0,
                    "ctx_loaded": m.get("context_length", "")}
    return {"mem_gb": 0, "vram_gb": 0, "gpu_pct": 0, "ctx_loaded": ""}


def installed_models():
    return {m["name"]: m for m in api("GET", "/api/tags").get("models", [])}


def pull(model):
    log(f"  downloading {model} ...")
    with requests.post(HOST + "/api/pull", json={"model": model, "stream": True}, stream=True,
                       timeout=None) as r:
        last = 0
        for line in r.iter_lines():
            if not line:
                continue
            d = json.loads(line)
            if "error" in d:
                raise RuntimeError(d["error"])
            if d.get("total") and time.time() - last > 5:
                last = time.time()
                log(f"    {d.get('status', '')}: {100 * d.get('completed', 0) / d['total']:.0f}%")
    log(f"  {model} downloaded")


def model_meta(model, tags):
    show = api("POST", "/api/show", json={"model": model})
    d, info = show.get("details", {}), show.get("model_info", {})
    tag = tags.get(model, {})
    return {
        "model": model, "digest": tag.get("digest", "")[:12],
        "weight_gb": round(tag.get("size", 0) / 1e9, 2),
        "family": d.get("family", model.split(":")[0]),
        "parameter_size": d.get("parameter_size", ""),
        "quantization": d.get("quantization_level", ""),
        "num_layers": next((v for k, v in info.items() if k.endswith(".block_count")), None),
        "max_context": next((v for k, v in info.items() if k.endswith(".context_length")), None),
        "capabilities": ",".join(show.get("capabilities", [])),
    }


# --------------------------------------------------------------- sampling ---
def pct(xs, p):
    if not xs:
        return ""
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(p / 100 * (len(xs) - 1))))]


class Samplers:
    """Background threads that keep timestamped samples; summarize any time window."""

    def __init__(self, gpu_index=0, mac_power=False):
        self.sys, self.stutter, self.gpu, self.mac = [], [], [], []
        self.gpu_index = gpu_index
        self.mac_power = mac_power
        self._stop = threading.Event()
        self._procs = []

    def start(self):
        for fn in (self._sys_loop, self._stutter_loop):
            threading.Thread(target=fn, daemon=True).start()
        if NVSMI:
            p = subprocess.Popen([NVSMI, "-i", str(self.gpu_index),
                                  "--query-gpu=power.draw,memory.used,utilization.gpu",
                                  "--format=csv,noheader,nounits", "-lms", "250"],
                                 stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
            self._procs.append(p)
            threading.Thread(target=self._nv_loop, args=(p,), daemon=True).start()
        if self.mac_power:
            p = subprocess.Popen(["sudo", "-n", "powermetrics", "--samplers", "cpu_power,gpu_power",
                                  "-i", "500"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
            self._procs.append(p)
            threading.Thread(target=self._mac_loop, args=(p,), daemon=True).start()
        time.sleep(1.5)

    def stop(self):
        self._stop.set()
        for p in self._procs:
            try:
                p.terminate()
            except Exception:
                pass

    def _sys_loop(self):
        psutil.cpu_percent(None)
        rss, last_rss = 0.0, 0
        while not self._stop.is_set():
            time.sleep(0.5)
            if time.time() - last_rss > 2:
                last_rss = time.time()
                rss = 0.0
                for p in psutil.process_iter(["name", "memory_info"]):
                    try:
                        if "ollama" in (p.info["name"] or "").lower() and p.info["memory_info"]:
                            rss += p.info["memory_info"].rss
                    except Exception:
                        pass
                rss /= 1e9
            vm, sw = psutil.virtual_memory(), psutil.swap_memory()
            self.sys.append((time.time(), psutil.cpu_percent(None), vm.percent, vm.used / 1e9,
                             sw.used / 1e9, rss))

    def _stutter_loop(self):
        while not self._stop.is_set():
            t = time.perf_counter()
            time.sleep(0.010)
            self.stutter.append((time.time(), (time.perf_counter() - t - 0.010) * 1000))

    def _nv_loop(self, p):
        for line in p.stdout:
            try:
                pw, mem, util = [float(x) for x in line.split(",")]
                self.gpu.append((time.time(), pw, mem, util))
            except ValueError:
                pass

    def _mac_loop(self, p):
        cur = {}
        for line in p.stdout:
            m = re.match(r"\s*(CPU|GPU|Combined) Power.*?:\s*([\d.]+)\s*mW", line)
            if m:
                cur[m.group(1)] = float(m.group(2)) / 1000
                if m.group(1) == "Combined":
                    self.mac.append((time.time(), cur.get("CPU", 0), cur.get("GPU", 0), cur["Combined"]))
                    cur = {}

    @staticmethod
    def _win(samples, t0, t1):
        w = [s for s in samples if t0 <= s[0] <= t1]
        if not w and samples:  # very short window: use the nearest sample
            w = [min(samples, key=lambda s: abs(s[0] - t1))]
        return w

    def summary(self, t0, t1, baseline=None):
        dur = max(t1 - t0, 1e-6)
        out = {}
        before = [s for s in self.sys if s[0] <= t0]
        sw0 = before[-1][4] if before else (self.sys[0][4] if self.sys else 0)
        s = self._win(self.sys, t0, t1)
        if s:
            out.update(cpu_pct_avg=round(statistics.mean(x[1] for x in s), 1),
                       ram_pct_peak=max(x[2] for x in s),
                       ram_used_gb_peak=round(max(x[3] for x in s), 2),
                       swap_growth_gb=round(max(0.0, max(x[4] for x in s) - sw0), 3),
                       ollama_rss_gb_peak=round(max(x[5] for x in s), 2))
        st = [x[1] for x in self.stutter if t0 <= x[0] <= t1]
        p99 = pct(st, 99)
        out.update(stutter_p99_ms=round(p99, 1) if st else "",
                   stutter_max_ms=round(max(st), 1) if st else "",
                   stutter_p99_excess_ms=(round(max(0.0, p99 - baseline.get("stutter_p99_ms", 0)), 1)
                                          if st and baseline else (round(p99, 1) if st else "")))
        g = self._win(self.gpu, t0, t1) if self.gpu else []
        if g:
            pw = statistics.mean(x[1] for x in g)
            out.update(gpu_power_w_avg=round(pw, 1), gpu_energy_j=round(pw * dur, 1),
                       gpu_mem_mib_peak=max(x[2] for x in g),
                       gpu_util_avg=round(statistics.mean(x[3] for x in g), 1))
        m = self._win(self.mac, t0, t1) if self.mac else []
        if m:
            comb = statistics.mean(x[3] for x in m)
            out.update(cpu_power_w_avg=round(statistics.mean(x[1] for x in m), 2),
                       gpu_power_w_avg=round(statistics.mean(x[2] for x in m), 2),
                       soc_power_w_avg=round(comb, 2), soc_energy_j=round(comb * dur, 1))
        return out


def energy_j(s):
    """Best available energy figure for a window: SoC on Macs, GPU on NVIDIA."""
    return s.get("soc_energy_j", s.get("gpu_energy_j", ""))


# --------------------------------------------------------------- hardware ---
def _run(cmd, timeout=20):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout.strip()
    except Exception:
        return ""


def detect_hardware():
    hw = {"computer": COMPUTER, "os": platform.platform(), "machine": platform.machine(),
          "cpu": platform.processor(), "cpu_cores": psutil.cpu_count(logical=False),
          "cpu_threads": psutil.cpu_count(logical=True),
          "ram_gb": round(psutil.virtual_memory().total / 1e9, 1), "gpus": [],
          "dedicated_vram_gb": 0.0, "unified_memory": False}
    sysname = platform.system()
    if sysname == "Windows":
        ps = ("$c=(Get-CimInstance Win32_Processor|Select -First 1).Name;"
              "$g=(Get-CimInstance Win32_VideoController|%{$_.Name}) -join ';';"
              "$v=(Get-ItemProperty 'HKLM:\\SYSTEM\\ControlSet001\\Control\\Class\\"
              "{4d36e968-e325-11ce-bfc1-08002be10318}\\0*' -ErrorAction SilentlyContinue|"
              "%{ $_.'HardwareInformation.qwMemorySize' }|?{$_}) -join ';';"
              "\"$c|$g|$v\"")
        out = _run(["powershell", "-NoProfile", "-Command", ps])
        if out.count("|") >= 2:
            c, g, v = out.split("|", 2)
            hw["cpu"] = c.strip() or hw["cpu"]
            hw["gpus"] = [x for x in g.split(";") if x]
            vr = [int(x) / 1e9 for x in v.split(";") if x.strip().isdigit()]
            if vr:
                hw["dedicated_vram_gb"] = round(max(vr), 1)
    elif sysname == "Darwin":
        hw["cpu"] = _run(["sysctl", "-n", "machdep.cpu.brand_string"]) or hw["cpu"]
        hw["unified_memory"] = platform.machine() == "arm64"
        sp = _run(["system_profiler", "SPDisplaysDataType"])
        hw["gpus"] = re.findall(r"Chipset Model:\s*(.+)", sp)
        cores = re.findall(r"Total Number of Cores:\s*(\d+)", sp)
        if cores:
            hw["gpu_cores"] = int(cores[0])
    else:
        for line in open("/proc/cpuinfo", encoding="utf-8", errors="ignore") if os.path.exists("/proc/cpuinfo") else []:
            if line.startswith("model name"):
                hw["cpu"] = line.split(":", 1)[1].strip()
                break
        hw["gpus"] = [l.split(": ", 1)[-1] for l in _run(["lspci"]).splitlines()
                      if re.search(r"VGA|3D controller", l)]
        if os.environ.get("SLURM_JOB_ID"):
            hw["slurm"] = {k: os.environ.get(k) for k in
                           ("SLURM_JOB_ID", "SLURM_JOB_PARTITION", "SLURMD_NODENAME", "SLURM_GPUS_ON_NODE")}
    if NVSMI:
        nv = _run([NVSMI, "--query-gpu=name,memory.total,memory.bandwidth,driver_version,power.limit",
                   "--format=csv,noheader"])
        if not nv:
            nv = _run([NVSMI, "--query-gpu=name,memory.total,driver_version,power.limit", "--format=csv,noheader"])
        hw["nvidia"] = nv.splitlines()
        mib = re.findall(r",\s*(\d+)\s*MiB", nv)
        if mib:
            hw["dedicated_vram_gb"] = round(max(int(x) for x in mib) / 1024, 1)
            if not hw["gpus"]:
                hw["gpus"] = [l.split(",")[0] for l in hw["nvidia"]]
    return hw


def gpu_memory_for_models(hw, gpu_used):
    """GB a model can occupy on the accelerator (0 if Ollama doesn't use the GPU)."""
    if not gpu_used:
        return 0.0
    if hw["unified_memory"]:
        return hw["ram_gb"] * 0.7  # macOS lets the GPU wire ~2/3-3/4 of RAM
    return max(0.0, hw["dedicated_vram_gb"] * 0.92 - 0.4)


def auto_preset(hw):
    if os.environ.get("SLURM_JOB_ID") or hw["dedicated_vram_gb"] >= 20 or (hw["unified_memory"] and hw["ram_gb"] >= 64):
        return "max"
    if hw["dedicated_vram_gb"] >= 8 or (hw["unified_memory"] and hw["ram_gb"] >= 32):
        return "standard"
    return "lite"


# -------------------------------------------------------------- estimator ---
def ram_copy_gbps():
    """Single-thread memcpy rate into a preallocated buffer (no page-fault cost)."""
    n = 256 * 2 ** 20
    src, dst = bytearray(b"\x01") * n, bytearray(n)
    mv = memoryview(dst)
    mv[:] = src
    t = time.perf_counter()
    for _ in range(6):
        mv[:] = src
    return 6 * n / 1e9 / (time.perf_counter() - t)


class Estimator:
    """Per-token time model: t = c0 + f*W/bw_fast + (1-f)*W/bw_slow
    (decode re-reads all weights W per token; f = share on the GPU)."""

    def __init__(self, hw):
        self.hw = hw
        self.c0, self.bw_fast, self.bw_slow = 0.006, 50.0, 15.0
        self.gpu_mem = 0.0
        self.correction = []  # measured / predicted minutes, per finished model

    def calibrate(self, probes, gpu_used):
        """probes: [(weight_gb, tok_s), ...] for small models that fit on the GPU."""
        self.gpu_mem = gpu_memory_for_models(self.hw, gpu_used)
        # multi-threaded decode reads ~2.5x faster than a 1-thread copy
        # (calibrated: Ryzen 5800H copy 11 GB/s, qwen3:8b CPU-only decode ~32 GB/s)
        cpu_bw = ram_copy_gbps() * 2.5
        pts = sorted((w, 1 / t) for w, t in probes if t > 0)  # (GB, seconds per token)
        fitted = False
        if len(pts) >= 2 and pts[1][1] > pts[0][1]:
            bw = (pts[1][0] - pts[0][0]) / (pts[1][1] - pts[0][1])
            c0 = pts[0][1] - pts[0][0] / bw
            if bw > 0 and c0 >= 0:
                self.bw_fast, self.c0, fitted = bw, c0, True
        if pts and not fitted:
            # one point, or a bad fit (e.g. a slow outlier on the small model):
            # trust the point with the highest implied bandwidth (GB read per second)
            w, s = max(pts, key=lambda p: p[0] / p[1])
            self.c0 = 0.4 * s
            self.bw_fast = w / (0.6 * s)
        self.bw_slow = self.bw_fast if self.gpu_mem == 0 else min(cpu_bw, self.bw_fast)

    def gpu_share(self, w):
        if self.gpu_mem <= 0:
            return 0.0
        if self.hw["unified_memory"]:
            return 1.0 if w * 1.15 <= self.gpu_mem else 0.0
        return min(1.0, self.gpu_mem / (w * 1.15))

    def tok_s(self, w, active=1.0):
        f = self.gpu_share(w)
        r = w * active  # GB actually read per token (MoE reads only the chosen experts)
        t = self.c0 + f * r / self.bw_fast + (1 - f) * r / self.bw_slow
        return 1 / t

    def minutes(self, model, preset, n_prompts, runs=None, corrected=True):
        w = CATALOG.get(model, {}).get("weight_gb", 5.0)
        thinks = CATALOG.get(model, {}).get("thinks", True)
        runs = preset["runs"] if runs is None else runs
        tps = self.tok_s(w, CATALOG.get(model, {}).get("active", 1.0))
        avg_tok = min(preset["num_predict"], 800 if thinks else 150)
        gen = n_prompts * runs * (avg_tok / tps + 0.5)
        long = preset["long_runs"] * sum(n / (tps * 30) + 32 / tps + 1 for n in preset["long_prompts"])
        load = 2 * (w / 0.8 + 3)  # cold load + one reload for the long-context test
        est = (gen + long + load) / 60
        if corrected and self.correction:
            est *= statistics.median(self.correction)
        return est, tps

    def fits(self, model):
        w = CATALOG.get(model, {}).get("weight_gb", 0)
        total = self.hw["ram_gb"] + (0 if self.hw["unified_memory"] else self.hw["dedicated_vram_gb"])
        return w * 1.1 <= total * 0.9


# ------------------------------------------------------------- prompting ---
def norm(s):
    return re.sub(r"[\s*`$_\\]", "", s.lower())


def auto_match(item, answer):
    a = norm(answer)
    return any(norm(x) in a for x in [item["expected"]] + item.get("accept", []))


def split_thinking(msg):
    content, thinking = msg.get("content", "") or "", msg.get("thinking", "") or ""
    m = re.search(r"<think>(.*?)</think>", content, re.S)  # older templates put it inline
    if m:
        thinking = (thinking + "\n" + m.group(1)).strip()
        content = content.replace(m.group(0), "")
    return content.strip(), thinking.strip()


def gen_metrics(d):
    ev, evd = d.get("eval_count", 0), d.get("eval_duration", 0) / 1e9
    pe, ped = d.get("prompt_eval_count", 0), d.get("prompt_eval_duration", 0) / 1e9
    return {"prompt_tokens": pe, "tokens_out": ev,
            "gen_tok_s": round(ev / evd, 2) if evd else "",
            "prefill_tok_s": round(pe / ped, 1) if ped else "",
            "ttft_s": round(ped + d.get("load_duration", 0) / 1e9, 3),
            "load_s": round(d.get("load_duration", 0) / 1e9, 3),
            "total_s": round(d.get("total_duration", 0) / 1e9, 3),
            "done_reason": d.get("done_reason", "")}


def long_prompt(n):
    # unique header defeats Ollama's prompt cache so prefill is really measured
    return f"Document {uuid.uuid4().hex}. Summarize the text below in one sentence.\n\n" + FILLER * max(1, n // 35)


def verdict(rows):
    """Usability verdict from the short-prompt rows of one model."""
    if not rows:
        return "failed", "no answers"
    tps = statistics.median([r["gen_tok_s"] for r in rows if r["gen_tok_s"] != ""] or [0])
    ram = max(r.get("ram_pct_peak", 0) or 0 for r in rows)
    swap = max(r.get("swap_growth_gb", 0) or 0 for r in rows)
    stut = pct([r["stutter_p99_excess_ms"] for r in rows if r.get("stutter_p99_excess_ms") != ""], 90) or 0
    for level, th in (("unusable", UNUSABLE), ("sluggish", SLUGGISH)):
        why = []
        if ram >= th["ram_pct"]:
            why.append(f"RAM {ram:.0f}%")
        if swap >= th["swap_gb"]:
            why.append(f"swap +{swap:.2f} GB")
        if stut >= th["stutter_ms"]:
            why.append(f"stutter +{stut:.0f} ms")
        if tps < th["tok_s"]:
            why.append(f"{tps:.1f} tok/s")
        if why:
            return level, "; ".join(why)
    return "usable", f"{tps:.1f} tok/s, RAM {ram:.0f}%, stutter +{stut:.0f} ms"


# ------------------------------------------------------------------ files ---
class CsvOut:
    """Append rows to a CSV; header written with the first row (fields fixed or from that row)."""

    def __init__(self, path, fields=None):
        self.path, self.fields, self.started = path, fields, False

    def write(self, row):
        new = not self.started
        self.started = True
        if self.fields is None:
            self.fields = list(row.keys())
        with open(self.path, "a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=self.fields, extrasaction="ignore")
            if new:
                w.writeheader()
            w.writerow(row)


RESP_FIELDS = [
    "row_id", "computer", "run_id", "preset", "model", "family", "parameter_size", "quantization",
    "weight_gb", "task_id", "difficulty", "category", "run", "prompt", "expected", "answer",
    "answer_chars", "thinking_chars", "tokens_out", "think_tokens_est", "answer_tokens_est",
    "hit_token_cap", "done_reason", "prompt_tokens", "gen_tok_s", "prefill_tok_s", "ttft_s",
    "total_s", "mem_gb", "vram_gb", "gpu_pct", "cpu_pct_avg", "ram_pct_peak", "ram_used_gb_peak",
    "swap_growth_gb", "ollama_rss_gb_peak", "stutter_p99_ms", "stutter_max_ms", "stutter_p99_excess_ms",
    "gpu_power_w_avg", "gpu_energy_j", "gpu_mem_mib_peak", "gpu_util_avg", "cpu_power_w_avg",
    "soc_power_w_avg", "soc_energy_j", "energy_j", "auto_match", "grade", "verbosity", "grade_notes"]


MODEL_FIELDS = [
    "computer", "run_id", "preset", "model", "approx_weight_gb", "status", "mode", "verdict", "reason",
    "runs_done", "digest", "weight_gb", "family", "parameter_size", "quantization", "num_layers",
    "max_context", "capabilities", "cold_load_s", "mem_gb", "vram_gb", "gpu_pct", "ctx_loaded",
    "load_ram_pct_peak", "load_swap_growth_gb", "median_gen_tok_s", "auto_match_rate", "avg_tokens_out",
    "stutter_p99_excess_ms", "ram_pct_peak", "swap_growth_gb", "minutes"]


# ------------------------------------------------------------------- main ---
def probe(est, args, tags, allow_pull=True):
    """Quick speed probe on the two smallest baseline models -> calibrates the estimator."""
    probes, gpu_used = [], False
    for m in ("qwen3:0.6b", "qwen3:1.7b"):
        if m not in tags:
            if not allow_pull or (args.estimate and not args.yes):
                log(f"  ({m} not installed - probe skipped; `ollama pull {m}` improves the estimate)")
                continue
            pull(m)
            tags.update(installed_models())
        unload_all()
        chat(m, "hi", {"num_predict": 1})
        info = loaded_info(m)
        gpu_used = gpu_used or info["vram_gb"] > 0
        # warm-up: the first generation after a load (or after the GPU wakes from idle)
        # can be several times slower, so time two runs after it and keep the faster one
        chat(m, "Count from 1 to 20.", {"num_predict": 48})
        speeds = []
        for _ in range(2):
            d = chat(m, "Write one paragraph about how a CPU executes instructions.", {"num_predict": 160})
            speeds.append(gen_metrics(d)["gen_tok_s"] or 0)
        tps = max(speeds)
        probes.append((CATALOG[m]["weight_gb"], tps))
        log(f"  probe {m}: {tps} tok/s (runs {speeds}), {info['gpu_pct']}% on GPU")
    unload_all()
    est.calibrate(probes, gpu_used)
    return gpu_used


def print_plan(est, preset_name, preset, models, n_prompts, runs, budget):
    log(f"\nEstimated time, preset '{preset_name}' ({n_prompts} prompts x {runs} runs, budget {budget:.0f} min):")
    log(f"  {'model':16s} {'weights':>8s} {'on GPU':>7s} {'tok/s':>7s} {'minutes':>8s}  note")
    total = 0.0
    for m in models:
        w = CATALOG.get(m, {}).get("weight_gb", 0)
        if not est.fits(m):
            log(f"  {m:16s} {w:6.1f}GB {'':>7s} {'':>7s} {'':>8s}  skip: bigger than this machine's memory")
            continue
        left = budget - total
        mins, tps = est.minutes(m, preset, n_prompts, runs)
        mode = "full"
        if mins > left and runs > 1:
            mins, mode = est.minutes(m, preset, n_prompts, 1)[0], "1 run"
        if (mins > left or tps < 2) and m not in BASELINE:
            mins, mode = est.minutes(m, preset, len(LIMIT_CHECK_IDS), 1)[0], "limit check (5 prompts)"
            if mins > max(left, 0) + 20:
                mins, mode = 0.0, "skipped: time budget"
        note = "likely unusable (<2 tok/s)" if tps < 2 else "likely sluggish (<5 tok/s)" if tps < 5 else ""
        if mode != "full":
            note = (note + "; " if note else "") + mode
        total += mins
        log(f"  {m:16s} {w:6.1f}GB {100 * est.gpu_share(w):6.0f}% {tps:7.1f} {mins:8.1f}  {note}")
    sweeps = 2 * (len(preset["gpu_fractions"]) + len(preset["ctx_sweep"]))
    log(f"  {'sweeps':16s} {'':>8s} {'':>7s} {'':>7s} {sweeps:8.1f}")
    log(f"  TOTAL ~ {total + sweeps:.0f} min. Rough: real runs usually land within ~0.5-2x.")
    return total + sweeps


def main():
    global COMPUTER
    ap = argparse.ArgumentParser(description="ELE548 LLM/SLM hardware benchmark v3",
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("--preset", choices=list(PRESETS), help="default: chosen from your hardware")
    ap.add_argument("--models", help="comma-separated tags (overrides the preset's list)")
    ap.add_argument("--runs", type=int, help="repeats per prompt (default from preset)")
    ap.add_argument("--time-budget", type=float, help="minutes; bigger models are shortened/skipped to fit")
    ap.add_argument("--estimate", action="store_true", help="probe speed and print the expected run time only")
    ap.add_argument("--yes", action="store_true", help="download missing models without asking")
    ap.add_argument("--no-pull", action="store_true", help="only use models already installed")
    ap.add_argument("--force", action="store_true", help="try models even if they look too big for memory")
    ap.add_argument("--no-sweeps", action="store_true")
    ap.add_argument("--no-long", action="store_true", help="skip long-prompt prefill test")
    ap.add_argument("--no-mac-power", action="store_true", help="don't use sudo powermetrics on macOS")
    ap.add_argument("--gpu-index", type=int, default=0, help="NVIDIA GPU to monitor")
    ap.add_argument("--prompts", default=os.path.join(SCRIPT_DIR, "prompts.json"))
    ap.add_argument("--out", default=os.path.join(SCRIPT_DIR, "results"))
    args = ap.parse_args()

    with open(args.prompts, encoding="utf-8") as f:
        promptset = json.load(f)
    items = promptset["items"]

    try:
        version = api("GET", "/api/version", timeout=10).get("version", "")
        tags = installed_models()
    except OllamaDown as e:
        sys.exit(str(e))

    hw = detect_hardware()
    if not COMPUTER:
        COMPUTER = machine_label(hw)
    hw["computer"] = COMPUTER
    preset_name = args.preset or auto_preset(hw)
    preset = dict(PRESETS[preset_name])
    models = [m.strip() for m in args.models.split(",")] if args.models else list(preset["models"])
    for m in models:
        CATALOG.setdefault(m, {"weight_gb": tags.get(m, {}).get("size", 5e9) / 1e9, "thinks": True,
                               "note": "custom"})
    models.sort(key=lambda m: CATALOG[m]["weight_gb"])
    runs = args.runs or preset["runs"]
    budget = args.time_budget or preset["time_budget_min"]

    log(f"ELE548 bench {VERSION} | {COMPUTER} | Ollama {version} | preset {preset_name}")
    log(f"  CPU {hw['cpu']} ({hw['cpu_cores']}C/{hw['cpu_threads']}T), RAM {hw['ram_gb']} GB, "
        f"GPUs {', '.join(hw['gpus']) or 'none found'}, "
        + ("unified memory" if hw["unified_memory"] else f"dedicated VRAM {hw['dedicated_vram_gb']} GB"))

    est = Estimator(hw)
    if args.estimate:
        log("\nProbing speed (about 1-2 minutes)...")
        probe(est, args, tags)
        print_plan(est, preset_name, preset, models, len(items), runs, budget)
        for alt in PRESETS:
            if alt != preset_name and not args.models:
                ms = sorted(PRESETS[alt]["models"], key=lambda m: CATALOG[m]["weight_gb"])
                t = sum(est.minutes(m, PRESETS[alt], len(items))[0] for m in ms if est.fits(m))
                log(f"  (preset '{alt}': ~{t:.0f} min with no time budget, "
                    f"capped near {PRESETS[alt]['time_budget_min']} min by its default budget)")
        return

    # ---------------- output folder + logging
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    outdir = os.path.join(args.out, f"{COMPUTER}_{stamp}_{preset_name}")
    os.makedirs(outdir, exist_ok=True)
    sys.stdout = Tee(os.path.join(outdir, "run.log"))
    log(f"Output folder: {os.path.relpath(outdir)}")

    # ---------------- downloads
    to_try = [m for m in models if args.force or est.fits(m)]
    missing = [m for m in to_try if m not in tags]
    ok = not args.no_pull
    if missing and not args.no_pull:
        gb = sum(CATALOG[m]["weight_gb"] for m in missing)
        free = shutil.disk_usage(os.path.expanduser("~")).free / 1e9
        log(f"\nNot installed: {', '.join(missing)} (~{gb:.1f} GB download, {free:.0f} GB free on disk)")
        if gb > free * 0.9:
            log("  Not enough disk space for all of them; the largest will be skipped.")
        ok = args.yes or input("Download them now? [y/N] ").strip().lower().startswith("y")
        if not ok:
            log("  Skipping models that aren't installed.")

    # ---------------- monitoring
    mac_power = IS_MAC and not args.no_mac_power
    if mac_power:
        log("\nmacOS power needs sudo for powermetrics (you'll be asked for your password once).")
        mac_power = subprocess.run(["sudo", "-v"]).returncode == 0
    samp = Samplers(args.gpu_index, mac_power)
    samp.start()

    log("\nMeasuring idle baseline (10 s, don't use the computer)...")
    unload_all()
    t0 = time.time()
    time.sleep(10)
    baseline = samp.summary(t0, time.time())
    log(f"  idle: CPU {baseline.get('cpu_pct_avg')}%, RAM {baseline.get('ram_pct_peak')}%, "
        f"stutter p99 {baseline.get('stutter_p99_ms')} ms, GPU {baseline.get('gpu_power_w_avg', 'n/a')} W")

    log("\nCalibrating time estimate...")
    gpu_used = probe(est, args, tags, allow_pull=ok)
    tags = installed_models()
    print_plan(est, preset_name, preset, models, len(items), runs, budget)

    resp_csv = CsvOut(os.path.join(outdir, "responses.csv"), RESP_FIELDS)
    models_csv = CsvOut(os.path.join(outdir, "models.csv"), MODEL_FIELDS)
    prefill_csv = CsvOut(os.path.join(outdir, "prefill.csv"))
    sweeps_csv = CsvOut(os.path.join(outdir, "sweeps.csv"))
    think_path = os.path.join(outdir, "thinking.jsonl")

    start = time.time()
    limit_gb = None  # weight size at which the machine stopped coping
    model_rows, metas = [], []
    interrupted = False
    try:
        for model in models:
            w_cat = CATALOG[model]["weight_gb"]
            mrow = {"computer": COMPUTER, "run_id": RUN_ID, "preset": preset_name, "model": model,
                    "approx_weight_gb": w_cat, "status": "", "verdict": "", "reason": "", "runs_done": 0}
            remaining = budget - (time.time() - start) / 60

            def skip(why):
                mrow.update(status="skipped", reason=why)
                models_csv.write(mrow)
                model_rows.append(mrow)
                log(f"\n=== {model}: skipped - {why}")

            if limit_gb is not None and w_cat >= limit_gb:
                skip(f"at/above this machine's limit ({limit_gb} GB model failed or was unusable)")
                continue
            if not args.force and not est.fits(model):
                skip("bigger than this machine's RAM+VRAM")
                continue
            if model not in tags:
                if args.no_pull or not ok:
                    skip("not installed")
                    continue
                try:
                    pull(model)
                    tags = installed_models()
                except Exception as e:
                    skip(f"download failed: {e}")
                    continue
            # Fit the time budget: full -> 1 run -> limit check (5 prompts, 1 run).
            # The limit check still gives speed + usability, so the machine's limit is found.
            m_runs, m_items, mode = runs, items, "full"
            mins, tps_pred = est.minutes(model, preset, len(items), m_runs)
            if mins > remaining and m_runs > 1:
                m_runs, mode = 1, "1-run"
                mins, _ = est.minutes(model, preset, len(items), 1)
            if (mins > remaining or tps_pred < 2) and model not in BASELINE:
                m_runs, mode = 1, "limit-check"
                m_items = [it for it in items if it["id"] in LIMIT_CHECK_IDS] or items[:5]
                mins, _ = est.minutes(model, preset, len(m_items), 1)
                if mins > max(remaining, 0) + 20:
                    skip(f"time budget (~{mins:.0f} min needed even for a limit check, {remaining:.0f} left)")
                    continue
            if mode != "full":
                log(f"\n(time budget / speed: {model} runs as '{mode}')")
            mrow["mode"] = mode

            meta = model_meta(model, tags)
            metas.append(meta)
            log(f"\n=== {model} === {meta['parameter_size']} params, {meta['quantization']}, "
                f"{meta['weight_gb']} GB, est. {mins:.0f} min")
            t_model = time.time()
            unload_all()
            tl = time.time()
            try:
                d = chat(model, "hi", {"num_predict": 1})
            except Exception as e:
                mrow.update(status="failed", verdict="failed", reason=f"load error: {e}"[:300])
                models_csv.write(mrow)
                model_rows.append(mrow)
                limit_gb = w_cat
                log(f"  FAILED to load: {e}")
                continue
            load = samp.summary(tl, time.time(), baseline)
            info = loaded_info(model)
            mrow.update(meta, cold_load_s=round(d.get("load_duration", 0) / 1e9, 2), **info,
                        load_ram_pct_peak=load.get("ram_pct_peak"), load_swap_growth_gb=load.get("swap_growth_gb"))
            log(f"  loaded in {mrow['cold_load_s']} s: {info['mem_gb']} GB in memory, {info['gpu_pct']}% on GPU")

            base = {"computer": COMPUTER, "run_id": RUN_ID, "preset": preset_name, "model": model,
                    "family": meta["family"], "parameter_size": meta["parameter_size"],
                    "quantization": meta["quantization"], "weight_gb": meta["weight_gb"], **info}
            rows = []
            stop_model = False
            for run in range(m_runs):
                for it in m_items:
                    if stop_model:
                        break
                    t0 = time.time()
                    try:
                        d = chat(model, it["prompt"], {"num_predict": preset["num_predict"]})
                    except Exception as e:
                        log(f"  {it['id']} run {run}: ERROR {e}")
                        continue
                    t1 = time.time()
                    answer, thinking = split_thinking(d.get("message", {}))
                    gm = gen_metrics(d)
                    tot_chars = len(answer) + len(thinking)
                    think_tok = round(gm["tokens_out"] * len(thinking) / tot_chars) if tot_chars else 0
                    s = samp.summary(t0, t1, baseline)
                    row = {**base, "row_id": f"{RUN_ID}-{len(model_rows)}-{len(rows)}",
                           "task_id": it["id"], "difficulty": it["difficulty"], "category": it["category"],
                           "run": run, "prompt": it["prompt"], "expected": it["expected"], "answer": answer,
                           "answer_chars": len(answer), "thinking_chars": len(thinking),
                           "think_tokens_est": think_tok, "answer_tokens_est": gm["tokens_out"] - think_tok,
                           "hit_token_cap": gm["tokens_out"] >= preset["num_predict"], **gm, **s,
                           "energy_j": energy_j(s), "auto_match": auto_match(it, answer),
                           "grade": "", "verbosity": "", "grade_notes": ""}
                    rows.append(row)
                    resp_csv.write(row)
                    with open(think_path, "a", encoding="utf-8") as f:
                        f.write(json.dumps({"row_id": row["row_id"], "model": model, "task_id": it["id"],
                                            "run": run, "thinking": thinking}) + "\n")
                    flag = "ok " if row["auto_match"] else "?? "
                    log(f"  r{run} {it['id']:9s} {flag}{gm['tokens_out']:5d} tok {gm['gen_tok_s']:>7} tok/s "
                        f"| {answer[:50]!r}")
                    if len(rows) == 3 and verdict(rows)[0] == "unusable":
                        log(f"  clearly unusable after 3 answers ({verdict(rows)[1]}) - stopping this model")
                        stop_model = True
                mrow["runs_done"] = run + 1
                if stop_model:
                    break
                v, why = verdict(rows)
                if v == "unusable" and run + 1 < m_runs:
                    log(f"  unusable after run {run} ({why}) - skipping remaining runs")
                    break

            v, why = verdict(rows)
            mrow.update(status="ran", verdict=v, reason=why,
                        median_gen_tok_s=statistics.median([r["gen_tok_s"] for r in rows if r["gen_tok_s"] != ""] or [0]),
                        auto_match_rate=round(sum(r["auto_match"] for r in rows) / len(rows), 3) if rows else "",
                        avg_tokens_out=round(statistics.mean(r["tokens_out"] for r in rows), 1) if rows else "",
                        stutter_p99_excess_ms=pct([r["stutter_p99_excess_ms"] for r in rows
                                                   if r["stutter_p99_excess_ms"] != ""], 90),
                        ram_pct_peak=max((r.get("ram_pct_peak") or 0) for r in rows) if rows else "",
                        swap_growth_gb=max((r.get("swap_growth_gb") or 0) for r in rows) if rows else "")
            log(f"  verdict: {v.upper()} ({why})")
            if v in ("unusable", "failed"):
                limit_gb = w_cat

            # long prompts: prefill speed and TTFT vs prompt length
            if not args.no_long and v != "unusable":
                for n in preset["long_prompts"]:
                    if meta["max_context"] and n > meta["max_context"]:
                        continue
                    for i in range(preset["long_runs"]):
                        t0 = time.time()
                        try:
                            d = api("POST", "/api/generate", json={
                                "model": model, "prompt": long_prompt(n), "stream": False, "think": False,
                                "keep_alive": "15m",
                                "options": {"num_predict": 32, "num_ctx": preset["long_num_ctx"]}})
                        except Exception as e:
                            log(f"  long-{n}: ERROR {e}")
                            break
                        s = samp.summary(t0, time.time(), baseline)
                        prefill_csv.write({**base, **loaded_info(model), "target_tokens": n, "run": i,
                                           "num_ctx": preset["long_num_ctx"], **gen_metrics(d), **s})
                    log(f"  ~{n}-token prompt: prefill {gen_metrics(d)['prefill_tok_s']} tok/s, "
                        f"TTFT {gen_metrics(d)['ttft_s']} s")

            measured = (time.time() - t_model) / 60
            pred, _ = est.minutes(model, preset, len(m_items), mrow["runs_done"] or 1, corrected=False)
            if pred > 0 and rows:
                est.correction.append(measured / pred)
            mrow["minutes"] = round(measured, 1)
            models_csv.write(mrow)
            model_rows.append(mrow)
            unload_all()

        # ---------------- sweeps on the largest model that still ran
        ran = [r for r in model_rows if r["status"] == "ran"]
        sweep_model = ran[-1]["model"] if ran else None
        elapsed = (time.time() - start) / 60
        if sweep_model and not args.no_sweeps and elapsed >= budget * 1.1:
            log(f"\n(sweeps skipped: {elapsed:.0f} min used of a {budget:.0f} min budget; "
                f"rerun with --models {sweep_model} --time-budget {elapsed + 30:.0f} to get them)")
        if sweep_model and not args.no_sweeps and elapsed < budget * 1.1:
            sm = next(x for x in metas if x["model"] == sweep_model)
            layers = sm["num_layers"] or 32
            if gpu_used:
                log(f"\n=== GPU offload sweep on {sweep_model} ({layers} layers) ===")
                for frac in preset["gpu_fractions"]:
                    n_gpu = int(round(frac * layers))
                    unload_all()
                    opts = {"num_predict": 128, "num_gpu": n_gpu}
                    try:
                        chat(sweep_model, "hi", {"num_gpu": n_gpu, "num_predict": 1})
                        t0 = time.time()
                        d = api("POST", "/api/generate", json={"model": sweep_model, "prompt": SWEEP_PROMPT,
                                                               "stream": False, "think": False, "options": opts})
                    except Exception as e:
                        log(f"  num_gpu={n_gpu}: ERROR {e}")
                        continue
                    s = samp.summary(t0, time.time(), baseline)
                    sweeps_csv.write({"computer": COMPUTER, "run_id": RUN_ID, "model": sweep_model,
                                      "sweep": "num_gpu", "value": n_gpu, "layers_total": layers,
                                      **loaded_info(sweep_model), **gen_metrics(d), **s, "energy_j": energy_j(s)})
                    log(f"  num_gpu={n_gpu:3d}: {loaded_info(sweep_model)['gpu_pct']:3d}% on GPU, "
                        f"{gen_metrics(d)['gen_tok_s']} tok/s, stutter p99 {s.get('stutter_p99_ms')} ms")
            if preset["ctx_sweep"]:
                log(f"\n=== Context-length sweep on {sweep_model} ===")
            for ctx in preset["ctx_sweep"]:
                if sm["max_context"] and ctx > sm["max_context"]:
                    continue
                unload_all()
                try:
                    chat(sweep_model, "hi", {"num_ctx": ctx, "num_predict": 1})
                    t0 = time.time()
                    d = api("POST", "/api/generate", json={"model": sweep_model, "prompt": SWEEP_PROMPT,
                                                           "stream": False, "think": False,
                                                           "options": {"num_predict": 128, "num_ctx": ctx}})
                except Exception as e:
                    log(f"  num_ctx={ctx}: ERROR {e}")
                    continue
                s = samp.summary(t0, time.time(), baseline)
                li = loaded_info(sweep_model)
                sweeps_csv.write({"computer": COMPUTER, "run_id": RUN_ID, "model": sweep_model,
                                  "sweep": "num_ctx", "value": ctx, "layers_total": layers, **li,
                                  **gen_metrics(d), **s, "energy_j": energy_j(s)})
                log(f"  num_ctx={ctx:6d}: {li['mem_gb']} GB in memory ({li['gpu_pct']}% on GPU), "
                    f"{gen_metrics(d)['gen_tok_s']} tok/s, RAM {s.get('ram_pct_peak')}%")
            unload_all()
    except KeyboardInterrupt:
        interrupted = True
        log("\nStopped early - saving what finished.")
    finally:
        samp.stop()

    usable = [r for r in model_rows if r.get("verdict") == "usable"]
    biggest = max(usable, key=lambda r: r["approx_weight_gb"])["model"] if usable else None
    meta = {
        "dataset": "ELE548 LLM/SLM local inference benchmark", "script_version": VERSION,
        "run_id": RUN_ID, "preset": preset_name, "interrupted": interrupted,
        "collected_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "minutes": round((time.time() - start) / 60, 1),
        "hardware": hw, "gpu_used_by_ollama": gpu_used,
        "software": {"ollama": version, "python": sys.version.split()[0], "os": platform.platform()},
        "settings": {**preset, "runs": runs, "time_budget_min": budget, "mode": "model defaults (no temperature/"
                     "seed/think overrides) for graded prompts; think=False for prefill/sweep speed tests"},
        "usability_thresholds": {"unusable": UNUSABLE, "sluggish": SLUGGISH},
        "idle_baseline": baseline,
        "estimator": {"c0_s": est.c0, "bw_fast_gbs": est.bw_fast, "bw_slow_gbs": est.bw_slow,
                      "gpu_mem_gb": est.gpu_mem, "correction": est.correction},
        "models": metas, "model_results": model_rows,
        "biggest_usable_model": biggest,
        "prompts": promptset,
    }
    with open(os.path.join(outdir, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, default=str)

    log("\n================ SUMMARY ================")
    for r in model_rows:
        log(f"  {r['model']:16s} {r.get('verdict') or r['status']:9s} {r.get('reason', '')}")
    log(f"  Biggest usable model on {COMPUTER}: {biggest}")
    log(f"  Total time {meta['minutes']} min. Results in {os.path.relpath(outdir)}")
    log("  Next: commit and push that folder to the repo (v3/README.md step 5); Claude grades responses.csv.")


if __name__ == "__main__":
    main()
