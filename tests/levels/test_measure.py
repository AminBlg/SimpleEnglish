import contextlib
import io
import json
import math
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "skills", "simple-english", "scripts"))
import measure as m  # noqa: E402

FIXTURES = tempfile.gettempdir()


def write(d, name, text):
    p = os.path.join(d, name)
    with open(p, "w") as fh:
        fh.write(text)
    return p


class Splitter(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(m.split_plain("One. Two! Three? Four."), ["One.", "Two!", "Three?", "Four."])

    def test_abbreviations(self):
        s = m.split_plain("Use a tool, e.g. a linter, or i.e. a script. Dr. Smith agrees with Mr. Jones vs. Mrs. Lee, etc. and more.")
        self.assertEqual(len(s), 2)

    def test_decimals_and_versions(self):
        s = m.split_plain("Version 3.11.2 costs 4.5 dollars. It runs on v1.2.3 and later.")
        self.assertEqual(len(s), 2)

    def test_initials(self):
        self.assertEqual(len(m.split_plain("J. R. Smith wrote it. It works.")), 2)

    def test_end_of_line_and_quote(self):
        self.assertEqual(len(m.split_plain('He said "stop." Then he left.')), 2)

    def test_hard_wrap_joined(self):
        self.assertEqual(len(m.split_sentences("This sentence runs\nacross two lines.\n\nNext one.")), 2)

    def test_heading_and_list_are_own_units(self):
        raw = "# Install the tool now\n\n- Run the installer first\n- Restart your shell\n\nDone."
        self.assertEqual(m.split_sentences(raw), ["Install the tool now", "Run the installer first",
                                                   "Restart your shell", "Done."])


class Markdown(unittest.TestCase):
    def test_strip(self):
        raw = ("# Title of the page\n\nSome **bold** and *italic* text with a [link](http://x.org/a) and `code`.\n\n"
               "```\nprint('hi.')\n```\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n- ok\n- A real list item here\n")
        out = m.strip_markdown(raw)
        self.assertIn("Some bold and italic text with a link and code.", out)
        self.assertNotIn("http", out)
        self.assertNotIn("print", out)
        self.assertNotIn("| a", out)
        self.assertNotIn("\nok", out)       # list item under 3 words is dropped
        self.assertIn("A real list item here", out)
        self.assertIn("Title of the page", out)

    def test_short_heading_dropped(self):
        self.assertEqual(m.strip_markdown("## Usage\n\nBody text goes here."), "Body text goes here.")


class Numbers(unittest.TestCase):
    def test_known_stats(self):
        # Sentence lengths 2, 4, 6, 8, 10.
        text = " ".join(" ".join(["Word"] * n) + "." for n in (2, 4, 6, 8, 10))
        s = m.stats(m.plain_sentences(text))
        self.assertEqual(s["sentences"], 5)
        self.assertAlmostEqual(s["mean_words"], 6.0)
        self.assertAlmostEqual(s["sd_words"], round(math.sqrt(8), 2))
        self.assertAlmostEqual(s["p10"], 2.8)
        self.assertAlmostEqual(s["p90"], 9.2)
        self.assertAlmostEqual(s["share_under_8"], 0.6)
        self.assertAlmostEqual(s["share_over_30"], 0.0)
        self.assertAlmostEqual(s["burstiness_B"], round((math.sqrt(8) - 6) / (math.sqrt(8) + 6), 3))

    def test_share_over_30(self):
        long_s = " ".join(["word"] * 31) + "."
        s = m.stats(m.plain_sentences(long_s + " Short one."))
        self.assertAlmostEqual(s["share_over_30"], 0.5)

    def test_profile_has_combined_and_samples(self):
        p = m.build_profile([("a", "One two three. Four five six seven eight nine ten eleven."), ("b", "Hello there you.")])
        self.assertEqual(len(p["samples"]), 2)
        self.assertEqual(p["combined"]["sentences"], 3)


class Runs(unittest.TestCase):
    def test_runs(self):
        sents = ["Short one.", "Short two.", "Short three.", "A much longer sentence that has well over eight words in it.",
                 "Short a.", "Short b."]
        runs = m.short_runs(sents)
        self.assertEqual(len(runs), 1)
        self.assertEqual(len(runs[0]), 3)


class Check(unittest.TestCase):
    def profile(self, d, texts):
        named = [(f"s{i}", t) for i, t in enumerate(texts)]
        return write(d, "profile.json", json.dumps(m.build_profile(named)))

    def run_check(self, draft_text, texts):
        with tempfile.TemporaryDirectory(dir=FIXTURES) as d:
            prof = self.profile(d, texts)
            draft = write(d, "draft.md", draft_text)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = m.main(["check", draft, "--profile", prof])
            return code, buf.getvalue()

    VARIED = ("Short. This one is a good deal longer than the first because it carries a reason and a clause. "
              "Mid length here today. Another long sentence follows, and it keeps going for quite a few more words than it needs. Tiny.")

    def test_flatter(self):
        flat = " ".join(["This sentence has exactly ten words in it for the test."] * 6)
        code, out = self.run_check(flat, [self.VARIED])
        self.assertEqual(code, 0)
        self.assertIn("Verdict: flatter than the samples", out)

    def test_more_short(self):
        # Bursty enough to pass the B test, but with more short sentences than the sample.
        draft = "No. Go. Do it. Stop now. Yes. " + " ".join(["word"] * 60) + "."
        sample = ("This sentence has a decent number of words in it. And this one has just about as many words too. "
                  "Here is a third one with the same sort of length. Now a short one. A fourth long sentence with plenty of words in it here.")
        code, out = self.run_check(draft, [sample])
        self.assertEqual(code, 0)
        self.assertIn("Verdict: more short sentences than the samples", out)

    def test_within(self):
        code, out = self.run_check(self.VARIED, [self.VARIED])
        self.assertEqual(code, 0)
        self.assertIn("Verdict: within the samples' range", out)

    def test_runs_quoted(self):
        code, out = self.run_check("Go now. Stop it. Do it. And then a long sentence follows that has more than eight words.", [self.VARIED])
        self.assertIn('"Go now."', out)
        self.assertIn("Runs of 3 or more", out)

    def test_markdown_stripped_before_measure(self):
        raw = "# Heading here now\n\n```\nlong code line that should not count as a sentence at all in this draft.\n```\n\nOne two three four five six seven eight nine."
        code, out = self.run_check(raw, [self.VARIED])
        self.assertIn("Draft sentences: 2.", out)

    def test_profile_cli(self):
        with tempfile.TemporaryDirectory(dir=FIXTURES) as d:
            f = write(d, "a.txt", "One two three four. Five six seven.")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.assertEqual(m.main(["profile", f]), 0)
            data = json.loads(buf.getvalue())
            self.assertEqual(data["samples"][0]["sentences"], 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
