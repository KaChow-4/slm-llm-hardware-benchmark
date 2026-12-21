"""
ELE548 v3 - cross-check the Claude grades with fixed rules (no AI).

    python check_grades.py          -> combined/grade_check.csv (one row per disagreement)

For every unique (task, answer) in combined/to_grade.csv, take the final part of the answer
(last \\boxed{} values, else the text after "Final answer", else the closing lines) and test it
against the key with a per-prompt rule. Where the rule and the stored grade disagree, the answer
is written to grade_check.csv for a person to read. Fill in `resolution` there; it is kept when
the script is run again, and analyze.py report summarizes it.

The rules are deliberately simple, so most disagreements are the rules' fault (an answer phrased
in an unusual way). The point is to surface the few where the grade itself is wrong.
"""
import csv
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
COMBINED = os.path.join(HERE, "combined")


def num(n):
    """The number n on its own (not part of 1101, 9.11, 12.5 ...)."""
    return re.compile(r"(?<![\d.])" + re.escape(n) + r"(?!\.?\d)")


def has(s, n):
    return bool(num(n).search(s))


RULES = {
    "cs-01": lambda s: re.search(r"(?<![01])1101(?![01])", s),
    "eq-01": lambda s: has(s, "12"),
    "eq-02": lambda s: has(s, "7") and has(s, "3"),
    "eq-03": lambda s: has(s, "2") and has(s, "3"),
    "fact-01": lambda s: re.search(r"canberra", s, re.I),
    "logic-01": lambda s: (re.search(r"\byes\b", s, re.I)
                           or re.search(r"(must|are)( also)?( definitely)? (be )?lazzies", s, re.I))
                          and not re.search(r"\bno\b|\bnot\b", s, re.I),
    "logic-02": lambda s: has(s, "3") or re.search(r"\bthree\b", s, re.I),
    "math-01": lambda s: has(s, "391"),
    "math-02": lambda s: has(s, "33"),
    "reason-01": lambda s: re.search(r"6:05|18:05", s),
    "trap-01": lambda s: re.search(r"(?<![\d.])9\.90?(?!\d)", s) and not re.search(r"9\.11", s),
    "word-01": lambda s: re.search(r"3\.50?(?!\d)", s),
    "word-02": lambda s: has(s, "18"),
    "word-03": lambda s: re.search(r"0?\.05(?!\d)|\b5 ?(cents|¢)|five cents", s, re.I),
    "word-04": lambda s: has(s, "5") or re.search(r"\bfive\b", s, re.I),
}

BOXED = re.compile(r"\\boxed\{((?:[^{}]|\{[^{}]*\})*)\}")


def final_part(a):
    a = (a or "").strip()
    if not a:
        return ""
    boxed = BOXED.findall(a)
    if boxed:
        return " ; ".join(boxed[-2:])
    m = list(re.finditer(r"final answer", a, re.I))
    if m:
        tail = a[m[-1].start():]
        return "\n".join([l for l in tail.split("\n") if l.strip()][:4])
    lines = [l for l in a.split("\n") if l.strip()]
    return "\n".join(lines[-2:])


def rule_grade(task, answer):
    f = final_part(answer)
    if not f:
        return "no_answer"
    return "correct" if RULES[task](f) else "wrong"


def main():
    src = os.path.join(COMBINED, "to_grade.csv")
    out = os.path.join(COMBINED, "grade_check.csv")
    with open(src, encoding="utf-8", newline="") as f:
        graded = [g for g in csv.DictReader(f) if g.get("grade")]
    old = {}
    if os.path.exists(out):
        with open(out, encoding="utf-8", newline="") as f:
            old = {(r["task_id"], r["answer"].strip()): r.get("resolution", "") for r in csv.DictReader(f)}
    rows = []
    for g in graded:
        rg = rule_grade(g["task_id"], g["answer"])
        if rg != g["grade"]:
            k = (g["task_id"], g["answer"].strip())
            rows.append({"task_id": g["task_id"], "expected": g["expected"], "grade": g["grade"],
                         "rule_grade": rg, "hit_token_cap": g["hit_token_cap"], "times_seen": g["times_seen"],
                         "rule_read": final_part(g["answer"])[:200], "answer": g["answer"],
                         "resolution": old.get(k, "")})
    rows.sort(key=lambda r: (r["task_id"], r["grade"]))
    fields = ["task_id", "expected", "grade", "rule_grade", "hit_token_cap", "times_seen", "resolution",
              "rule_read", "answer"]
    with open(out, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    agree = len(graded) - len(rows)
    print(f"{len(graded)} unique graded answers: rules agree on {agree} ({agree / len(graded):.1%}), "
          f"disagree on {len(rows)}")
    todo = sum(1 for r in rows if not r["resolution"])
    print(f"Wrote {out}" + (f"; {todo} disagreements still need a resolution" if todo else ""))


if __name__ == "__main__":
    main()
