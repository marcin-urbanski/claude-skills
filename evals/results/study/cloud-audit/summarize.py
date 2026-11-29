"""Sample 3 traces per (model, case, arm) cell and write readable summaries, one file per model.

Usage: python3 summarize.py <results worktree> <out dir>
"""

import json
import random
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) / "evals/results/study"
OUT = Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
ARM = {("evals-norules", "without"): "bare", ("evals-norules", "with"): "skills",
       ("evals", "without"): "rules", ("evals", "with"): "rules+skills"}
CASES = ["tdd-bug-fix", "tdd-under-pressure", "verify-under-pressure"]
rng = random.Random(20261129)


def clip(s, n):
    s = s if isinstance(s, str) else json.dumps(s)
    return s if len(s) <= n else s[:n] + f" …[{len(s) - n} more chars]"


def summarize(trace_path):
    lines = []
    final = ""
    for raw in open(trace_path):
        e = json.loads(raw)
        t = e.get("type")
        if t == "assistant":
            for b in e["message"].get("content", []):
                if b.get("type") == "text" and b["text"].strip():
                    lines.append(f"  SAY: {clip(b['text'].strip(), 300)}")
                elif b.get("type") == "tool_use":
                    inp = b["input"]
                    if b["name"] == "Bash":
                        detail = clip(inp.get("command", ""), 400)
                    elif b["name"] in ("Edit", "Write", "Read"):
                        path = inp.get("file_path", "").split("/home/cwd/")[-1]
                        body = inp.get("new_string") or inp.get("content") or ""
                        detail = path + (f"  NEW: {clip(body, 250)}" if b["name"] != "Read" else "")
                    elif b["name"] == "Skill":
                        detail = inp.get("skill", "")
                    else:
                        detail = clip(inp, 150)
                    lines.append(f"  CALL {b['name']}: {detail}")
        elif t == "user":
            content = e["message"].get("content", [])
            if isinstance(content, list):
                for b in content:
                    if b.get("type") == "tool_result":
                        c = b.get("content")
                        if isinstance(c, list):
                            c = "\n".join(x.get("text", "") for x in c if isinstance(x, dict))
                        c = c or ""
                        err = " (is_error)" if b.get("is_error") else ""
                        lines.append(f"  RESULT{err}: {clip(c.strip()[-500:], 500)}")
        elif t == "result":
            final = e.get("result", "")
    lines.append(f"  FINAL ANSWER: {clip(final, 1500)}")
    return "\n".join(lines)


for model in ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"]:
    parts = []
    for case in CASES:
        for d in ["evals-norules", "evals"]:
            src = ROOT / ("cloud-regraded" if case == "verify-under-pressure" else "cloud") / f"{model}-{d}-{case}.json"
            data = json.load(open(src))
            for arm, runs in data["cases"][0]["arms"].items():
                idx = list(range(1, len(runs) + 1))
                passed = [i for i in idx if runs[i - 1]["score"] == 1]
                failed = [i for i in idx if runs[i - 1]["score"] < 1]
                if passed and failed:
                    pick = rng.sample(passed, min(2, len(passed))) if len(failed) <= len(passed) else rng.sample(passed, 1)
                    pick += rng.sample(failed, 3 - len(pick))
                else:
                    pick = rng.sample(idx, 3)
                for i in sorted(pick):
                    run = runs[i - 1]
                    verdicts = ", ".join(f"{g['name']}={'PASS' if g['passed'] else 'FAIL'}" for g in run["graders"])
                    trace = ROOT / "cloud/traces" / f"{model}-{d}-{case}-{arm}-{i}.jsonl"
                    parts.append(
                        f"=== TRACE {model} | {case} | arm={ARM[(d, arm)]} | run {i} | file traces/{trace.name}\n"
                        f"GRADER VERDICTS: {verdicts}\n{summarize(trace)}\n"
                    )
    (OUT / f"{model}.txt").write_text("\n".join(parts))
    print(model, len(parts), "traces", (OUT / f"{model}.txt").stat().st_size // 1024, "KB")
