# Simple English hooks

The Codex plugin includes a `SessionStart` hook. The hook loads the Simple English writing rules when a session starts, resumes, clears, or compacts. You do not need to name the skill.

The hook needs Node.js. The plugin runs `src/hooks/simple-english-activate.js` with the `node` command.

The Claude Code plugin has no `SessionStart` hook. Its output style, `output-styles/simple-english.md`, carries the same rules, and Claude Code puts the output style in the system prompt. A hook there loads the same text a second time (#71). To get the rules in Claude Code, select the output style: see the install section of the main README.

## Install

Claude Code:

```bash
claude plugin marketplace add AminBlg/SimpleEnglish
claude plugin install simple-english@simple-english
```

Codex:

```bash
codex plugin marketplace add AminBlg/SimpleEnglish
codex plugin add simple-english@simple-english
```

Codex asks you to review and trust the hook before its first run. Open `/hooks` to approve it.

## What the hook sends

The hook writes the fenced rule block of `prompts/system-prompt.md` to standard output, about 3,500 characters. The page title, the paste instructions, and the word-budget variant stay out. The full skill, `skills/simple-english/SKILL.md`, is about 7,500 characters, and Claude Code caps hook output at 10,000 characters. Output over the cap goes to a file and the model gets only a preview. The condensed rules fit, and the hook names the full skill path so the model can read it for a compliance check or strict mode.

Codex applies its own cap to hook context. The `additionalContextLimit: 0` setting in `.codex-plugin/hooks.json` turns off the spill-to-disk threshold. It does not remove the cap. The condensed rules fit under it.

If the hook cannot read the prompt file, it tries the next location. If every location fails, it prints a short fallback rule set and exits 0. The session still starts.

## Where Codex loads the hook

Codex reads `.codex-plugin/hooks.json`, which the `hooks` field in `.codex-plugin/plugin.json` names. The marketplace catalog is `.agents/plugins/marketplace.json`.

## Test

From the repository root:

```bash
node --test src/hooks/simple-english-activate.test.js
```

## Advisory writing checks (Claude Code)

Three hooks run under Claude Code, all advisory. None of them blocks. None of them writes to stderr or exits with code 2, so Claude Code raises no hook error.

- `PostToolUse` on `Write` and `Edit`: when the file is Markdown, `src/hooks/lint_hook.py` lints it with `evals/ste_lint.py` and shows the model each hit with its line number, up to 12 hits. After an `Edit`, it shows only the hits on the lines that the edit wrote, and a sentence hit whose sentence wraps onto those lines. When it cannot place the new text, it shows every hit. The hook passes the hits to the model as `additionalContext` and exits with code 0, so Claude Code shows no error to the user.
- `Stop`: the same script reads the last reply. When the reply has an em-dash, bold, a filler opener or closer, or a slop word, it saves those problems for the session in the plugin data dir (`CLAUDE_PLUGIN_DATA`). If that variable is not set, it uses `~/.cache/simple-english`. It does not use the shared temp dir, follow a symlink, or use a folder that another user owns or can write. A clean reply deletes the saved problems.
- `UserPromptSubmit`: when the user sends the next prompt, the script passes the saved problems to the model as `additionalContext` and deletes them. So the model hears about a reply one turn late.

Codex runs only the `SessionStart` hook. Test the checks with `python3 src/hooks/test_lint_hook.py`.

## What the file check skips

The writing rules cover the documents that you write for a reader. They do not cover the files that the agent keeps for itself, such as memory files. A summary of the violations in such a file only spends tokens. The `PostToolUse` check therefore skips three groups of paths:

- Every path under the Claude configuration directory. The check reads `CLAUDE_CONFIG_DIR` and falls back to `~/.claude`. When `CLAUDE_CODE_SUBPROCESS_ENV_SCRUB` is set, Claude Code removes `CLAUDE_CONFIG_DIR` from the hook environment. The check therefore also takes the directory from `transcript_path` in the hook input.
- Every path with a `.claude` directory component, for example `my-project/.claude/agent-memory/reviewer/MEMORY.md`. A skill or a command that you write under `.claude/` is also skipped.
- Every path that matches a glob in `SIMPLE_ENGLISH_LINT_EXCLUDE`.

A symlink does not defeat a skip. The check tests the absolute path in two forms, as written and with the symlinks resolved. A match on either form is enough.

`SIMPLE_ENGLISH_LINT_EXCLUDE` holds glob patterns, separated by the path separator of the platform (`:` on Linux and macOS, `;` on Windows). In a pattern, `*` also matches `/`. The check expands a leading `~` to your home directory.

```bash
export SIMPLE_ENGLISH_LINT_EXCLUDE="$HOME/notes/*:*/CHANGELOG.md"
```

To turn the file check off, set the variable to `*`. The `Stop` reply check stays on.

The rules are for English, so the linter also skips sentences in another script. When most words of a sentence have letters outside the Latin script, such as Korean or Chinese, the linter does not lint that sentence. It counts the sentence in `skipped_sentences`. The check therefore does not tell the model to change Korean sentences, and the English sentences in the same file still get the checks.
