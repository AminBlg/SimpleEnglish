"""Recompute the reader-test figures from a saved result of run_reader_test.py.
A planted defect counts as quoted when the notes reader quoted its sentence under UNSURE or named its term under UNKNOWN WORDS.
Usage: python3 evals/levels/summarize_reader.py RESULT.json"""
import json
import sys

for path in sys.argv[1:]:
    out = json.load(open(path, encoding="utf-8"))
    quoted = sum(x["quoted"] for r in out if r["kind"] == "defect" for x in r["rows"][:5])
    clean_lines = [r["unsure_lines"] for r in out if r["kind"] == "clean"]
    clean_miss = sum(not x["right"] for r in out if r["kind"] == "clean" for x in r["rows"])
    clean_total = sum(len(r["rows"]) for r in out if r["kind"] == "clean")
    print(f"{path}: defect sentences quoted {quoted} of 15. UNSURE lines in the clean texts: {clean_lines}. "
          f"Clean questions that the script graded wrong: {clean_miss} of {clean_total} (the grade is a substring match, so read the answers).")
