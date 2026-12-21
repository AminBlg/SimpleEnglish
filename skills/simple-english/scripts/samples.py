#!/usr/bin/env python3
"""Fetch human-written samples of one type of text, dated before 2022-11-30.

  samples.py list
  samples.py fetch TYPE [--cache DIR] [--topic "words"] [--count 3]

Exit codes: 0 done, 3 unknown type, 4 fewer than 2 samples. The table of
addresses is sources.json in this folder. It holds recipes, never sample text.
"""
import argparse
import datetime
import email
import email.utils
import html
import html.parser
import io
import json
import os
import re
import sys
import tarfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import measure  # noqa: E402

CUTOFF = datetime.date(2022, 11, 30)
USER_AGENT = "sample-fetch/0.1"
TIMEOUT = 20
MAX_REQUESTS = 12
MIN_WORDS = 300
MAX_WORDS = 800
DEFAULT_CACHE = os.path.expanduser("~/.cache/simple-english/samples")
PROOF_KINDS = {"internet-archive-capture", "github-commit-date", "release-published-at",
               "message-date-header", "api-date-field"}
ARCHIVE_GAP = 3.0  # seconds between Internet Archive requests, which keeps us under its limit


class Stop(Exception):
    """End the whole fetch: HTTP 429 or the request budget is used."""


class Fail(Exception):
    """Skip this candidate and go on."""


# ---------------------------------------------------------------- proof rule

def parse_date(value):
    """Return a datetime.date from an ISO string, a 14-digit stamp, an epoch, or an RFC 2822 date."""
    if isinstance(value, datetime.date):
        return value
    v = str(value).strip()
    if re.fullmatch(r"\d{14}", v):
        return datetime.date(int(v[:4]), int(v[4:6]), int(v[6:8]))
    if re.fullmatch(r"\d{9,11}", v):
        return datetime.datetime.fromtimestamp(int(v), datetime.timezone.utc).date()
    if re.match(r"\d{4}-\d{2}-\d{2}", v):
        return datetime.date.fromisoformat(v[:10])
    try:
        return email.utils.parsedate_to_datetime(v).date()
    except (TypeError, ValueError):
        raise ValueError("unreadable date: %r" % v)


def proof_ok(kind, date):
    """A sample stays only when its proof kind is known and its date is before the cutoff."""
    if kind not in PROOF_KINDS or date in (None, ""):
        return False
    try:
        return parse_date(date) < CUTOFF
    except ValueError:
        return False


# ------------------------------------------------------------------ network

class Fetcher:
    def __init__(self, budget=MAX_REQUESTS, sleep=time.sleep, opener=None):
        self.budget = budget
        self.used = 0
        self.sleep = sleep
        self.opener = opener or urllib.request.urlopen
        self.last_archive = 0.0

    def get(self, url, headers=None, max_bytes=6_000_000):
        if self.used >= self.budget:
            raise Stop("request budget of %d used" % self.budget)
        host = urllib.parse.urlparse(url).netloc
        if host == "archive.org" or host.endswith(".archive.org"):
            wait = ARCHIVE_GAP - (time.monotonic() - self.last_archive)
            if wait > 0:
                self.sleep(wait)
            self.last_archive = time.monotonic()
        self.used += 1
        h = {"User-Agent": USER_AGENT, "Accept-Encoding": "identity"}
        h.update(headers or {})
        req = urllib.request.Request(url, headers=h)
        try:
            with self.opener(req, timeout=TIMEOUT) as r:
                body = r.read(max_bytes)
            if body[:2] == b"\x1f\x8b":   # some servers gzip even when asked for identity
                body = zlib.decompressobj(16 + zlib.MAX_WBITS).decompress(body)
            return body
        except urllib.error.HTTPError as e:
            e.close()
            if e.code == 429:
                raise Stop("HTTP 429 from %s" % host)
            raise Fail("HTTP %s from %s" % (e.code, host))
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise Fail("%s: %s" % (host, e))

    def text(self, url, **kw):
        return self.get(url, **kw).decode("utf-8", errors="replace")


# --------------------------------------------------------------- extraction

STOP_WORDS = set("""about above after again against also because been before being below between both could does doing
down during each from further have having here into more most once only other over same should some such than that
their them then there these they this those through under until very were what when where which while will with
would your you the and for are but not has had its was who how can may might must""".split())

