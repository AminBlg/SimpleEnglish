import gzip
import io
import json
import os
import sys
import tarfile
import tempfile
import unittest
import urllib.error
import contextlib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "skills", "simple-english", "scripts"))
import samples as S  # noqa: E402

FIXTURES = tempfile.gettempdir()


def para(n, tag="alpha"):
    """One paragraph of about 36 words, different for each n and tag."""
    return (f"This is paragraph {n} of the {tag} text and it has a fair number of plain words in it. "
            f"The second sentence of paragraph {n} adds a few more words so that the length is steady. "
            f"A third short one follows here.")


def paragraphs(k, tag="alpha"):
    return [para(i, tag) for i in range(k)]


class FakeResponse:
    def __init__(self, body):
        self.body = body if isinstance(body, bytes) else body.encode()

    def read(self, n=-1):
        return self.body[:n] if n and n > 0 else self.body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def fake_opener(routes, log=None):
    """routes maps a URL substring to a body, or to an int HTTP status."""
    def opener(req, timeout=None):
        url = req.full_url
        if log is not None:
            log.append(url)
        for key, val in routes.items():
            if key in url:
                if isinstance(val, int):
                    raise urllib.error.HTTPError(url, val, "err", {}, None)
                return FakeResponse(val)
        raise urllib.error.HTTPError(url, 404, "not found", {}, None)
    return opener


class ProofRule(unittest.TestCase):
    def test_before_cutoff_kept(self):
        self.assertTrue(S.proof_ok("api-date-field", "2022-11-29T23:59:59Z"))
        self.assertTrue(S.proof_ok("internet-archive-capture", "20221129235959"))

    def test_on_or_after_cutoff_rejected(self):
        self.assertFalse(S.proof_ok("api-date-field", "2022-11-30T00:00:00Z"))
        self.assertFalse(S.proof_ok("internet-archive-capture", "20221201000000"))
        self.assertFalse(S.proof_ok("message-date-header", "2023-01-02"))

    def test_missing_or_unknown_proof_rejected(self):
        self.assertFalse(S.proof_ok("api-date-field", ""))
        self.assertFalse(S.proof_ok("api-date-field", None))
        self.assertFalse(S.proof_ok("a-guess", "2020-01-01"))
        self.assertFalse(S.proof_ok("api-date-field", "not a date"))

    def test_rfc2822_and_epoch(self):
        self.assertEqual(str(S.parse_date("Sat, 26 Mar 2022 18:28:26 +0100")), "2022-03-26")
        self.assertEqual(str(S.parse_date("1359633600")), "2013-01-31")


