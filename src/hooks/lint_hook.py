#!/usr/bin/env python3
"""Advisory writing checks for Claude Code hooks. Never blocks.

PostToolUse (Write|Edit on a .md file): lint the file with evals/ste_lint.py.
After an Edit, keep only the hits on the lines of the new text, so an edit
to an old document does not report violations that the edit did not write.
When there are hits, pass the offending text and line number for each hit
(capped at MAX_HOOK_HITS) to the model as additionalContext and exit 0.
Exit 2 would make Claude Code show a "hook blocking error" to the user,
although the tool already ran. Agent-internal
Markdown, such as memory files under the Claude configuration directory, is
skipped. The writing rules do not govern it, and a summary of its
violations only spends tokens. Set SIMPLE_ENGLISH_LINT_EXCLUDE to skip more
paths.

Stop: read `last_assistant_message` and check the reply register (no bold,
no em-dashes, no slop words, no filler opener or closer). Print nothing. When
the reply breaks the register, save the problems for this session in the
plugin data dir (CLAUDE_PLUGIN_DATA), or in ~/.cache/simple-english when that
is not set. A clean reply deletes any saved problems. The shared temp dir is
not used: another local user could plant a file there that the next hook
passes to the model. A systemMessage would show
the check to the user, and Stop additionalContext would force another turn.

UserPromptSubmit: pass the saved problems to the model as additionalContext,
which the user does not see, and delete them. So the model hears about its
last reply when the user sends the next prompt.

Every event exits 0, so the session never loops or blocks.
"""
import fnmatch
import json
import os
import pathlib
import re
import stat
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "evals"))

MAX_HOOK_HITS = 12
CLAUDE_DIR = ".claude"
OPENERS = re.compile(r"^\s*(certainly|great question|you're absolutely right|sure[,!]|absolutely[,!])", re.I)
CLOSERS = re.compile(r"(i hope this helps|let me know if|feel free to)", re.I)
# The linter still scores the published benchmarks with the 2.x rules. Since
# 3.0.0 the skill sets no sentence-length limit and keeps may, might, and could
# for real uncertainty, so the file hook drops those hits. Contractions are
# banned only in strict mode since 3.0.0, so the hook drops those hits too.
DROPPED_MODALS = re.compile(r"^(may|might|could)$", re.I)
# These hits carry the line where their sentence starts, not the line of the word.
SENTENCE_HITS = {"trailing_condition", "sentence_over_limit"}
PENDING_DIR = "reply-check"
NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
UNSAFE_ID = re.compile(r"[^A-Za-z0-9_-]")


def current_rule(hit):
    if hit["category"] in ("sentence_over_limit", "contraction"):
        return False
    return not (hit["category"] == "banned_modal" and DROPPED_MODALS.match(hit["text"]))


def load_linter():
    try:
        import ste_lint  # noqa: WPS433
        return ste_lint
    except Exception:  # noqa: BLE001
        return None


def absolute(path, cwd=None):
    """Make the path absolute. The harness can send it relative to the session directory."""
    return pathlib.Path(cwd or ".", pathlib.Path(path).expanduser()).absolute()


def variants(path):
    """The path as written and the path with symlinks resolved. An exclusion matches either form.

    A symlink hides a directory name in both directions. `notes.md` can point into `.claude`,
    and `.claude` itself can point at a dotfiles repository. Both forms must miss for the
    file to reach the linter.
    """
    return {pathlib.Path(os.path.normpath(path)), path.resolve()}


def transcript_config_dir(transcript):
    """The config directory that holds a transcript at <config>/projects/<project>/<session>.jsonl, or None.

    Claude Code removes CLAUDE_CONFIG_DIR from hook processes when
    CLAUDE_CODE_SUBPROCESS_ENV_SCRUB is set (#66), but the hook input still
    carries transcript_path.
    """
    if not isinstance(transcript, str) or not transcript:
        return None
    path = absolute(transcript)
    if path.suffix != ".jsonl" or path.parent.parent.name != "projects":
        return None
    return path.parent.parent.parent


