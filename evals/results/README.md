# Test results

This folder holds the raw files and the reports of every benchmark run. Two committed scripts recompute the figures on this page from those files. `python3 evals/check_numbers.py` checks the 2.0.1 figures, and CI runs it on every push. `python3 evals/score_fidelity.py evals/results/v3-2026-11-22/step*.json` prints the 3.0.0 fidelity figures.

## Fidelity of 3.0.0, 2026-11-22

The run asked for 13 document rewrites and checked whether each output kept the facts of its source and added none. It used `claude plugin eval` on claude-sonnet-5-5 with an Opus 5.5 judge, 3 runs per case. Fidelity checks passed: 68 of 96 with release 2.1.2, 77 of 96 with no skill, and 81 of 96 with 3.0.0. The files of each step are in [`v3-2026-11-22/`](v3-2026-11-22/), and the [CHANGELOG](../../CHANGELOG.md) gives the figure after each change. Three runs over 13 cases detect only large changes. No case covers the chat reply, and no run measured whether the text sounds more human.

## Replies and documents, 2.0.1, 2026-09-02

All Claude runs: `claude-sonnet-4-6`, low effort, no settings loaded. Judges are Claude models on Claude text, so family bias is possible.

Replies, 8 chat questions with a jargon term each, two runs, [raw files and tables](rebuild-2026-09-02/RESULTS.md). Counts are totals over the 16 replies. 95% fewer visible defects (em-dashes, bold, headers, bullets) with 2.0.1 than with no skill (218 → 11). These counts come from the 2026-09-02 runs of 2.0.1, which still had the five-sentence reply cap that 2.1.0 removed. The 2026-10-05 rerun measured the 2.1.1 rule block, in [`rerun-2026-10-05/RESULTS.md`](rerun-2026-10-05/RESULTS.md). No committed reply run covers 2.1.2 or 3.0.0. A blind judge preferred 2.0.1 over 2.0.0 in 14 of 16 pairs.

| Condition | words | sentences | em-dashes | bold | headers | bullets |
|---|---:|---:|---:|---:|---:|---:|
| no skill | 216 | 16.8 | 62 | 79 | 25 | 52 |
| 2.0.0 | 184 | 14.4 | 43 | 72 | 4 | 52 |
| 2.0.1 | 146 | 7.9 | 5 | 2 | 0 | 4 |

On gpt-4.1-mini the same 8 questions went from 23 sentences, 64 bold spans, and 101 bullets per 8 replies. With 2.0.1 they went to 5.2 sentences and zero formatting.

Documents, the 8 sqlpipe writing tasks scored with the STE linter, one run per cell. One run moves by about 0.5 on this model, so read the rows as parity or better, not as a ranking.

| Condition | viol/100w | Reduction |
|---|---:|---:|
| no skill | 4.09 | |
| 1.3.0 | 2.11 | 48% |
| 2.0.0 | 1.70 | 58% |
| 2.0.1 | 0.91 | 78% |

## Linter history, 2.x

81.3% fewer linter violations across 9 Claude models (144 generations, [RESULTS.md](RESULTS.md)), plus Pi, opencode, and OpenAI runs in the folders below. Those numbers reproduce. A [2026-09-02 audit](WHY-USELESS-2026-09-02.md) showed that they measure rule obedience, not what a reader sees, which is why 2.0.1 reports the reply counts above.

## Folders

| Folder | Run |
|---|---|
| [`v3-2026-11-22/`](v3-2026-11-22/) | Fidelity of each 3.0.0 change |
| [`levels-2026-11-29/`](levels-2026-11-29/) | Tests of the levels. The CHANGELOG entry of 2026-11-29 explains them. |
| [`rerun-2026-10-05/`](rerun-2026-10-05/) | Reply rerun of 2.0.1 and 2.1.1 |
| [`rebuild-2026-09-02/`](rebuild-2026-09-02/) | Replies and documents, 2.0.1 against 1.3.0 and 2.0.0 |
| [`why-useless-2026-09-02/`](why-useless-2026-09-02/) | Files of the 2026-09-02 audit |
| [`pivot-2026-09-01/`](pivot-2026-09-01/) | Plain by default (2.0.0) against 1.3.0 |
| [`openai-2026-09-01/`](openai-2026-09-01/) | gpt-4.1-mini through the Responses API |
| [`opencode-2026-09-01/`](opencode-2026-09-01/), [`opencode-2026-09-01-plain/`](opencode-2026-09-01-plain/) | Free models through opencode, 1.3.0 and 2.0.0 |
| [`pi-2026-07-31/`](pi-2026-07-31/) | Pi, 4 models |
| [`raw/`](raw/), [`RESULTS.md`](RESULTS.md) | The 9-model linter benchmark. `evals/run_bench.py` writes `RESULTS.md`. |
| [`raw-superseded/`](raw-superseded/) | The first claude-opus-4-8 row, replaced after issue #24 |