class Extraction(unittest.TestCase):
    def test_html_drops_nav_code_table_and_link_lists(self):
        page = ("<html><body><nav><p>Home page of this very long site and so on and so forth here.</p></nav>"
                "<article><h1>A heading that is long enough</h1>"
                "<p>The first real paragraph has more than eight words in it, so it counts as prose.</p>"
                "<pre>code. code. code. code. code. code. code. code. code. code.</pre>"
                "<table border=\"1\"><tr><td>Cell text that has quite a few words in it and a full stop.</td></tr></table>"
                "<ul><li><a href='a'>One link</a></li><li><a href='b'>Two link</a></li></ul>"
                "<p>The second real paragraph also has more than eight words, and it ends well.</p></article>"
                "<footer><p>Footer text that has more than eight words in it and a full stop.</p></footer></body></html>")
        out = S.html_prose(page)
        self.assertEqual(len(out), 2)
        self.assertTrue(out[0].startswith("The first real"))

    def test_html_layout_table_is_kept_and_gzip_is_read(self):
        page = ("<body><table border=\"0\"><tr><td><font>An essay inside a layout table has many words in it, and it ends here."
                "<br><br>A second paragraph of the same essay also has many words in it today.</font></td></tr></table></body>")
        self.assertEqual(len(S.html_prose(page)), 2)
        import gzip
        f = S.Fetcher(opener=fake_opener({"x": gzip.compress(b"plain text")}), sleep=lambda s: None)
        self.assertEqual(f.get("https://example.org/x"), b"plain text")

    def test_html_old_style_br_paragraphs(self):
        page = "<body><font>One old paragraph that has plenty of words in it today.<br><br>Another old paragraph with plenty of words in it too.<br><br></font></body>"
        self.assertEqual(len(S.html_prose(page)), 2)

    def test_markdown(self):
        md = ("# Title of the project\n\n[![Build](https://x/y.svg)](https://x)\n\n"
              "This project does one useful thing, and it does it with care for the reader.\n\n"
              "```sh\nrun this. and this. and that.\n```\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n"
              "- a list item with enough words in it\n")
        out = S.markdown_prose(md)
        self.assertEqual(out, ["This project does one useful thing, and it does it with care for the reader."])
        self.assertEqual(len(S.markdown_prose(md, keep_lists=True)), 2)

    def test_rst(self):
        rst = ("Heading\n=======\n\nThis is a paragraph of the guide, and it has more than eight words.\n\n"
               ".. note::\n\n   A note that must not appear in the output of the extractor at all.\n\n"
               "Run the following command to see the result::\n\n    $ python run.py --flag. Done.\n\n"
               "After that, read :func:`os.path.join` and ``code`` in the text, which is plain prose.\n")
        out = S.rst_prose(rst)
        # The lead-in "...the result::" has no end mark once "::" is cut, so it is not prose.
        self.assertEqual(len(out), 2)
        self.assertNotIn("note", " ".join(out).lower().replace("notes", ""))
        self.assertNotIn("run.py", " ".join(out))
        self.assertIn("os.path.join", out[1])
        self.assertNotIn("::", " ".join(out))

    def test_email_cuts_quotes_and_diffs(self):
        body = ("Hi all,\n\nThis cover letter explains the change, and it says why we need it now.\n\n"
                "> quoted line that is long enough to count as words if it were kept here\n\n"
                "Signed-off-by: A Person <a@example.org>\n---\ndiff --git a/x b/x\n+ added line. with dots.\n")
        out = S.email_prose(body)
        self.assertEqual(out, ["This cover letter explains the change, and it says why we need it now."])

    def test_email_keeps_text_after_a_ruled_header(self):
        body = ("\n\n" + "-" * 60 + "\nThe Debian Project          https://www.debian.org/\nUpdated release          press@debian.org\n"
                + "-" * 60 + "\n\nThe project is pleased to announce the update of its stable release today.\n")
        self.assertEqual(S.email_prose(body), ["The project is pleased to announce the update of its stable release today."])

    def test_cut_whole_paragraphs_in_range(self):
        paras = paragraphs(60)
        cut = S.cut_paragraphs(paras)
        words = sum(S.measure.count_words(p) for p in cut)
        self.assertTrue(300 <= words <= 800)
        self.assertTrue(all(p in paras for p in cut))
        self.assertNotEqual(cut[0], paras[0])   # taken from the middle

    def test_cut_rejects_short_text(self):
        self.assertIsNone(S.cut_paragraphs(paragraphs(5)))

    def test_auto_release_notes_rejected(self):
        auto = "## What's Changed\n* Fix thing by @bob in https://github.com/o/r/pull/12\n"
        lines = "\n".join(f"* Fix thing {i} by @bob in https://github.com/o/r/pull/{i}" for i in range(5))
        self.assertTrue(S.is_auto_release(auto))
        self.assertTrue(S.is_auto_release(lines))
        self.assertFalse(S.is_auto_release("This release fixes three bugs.\n\n* Fix the parser crash on empty input\n"))