def excluded(target, transcript=None):
    """True for agent-internal Markdown and for the paths the user excludes."""
    config_dirs = variants(absolute(os.environ.get("CLAUDE_CONFIG_DIR") or f"~/{CLAUDE_DIR}"))
    from_transcript = transcript_config_dir(transcript)
    if from_transcript is not None:
        config_dirs |= variants(from_transcript)
    raw = os.environ.get("SIMPLE_ENGLISH_LINT_EXCLUDE", "").split(os.pathsep)
    patterns = [os.path.expanduser(p) for p in raw if p]
    for form in variants(target):
        if CLAUDE_DIR in form.parts or any(form.is_relative_to(d) for d in config_dirs):
            return True
        if any(fnmatch.fnmatch(str(form), p) for p in patterns):
            return True
    return False


def patch_lines(patch):
    """The 1-based line numbers that a structuredPatch adds, or None if it has none."""
    if not isinstance(patch, list) or not patch:
        return None
    lines = set()
    for hunk in patch:
        if not isinstance(hunk, dict) or not isinstance(hunk.get("newStart"), int):
            return None
        n = hunk["newStart"]
        rows = hunk.get("lines") or []
        if not isinstance(rows, list):
            return None
        for row in rows:
            if not isinstance(row, str) or row.startswith("\\"):
                continue
            if row.startswith("+"):
                lines.add(n)
            if not row.startswith("-"):
                n += 1
    return lines


def written_lines(event, text):
    """The 1-based line numbers of the text that an Edit wrote, or None.

    None means the hook reports every hit in the file. A Write wrote the
    whole file. For an Edit, Claude Code sends tool_response.structuredPatch
    (seen in Claude Code 2.1.337), and its "+" rows give the exact lines.
    Without a patch, the hook looks for new_string in the file, and it gives
    up when new_string is missing or appears more than once, because it
    cannot tell which copy the edit wrote. The file is linted as a whole,
    not the new text alone, so code fences and tables around the edit still
    count.
    """
    tool_input = event.get("tool_input") or {}
    if event.get("tool_name") != "Edit":
        return None
    response = event.get("tool_response")
    if isinstance(response, dict):
        lines = patch_lines(response.get("structuredPatch"))
        if lines is not None:
            return lines
    new = tool_input.get("new_string")
    if not isinstance(new, str):
        return None
    if not new.strip():
        return set()
    core = new.strip("\r\n")
    if not tool_input.get("replace_all") and text.count(core) != 1:
        return None
    lines, start = set(), text.find(core)
    if start == -1:
        return None
    while start != -1:
        first = text.count("\n", 0, start) + 1
        lines.update(range(first, first + core.count("\n") + 1))
        start = text.find(core, start + len(core))
    return lines


BLOCK_START = re.compile(r"^\s*(?:[-*+]\s|\d+[.)]\s|#|>|\|)")


def sentence_lines(text, lines):
    """Lines from the start of the sentence on each written line.

    A sentence hit carries the line where its sentence starts. When an edit
    changes the second line of a wrapped sentence, the hit sits on an earlier
    line, so sentence hits are kept on the lines that the sentence wraps
    over. The walk back stops at a blank line, at a line that starts a list
    item, a heading, a quote or a table row, and after a line that ends a
    sentence.
    """
    rows = text.split("\n")
    out = set()
    for n in lines:
        if not 1 <= n <= len(rows):
            continue
        k = n
        while k > 1:
            prev, cur = rows[k - 2].rstrip(), rows[k - 1]
            if not prev.strip() or BLOCK_START.match(cur) or prev.endswith((".", "!", "?", ":")):
                break
            k -= 1
        out.update(range(k, n + 1))
    return out


