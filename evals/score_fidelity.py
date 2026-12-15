#!/usr/bin/env python3
"""Split `claude plugin eval --json` results into fidelity and style scores.

The v3 changes remove some old style rules on purpose, so a single score would
count those removals as failures. Fidelity graders check facts, links, scope,
and certainty. Style graders check rules that a version can drop.

Usage: python3 evals/score_fidelity.py RESULT.json [RESULT.json ...]
"""
import json
import sys
from collections import defaultdict

STYLE = {
    "no-bold", "no-em-dash", "no-slop-words", "no-contractions",
    "no-ing-after-comma", "no-hedge-modals", "no-soft-phrasing", "no-ensure",
    "no-telegraph-article-drop", "condition-before-command",
    "complete-sentence-condition-first",
}
INDICATOR = {"skill-fired"}


def kind(name):
    if name in INDICATOR:
        return None
    return "style" if name in STYLE else "fidelity"


def tally(paths):
    # counts[label][arm][kind] = [passed, total]
    counts = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: [0, 0])))
    fails = defaultdict(list)
    for path in paths:
        data = json.load(open(path))
        for case in data["cases"]:
            for arm, runs in case["arms"].items():
                for run in runs:
                    if run.get("error"):
                        raise SystemExit(f"{path}: {case['name']} {arm} run failed: {run['error']}")
                    for grader in run["graders"]:
                        k = kind(grader["name"])
                        if k is None:
                            continue
                        cell = counts[path][arm][k]
                        cell[1] += 1
                        if grader["passed"]:
                            cell[0] += 1
                        elif k == "fidelity":
                            fails[(path, arm)].append(f"{case['name']}/{grader['name']}")
    return counts, fails


def main(paths):
    counts, fails = tally(paths)
    print("result | arm | fidelity passed | style passed")
    for path, arms in counts.items():
        for arm, kinds in arms.items():
            f, s = kinds["fidelity"], kinds["style"]
            print(f"{path} | {arm} | {f[0]}/{f[1]} | {s[0]}/{s[1]}")
    for (path, arm), names in fails.items():
        print(f"\nfidelity failures, {path} {arm}:")
        for name in sorted(set(names)):
            print(f"  {name} x{names.count(name)}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    main(sys.argv[1:])