class Gather(unittest.TestCase):
    def release_json(self, published, n_paras=40, tag="v1"):
        body = "\n\n".join(paragraphs(n_paras, tag))
        return json.dumps([{"tag_name": tag, "published_at": published, "body": body, "draft": False,
                            "prerelease": False, "html_url": f"https://github.com/o/r/releases/{tag}"}])

    def rec(self, cands, **kw):
        d = {"candidates": cands}
        d.update(kw)
        return d

    def test_sample_on_cutoff_day_is_dropped(self):
        routes = {"repos/o/r/releases": self.release_json("2022-11-30T00:00:01Z")}
        f = S.Fetcher(opener=fake_opener(routes), sleep=lambda s: None)
        kept = S.gather(self.rec([{"id": "r", "kind": "github_releases", "repo": "o/r"}]), f, 3)
        self.assertEqual(kept, [])

    def test_sample_before_cutoff_is_kept_with_proof(self):
        routes = {"repos/o/r/releases": self.release_json("2022-11-29T10:00:00Z")}
        f = S.Fetcher(opener=fake_opener(routes), sleep=lambda s: None)
        kept = S.gather(self.rec([{"id": "r", "kind": "github_releases", "repo": "o/r"}]), f, 3)
        self.assertEqual(len(kept), 1)
        self.assertEqual(kept[0]["proof_kind"], "release-published-at")
        self.assertEqual(kept[0]["proved_date"], "2022-11-29")

    def test_wayback_uses_id_form_and_cutoff(self):
        log = []
        page = "<article>" + "".join(f"<p>{p}</p>" for p in paragraphs(40)) + "</article>"
        routes = {"cdx/search/cdx": "20221129063904 https://example.org/post/", "id_/https://example.org/post/": page}
        f = S.Fetcher(opener=fake_opener(routes, log), sleep=lambda s: None)
        kept = S.gather(self.rec([{"id": "w", "kind": "wayback", "url": "https://example.org/post/"}]), f, 3)
        self.assertEqual(len(kept), 1)
        self.assertTrue(any("web/20221129063904id_/https://example.org/post/" in u for u in log))
        self.assertTrue(any("to=20221129235959" in u for u in log))
        self.assertEqual(kept[0]["proof_kind"], "internet-archive-capture")

    def test_wayback_without_capture_is_skipped(self):
        f = S.Fetcher(opener=fake_opener({"cdx/search/cdx": ""}), sleep=lambda s: None)
        self.assertEqual(S.gather(self.rec([{"id": "w", "kind": "wayback", "url": "https://example.org/x"}]), f, 3), [])

    def test_failure_skips_candidate_and_goes_on(self):
        routes = {"repos/bad/r/releases": 500, "repos/o/r/releases": self.release_json("2022-01-01T00:00:00Z")}
        f = S.Fetcher(opener=fake_opener(routes), sleep=lambda s: None)
        cands = [{"id": "bad", "kind": "github_releases", "repo": "bad/r"}, {"id": "ok", "kind": "github_releases", "repo": "o/r"}]
        self.assertEqual(len(S.gather(self.rec(cands), f, 3)), 1)

    def test_429_stops_everything(self):
        log = []
        routes = {"repos/a/r/releases": 429, "repos/o/r/releases": self.release_json("2022-01-01T00:00:00Z")}
        f = S.Fetcher(opener=fake_opener(routes, log), sleep=lambda s: None)
        cands = [{"id": "a", "kind": "github_releases", "repo": "a/r"}, {"id": "ok", "kind": "github_releases", "repo": "o/r"}]
        self.assertEqual(S.gather(self.rec(cands), f, 3), [])
        self.assertEqual(len(log), 1)

    def test_request_budget(self):
        f = S.Fetcher(budget=2, opener=fake_opener({"x": "a"}), sleep=lambda s: None)
        f.get("https://example.org/x")
        f.get("https://example.org/x")
        with self.assertRaises(S.Stop):
            f.get("https://example.org/x")

    def test_user_agent_is_generic(self):
        seen = []

        def opener(req, timeout=None):
            seen.append((req.get_header("User-agent"), timeout))
            return FakeResponse("ok")
        S.Fetcher(opener=opener).get("https://example.org/")
        self.assertEqual(seen, [("sample-fetch/0.1", 20)])

    def test_topic_prefers_low_overlap(self):
        a = {"text": "kubernetes cluster scheduling pods nodes", "url": "a"}
        b = {"text": "gardening tomatoes watering compost soil", "url": "b"}
        self.assertEqual(S.choose([a, b], "kubernetes cluster pods", 1)[0]["url"], "b")
        self.assertEqual(S.choose([a, b], "", 1)[0]["url"], "a")


class Issue69(unittest.TestCase):
    """The faults that issue #69 reported for 3.0.1."""

    def paced_sleeps(self, host):
        sleeps = []
        f = S.Fetcher(opener=fake_opener({host: "x"}), sleep=sleeps.append)
        f.get("https://%s/a" % host)
        f.get("https://%s/b" % host)
        return sleeps

    def test_archive_pacing_covers_archive_org_and_its_subdomains_only(self):
        self.assertTrue(self.paced_sleeps("web.archive.org"), "a subdomain of archive.org is paced")
        self.assertTrue(self.paced_sleeps("archive.org"), "archive.org itself is paced")
        self.assertEqual(self.paced_sleeps("evilarchive.org"), [], "a host that only ends in the same letters is not paced")

    def test_enron_tarball_gives_a_sample(self):
        mail = ("Date: Mon, 5 Mar 2001 10:00:00 -0800\nFrom: a@example.test\n\n"
                + "\n\n".join(paragraphs(12, "mail"))).encode()
        raw = io.BytesIO()
        with tarfile.open(fileobj=raw, mode="w") as tar:
            info = tarfile.TarInfo("maildir/x/inbox/1.")
            info.size = len(mail)
            tar.addfile(info, io.BytesIO(mail))
        blob = gzip.compress(raw.getvalue())
        f = S.Fetcher(opener=fake_opener({"enron.tar.gz": blob}), sleep=lambda s: None)
        cand = {"id": "e", "kind": "enron_range", "url": "https://example.test/enron.tar.gz", "bytes": len(blob)}
        kept = S.gather({"candidates": [cand]}, f, 3)
        self.assertEqual(len(kept), 1)
        self.assertEqual(kept[0]["proof_kind"], "message-date-header")

    def test_a_cut_off_cache_is_not_a_cache_hit(self):
        with tempfile.TemporaryDirectory(dir=FIXTURES) as d:
            for name, text in (("sources.json", "{}"), ("sample-1.txt", "x\n"), ("profile.json", '{"samples": [')):
                with open(os.path.join(d, name), "w", encoding="utf-8") as fh:
                    fh.write(text)
            self.assertFalse(S.cached(d), "profile.json stops in the middle of a value")
            with open(os.path.join(d, "profile.json"), "w", encoding="utf-8") as fh:
                fh.write("{}")
            self.assertTrue(S.cached(d))