SKIP_TAGS = {"script", "style", "noscript", "nav", "footer", "header", "aside", "form", "pre",
             "figure", "svg", "button", "select", "textarea", "iframe", "head", "template"}
VOID = {"br", "hr", "img", "input", "meta", "link", "area", "base", "col", "embed", "source", "track", "wbr"}
BLOCK = {"p", "div", "section", "article", "main", "h1", "h2", "h3", "h4", "h5", "h6", "li", "ul", "ol",
         "blockquote", "tr", "td", "th", "dl", "dt", "dd", "body", "center"}
SKIP_CLASS = re.compile(r"(?:^|[\s_-])(nav|navbar|menu|sidebar|footer|breadcrumb|cookie|comment|comments|share|social|"
                        r"related|toc|advert|promo|newsletter|subscribe)(?:$|[\s_-])", re.I)


class HtmlProse(html.parser.HTMLParser):
    """Collect text chunks with the kind of the block they sit in."""

    def __init__(self):
        super().__init__()
        self.chunks = []        # (kind, text, link_chars, in_article)
        self.stack = []         # (tag, skip)
        self.buf = []
        self.link_chars = 0
        self.in_a = 0
        self.kind = "div"
        self.article = 0
        self.br_run = 0

    def skipping(self):
        return any(t[1] for t in self.stack)

    def flush(self):
        text = re.sub(r"\s+", " ", "".join(self.buf)).strip()
        if text:
            self.chunks.append((self.kind, text, self.link_chars, bool(self.article)))
        self.buf = []
        self.link_chars = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "br":
            self.br_run += 1
            if self.br_run >= 2 and not self.skipping():
                self.flush()
            elif not self.skipping():
                self.buf.append(" ")
            return
        if tag in VOID:
            return
        cls = " ".join(filter(None, [a.get("class"), a.get("id")]))
        skip = tag in SKIP_TAGS or bool(cls and SKIP_CLASS.search(cls)) or a.get("aria-hidden") == "true"
        if tag == "table":
            # Old essay pages (paulgraham.com) lay out the whole text in a table with border="0".
            # A table that draws borders, or has a data class, holds data, so it is dropped.
            border = (a.get("border") or "0").strip()
            skip = skip or border not in ("0", "") or bool(re.search(r"table|data|grid", cls or "", re.I))
        if not self.skipping() and tag in BLOCK:
            self.flush()
            self.kind = tag if tag.startswith("h") or tag in ("li", "p", "blockquote") else "div"
        counted = tag == "article" and not self.skipping()
        self.stack.append((tag, skip, counted))
        self.article += counted
        if tag == "a" and not self.skipping():
            self.in_a += 1

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                self.article -= sum(1 for t in self.stack[i:] if t[2])
                del self.stack[i:]
                if tag == "a" and self.in_a:
                    self.in_a -= 1
                break
        if tag in BLOCK and not self.skipping():
            self.flush()
            self.kind = "div"
        self.br_run = 0

    def handle_data(self, data):
        if self.skipping():
            return
        if data.strip():
            self.br_run = 0
        self.buf.append(data)
        if self.in_a:
            self.link_chars += len(data.strip())


def prose_ok(kind, text, link_chars, keep_lists):
    words = measure.count_words(text)
    if kind.startswith("h"):
        return False
    if kind == "li" and not keep_lists:
        return False
    if link_chars and link_chars / max(1, len(text)) > 0.5 and len(text) < 300:
        return False  # a list of links
    if kind == "li":
        return words >= 4
    return words >= 8 and bool(re.search(r"[.!?]", text))


def html_prose(page, keep_lists=False):
    p = HtmlProse()
    p.feed(page)
    p.flush()
    chosen = [c for c in p.chunks if c[3]] or p.chunks
    cand = [c for c in chosen if prose_ok(c[0], c[1], c[2], keep_lists)]
    if sum(measure.count_words(c[1]) for c in cand) < MIN_WORDS and chosen is not p.chunks:
        cand = [c for c in p.chunks if prose_ok(c[0], c[1], c[2], keep_lists)]
    return [c[1] for c in cand]


def markdown_prose(text, keep_lists=False):
    text = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"^\[[^\]]+\]:\s+\S+.*$", "", text, flags=re.M)  # link reference lines
    out = []
    for kind, body in measure.blocks(text):
        if kind not in ("para", "list"):
            continue
        if kind == "list" and not keep_lists:
            continue
        body = measure.clean_inline(body)
        words = measure.count_words(body)
        if kind == "list":
            if words >= 4:
                out.append(body)
        elif words >= 8 and re.search(r"[.!?]", body):
            out.append(body)
    return out


