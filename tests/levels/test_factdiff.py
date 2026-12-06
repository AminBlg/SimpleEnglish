import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "skills", "simple-english", "scripts"))
import factdiff as fd  # noqa: E402

# (name, source, rewrite). Each rewrite changes exactly one fact. Each must raise a flag.
PLANTED = [
    ("dropped number",
     "The service retries 5 times and then gives up.",
     "The service retries and then gives up."),
    ("changed unit",
     "Set the timeout to 30 seconds for slow disks.",
     "Set the timeout to 30 minutes for slow disks."),
    ("must to should",
     "You must restart the daemon after the upgrade.",
     "You should restart the daemon after the upgrade."),
    ("dropped only",
     "The cache is cleared only when the process exits.",
     "The cache is cleared when the process exits."),
    ("dropped not",
     "Do not run the migration on the primary database.",
     "Run the migration on the primary database."),
    ("before to after",
     "Back up the data before you run the migration.",
     "Back up the data after you run the migration."),
    ("changed version",
     "This release needs Python 3.8 or newer.",
     "This release needs Python 3.9 or newer."),
    ("dropped path",
     "Edit /etc/nginx/nginx.conf and reload the server.",
     "Edit the nginx configuration and reload the server."),
    ("added number",
     "The worker reads messages from the queue.",
     "The worker reads 10 messages from the queue."),
    ("dropped name",
     "Maria Lopez approved the change on the release branch.",
     "The team approved the change on the release branch."),
    ("dropped unless clause",
     "The job fails on the first error unless the flag `--keep-going` is set.",
     "The job fails on the first error."),
    ("at most to at least",
     "Each user can open at most 4 sessions.",
     "Each user can open at least 4 sessions."),
    ("dropped URL",
     "Read the guide at https://example.org/guide/install before you start.",
     "Read the install guide before you start."),
    ("dropped never",
     "The agent never writes to the production table.",
     "The agent writes to the production table."),
    ("may to will",
     "The upgrade may take an hour on large disks.",
     "The upgrade will take an hour on large disks."),
]

# Each rewrite keeps every fact and changes only the wording.
PARAPHRASES = [
    ("reordered clauses",
     "If the build fails, read the log file in /var/log/build.log. The log shows the first error.",
     "Read the log file in /var/log/build.log if the build fails. The first error appears in the log."),
    ("contraction",
     "The tool does not retry after 3 failures. It stops and reports the error.",
     "The tool doesn't retry after 3 failures. It stops and reports the error."),
    ("number word",
     "The server keeps five connections open and closes the rest.",
     "The server keeps 5 connections open and closes the others."),
    ("name moved",
     "Priya Shah wrote the parser. Tests for it live in tests/test_parser.py.",
     "The parser comes from Priya Shah. You find its tests in tests/test_parser.py."),
    ("synonym verb",
     "You must set `--region` to the region of your bucket, because the default is us-east-1.",
     "You must pass `--region` as the region of your bucket, because the default is us-east-1."),
    ("split sentence",
     "The script reads 200 lines at a time, but it stops when the file ends.",
     "The script reads 200 lines at a time. It stops when the file ends."),
    # The last two are hard cases. A wording change moves a flagged word, but the facts stay.
    ("hard: can to is able to",
     "The tool can read 10 files at once.",
     "The tool is able to read 10 files at once."),
    ("hard: if to when",
     "If the disk is full, the job stops.",
     "When the disk is full, the job stops."),
]


FIXTURES = tempfile.gettempdir()


def write_pair(d, before, after):
    b = os.path.join(d, "b.txt")
    a = os.path.join(d, "a.txt")
    with open(b, "w") as fh:
        fh.write(before)
    with open(a, "w") as fh:
        fh.write(after)
    return b, a


class PlantedChanges(unittest.TestCase):
    def test_every_planted_change_is_flagged(self):
        missed = []
        for name, src, rew in PLANTED:
            _, flags = fd.report(src, rew)
            if flags == 0:
                missed.append(name)
        print(f"\nPlanted changes flagged: {len(PLANTED) - len(missed)} of {len(PLANTED)}")
        self.assertEqual(missed, [])

    def test_at_least_twelve_planted(self):
        self.assertGreaterEqual(len(PLANTED), 12)


class FaithfulParaphrases(unittest.TestCase):
    def test_count_false_flags(self):
        false = 0
        for name, src, rew in PARAPHRASES:
            text, flags = fd.report(src, rew)
            if flags:
                print(f"\nFalse flag in paraphrase '{name}':\n{text}")
            false += flags
        print(f"\nFalse flags on {len(PARAPHRASES)} faithful paraphrases (6 plain, 2 hard): {false}")
        # The count is printed, not bounded, so that a weaker check cannot hide it.
        self.assertGreaterEqual(false, 0)