class Cli(unittest.TestCase):
    def table(self):
        return {"cutoff": "2022-11-30", "aliases": {"blog post": "blog"},
                "types": {"blog": {"max_per_candidate": 3, "candidates": [{"id": "r", "kind": "github_releases", "repo": "o/r"}]}}}

    def run_main(self, argv, opener=None):
        out = io.StringIO()
        err = io.StringIO()
        f = S.Fetcher(opener=opener, sleep=lambda s: None) if opener else None
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = S.main(argv, fetcher=f, table=self.table())
        return code, out.getvalue().strip()

    def releases(self, k=3):
        items = []
        for i in range(k):
            items.append({"tag_name": f"v{i}", "published_at": "2022-05-0%dT00:00:00Z" % (i + 1),
                          "body": "\n\n".join(paragraphs(40, f"t{i}")), "draft": False, "prerelease": False,
                          "html_url": f"https://github.com/o/r/releases/v{i}"})
        return json.dumps(items)

    def test_unknown_type_exit_3(self):
        with tempfile.TemporaryDirectory(dir=FIXTURES) as d:
            code, out = self.run_main(["fetch", "sonnet", "--cache", d])
        self.assertEqual(code, 3)
        self.assertIn("No source exists for this type", out)
        self.assertEqual(len(out.splitlines()), 1)

    def test_fewer_than_two_exit_4(self):
        with tempfile.TemporaryDirectory(dir=FIXTURES) as d:
            code, out = self.run_main(["fetch", "blog", "--cache", d], fake_opener({"repos/o/r": self.releases(1)}))
            self.assertFalse(os.path.exists(os.path.join(d, "blog", "sources.json")))
        self.assertEqual(code, 4)
        self.assertIn("Fewer than 2 samples", out)

    def test_alias_fetch_writes_files_then_cache_hit_makes_no_request(self):
        with tempfile.TemporaryDirectory(dir=FIXTURES) as d:
            code, out = self.run_main(["fetch", "blog post", "--cache", d, "--count", "3"],
                                      fake_opener({"repos/o/r": self.releases(3)}))
            self.assertEqual(code, 0)
            path = os.path.join(d, "blog")
            self.assertEqual(out, path)
            for name in ("sample-1.txt", "sample-2.txt", "sources.json", "profile.json"):
                self.assertTrue(os.path.isfile(os.path.join(path, name)), name)
            src = json.load(open(os.path.join(path, "sources.json")))
            for s in src["samples"]:
                for key in ("url", "proof_kind", "proved_date", "fetched_at", "word_count"):
                    self.assertIn(key, s)
                self.assertLess(s["proved_date"], "2022-11-30")
            prof = json.load(open(os.path.join(path, "profile.json")))
            self.assertEqual(len(prof["samples"]), len(src["samples"]))
            self.assertGreater(prof["combined"]["sentences"], 10)
            for key in ("mean_words", "sd_words", "p10", "p90", "burstiness_B", "share_under_8", "share_over_30"):
                self.assertIn(key, prof["combined"])
            # Second call: any request would raise, because the opener is missing.
            calls = []
            code2, out2 = self.run_main(["fetch", "blog", "--cache", d], fake_opener({}, calls))
            self.assertEqual((code2, out2, calls), (0, path, []))

    def test_list_prints_every_type(self):
        code, out = self.run_main(["list"])
        self.assertEqual(code, 0)
        self.assertIn("blog", out)


class Table(unittest.TestCase):
    def test_real_table_covers_types_with_two_candidates_and_no_text(self):
        t = S.load_table()
        want = {"blog", "essay", "readme", "release-notes", "postmortem", "how-to", "announcement", "email", "news"}
        self.assertEqual(set(t["types"]), want)
        for name, rec in t["types"].items():
            self.assertGreaterEqual(len(rec["candidates"]), 2, name)
            for c in rec["candidates"]:
                self.assertIn(c["kind"], S.KINDS)
        self.assertLess(len(json.dumps(t)), 12000)    # recipes only, no sample text

    def test_real_aliases_resolve(self):
        t = S.load_table()
        self.assertEqual(S.resolve_type(t, "Blog Post"), "blog")
        self.assertEqual(S.resolve_type(t, "release notes"), "release-notes")
        self.assertIsNone(S.resolve_type(t, "haiku"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
