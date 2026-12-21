"""
ELE548 v3 - merge results from many machines, grade them (any AI or by hand), and report.

Workflow
  1. merge     python analyze.py merge results/          -> combined/responses_all.csv (+ models, prefill, sweeps)
  2. to-grade  python analyze.py to-grade                -> combined/to_grade.csv
               Each UNIQUE (task, answer) appears once, so identical answers across runs,
               models and machines are graded only once. Fill in grade / verbosity / grade_notes
               by hand or with any AI tool (we used Claude Code: "grade combined/to_grade.csv").
  3. apply     python analyze.py apply                   -> grades copied back into responses_all.csv
  4. report    python analyze.py report                  -> combined/report.md + summary CSVs

Grade values
  grade      correct | partial | wrong | no_answer
             correct: final answer matches the key in any equivalent form
             partial: right idea but incomplete (e.g. one of two roots), or right answer buried
                      among contradicting answers
             no_answer: empty / cut off before answering (usually ran out of tokens while thinking)
  verbosity  concise | ok | verbose | runaway
             concise: answered in the requested format    ok: short explanation
             verbose: long explanation when a short answer was asked for
             runaway: hit the token cap or rambled without converging
  anomaly    filled in automatically (semicolon-separated), so odd results are never silent:
             token_cap_no_answer: hit the output-token cap before giving any answer
             token_cap_answered:  hit the cap, but a final answer was already given (graded as usual)
             empty_answer:        the model returned no text at all
             regraded:            a grade was changed after review (see `review`)
             judgment_call:       a borderline grade kept after review (see `review`)
  review     free text from a human or Claude review; start it with "regraded" or "judgment call"
             to set the matching anomaly.
Rows with no grade fall back to auto_match (a substring check) and are marked as such in the report.
check_grades.py re-grades every answer with fixed rules (no AI) and lists disagreements with Claude.
"""
import argparse
import csv
import glob
import json
import os
import statistics
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
COMBINED = os.path.join(HERE, "combined")


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path, rows, fields=None):
    if not rows:
        return
    if fields is None:
        fields = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def num(x, default=None):
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


# ---------------------------------------------------------------- merge ---
def cmd_merge(args):
    os.makedirs(COMBINED, exist_ok=True)
    runs = sorted({os.path.dirname(p) for p in glob.glob(os.path.join(args.folder, "**", "meta.json"),
                                                         recursive=True)})
    if not runs:
        sys.exit(f"No result folders (with meta.json) under {args.folder}")
    tables = defaultdict(list)
    machines = []
    for d in runs:
        meta = json.load(open(os.path.join(d, "meta.json"), encoding="utf-8"))
        hw = meta["hardware"]
        tag = {"machine_gpu": "; ".join(hw.get("gpus", [])), "machine_cpu": hw.get("cpu", ""),
               "machine_ram_gb": hw.get("ram_gb"), "machine_vram_gb": hw.get("dedicated_vram_gb"),
               "unified_memory": hw.get("unified_memory"), "script_version": meta.get("script_version")}
        machines.append({"computer": hw["computer"], "run_id": meta["run_id"], "folder": os.path.basename(d),
                         "preset": meta["preset"], "minutes": meta["minutes"],
                         "biggest_usable_model": meta.get("biggest_usable_model"),
                         "interrupted": meta.get("interrupted"), "ollama": meta["software"]["ollama"], **tag})
        for name in ("responses", "models", "prefill", "sweeps"):
            p = os.path.join(d, f"{name}.csv")
            if os.path.exists(p):
                tables[name] += [{**r, **tag} for r in read_csv(p)]
    for name, rows in tables.items():
        write_csv(os.path.join(COMBINED, f"{name}_all.csv"), rows)
    write_csv(os.path.join(COMBINED, "machines.csv"), machines)
    print(f"Merged {len(runs)} run folders -> {COMBINED}")
    for m in machines:
        print(f"  {m['computer']:20s} {m['preset']:9s} {m['minutes']:>6} min  biggest usable: {m['biggest_usable_model']}")
    print(f"  {len(tables['responses'])} answers total")