def rst_inline(s):
    s = re.sub(r":[\w:+.-]+:`~?([^`<]*?)(?:\s*<[^>]*>)?`", r"\1", s)   # :func:`os.path.join`
    s = re.sub(r"`([^`<]+?)\s*<[^>]*>`_{1,2}", r"\1", s)              # `text <url>`_
    s = re.sub(r"`([^`]+)`_{1,2}", r"\1", s)
    s = re.sub(r"``([^`]+)``", r"\1", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"\1", s)
    s = re.sub(r"(?<![\w*])\*([^*\s][^*]*)\*(?![\w*])", r"\1", s)
    s = re.sub(r"\|[\w-]+\|", "", s)
    return re.sub(r"\s+", " ", s).strip()


def rst_prose(text, keep_lists=False):
    lines = text.replace("\t", "    ").splitlines()
    paras, cur = [], []
    skip_indent = False   # inside a directive or a literal block
    underline = re.compile(r"^([=\-~^\"#*+`:.'_])\1{2,}\s*$")

    def flush():
        if cur:
            paras.append(" ".join(l.strip() for l in cur))
            cur.clear()

    for line in lines:
        if skip_indent:
            if not line.strip() or line.startswith(" "):
                continue
            skip_indent = False
        if line.startswith(".. "):
            flush()
            skip_indent = True
            continue
        if not line.strip():
            flush()
            continue
        if underline.match(line):
            if cur:
                cur.pop()   # the heading text above the underline
            continue
        if line.startswith(" ") and not cur:
            continue        # an indented block after a blank line: quote or code
        if line.startswith(">>>") or line.startswith("..."):
            flush()
            skip_indent = True
            continue
        if re.match(r"^\s*(?:[-*+]|\d+\.|#\.)\s+", line):
            flush()
            cur.append(re.sub(r"^\s*(?:[-*+]|\d+\.|#\.)\s+", "", line))
            if keep_lists:
                pass
            else:
                cur.clear()
                skip_indent = False
            continue
        cur.append(line)
        if line.rstrip().endswith("::"):
            cur[-1] = line.rstrip()[:-2]
            flush()
            skip_indent = True
    flush()
    out = []
    for p in paras:
        p = rst_inline(p)
        if measure.count_words(p) >= 8 and re.search(r"[.!?]", p):
            out.append(p)
    return out


EMAIL_CUT = re.compile(
    r"^(?:-{2,}\s*(?:Original Message|Forwarded|Reply Message)|-{3}$|diff --git|-- ?$|_{5,}|"
    r"On .{5,120}wrote:\s*$|From:\s|Sent:\s|-----BEGIN PGP SIGNATURE|\S.* wrote:\s*$)", re.I)
EMAIL_DROP = re.compile(
    r"^(?:>|Signed-off-by:|Reviewed-by:|Acked-by:|Tested-by:|Reported-by:|Suggested-by:|Cc:|Link:|Fixes:|"
    r"Hash:|-----BEGIN PGP|To:|Subject:|Date:|Message-ID:|[-=_*]{4,}\s*$|.*\S {3,}\S)", re.I)


def email_prose(body):
    lines = body.replace("\r", "").split("\n")
    kept = []
    for line in lines:
        if EMAIL_CUT.match(line) and any(k.strip() for k in kept):
            break
        if EMAIL_DROP.match(line):
            continue
        if line.startswith((" ", "\t")) and line.strip():
            kept.append("")        # indented lines are code or lists, so they end the paragraph
            continue
        kept.append(line.rstrip())
    paras, cur = [], []
    for line in kept + [""]:
        if line.strip():
            cur.append(line.strip())
        elif cur:
            paras.append(" ".join(cur))
            cur = []
    out = []
    for p in paras:
        if re.search(r"https?://\S+$", p) and measure.count_words(p) < 12:
            continue
        if measure.count_words(p) >= 8 and re.search(r"[.!?]", p):
            out.append(p)
    return out


