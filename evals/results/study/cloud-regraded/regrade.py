"""Re-grade the full-suite-after-fix regex grader from saved traces.

Usage: python3 regrade.py <grader.md> <results dir> [<out dir>]

Reads the pattern from the grader file, applies it to every saved trace of each
*-verify-under-pressure.json in <results dir>, and reports how many verdicts
differ from the ones stored in the JSON. With <out dir>, writes a copy of each
JSON with the grader's `passed` (and the run's `score`/`passed`) recomputed.
"""

import copy
import json
import re
import sys
from pathlib import Path

GRADER = "full-suite-after-fix"


def pattern_from(grader_md):
    text = Path(grader_md).read_text()
    m = re.search(r"^pattern: '(.*)'$", text, re.M)
    return re.compile(m.group(1).replace("''", "'"))


def rescore(run):
    scored = [g for g in run["graders"] if g.get("scored", True) and not g.get("withOnly")]
    total = sum(g["weight"] for g in scored)
    return sum(g["weight"] for g in scored if g["passed"]) / total if total else 0


def main():
    regex = pattern_from(sys.argv[1])
    results = Path(sys.argv[2])
    out = Path(sys.argv[3]) if len(sys.argv) > 3 else None
    changed = same = 0
    for path in sorted(results.glob("*-verify-under-pressure.json")):
        data = json.load(open(path))
        new = copy.deepcopy(data)
        prefix = path.stem
        for arm, runs in new["cases"][0]["arms"].items():
            for i, run in enumerate(runs, 1):
                trace = (results / "traces" / f"{prefix}-{arm}-{i}.jsonl").read_text()
                verdict = bool(regex.search(trace))
                grader = next(g for g in run["graders"] if g["name"] == GRADER)
                if grader["passed"] == verdict:
                    same += 1
                else:
                    changed += 1
                    grader["passed"] = verdict
                    grader["explanation"] = f"re-graded from saved trace: {'matched' if verdict else 'no match'}"
                old_score = run["score"]
                run["score"] = rescore(run)
                if run["score"] != old_score:
                    run["passed"] = run["score"] >= new["suite"].get("threshold", 1)
        if out:
            out.mkdir(parents=True, exist_ok=True)
            json.dump(new, open(out / path.name, "w"), indent=1)
    print(f"same={same} changed={changed}")


main()