# ------------------------------------------------------------- grading ---
def key(r):
    return (r["task_id"], r["answer"].strip())


def anomalies(r):
    """Flags for results that need a second look (see the module docstring)."""
    out = []
    if not r.get("answer", "").strip():
        out.append("empty_answer")
    if r.get("hit_token_cap") == "True":
        out.append("token_cap_no_answer" if r.get("grade") == "no_answer" else "token_cap_answered")
    review = r.get("review", "").strip().lower()
    if review.startswith("regraded"):
        out.append("regraded")
    elif review.startswith("judgment call"):
        out.append("judgment_call")
    return ";".join(out)


def cmd_to_grade(args):
    rows = read_csv(os.path.join(COMBINED, "responses_all.csv"))
    seen = {}
    for r in rows:
        k = key(r)
        if k not in seen:
            seen[k] = {"task_id": r["task_id"], "prompt": r["prompt"], "expected": r["expected"],
                       "answer": r["answer"], "hit_token_cap": r["hit_token_cap"],
                       "auto_match": r["auto_match"], "times_seen": 0,
                       "grade": r.get("grade", ""), "verbosity": r.get("verbosity", ""),
                       "grade_notes": r.get("grade_notes", ""), "review": r.get("review", ""),
                       "anomaly": ""}
        seen[k]["times_seen"] += 1
        if r["hit_token_cap"] == "True":
            seen[k]["hit_token_cap"] = "True"
    old = os.path.join(COMBINED, "to_grade.csv")
    if os.path.exists(old):  # keep grades already given
        for g in read_csv(old):
            k = (g["task_id"], g["answer"].strip())
            if k in seen and g.get("grade"):
                for c in ("grade", "verbosity", "grade_notes", "review"):
                    seen[k][c] = g.get(c, "")
    for x in seen.values():
        x["anomaly"] = anomalies(x)
    out = sorted(seen.values(), key=lambda x: (x["task_id"], x["grade"] != "", x["answer"]))
    write_csv(old, out)
    todo = sum(1 for x in out if not x["grade"])
    print(f"{len(rows)} answers -> {len(out)} unique (task, answer) pairs; {todo} still need a grade")
    print(f"Wrote {old}\nNext: fill in the empty grades (by hand or with any AI tool), then run `python analyze.py apply`.")


def cmd_apply(args):
    path = os.path.join(COMBINED, "responses_all.csv")
    rows = read_csv(path)
    grades = {(g["task_id"], g["answer"].strip()): g for g in read_csv(os.path.join(COMBINED, "to_grade.csv"))
              if g.get("grade")}
    n = 0
    for r in rows:
        g = grades.get(key(r))
        if g:
            r.update(grade=g["grade"], verbosity=g["verbosity"], grade_notes=g["grade_notes"],
                     review=g.get("review", ""))
            r["anomaly"] = anomalies(r)
            if r["hit_token_cap"] == "True" and g["verbosity"] != "runaway":
                r["verbosity"] = "runaway"
            n += 1
    write_csv(path, rows)
    print(f"Applied grades to {n}/{len(rows)} answers in {path}")


# -------------------------------------------------------------- report ---
def is_correct(r):
    g = r.get("grade", "").strip().lower()
    if g:
        return g == "correct"
    return r.get("auto_match") == "True"


def fmt(x, spec=".1f"):
    return "-" if x is None or x == "" else format(x, spec)


CAP = {"lite": 2048, "standard": 4096, "max": 8192}