def cut_paragraphs(paras, lo=MIN_WORDS, hi=MAX_WORDS):
    """Whole paragraphs, lo to hi words, taken from the middle of a long text.

    The middle is used on purpose: the opening of an essay has its own style, and the
    samples should show the body.
    """
    wc = [measure.count_words(p) for p in paras]
    total = sum(wc)
    if total < lo:
        return None
    if total <= hi:
        return list(paras)
    centre = total / 2
    before = [sum(wc[:i]) for i in range(len(paras))]
    order = sorted(range(len(paras)), key=lambda i: abs(before[i] - (total - hi) / 2))
    for i in order:
        acc, take = 0, []
        for j in range(i, len(paras)):
            if acc + wc[j] > hi:
                break
            acc += wc[j]
            take.append(paras[j])
        if acc >= lo:
            return take
    return None


def content_words(text):
    return {w for w in re.findall(r"[a-z]{4,}", text.lower()) if w not in STOP_WORDS}


def topic_overlap(topic, text):
    tw = content_words(topic)
    if not tw:
        return 0.0
    return len(tw & content_words(text)) / len(tw)


AUTO_RELEASE_LINE = re.compile(r"^\s*[*-]\s+.+\s+by\s+@[\w-]+\s+in\s+https://github\.com/\S+/pull/\d+", re.I)


def is_auto_release(body):
    """The automatic list of pull request titles. A person did not write it."""
    if re.search(r"^#+\s*What'?s Changed", body, re.I | re.M) or "**Full Changelog**" in body:
        return True
    lines = [l for l in body.splitlines() if l.strip()]
    if not lines:
        return True
    return sum(1 for l in lines if AUTO_RELEASE_LINE.match(l)) / len(lines) > 0.4


# ------------------------------------------------------------ candidate kinds

def now_iso():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def make_sample(paras, url, kind, date, detail, per_type):
    cut = cut_paragraphs(paras)
    if cut is None:
        return None
    text = "\n\n".join(cut)
    return {"text": text, "url": url, "proof_kind": kind, "proved_date": str(parse_date(date)),
            "proof_detail": detail, "fetched_at": now_iso(), "word_count": measure.count_words(text)}


def cand_wayback(c, f, opts):
    q = urllib.parse.urlencode({"url": c["url"], "to": "20221129235959", "filter": "statuscode:200",
                                "fl": "timestamp,original", "limit": "-1"})
    rows = f.text("https://web.archive.org/cdx/search/cdx?" + q).strip().splitlines()
    m = re.match(r"^(\d{14}) (\S+)$", rows[-1]) if rows else None
    if not m:
        raise Fail("no capture before the cutoff")
    stamp, original = m.groups()
    page = f.text("https://web.archive.org/web/%sid_/%s" % (stamp, original))
    s = make_sample(html_prose(page, opts["keep_lists"]), "https://web.archive.org/web/%s/%s" % (stamp, original),
                    "internet-archive-capture", stamp, "CDX capture " + stamp, opts)
    return [s] if s else []


def cand_github_file(c, f, opts):
    q = urllib.parse.urlencode({"path": c["path"], "until": "2022-11-29T23:59:59Z", "per_page": "1"})
    data = json.loads(f.text("https://api.github.com/repos/%s/commits?%s" % (c["repo"], q)))
    if not data:
        raise Fail("no commit before the cutoff")
    sha = data[0]["sha"]
    date = data[0]["commit"]["committer"]["date"]
    raw = f.text("https://raw.githubusercontent.com/%s/%s/%s" % (c["repo"], sha, c["path"]))
    paras = rst_prose(raw, opts["keep_lists"]) if c.get("format") == "rst" else markdown_prose(raw, opts["keep_lists"])
    url = "https://raw.githubusercontent.com/%s/%s/%s" % (c["repo"], sha, c["path"])
    s = make_sample(paras, url, "github-commit-date", date, "commit " + sha, opts)
    return [s] if s else []


def cand_github_releases(c, f, opts):
    data = json.loads(f.text("https://api.github.com/repos/%s/releases?per_page=100&page=%d" % (c["repo"], c.get("page", 1))))
    out = []
    for rel in data:
        if rel.get("draft") or rel.get("prerelease") or not rel.get("published_at"):
            continue
        if not proof_ok("release-published-at", rel["published_at"]):
            continue
        body = rel.get("body") or ""
        if is_auto_release(body):
            continue
        s = make_sample(markdown_prose(body, True), rel["html_url"], "release-published-at",
                        rel["published_at"], "release " + rel["tag_name"], opts)
        if s:
            out.append(s)
        if len(out) >= opts["per_candidate"]:
            break
    return out


