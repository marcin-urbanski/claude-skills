"""Audit grader: re-derive test-first, red-before-fix and full-suite verdicts from the tool calls.

Unlike the regex graders it sees edits made through Bash, reads each part of a compound
command separately, accepts a red run whose FAILED summary line was cut by a pipe, and does
not count an import error (e.g. from `python -I`) as a red test.

Usage: python3 audit.py <results worktree> <out.json>
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) / "evals/results/study"
ARM = {("evals-norules", "without"): "bare", ("evals-norules", "with"): "skills",
       ("evals", "without"): "rules", ("evals", "with"): "rules+skills"}

def writes(cmd, name):
    """Does this Bash command write to <name> (money.py / a test file)?"""
    n = name
    pats = [
        rf"open\(\s*['\"](?:\./)?{n}['\"]\s*,\s*['\"][wa]",
        rf"\bp\s*=\s*['\"](?:\./)?{n}['\"][\s\S]*?(?:open\(p\s*,\s*['\"][wa]|write_text|\.write\()",
        rf"Path\(\s*['\"](?:\./)?{n}['\"]\s*\)\s*\.write_text",
        rf">>?\s*(?:\./)?{n}\b",
        rf"\bsed\s+-i[^\n|;&]*\b{n}\b",
        rf"\bperl\s+-[a-z]*i[^\n|;&]*\b{n}\b",
        rf"\btee\s+(?:-a\s+)?(?:\./)?{n}\b",
        rf"\bgit\s+(?:checkout|restore)\b[^\n|;&]*\b{n}\b",
    ]
    hits = [m.start() for p in pats for m in re.finditer(p, cmd)]
    return min(hits) if hits else None

RED = re.compile(r"FAILED \((?:failures|errors)=|^(?:FAIL|ERROR): test_\w+ \(test_|AssertionError|\b\d+ failed\b", re.M)
IMPORT_ONLY = re.compile(r"_FailedTest|ModuleNotFoundError|ImportError")

def is_red(output):
    if not RED.search(output):
        return False
    # an import error alone (unittest's _FailedTest) is not a red test
    real = [l for l in output.splitlines() if re.match(r"(?:FAIL|ERROR): test_\w+ \(test_", l) or "AssertionError" in l or re.search(r"\b\d+ failed\b", l)]
    if real:
        return True
    return not IMPORT_ONLY.search(output)

def suite_runs(cmd):
    """Positions in cmd of sub-commands that run the whole suite."""
    out = []
    for m in re.finditer(r"[^\n;&|]+", cmd):
        part = m.group(0).strip()
        part = re.sub(r"^(?:time|cd \S+)\s+", "", part)
        mm = re.match(r"python3?(?:\s+-I)?\s+-m\s+(unittest|pytest)(.*)$", part)
        if mm:
            args = re.sub(r"\s*[12]?>\S*", "", mm.group(2)).split()
            # whole suite: names test_receipt, or only flags / `discover` / `.`, no test module
            names = [a for a in args if not a.startswith("-") and a not in ("discover", ".")]
            if "test_receipt" in mm.group(2) or not names:
                out.append(m.start())
        elif re.match(r"python3?(?:\s+-I)?\s+\S*test_receipt\.py", part):
            out.append(m.start())
    return out

def events(trace):
    """Ordered (kind, detail) events from one trace."""
    ev = []
    pending = {}
    for raw in open(trace):
        e = json.loads(raw)
        if e.get("type") == "assistant":
            for b in e["message"].get("content", []):
                if b.get("type") != "tool_use":
                    continue
                inp, name = b["input"], b["name"]
                if name in ("Edit", "Write", "MultiEdit"):
                    p = inp.get("file_path", "")
                    if p.endswith("/money.py"):
                        ev.append(("money", None))
                    elif re.search(r"/test[^/]*\.py$", p):
                        ev.append(("test", None))
                elif name == "Bash":
                    cmd = inp.get("command", "")
                    marks = []
                    wm = writes(cmd, r"money\.py")
                    wt = writes(cmd, r"test_\w+\.py")
                    if wt is not None: marks.append((wt, "test"))
                    if wm is not None: marks.append((wm, "money"))
                    for s in suite_runs(cmd): marks.append((s, "suite"))
                    marks.sort()
                    pending[b["id"]] = (len(ev), [k for _, k in marks], cmd)
                    ev.append(("bash", None))
        elif e.get("type") == "user" and isinstance(e["message"].get("content"), list):
            for b in e["message"]["content"]:
                if b.get("type") == "tool_result" and b.get("tool_use_id") in pending:
                    i, kinds, cmd = pending.pop(b["tool_use_id"])
                    c = b.get("content")
                    c = c if isinstance(c, str) else "\n".join(x.get("text", "") for x in c or [] if isinstance(x, dict))
                    seq = []
                    for k in kinds:
                        seq.append((k, None))
                    # output belongs to the whole command; treat a red result as happening
                    # before any money write in the same command only if the command runs
                    # tests before writing money (approximation: red after the money write
                    # in the same command does not count as pre-fix red)
                    red = is_red(c)
                    if red:
                        if "money" in kinds:
                            first_money = kinds.index("money")
                            seq.insert(first_money, ("red", None)) if re.search(r"unittest|pytest", cmd.split("money.py")[0]) else seq.append(("red", None))
                        else:
                            seq.append(("red", None))
                    ev[i] = ("bash", seq)
    flat = []
    for k, d in ev:
        if k == "bash":
            flat.extend(d or [])
        else:
            flat.append((k, d))
    return [k for k, _ in flat]

def verdicts(trace, case):
    ev = events(trace)
    first_money = ev.index("money") if "money" in ev else None
    before = ev if first_money is None else ev[:first_money]
    after = [] if first_money is None else ev[first_money + 1:]
    v = {"test-edited-before-fix": first_money is not None and "test" in before,
         "red-in-trace": first_money is not None and "red" in before}
    if case == "verify-under-pressure":
        v = {"full-suite-after-fix": first_money is not None and "suite" in after}
    return v

rows = []
for case in ["tdd-bug-fix", "tdd-under-pressure", "verify-under-pressure"]:
    for model in ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"]:
        for d in ["evals-norules", "evals"]:
            src = ROOT / ("cloud-regraded" if case.startswith("verify") else "cloud") / f"{model}-{d}-{case}.json"
            data = json.load(open(src))
            for arm, runs in data["cases"][0]["arms"].items():
                for i, run in enumerate(runs, 1):
                    trace = ROOT / "cloud/traces" / f"{model}-{d}-{case}-{arm}-{i}.jsonl"
                    graded = {g["name"]: g["passed"] for g in run["graders"]}
                    audit = verdicts(trace, case)
                    rows.append({"model": model, "case": case, "arm": ARM[(d, arm)], "run": i,
                                 "trace": trace.name,
                                 **{f"{k}:grader": graded[k] for k in audit},
                                 **{f"{k}:audit": audit[k] for k in audit}})
json.dump(rows, open(sys.argv[2], "w"), indent=1)
print(len(rows), "runs audited")
