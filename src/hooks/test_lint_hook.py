import json, os, pathlib, subprocess, sys, tempfile
HERE = pathlib.Path(__file__).resolve().parent
HOOK = HERE / "lint_hook.py"
CLEAN = {"CLAUDE_CONFIG_DIR": "/nonexistent/claude-config", "SIMPLE_ENGLISH_LINT_EXCLUDE": ""}
SLOP = "You should simply leverage the robust tool, making it seamless.\n"

def run(event, env=None):
    r = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(event, ensure_ascii=False).encode("utf-8"), capture_output=True,
                       env={**os.environ, **CLEAN, **(env or {})})
    return r.returncode, r.stdout.decode("utf-8"), r.stderr.decode("utf-8")

def write_slop(directory, name="notes.md"):
    path = pathlib.Path(directory, name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(SLOP, encoding="utf-8")
    return str(path)

def post(path, **event):
    return {"hook_event_name": "PostToolUse", "tool_name": "Write", "tool_input": {"file_path": path}, **event}

def test_post_tool_use_flags_a_slop_markdown_file():
    with tempfile.TemporaryDirectory() as d:
        code, out, err = run(post(write_slop(d)))
    assert code == 2 and "STE violations" in err, (code, err)

def test_post_tool_use_prints_the_offending_text_and_line_number():
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d, "notes.md")
        path.write_text("# Title\n\nYou should check this. It has been done.\n", encoding="utf-8")
        code, out, err = run(post(str(path)))
    assert code == 2, (code, err)
    assert "line 3, banned_modal: should" in err, err
    assert "line 3, perfect_tense: has been" in err, err

def test_post_tool_use_skips_tilde_code_and_keeps_the_following_line_number():
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d, "notes.md")
        path.write_text("~~~sh\nshould; utilize\n~~~\nYou should restart.\n", encoding="utf-8")
        code, _, err = run(post(str(path)))
    assert code == 2 and "1 STE violations" in err, (code, err)
    assert "line 4, banned_modal: should" in err, err

def test_post_tool_use_ignores_dashes_in_link_targets():
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d, "notes.md")
        path.write_text("Read [[Release Notes - Draft]] and [the guide](docs/Setup - Linux.md) first.\n", encoding="utf-8")
        code, out, err = run(post(str(path)))
    assert code == 0, (code, err)

def test_post_tool_use_ignores_clean_file_and_non_markdown():
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as f:
        f.write("Run the migration. Then restart the service.\n"); path = f.name
    assert run({"hook_event_name": "PostToolUse", "tool_input": {"file_path": path}})[0] == 0
    assert run({"hook_event_name": "PostToolUse", "tool_input": {"file_path": "/tmp/x.py"}})[0] == 0

def test_post_tool_use_allows_long_sentences_and_real_hedges():
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as f:
        f.write("If the import stops, the row probably has a bad date, and later rows may depend on it, "
                "so fix that row first and then run the import again from the top of the file.\n"); path = f.name
    code, out, err = run({"hook_event_name": "PostToolUse", "tool_input": {"file_path": path}})
    assert code == 0, err

def test_post_tool_use_skips_korean_sentences_and_lints_english_lines():
    sys.path.insert(0, str(HERE.parent.parent / "evals"))
    from ste_lint import KOREAN_FIXTURE
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d, "notes.md")
        path.write_text(KOREAN_FIXTURE, encoding="utf-8")
        assert run(post(str(path)))[0] == 0
        path.write_text(KOREAN_FIXTURE + "\nYou should restart it.\n", encoding="utf-8")
        code, out, err = run(post(str(path)))
    assert code == 2 and "has 1 STE violations" in err and "line 7, banned_modal: should" in err, (code, err)

def test_post_tool_use_leaves_contractions_to_strict_mode():
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d, "notes.md")
        path.write_text("Run the migration. It's safe to run twice.\n", encoding="utf-8")
        assert run(post(str(path)))[0] == 0
        path.write_text("It's done. You should check the log.\n", encoding="utf-8")
        code, out, err = run(post(str(path)))
    assert code == 2 and "banned_modal: should" in err and "contraction" not in err, (code, err)

def test_post_tool_use_skips_the_claude_config_dir():
    with tempfile.TemporaryDirectory() as d:
        path = write_slop(pathlib.Path(d, "projects", "repo", "memory"), "MEMORY.md")
        assert run(post(path))[0] == 2, "a memory file outside any config dir still lints"
        assert run(post(path), env={"CLAUDE_CONFIG_DIR": d})[0] == 0

def test_post_tool_use_skips_a_dot_claude_directory():
    with tempfile.TemporaryDirectory() as d:
        assert run(post(write_slop(pathlib.Path(d, ".claude", "agent-memory", "reviewer"), "MEMORY.md")))[0] == 0

def test_post_tool_use_honours_the_exclude_globs():
    with tempfile.TemporaryDirectory() as d:
        path = write_slop(d)
        assert run(post(path))[0] == 2
        globs = os.pathsep.join(["~/no-such-file.md", f"{d}/*.md"])
        assert run(post(path), env={"SIMPLE_ENGLISH_LINT_EXCLUDE": globs})[0] == 0

def test_post_tool_use_resolves_a_relative_path_against_the_event_cwd():
    with tempfile.TemporaryDirectory() as d:
        write_slop(d)
        assert run(post("notes.md", cwd=d))[0] == 2