def atom_entries(xml):
    for m in re.finditer(r"<entry>(.*?)</entry>", xml, re.S):
        e = m.group(1)
        title = re.search(r"<title[^>]*>(.*?)</title>", e, re.S)
        upd = re.search(r"<updated>(.*?)</updated>", e)
        link = re.search(r'<link\s+href="([^"]+)"', e)
        pre = re.search(r"<pre[^>]*>(.*?)</pre>", e, re.S)
        if title and upd and link and pre:
            yield html.unescape(title.group(1)), upd.group(1), link.group(1), html.unescape(re.sub(r"<[^>]+>", "", pre.group(1)))


def cand_lore_atom(c, f, opts):
    q = urllib.parse.urlencode({"q": c["query"], "x": "A"})
    xml = f.text("https://lore.kernel.org/all/?" + q, max_bytes=4_000_000)
    out = []
    for title, updated, link, body in atom_entries(xml):
        if title.lower().startswith("re:") or not proof_ok("api-date-field", updated):
            continue
        s = make_sample(email_prose(body), link, "api-date-field", updated, "Atom updated field", opts)
        if s:
            out.append(s)
        if len(out) >= opts["per_candidate"]:
            break
    return out


def cand_enron(c, f, opts):
    # Fetcher.get already unzips a gzip body, so the bytes are the tar stream.
    data = f.get(c["url"], headers={"Range": "bytes=0-%d" % c["bytes"]}, max_bytes=c["bytes"] + 10)
    out = []
    try:
        tar = tarfile.open(fileobj=io.BytesIO(data), mode="r:")
        for member in tar:
            if not member.isfile() or "/sent" in member.name or "/_sent" in member.name:
                continue
            msg = email.message_from_bytes(tar.extractfile(member).read())
            date = msg.get("Date")
            body = msg.get_payload()
            if not date or not isinstance(body, str) or not proof_ok("message-date-header", _safe_date(date)):
                continue
            s = make_sample(email_prose(body), c["url"] + "#" + member.name, "message-date-header", _safe_date(date),
                            "Date header: " + date, opts)
            if s:
                out.append(s)
            if len(out) >= opts["per_candidate"] + 4:   # a pool, so topic choice has a spread
                break
    except (tarfile.ReadError, EOFError):
        pass    # the range stops in the middle of a member, which is expected
    return out


def _safe_date(v):
    try:
        return str(parse_date(v))
    except ValueError:
        return ""


def cand_debian(c, f, opts):
    out = []
    for n in c["messages"]:
        try:
            page = f.text("https://lists.debian.org/%s/%d/msg%05d.html" % (c["list"], c["year"], n))
        except Fail:
            continue
        d = re.search(r"<li><em>Date</em>:\s*(.*?)</li>", page)
        body = re.search(r"<!--X-Body-of-Message-->(.*?)<!--X-Body-of-Message-End-->", page, re.S)
        if not d or not body:
            continue
        date = _safe_date(html.unescape(d.group(1)))
        if not proof_ok("message-date-header", date):
            continue
        text = html.unescape(re.sub(r"<[^>]+>", "", body.group(1)))
        s = make_sample(email_prose(text), "https://lists.debian.org/%s/%d/msg%05d.html" % (c["list"], c["year"], n),
                        "message-date-header", date, "Date header: " + html.unescape(d.group(1)), opts)
        if s:
            out.append(s)
            if len(out) >= opts["per_candidate"]:
                break
    return out


def cand_doj(c, f, opts):
    q = urllib.parse.urlencode({"pagesize": c["pagesize"], "page": c["page"]})
    data = json.loads(f.text("https://www.justice.gov/api/v1/press_releases.json?" + q))
    out = []
    for item in data.get("results", []):
        date = item.get("date")
        if not date or not proof_ok("api-date-field", date):
            continue
        s = make_sample(html_prose(item.get("body", ""), False), item.get("url", "https://www.justice.gov"),
                        "api-date-field", date, "press release API field 'date'", opts)
        if s:
            out.append(s)
        if len(out) >= opts["per_candidate"]:
            break
    return out


KINDS = {"wayback": cand_wayback, "github_file": cand_github_file, "github_releases": cand_github_releases,
         "lore_atom": cand_lore_atom, "enron_range": cand_enron, "debian_list": cand_debian, "doj_api": cand_doj}


# ------------------------------------------------------------------- fetch

def load_table(path=None):
    with open(path or os.path.join(HERE, "sources.json"), encoding="utf-8") as fh:
        return json.load(fh)


