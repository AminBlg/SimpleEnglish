# Changelog

Each entry names the version, the date, and the measured effect where one exists.

## 3.0.3, 2026-12-25

- Fixed: the linter in `evals/ste_lint.py` did not end a sentence at a
  period that a closing quote, bracket or tag end follows, as in
  `alt="A laptop and a display.">`. The text after it joined that sentence,
  so a short sentence and the next paragraph were reported as one long
  sentence. If no lowercase word follows the closing mark, the sentence now
  ends there. The PostToolUse hook uses the same linter (#73, #74, by
  pszypowicz). The fix has two limits. A sentence can start with a lowercase
  name such as `iOS`. If the sentence before it ends in a closing mark and
  no blank line separates them, the two still join. Two spaces after
  `etc.)` still end a sentence there.

## 3.0.2, 2026-12-21

- Fixed: when `CLAUDE_CODE_SUBPROCESS_ENV_SCRUB` is set, Claude Code
  removes `CLAUDE_CONFIG_DIR` from hook processes, so the PostToolUse file
  check linted memory files in a config directory other than `~/.claude`.
  The check now also takes the config directory from `transcript_path` in
  the hook input (#66, #70, by pszypowicz).
- Changed: the Claude Code plugin no longer has a SessionStart hook (#71).
  Its output style carries the same rule text, and Claude Code puts the
  output style in the system prompt, so the hook loaded the rules a second
  time. To get the rules in Claude Code, select the output style
  `simple-english:simple-english`. The Codex plugin keeps its hook, because
  Codex has no output style.
- Fixed: `scripts/samples.py` paced any host that ended in `archive.org`,
  for example `evilarchive.org`. It now paces `archive.org` and its
  subdomains only (#69).
- Fixed: the Enron source in `scripts/samples.py` decompressed the same
  download twice and failed with `Error -3 while decompressing data`, so the
  `email` type had only one source left (#69). A test that serves a
  `.tar.gz` file with one email now covers it.
- Fixed: `scripts/samples.py` treated a folder as a finished cache when
  `profile.json` was cut off, for example after a stopped run. It now reads
  `sources.json` and `profile.json`. If either one does not parse, it
  fetches again (#69).
- Fixed: the "After" example in `SKILL.md` added a queue and a recovery that
  the "Before" text does not state. Rule 3.6 in `references/rule-catalog.md`
  told the writer to add "we (your company)" as an actor. It now says to use
  the actor that the source names. If the source names none, the passive
  stays (#69).
- Fixed: `references/level-ultra.md` gave one cost for a run. It now gives the
  agent calls for a rewrite, for a new text, and for a draft with several
  sections (#69).
- Fixed: `references/level-full.md` and `references/level-ultra.md` gave
  `python3 scripts/...` commands without saying where to run them. Both now
  say to run them from the folder that holds `SKILL.md` (#69).

## 3.0.1, 2026-12-15

- Changed: the Stop hook no longer shows its reply check to the user as a
  system message. It saves the problems with the last reply (em-dash, bold,
  slop word, filler opener or closer) for the session. The file goes in the
  plugin data dir (`CLAUDE_PLUGIN_DATA`). If that variable is not set, the
  file goes in `~/.cache/simple-english`. The hook does not follow symlinks,
  and it skips a folder that another user owns or can write. When the user
  sends the next prompt, a new UserPromptSubmit hook passes the problems to
  the model as `additionalContext` and deletes them. So the model hears about
  a reply one turn late, and the user sees nothing. A clean reply deletes
  saved problems. Stop `additionalContext` was not used, because Claude Code
  then makes Claude take another turn and shows the text to the user.
- Changed: the PostToolUse file hook passes its hits to the model as
  `additionalContext` and exits with code 0. Before, it printed them to
  stderr and exited with code 2, which Claude Code shows to the user as a
  "hook blocking error" after every Markdown write with a hit. The model
  gets the same text as before (#58).

## 3.0.0, 2026-11-22

- Added, 2026-11-29: three levels. Lite is the existing rule set and stays
  the default. Full and ultra are for documents, and the user asks for them
  by name, for example `/simple-english full`. SKILL.md has a new section
  "Levels", and the steps are in `references/level-full.md` and
  `references/level-ultra.md`.
- Added, 2026-11-29: the full level fetches human samples of the type of
  text that the user asks for, from pages dated before 2022-11-30, and keeps
  them on the user's machine. Three Python scripts with no dependency do the
  work: `scripts/samples.py` fetches the samples and proves each date,
  `scripts/measure.py` compares the sentence lengths of a draft with the
  samples, and `scripts/factdiff.py` lists each number, name, negation,
  condition, and modal that a rewrite lost or added. The table in
  `scripts/sources.json` holds addresses and no sample text. The tests are in
  `tests/levels/`.
- Added, 2026-11-29: the ultra level tests a draft on fresh agents. One agent
  takes notes on the text, a second answers questions from those notes, and
  the writer repairs only the sentences behind the missed answers.
  `factdiff.py --unchanged` checks that no other sentence changed and
  that no sentence was added between two sentences that the repair did
  not touch. A sentence added next to a repaired sentence still passes.
- Tested, 2026-11-29, with the same setup as the entry below and Bash allowed
  in every run (`evals/results/levels-2026-11-29/`, scored with
  `evals/score_fidelity.py`): full 79 and 79 of 96 fidelity checks in two
  rounds, v3 80 in one round. Without Bash, v3 scored 82. With Bash allowed,
  both add a Co-Authored-By trailer to the commit message case, which fails
  one grader in all of their runs. The full level runs took longer and cost
  more than the v3 run. The eval sandbox has no network, so the full rounds
  used samples that were fetched before the run.
- Known gap: in case 08 the full level keeps "lightweight" or writes "small",
  and the grader counts that as a word with no fact. It failed that grader in
  6 of 6 runs of the two full rounds, and in 9 of 9 runs of three variants
  (`case08-*.json`): one with a changed step 5 and step 6, one that reads no
  samples, and one without the step that restores lost facts. v3 failed it
  in 2 of 3 runs without Bash and in 1 of 3 runs with Bash. The cause is not
  known.
- Tested, 2026-11-29: the ultra reader on three texts of 110 to 160 words,
  with five planted defects each (`evals/levels/`, figures from
  `evals/levels/summarize_reader.py`). The notes reader quoted 15 of 15 and
  then 14 of 15 defect sentences. It also quoted 3 to 5 sentences in each
  clean text, and those ask for facts that the texts never had. Most planted
  defects deleted the fact that their question asked for, so the answer
  reader had to miss those questions. No run tested a longer text, or
  whether the writer drops the quotes that ask for missing facts. How human
  the text of any level reads was not measured.
- Not shipped, 2026-11-29: a new lite text that described the reader and
  moved the tense, semicolon, and modal rules to strict mode. It scored 77,
  78, and 79 of 96 in three rounds against 82 for v3 on the same day
  (`lite-round*.json`, `v3-fresh.json`). It bundled five changes, so no
  single change was tested alone.

- Changed: no sentence-length limits. A sentence is split only when it is
  hard to follow, and the split keeps its "because", "so", or "if". The
  rules ask for varied sentence length and no stacked fragments. "may",
  "might", "could", "probably", and "usually" stay when the facts are
  uncertain. "should" and "would" stay banned. The idea comes from
  petergyang/no-ai-slop (MIT).
- Changed: a fidelity contract. Keep every fact, number, unit, negation,
  condition, cause, and level of certainty. Add no fact, cause, actor, host,
  or promise. Say what is missing instead of guessing. Leave a passage with
  nothing to fix as it is. The 2.1.0 rule to name the host, the flag, or the
  prior step is gone. The idea comes from conorbronsdon/avoid-ai-writing (MIT).
- Changed: ground each concept before a sentence leans on it, instead of
  defining each term. Add no definition that the source lacks. Replies use
  no names made up during the session. The idea comes from mattpocock/skills
  writing-shape (MIT).
- Added: two voice samples from the SQLite documentation (public domain,
  archived 2022-11-29 and 2022-12-31). Neither is a chat reply.
- Changed: the PostToolUse file hook no longer reports sentence length or
  may, might, and could. `evals/ste_lint.py` is unchanged, because it
  recomputes the published 2.x figures.
- Changed: contractions are banned only in strict mode, ported from PR #43
  by Jeffrey Girard. The 11 no-contractions eval graders are removed.
- Fixed, from contributor PRs: the linter skips `~~~` code blocks (#57), the
  hooks decode their JSON input as UTF-8 bytes, which stops false em-dash
  reports on Windows (#52, fixes #51), the linter skips dashes in link
  targets (#44, applied without its Co-Authored-By trailer), and the linter
  skips sentences in a non-Latin script (#42, part of #41).
- Changed, 2026-12-08: rule 5 keeps the strength of each "should" (#45). It
  becomes "must" only for a required step. Advice becomes "We recommend that
  you ..." and is never deleted, and the rewrite adds no reason that the
  source lacks. An expected result takes "usually" or "probably". The modal
  ladder no longer turns a hypothetical "would" into "can". RECOMMEND (v) is
  an approved word in the Issue 9 dictionary. Three eval cases test this
  (`evals/14-*` to `evals/16-*`).
- Tested, 2026-12-08: the three cases on claude-sonnet-5-5 with an Opus 5.5
  judge, 3 runs per case (`evals/results/should-2026-12-08/`, scored with
  `evals/score_fidelity.py`). Fidelity checks passed: 6 of 9 with the new
  rule, 6 of 9 with no skill, and 4 of 9 with the old rule, which turned
  advice into "must" and once added a cause ("so you must rotate"). The new
  rule removed "should" in all 9 runs. In the case with advice and a reason,
  every arm failed in all 3 runs: the advice became a bare command and the
  "because" was lost. The graders were written together with the rule, and
  the judge kept no reasons. Nine runs per arm detect only large changes.
  No run measured whether "We recommend" reads well.
- Changed and tested, 2026-12-08: rule 5 adds that advice stays advice in a
  procedure too, never a bare command, with the source's reason in the same
  sentence. Same setup, skill arm only
  (`evals/results/should-2026-12-08/option-b-procedure.json`): fidelity 6 of
  9 again. The case with advice and a reason passed once in 3 runs; the
  other two runs gave a bare command or split off the reason. One run of
  the expected-result case added a definition that the source lacks. The
  gap of the case with a reason stays open.
- Fixed, 2026-12-06: after an Edit, the PostToolUse file hook reports only
  the hits on the lines that the edit wrote, so an edit to an old document
  no longer reports violations that the edit did not write (#53, #58). It
  takes those lines from the edit's `structuredPatch`. A sentence hit also
  counts when its sentence starts on an earlier line and wraps onto an
  edited line. The hook still lints the whole file, so code fences around
  the edit still count. After a Write, and after an Edit whose new text it
  cannot place, it reports every hit, as before.
- Fixed, 2026-12-06: the linter reports the right line number after a code
  fence, a table, a heading, or a list item without a full stop (#46). An
  empty `#` heading no longer hides the next line from the linter. This
  change moves line numbers only, and `evals/check_numbers.py` still passes.
- Fixed, 2026-12-06: the trailing-condition check accepts a short lead-in
  before "if" or "when", such as "First,", "For example,", "On Postgres
  12+," or "Even". A command before the comma is still flagged in most
  cases, for example "Run the tests, if the build passes." A short phrase
  after a preposition, such as "On error retry,", still passes. The idea
  comes from PR #60 by mubarak-j.
- Fixed, 2026-12-06: `references/rule-catalog.md` approves "could" as the
  past form of "can", as the Issue 9 dictionary does. It still bans "could"
  for a possibility.
- Fixed, 2026-12-06: the word-list linter in `tools/ste-dictionary/` keeps
  the y in words such as "delays" and "keys" (PR #56 by kevin9327).
- Fixed, 2026-12-14: the linter counts a contraction written with a
  typographic apostrophe (U+2019), such as "shouldn’t", the same as one
  with a straight apostrophe (PR #67 by fcy222fcy, part of #46).
- Added: the 13 eval cases from release-2.2.0, with the hedge grader limited
  to should and would, and `evals/score_fidelity.py`.
- Tested: `claude plugin eval` on claude-sonnet-5-5 with an Opus 5.5 judge,
  3 runs per case, 2026-11-22. Fidelity checks passed: main 2.1.2 68 of 96,
  no plugin 77, then 71, 79, 83, 83, and 81 after each change in the order
  above. The files are in `evals/results/v3-2026-11-22/`. Three runs over 13
  document cases detect only large changes. No case covers the reply. No
  run measured whether the text sounds more human, which is the goal of the
  cadence change and the samples.

## 2.1.2, 2026-11-10

- Changed: the reply rule. A reply is prose by default. A label line, a list,
  or a table is legal when the content has that shape: separate blocks, three
  or more parallel items, steps in order, or a comparison across attributes.
  Bold stays banned.
- Changed: the Stop hook no longer reports headers and list items. It still
  reports bold, em-dashes, slop words, openers, and closers.
- Changed: `evals/run_reply_bench.py` defaults to `claude-sonnet-5-5`.
- Tested: the same reply rule ran once through `evals/run_reply_bench.py` on
  `claude-sonnet-5-5` at low effort, 2026-11-10, inside the 2.2.0 rule block.
  The replies used lists only for steps, options, or checks, and used no bold
  or headers. Two replies used a two-item list, which the rule does not allow.
  This release carries the 2.1.1 document rules, so that run is not a test of
  this exact prompt. Its files are not committed. No published README figure
  covers 2.1.2.
- Known gap: `reader_check` in `evals/ste_lint.py` still counts headers and
  list items in `visible_total`, so the reply benchmark scores a fitting list
  as a defect.

## 2.1.1, 2026-09-30

- Changed: removed wording in the skill that broke the skill's own rules. The
  12 document rules in SKILL.md lost their bold lead-ins. Rule 11 lost its
  "not X, but Y" title. The References list, the rule-catalog headings, and
  four cells in word-swaps.md lost their em-dashes. The rule content did not
  change.
- Removed: filler and claims with no source. SKILL.md lost "a tired
  mechanic", "Nothing else in this file is optional", and "Read them last,
  apply them first". use-cases.md lost "a stressed reader at 2 a.m." and "STE
  cuts the error rate and the cost". rule-catalog.md lost "The ones agents
  break are 1.7, 1.11, and 1.13". The SKILL.md example is now labeled "AI
  output" and not "real AI output", because no committed eval file holds it.
- Changed: the sentence "The same rule covers a fact, not just a word" in
  SKILL.md, `prompts/system-prompt.md`, and `output-styles/simple-english.md`
  now starts "Also name the host". The two mirrors stay byte-identical.
- No benchmark ran on this release. The published figures still describe
  2.0.1.

## 2.1.0, 2026-09-16

- Removed: the five-sentence cap on the reply. The rule is gone from SKILL.md,
  the output style, the system prompt, the self-check, the Stop hook, and the
  linter. Users reported that replies on multi-part questions came out as one
  paragraph. A rescore of the committed 2026-09-02 replies shows the cap was
  met in only 5 of 16 replies, and that the same replies had 18.9% of sentences
  over 25 words against 5.7% for release 2.0.0, which had no formatting rule.
  The cap did not hold and it did not shorten sentences. (#35)
- Changed: `reader_check()` no longer counts over-cap sentences in
  `visible_total`, because the skill no longer asks for five sentences. The
  published reply figure moves from 86% fewer visible defects (406 to 58) to
  95% fewer (218 to 11), recomputed from the same raw files by
  `python3 evals/check_numbers.py`. The counted classes are now em-dashes,
  bold, headers, and bullets. `sentences` is still reported, as a count and
  not a limit.

## 2.0.2, 2026-09-08

- Fixed: the PostToolUse hook message said "Run the self-check in SKILL.md
  before you deliver." At least one harness read that as an instruction to
  search the install folder for a file. It read this instead of running the
  check inside the skill already loaded. The message now names the change
  directly. (#31)

## 2.0.1, 2026-09-04 to 2026-09-06

- Rebuilt the skill around two registers, the document and the reply, after
  an audit found the old benchmark measured obedience to the linter, not what
  a reader sees. SKILL.md is 1,825 tokens. The 53-rule catalog moved to
  `references/rule-catalog.md`. Visible reply defects (over-cap sentences,
  em-dashes, bold, headers, bullets) fell from 406 to 58 pooled over 16
  replies on claude-sonnet-4-6. A blind judge preferred 2.0.1 over 2.0.0 in
  14 of 16 pairs. Full method: `evals/results/rebuild-2026-09-02/RESULTS.md`.
- Added `evals/check_numbers.py`, which recomputes every published number
  from the raw files and fails the build on a mismatch. Wired into CI.
- Fixed the Codex hook file collision: Claude Code auto-discovers
  `hooks/hooks.json` at the plugin root, so the Codex configuration moved to
  `.codex-plugin/hooks.json`.
- Fixed: table rows in Markdown were blanked whole by the linter, which
  exempted every cell inside them from every check. Each cell is now its own
  sentence unit.
- Fixed: the PostToolUse hook linted Claude's own memory and configuration
  files. It now skips the Claude configuration directory and any path a
  `SIMPLE_ENGLISH_LINT_EXCLUDE` glob names.
- Fixed: the `claude-opus-4-8` benchmark row (1.05 baseline) did not
  reproduce. Re-run with a clean baseline: 3.64. Old files moved to
  `evals/results/raw-superseded/`.
- Removed `references/checklist.md`. Nothing loaded it, and its content
  restated the self-check, the catalog, and the linter.
- Took the ASD-STE100 word-list extractor and the word-choice linter from a
  closed pull request, without the extracted word lists themselves: the
  standard forbids reproducing them without written authority from ASD. Users
  build the lists locally from their own copy of the free PDF, in
  `tools/ste-dictionary/`.
- Added claude-fable-5-1 and claude-fable-5 rows to the linter benchmark, and
  seven opencode model rows.

## 2.0.0, 2026-09-01

- Pivoted the default mode from strict ASD-STE100 enforcement to Plain: the
  same structural rules, plus rules for readers outside the field and a
  reply register, with Strict kept as a document-only overlay.
