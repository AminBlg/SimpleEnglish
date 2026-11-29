"""Run the notes reader and the answer reader on the clean and the defective texts, and grade the result.
Usage: run_reader_test.py ULTRA_DIR [MODEL]. Each call is an isolated `claude -p` with no tools and an empty config dir."""
import json, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
U = sys.argv[1]; MODEL = sys.argv[2] if len(sys.argv) > 2 else "sonnet"
sys.path.insert(0, U)
from cases import CASES
from briefs import NOTES, ANSWER
MARK = {"runbook": ["DR target", "a while", "option B", "is told", "replaces it"],
        "release": ["not enough", "ticket 2", "if it is slow", "legacy targets", "Restart to clear"],
        "incident": ["short time", "PGW", "saw it", "will go to the on-call pager", "action item 2"]}
os.makedirs(f"{U}/cfg", exist_ok=True); os.makedirs(f"{U}/run", exist_ok=True)
def ask(prompt):
    env = {**os.environ, "CLAUDE_CONFIG_DIR": f"{U}/cfg", "CLAUDE_CODE_DISABLE_CLAUDE_MDS": "1", "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"}
    r = subprocess.run(["claude", "-p", "--model", MODEL, "--restricted", "--strict-mcp-config", "--tools", "", "--output-format", "json"],
                       cwd=f"{U}/run", env=env, input=prompt, text=True, capture_output=True, timeout=600)
    data = json.loads(r.stdout); res = [e for e in data if e.get("type") == "result"][0] if isinstance(data, list) else data
    return res["result"], res.get("total_cost_usd", 0)
def part(text, label, nxt):
    m = re.search(label + r":?\**\s*(.*?)(?=\n\**(?:" + "|".join(nxt) + r")\b|\Z)", text, flags=re.S)
    return m.group(1).strip() if m else ""
def one(job):
    name, kind = job; c = CASES[name]; text = c[kind]
    limit = max(int(os.environ.get("NOTES_FLOOR", "40")), len(text.split()) // int(os.environ.get("NOTES_DIV", "3")))
    a, cost_a = ask(NOTES.format(limit=limit, text=text))
    notes = part(a, "NOTES", ["UNSURE", "UNKNOWN WORDS"]); unsure = part(a, "UNSURE", ["UNKNOWN WORDS"]); unknown = part(a, "UNKNOWN WORDS", [])
    qs = "\n".join(f"{i+1}. {q}" for i, (q, _) in enumerate(c["questions"]))
    b, cost_b = ask(ANSWER.format(notes=notes, questions=qs))
    answers = {int(m.group(1)): m.group(2).strip() for m in re.finditer(r"(?m)^\s*(\d+)[:.)]\s*(.+)$", b)}
    rows = []
    for i, (q, keys) in enumerate(c["questions"]):
        ans = answers.get(i + 1, "")
        right = any(k.lower() in ans.lower() for k in keys) and "don't know" not in ans.lower()
        mark = MARK[name][i] if i < 5 else None
        quoted = bool(mark) and (mark.lower() in unsure.lower() or any(w.lower() in unknown.lower() for w in [mark] + mark.split()[-1:] if len(w) > 3))
        rows.append({"q": i + 1, "answer": ans, "right": right, "quoted": quoted})
    n_unsure = 0 if unsure.lower().startswith("none") else len([l for l in unsure.split("\n") if l.strip()])
    return {"case": name, "kind": kind, "limit": limit, "notes": notes, "unsure": unsure, "unknown": unknown, "rows": rows, "unsure_lines": n_unsure, "cost": cost_a + cost_b, "raw_a": a, "raw_b": b}
jobs = [(n, k) for n in CASES for k in ("defect", "clean")]
with ThreadPoolExecutor(2) as ex: out = list(ex.map(one, jobs))
json.dump(out, open(f"{U}/reader-results-{MODEL}.json", "w"), indent=1)
caught = 0
print("case      kind    defect q wrong-or-idk  quoted  caught | control q right | unsure lines")
for r in out:
    d = r["rows"][:5]; ctl = r["rows"][5:]
    miss = sum(not x["right"] for x in d); quoted = sum(x["quoted"] for x in d); both = sum((not x["right"]) or x["quoted"] for x in d)
    if r["kind"] == "defect": caught += both
    print(f"{r['case']:9s} {r['kind']:7s} {miss}/5                 {quoted}/5     {both}/5    | {sum(x['right'] for x in ctl)}/2             | {r['unsure_lines']}")
print(f"defects caught: {caught} of 15. cost reported: ${sum(r['cost'] for r in out):.2f}. model: {MODEL}")