def post_tool_use(event):
    path = (event.get("tool_input") or {}).get("file_path") or ""
    if not path.endswith(".md"):
        return 0
    target = absolute(path, event.get("cwd"))
    if excluded(target, event.get("transcript_path")):
        return 0
    lint = load_linter()
    if lint is None:
        return 0
    try:
        text = target.read_text(encoding="utf-8")
    except OSError:
        return 0
    detail = [h for h in lint.lint_detail(text, "descriptive") if current_rule(h)]
    keep = written_lines(event, text)
    if keep is not None:
        whole = sentence_lines(text, keep)
        detail = [h for h in detail
                  if h["line"] in (whole if h["category"] in SENTENCE_HITS else keep)]
    if not detail:
        return 0
    where = "the file you just wrote" if keep is None else "the text you just wrote"
    scope = "" if keep is None else " in the text you just wrote"
    lines = [f"simple-english: {target.name} has {len(detail)} STE violations{scope}."]
    for h in detail[:MAX_HOOK_HITS]:
        lines.append(f"  line {h['line']}, {h['category']}: {h['text']}")
    if len(detail) > MAX_HOOK_HITS:
        lines.append(f"  and {len(detail) - MAX_HOOK_HITS} more hit(s).")
    lines.append(f"Fix these hits in {where}, then continue.")
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PostToolUse", "additionalContext": "\n".join(lines)}}))
    return 0


def stop(event):
    reply = event.get("last_assistant_message") or ""
    problems = []
    lint = load_linter()
    if lint is not None:
        c = lint.reader_check(reply)["counts"]
        for key, label in (("em_dash", "em-dash"), ("bold_spans", "bold span")):
            if c[key]:
                problems.append(f"{c[key]} {label}(s)")
        prose = re.sub(r"`[^`]*`", " ", lint.strip_fenced_code(reply))
        slop = lint.lint(prose, "descriptive")["violations"].get("slop_word", 0)
        if slop:
            problems.append(f"{slop} slop word(s)")
    if OPENERS.search(reply):
        problems.append("a filler opener")
    if CLOSERS.search(reply):
        problems.append("a filler closer")
    path = pending_path(event)
    if path is None:
        return 0
    if not problems:
        path.unlink(missing_ok=True)
        return 0
    note = "simple-english reply check of your last reply: " + "; ".join(problems) + "."
    try:
        # O_NOFOLLOW: a planted symlink must not redirect the write to another file.
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | NOFOLLOW, 0o600)
    except OSError:
        return 0
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(note)
    return 0


def private_dir(folder):
    """Return folder when only this user can use it, else None."""
    try:
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        st = os.lstat(folder)
    except OSError:
        return None
    if not stat.S_ISDIR(st.st_mode):
        return None
    if hasattr(os, "getuid") and (st.st_uid != os.getuid() or st.st_mode & 0o077):
        return None
    return folder


def pending_path(event):
    session = event.get("session_id")
    if not isinstance(session, str) or not session:
        return None
    base = os.environ.get("CLAUDE_PLUGIN_DATA")
    if base:
        folder = pathlib.Path(base, PENDING_DIR)
    else:
        cache = os.environ.get("XDG_CACHE_HOME") or os.path.join(os.path.expanduser("~"), ".cache")
        folder = pathlib.Path(cache, "simple-english", PENDING_DIR)
    if private_dir(folder) is None:
        return None
    # The session id names a file, so it must not carry a path.
    return folder / (UNSAFE_ID.sub("_", session) + ".txt")


def user_prompt_submit(event):
    path = pending_path(event)
    if path is None:
        return 0
    try:
        fd = os.open(path, os.O_RDONLY | NOFOLLOW)
    except OSError:
        return 0
    with os.fdopen(fd, encoding="utf-8") as f:
        if hasattr(os, "getuid") and os.fstat(f.fileno()).st_uid != os.getuid():
            return 0
        note = f.read(4096)
    path.unlink(missing_ok=True)
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": note}}))
    return 0


def main():
    try:
        # Read the event bytes independently of the pipe's locale encoding.
        event = json.load(sys.stdin.buffer)
    except Exception:  # noqa: BLE001
        return 0
    try:
        name = event.get("hook_event_name", "")
        if name == "PostToolUse":
            return post_tool_use(event)
        if name == "Stop":
            return stop(event)
        if name == "UserPromptSubmit":
            return user_prompt_submit(event)
    except Exception:  # noqa: BLE001  advisory hook: a crash must never block or loop the session
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