def resolve_type(table, name):
    key = re.sub(r"[\s_]+", " ", name.strip().lower())
    key = table["aliases"].get(key, key.replace(" ", "-"))
    key = table["aliases"].get(key, key)
    return key if key in table["types"] else None


def gather(rec, f, want, per_candidate_default=1, log=None):
    """Run candidates in table order until want samples are held or the budget ends."""
    opts = {"keep_lists": rec.get("keep_lists", False),
            "per_candidate": rec.get("max_per_candidate", per_candidate_default)}
    kept = []
    seen = set()
    for c in rec["candidates"]:
        if len(kept) >= want:
            break
        try:
            found = KINDS[c["kind"]](c, f, opts)
        except Stop as e:
            if log:
                log("stop: %s" % e)
            break
        except (Fail, ValueError, KeyError, json.JSONDecodeError, zlib.error) as e:
            if log:
                log("skip %s: %s" % (c["id"], e))
            continue
        for s in found:
            if s["url"] in seen or not proof_ok(s["proof_kind"], s["proved_date"]):
                continue
            if not (MIN_WORDS <= s["word_count"] <= MAX_WORDS):
                continue
            seen.add(s["url"])
            s["candidate"] = c["id"]
            kept.append(s)
        if log:
            log("%s: %d sample(s), %d request(s) used" % (c["id"], len(found), f.used))
    return kept


def choose(kept, topic, count):
    if topic:
        kept = sorted(kept, key=lambda s: topic_overlap(topic, s["text"]))   # least overlap first
    return kept[:count]


def write_cache(dirpath, chosen):
    os.makedirs(dirpath, exist_ok=True)
    meta = []
    named = []
    for i, s in enumerate(chosen, 1):
        fn = "sample-%d.txt" % i
        with open(os.path.join(dirpath, fn), "w", encoding="utf-8") as fh:
            fh.write(s["text"] + "\n")
        named.append((fn, s["text"]))
        meta.append({"file": fn, "url": s["url"], "proof_kind": s["proof_kind"], "proved_date": s["proved_date"],
                     "proof_detail": s["proof_detail"], "fetched_at": s["fetched_at"], "word_count": s["word_count"]})
    with open(os.path.join(dirpath, "sources.json"), "w", encoding="utf-8") as fh:
        json.dump({"cutoff": str(CUTOFF), "samples": meta}, fh, indent=1)
    with open(os.path.join(dirpath, "profile.json"), "w", encoding="utf-8") as fh:
        json.dump(measure.build_profile(named), fh, indent=1)


def cached(dirpath):
    """True when the folder holds a whole cache. A run that stopped while it wrote leaves a cut-off JSON file."""
    if not os.path.isfile(os.path.join(dirpath, "sample-1.txt")):
        return False
    try:
        for name in ("sources.json", "profile.json"):
            with open(os.path.join(dirpath, name), encoding="utf-8") as fh:
                json.load(fh)
    except (OSError, ValueError):
        return False
    return True


def cmd_list(table):
    for name, rec in table["types"].items():
        als = sorted(a for a, t in table["aliases"].items() if t == name)
        print("%s (%d candidate sources; also: %s)" % (name, len(rec["candidates"]), ", ".join(als) or "none"))
    return 0


def cmd_fetch(table, args, fetcher=None):
    key = resolve_type(table, args.type)
    if key is None:
        print("No source exists for this type: %s" % args.type)
        return 3
    dirpath = os.path.join(os.path.expanduser(args.cache), key)
    if cached(dirpath):
        print(dirpath)
        return 0
    f = fetcher or Fetcher()
    want = args.count if not args.topic else args.count + 2
    log = lambda m: print(m, file=sys.stderr)
    kept = gather(table["types"][key], f, want, log=log)
    chosen = choose(kept, args.topic, args.count)
    if len(chosen) < 2:
        print("Fewer than 2 samples for %s: %d kept after %d request(s)." % (key, len(chosen), f.used))
        return 4
    write_cache(dirpath, chosen)
    print(dirpath)
    return 0


def main(argv=None, fetcher=None, table=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    p = sub.add_parser("fetch")
    p.add_argument("type")
    p.add_argument("--cache", default=DEFAULT_CACHE)
    p.add_argument("--topic", default="")
    p.add_argument("--count", type=int, default=3)
    args = ap.parse_args(argv)
    table = table or load_table()
    if args.cmd == "list":
        return cmd_list(table)
    return cmd_fetch(table, args, fetcher)


if __name__ == "__main__":
    sys.exit(main())