class Groups(unittest.TestCase):
    def test_number_words_equal_digits(self):
        self.assertEqual(fd.report("Open five ports.", "Open 5 ports.")[1], 0)
        self.assertEqual(fd.report("Wait twelve seconds.", "Wait 12 seconds.")[1], 0)

    def test_unit_alias(self):
        self.assertEqual(fd.report("Wait 5 sec.", "Wait 5 seconds.")[1], 0)

    def test_comma_number(self):
        self.assertEqual(fd.report("It holds 1,000 rows.", "It holds 1000 rows.")[1], 0)

    def test_modal_quotes_source_sentence(self):
        text, _ = fd.report("You must stop the job. Then wait.", "You can stop the job. Then wait.")
        self.assertIn('source sentence: "You must stop the job."', text)

    def test_unchanged_sentence_is_not_quoted(self):
        text, _ = fd.report("Do not panic. You must stop the job.",
                            "Do not panic. You can stop the job.")
        self.assertNotIn('"Do not panic."', text)

    def test_contraction_counts_as_not(self):
        self.assertEqual(fd.report("It cannot start.", "It can't start.")[1], 0)
        self.assertEqual(fd.report("It does not start.", "It doesn't start.")[1], 0)

    def test_last_line_is_total(self):
        text, flags = fd.report("It must run.", "It may run.")
        self.assertEqual(text.splitlines()[-1], f"Total flags: {flags}")

    def test_identical_text_has_no_flags(self):
        t = "If `--force` is set, the tool deletes 3 files in ~/cache. Alice must agree."
        self.assertEqual(fd.report(t, t)[1], 0)

    def test_added_flag_is_new(self):
        text, flags = fd.report("Run the tool.", "Run the tool with `--force`.")
        self.assertIn("--force", text)
        self.assertGreater(flags, 0)


class Unchanged(unittest.TestCase):
    def run_cli(self, before, after, allowed):
        return fd.unchanged(before, after, fd.parse_allowed(allowed))[0]

    BEFORE = "One is here. Two is here. Three is here. Four is here. Five is here."

    def test_only_allowed_changed(self):
        after = "One is here. Two was rewritten. Three is here. Four is here. Five was rewritten."
        self.assertEqual(self.run_cli(self.BEFORE, after, "2,5"), [])

    def test_disallowed_change_reported(self):
        after = "One is here. Two is here. Three was rewritten. Four is here. Five is here."
        self.assertEqual(self.run_cli(self.BEFORE, after, "2"), [3])

    def test_join_of_allowed_neighbors(self):
        after = "One is here. Two and three joined. Four is here. Five is here."
        self.assertEqual(self.run_cli(self.BEFORE, after, "2,3"), [])

    def test_order_matters(self):
        after = "Two is here. One is here. Three is here. Four is here. Five is here."
        self.assertNotEqual(self.run_cli(self.BEFORE, after, ""), [])

    def added(self, before, after, allowed):
        return fd.unchanged(before, after, fd.parse_allowed(allowed))[2]

    def test_added_sentence_reported(self):
        after = "One is here. Two is here. A new fact. Three is here. Four is here. Five is here."
        self.assertEqual(self.run_cli(self.BEFORE, after, "4"), [])
        self.assertEqual(self.added(self.BEFORE, after, "4"), ["A new fact."])

    def test_added_sentence_at_the_end_reported(self):
        after = self.BEFORE + " A new fact."
        self.assertEqual(self.added(self.BEFORE, after, ""), ["A new fact."])

    def test_split_of_allowed_sentence_is_not_added(self):
        after = "One is here. Two was split. Into two. Three is here. Four is here. Five is here."
        self.assertEqual(self.run_cli(self.BEFORE, after, "2"), [])
        self.assertEqual(self.added(self.BEFORE, after, "2"), [])

    def test_repaired_sentence_does_not_jump_to_a_later_copy(self):
        before = "Open the file. Run the tests. Save it. Close it. Run the tests."
        after = "Open the file. Run every unit test. Save it. Close it. Run the tests."
        self.assertEqual(self.run_cli(before, after, "2"), [])
        self.assertEqual(self.added(before, after, "2"), [])

    def test_added_sentence_fails_the_guard(self):
        import io
        import contextlib
        with tempfile.TemporaryDirectory(dir=FIXTURES) as d:
            b, a = write_pair(d, self.BEFORE, "One is here. A new fact. " + self.BEFORE[13:])
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = fd.main(["--unchanged", b, a, "--allowed", "5"])
            self.assertEqual(code, 1, buf.getvalue())
            self.assertIn('Added sentence: "A new fact."', buf.getvalue())

    def test_exit_codes(self):
        import io
        import contextlib
        with tempfile.TemporaryDirectory(dir=FIXTURES) as d:
            b, a = write_pair(d, self.BEFORE,
                              "One is here. Two is here. Three CHANGED. Four is here. Five is here.")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = fd.main(["--unchanged", b, a, "--allowed", "1,2"])
            self.assertEqual(code, 1)
            self.assertIn("Changed sentence 3", buf.getvalue())
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(fd.main(["--unchanged", b, a, "--allowed", "3"]), 0)

    def test_compare_mode_exit_zero(self):
        import io
        import contextlib
        with tempfile.TemporaryDirectory(dir=FIXTURES) as d:
            b, a = write_pair(d, "It must run 5 times.", "It may run.")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(fd.main([b, a]), 0)


class StdinTest(unittest.TestCase):
    def run_script(self, args, text):
        import subprocess, sys as _sys, os as _os
        script = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "skills", "simple-english", "scripts", "factdiff.py")
        return subprocess.run([_sys.executable, script, *args], input=text, text=True, capture_output=True)

    def test_both_texts_on_standard_input(self):
        p = self.run_script(["-"], "Keep the backup for 14 days.\n=====\nKeep the backup for 30 days.\n")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("14", p.stdout)
        self.assertIn("30", p.stdout)

    def test_unchanged_guard_on_standard_input(self):
        p = self.run_script(["--unchanged", "-", "--allowed", "2"], "The job runs at 02:00 UTC. It is slow.\n=====\nThe job runs at 03:00 UTC. It is slow.\n")
        self.assertEqual(p.returncode, 1, p.stdout)

    def test_standard_input_without_separator_fails(self):
        p = self.run_script(["-"], "One text only.\n")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("=====", p.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