def anomaly_section(rows):
    """Report section listing every result that is not a plain correct/wrong answer."""
    flags = defaultdict(int)
    for r in rows:
        for f in filter(None, r.get("anomaly", "").split(";")):
            flags[f] += 1
    L = ["", "## Anomalies",
         "Results that need a second look. Every one is still counted in the accuracy above with the grade shown.",
         "", "| Anomaly | Answers | Meaning |", "|---|---|---|"]
    meaning = {"token_cap_no_answer": "hit the output-token cap before giving any answer (graded no_answer)",
               "token_cap_answered": "hit the cap, but graded on an answer already stated in the text",
               "empty_answer": "no answer text at all (usually thinking used the whole token budget)",
               "regraded": "grade changed after review",
               "judgment_call": "borderline grade kept after review"}
    for f in meaning:
        L.append(f"| {f} | {flags.get(f, 0)} | {meaning[f]} |")

    capped = defaultdict(list)
    for r in rows:
        if r.get("hit_token_cap") == "True":
            capped[(r["computer"], r["model"], r.get("preset", ""))].append(r)
    totals = defaultdict(int)
    for r in rows:
        totals[(r["computer"], r["model"])] += 1
    L += ["", "### Answers that hit the token cap",
          "| Computer | Model | Cap (tokens) | Hit cap | of answers | Still correct | Wrong | No answer |",
          "|---|---|---|---|---|---|---|---|"]
    for (comp, model, preset), rs in sorted(capped.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        g = [r.get("grade", "") for r in rs]
        L.append(f"| {comp} | {model} | {CAP.get(preset, preset)} | {len(rs)} | {totals[(comp, model)]} | "
                 f"{g.count('correct')} | {g.count('wrong')} | {g.count('no_answer')} |")
    if not capped:
        L.append("| - | - | - | 0 | - | - | - | - |")

    reviewed = [r for r in rows if any(f in r.get("anomaly", "") for f in ("regraded", "judgment_call"))]
    L += ["", "### Reviewed grades", "| Computer | Model | Task | Grade | Flags | Review |", "|---|---|---|---|---|---|"]
    for r in sorted(reviewed, key=lambda r: (r["task_id"], r["computer"], r["model"])):
        L.append(f"| {r['computer']} | {r['model']} | {r['task_id']} | {r['grade']} | {r['anomaly']} | "
                 f"{r.get('review', '').replace('|', '/')} |")
    if not reviewed:
        L.append("| - | - | - | - | - | - |")

    check = os.path.join(COMBINED, "grade_check.csv")
    if os.path.exists(check):
        c = read_csv(check)
        res = defaultdict(int)
        for x in c:
            res[x.get("resolution") or "unresolved"] += 1
        uniq = len({key(r) for r in rows})
        L += ["", "### Cross-check of the Claude grades",
              f"check_grades.py re-graded all {uniq} unique answers with fixed rules (no AI). "
              f"It disagreed with the current grade on {len(c)} ({len(c) / max(1, uniq):.1%}); "
              "each disagreement was read in full:", "",
              "| Resolution | Unique answers |", "|---|---|"]
        for k, v in sorted(res.items(), key=lambda kv: -kv[1]):
            L.append(f"| {k} | {v} |")
    return L


def cmd_report(args):
    rows = read_csv(os.path.join(COMBINED, "responses_all.csv"))
    models = read_csv(os.path.join(COMBINED, "models_all.csv"))
    machines = read_csv(os.path.join(COMBINED, "machines.csv"))
    graded = sum(1 for r in rows if r.get("grade"))
    # A machine can have several runs (e.g. a later run that only adds the largest models). For each
    # (computer, model) keep the run where the model actually ran, so a "skipped: not installed" row
    # from an earlier run never hides the result of a later one.
    verdicts = {}
    for m in models:
        k = (m["computer"], m["model"])
        if k not in verdicts or (verdicts[k].get("status") != "ran" and m.get("status") == "ran"):
            verdicts[k] = m

    groups = defaultdict(list)
    for r in rows:
        groups[(r["computer"], r["model"])].append(r)

    summary = []
    for (comp, model), rs in groups.items():
        correct = [r for r in rs if is_correct(r)]
        tok = [num(r["tokens_out"], 0) for r in rs]
        en = [num(r["energy_j"]) for r in rs if num(r["energy_j"]) is not None]
        secs = [num(r["total_s"], 0) for r in rs]
        mv = verdicts.get((comp, model), {})
        summary.append({
            "computer": comp, "model": model, "weight_gb": rs[0]["weight_gb"],
            "gpu": rs[0].get("machine_gpu", ""), "gpu_pct": rs[0]["gpu_pct"],
            "verdict": mv.get("verdict", ""), "verdict_reason": mv.get("reason", ""),
            "answers": len(rs), "accuracy": round(len(correct) / len(rs), 3),
            "gen_tok_s_median": statistics.median([num(r["gen_tok_s"], 0) for r in rs]),
            "avg_tokens": round(statistics.mean(tok), 1),
            "think_share": round(sum(num(r["think_tokens_est"], 0) for r in rs) / max(1, sum(tok)), 3),
            "runaway_rate": round(sum(r["hit_token_cap"] == "True" for r in rs) / len(rs), 3),
            "tokens_per_correct": round(sum(tok) / len(correct), 1) if correct else None,
            "seconds_per_correct": round(sum(secs) / len(correct), 2) if correct else None,
            "joules_per_correct": round(sum(en) / len(correct), 1) if correct and en else None,
            "tokens_on_wrong_pct": round(100 * sum(num(r["tokens_out"], 0) for r in rs if not is_correct(r))
                                         / max(1, sum(tok)), 1),
            "verbose_or_runaway_pct": round(100 * sum(r.get("verbosity") in ("verbose", "runaway") for r in rs)
                                            / len(rs), 1) if any(r.get("verbosity") for r in rs) else None,
            "stutter_excess_ms_p90": mv.get("stutter_p99_excess_ms", ""),
            "ram_pct_peak": mv.get("ram_pct_peak", ""),
        })
    summary.sort(key=lambda s: (s["computer"], num(s["weight_gb"], 0)))
    write_csv(os.path.join(COMBINED, "summary_by_machine_model.csv"), summary)

    L = ["# ELE548 LLM/SLM benchmark report", "",
         f"{len(machines)} machine runs, {len(rows)} answers, {graded} graded by Claude "
         f"({len(rows) - graded} fall back to auto substring match).", "",
         "## Machines", "| Computer | Run folder | GPU | RAM GB | VRAM GB | Preset | Minutes | Biggest usable model |",
         "|---|---|---|---|---|---|---|---|"]
    for m in machines:
        L.append(f"| {m['computer']} | {m.get('folder', '')} | {m['machine_gpu']} | {m['machine_ram_gb']} | "
                 f"{'unified' if m['unified_memory'] == 'True' else m['machine_vram_gb']} | {m['preset']} | "
                 f"{m['minutes']} | **{m['biggest_usable_model']}** |")

    # biggest model that is usable AND reasonably accurate
    L += ["", f"## Biggest *functional* model per machine (usable and accuracy >= {args.min_acc:.0%})",
          "| Computer | Model | Accuracy | tok/s | Why bigger models weren't |", "|---|---|---|---|---|"]
    for comp in dict.fromkeys(s["computer"] for s in summary):
        ss = [s for s in summary if s["computer"] == comp]
        ok = [s for s in ss if s["verdict"] == "usable" and s["accuracy"] >= args.min_acc]
        best = max(ok, key=lambda s: num(s["weight_gb"], 0)) if ok else None
        bigger = sorted((m for (c, mod), m in verdicts.items() if c == comp and best and mod != best["model"]
                         and num(m["approx_weight_gb"], 0) > num(best["weight_gb"], 0)),
                        key=lambda m: num(m["approx_weight_gb"], 0))
        why = "; ".join(f"{m['model']}: {m.get('verdict') or m['status']} ({m['reason'][:60]})" for m in bigger[:3])
        L.append(f"| {comp} | {best['model'] if best else '-'} | "
                 f"{fmt(best['accuracy'] * 100 if best else None, '.0f')}% | "
                 f"{fmt(best['gen_tok_s_median'] if best else None)} | {why or '-'} |")

    L += ["", "## Every model on every machine",
          "| Computer | Model | GB | % GPU | Verdict | tok/s | Accuracy | Avg tokens | Thinking share | "
          "Runaway | Tokens/correct | J/correct | Tokens on wrong answers |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for s in summary:
        L.append(f"| {s['computer']} | {s['model']} | {s['weight_gb']} | {s['gpu_pct']}% | {s['verdict']} | "
                 f"{fmt(s['gen_tok_s_median'])} | {s['accuracy']:.0%} | {s['avg_tokens']:.0f} | "
                 f"{s['think_share']:.0%} | {s['runaway_rate']:.0%} | {fmt(s['tokens_per_correct'], '.0f')} | "
                 f"{fmt(s['joules_per_correct'], '.0f')} | {s['tokens_on_wrong_pct']}% |")

    # accuracy is a model property: pool all machines
    by_model = defaultdict(list)
    for r in rows:
        by_model[r["model"]].append(r)
    diffs = ["easy", "medium", "hard"]
    L += ["", "## Accuracy by difficulty (all machines pooled)",
          "| Model | " + " | ".join(diffs) + " | overall | answers |", "|---|" + "---|" * (len(diffs) + 2)]
    for model, rs in sorted(by_model.items(), key=lambda kv: num(kv[1][0]["weight_gb"], 0)):
        cells = []
        for d in diffs:
            dr = [r for r in rs if r["difficulty"] == d]
            cells.append(f"{sum(map(is_correct, dr)) / len(dr):.0%}" if dr else "-")
        L.append(f"| {model} | " + " | ".join(cells) + f" | {sum(map(is_correct, rs)) / len(rs):.1%} | {len(rs)} |")

    tasks = list(dict.fromkeys(r["task_id"] for r in rows))
    L += ["", "## Per prompt: share of correct answers",
          "| Task | Expected | " + " | ".join(by_model) + " |", "|---|---|" + "---|" * len(by_model)]
    for t in tasks:
        exp = next(r["expected"] for r in rows if r["task_id"] == t)
        cells = []
        for model, rs in by_model.items():
            tr = [r for r in rs if r["task_id"] == t]
            cells.append(f"{sum(map(is_correct, tr))}/{len(tr)}" if tr else "-")
        L.append(f"| {t} | {exp} | " + " | ".join(cells) + " |")

    L += anomaly_section(rows)

    L += ["", "## How to read this",
          "- **Verdict**: usable / sluggish / unusable from RAM use, swap growth, stutter probe and tok/s "
          "(thresholds in each run's meta.json). The biggest usable model is the practical limit of that machine.",
          "- **Thinking share**: fraction of generated tokens spent on hidden reasoning.",
          "- **Runaway**: answers that hit the token cap - usually thinking that never converged.",
          "- **Tokens/correct, J/correct**: total cost divided by correct answers - the resource-waste metric.",
          "- **Tokens on wrong answers**: share of all generated tokens that produced a wrong answer.",
          "- Accuracy is pooled across machines per model: quantized weights are identical everywhere, so "
          "differences between machines are sampling noise.",
          "- **Anomalies** are flagged automatically (`anomaly` column in to_grade.csv and responses_all.csv); "
          "see the analyze.py docstring for each flag."]
    out = os.path.join(COMBINED, "report.md")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print("\n".join(L))
    print(f"\nWrote {out} and summary_by_machine_model.csv")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("merge")
    m.add_argument("folder", nargs="?", default=os.path.join(HERE, "results"))
    sub.add_parser("to-grade")
    sub.add_parser("apply")
    r = sub.add_parser("report")
    r.add_argument("--min-acc", type=float, default=0.6, help="accuracy needed to count as functional")
    args = ap.parse_args()
    {"merge": cmd_merge, "to-grade": cmd_to_grade, "apply": cmd_apply, "report": cmd_report}[args.cmd](args)


if __name__ == "__main__":
    main()