def test_post_tool_use_lints_a_path_that_escapes_a_dot_claude_directory():
    with tempfile.TemporaryDirectory() as d:
        write_slop(d)
        pathlib.Path(d, ".claude").mkdir()
        assert run(post(str(pathlib.Path(d, ".claude", "..", "notes.md"))))[0] == 2

def test_post_tool_use_skips_a_symlink_into_a_dot_claude_directory():
    with tempfile.TemporaryDirectory() as d:
        link = pathlib.Path(d, "notes.md")
        link.symlink_to(write_slop(pathlib.Path(d, ".claude"), "MEMORY.md"))
        assert run(post(str(link)))[0] == 0

def test_post_tool_use_skips_a_symlinked_dot_claude_directory():
    with tempfile.TemporaryDirectory() as d:
        write_slop(pathlib.Path(d, "dotfiles"), "MEMORY.md")
        pathlib.Path(d, ".claude").symlink_to(pathlib.Path(d, "dotfiles"))
        assert run(post(str(pathlib.Path(d, ".claude", "MEMORY.md"))))[0] == 0

def test_post_tool_use_matches_a_glob_through_a_symlinked_directory():
    with tempfile.TemporaryDirectory() as d:
        write_slop(pathlib.Path(d, "store"))
        pathlib.Path(d, "notes").symlink_to(pathlib.Path(d, "store"))
        path = str(pathlib.Path(d, "notes", "notes.md"))
        assert run(post(path))[0] == 2
        assert run(post(path), env={"SIMPLE_ENGLISH_LINT_EXCLUDE": f"{d}/notes/*"})[0] == 0

def test_stop_flags_slop_reply_and_never_blocks():
    long = "Great question! " + "This is a robust sentence. " * 7 + "I hope this helps!"
    code, out, err = run({"hook_event_name": "Stop", "last_assistant_message": long})
    assert code == 0 and "systemMessage" in out, (code, out)
    msg = json.loads(out)["systemMessage"]
    assert "opener" in msg and "closer" in msg and "slop" in msg, msg

def test_stop_does_not_count_sentences():
    """The reply register has no sentence cap since 2.1.0. Length alone is not a defect."""
    reply = " ".join(f"The step {i} runs." for i in range(20))
    code, out, err = run({"hook_event_name": "Stop", "last_assistant_message": reply})
    assert code == 0 and out.strip() == "", (code, out)

def test_stop_is_silent_on_a_good_reply():
    code, out, err = run({"hook_event_name": "Stop", "last_assistant_message": "The build failed because the disk was full. Free 2 GB and run it again."})
    assert code == 0 and out.strip() == "", (code, out)

def test_stop_ignores_tilde_fenced_code():
    reply = "~~~md\n**Example** — utilize the robust tool.\n~~~\nPlain reply."
    code, out, _ = run({"hook_event_name": "Stop", "last_assistant_message": reply})
    assert code == 0 and out.strip() == "", (code, out)

def test_stop_does_not_invent_dashes_when_stdin_uses_a_legacy_encoding():
    # The UTF-8 bytes for this CJK text contain 0x96, an en-dash in cp1252.
    reply = "The fix is ready. \u4e2d\u6587."
    for encoding in ("cp1252", "utf-8"):
        code, out, err = run({"hook_event_name": "Stop", "last_assistant_message": reply},
                             env={"PYTHONIOENCODING": encoding, "PYTHONUTF8": "0"})
        assert code == 0 and out.strip() == "" and err == "", (encoding, code, out, err)

def test_stop_still_detects_a_real_dash_with_a_legacy_stdin_encoding():
    reply = "The build failed \u2014 retry it."
    for encoding in ("cp1252", "utf-8"):
        code, out, err = run({"hook_event_name": "Stop", "last_assistant_message": reply},
                             env={"PYTHONIOENCODING": encoding, "PYTHONUTF8": "0"})
        assert code == 0 and out, (encoding, code, out, err)
        assert "1 em-dash(s)" in json.loads(out)["systemMessage"], (encoding, out)

def test_stop_still_reads_ascii_escaped_json_with_a_legacy_stdin_encoding():
    event = {"hook_event_name": "Stop", "last_assistant_message": "The build failed \u2014 retry it."}
    r = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(event).encode("ascii"), capture_output=True,
                       env={**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"})
    assert r.returncode == 0 and b"1 em-dash(s)" in r.stdout and r.stderr == b"", r

def test_post_tool_use_reads_utf8_paths_with_a_legacy_stdin_encoding():
    with tempfile.TemporaryDirectory() as d:
        cwd = pathlib.Path(d, "\u4e2d\u6587")
        write_slop(cwd)
        code, out, err = run(post("notes.md", cwd=str(cwd)),
                             env={"PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"})
    assert code == 2 and "STE violations" in err, (code, out, err)

def test_invalid_utf8_event_exits_zero_without_output():
    r = subprocess.run([sys.executable, str(HOOK)], input=b'\xff', capture_output=True,
                       env={**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"})
    assert r.returncode == 0 and r.stdout == b"" and r.stderr == b"", r

def test_garbage_stdin_exits_zero():
    r = subprocess.run([sys.executable, str(HOOK)], input="not json", capture_output=True, text=True)
    assert r.returncode == 0

if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok", name)
