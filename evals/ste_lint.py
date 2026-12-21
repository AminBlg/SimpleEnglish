#!/usr/bin/env python3
"""Deterministic ASD-STE100 violation counter for benchmark runs.

Counts mechanical violations that a regex can catch: sentence length,
contractions, banned modals, perfect tenses, "-ing" clauses, semicolons,
em-dashes, Latin abbreviations, slop words, trailing conditions, synonym
rotation.

Known ceiling: this is a regex pass, not a grammar parser. It undercounts
(no passive-voice detection, no part-of-speech checks) and it can miscount
sentence bounds in unusual markdown. Numbers from this tool are comparable
between two texts run through the same version; they are not a compliance
verdict. No tool can guarantee STE compliance.

The rules are for English. A sentence whose words are mostly in another
script, such as Korean or Chinese, is skipped and counted in
skipped_sentences.

Usage:
  python3 ste_lint.py --type procedural file.md
  cat text.md | python3 ste_lint.py --type descriptive -
  python3 ste_lint.py --self-test
"""
import json
import pathlib
import re
import sys
import unicodedata
from collections import Counter

BANNED_MODALS = re.compile(r"\b(should|would|may|might|could)\b", re.I)
PERFECT = re.compile(r"\b(has|have|had)\s+been\b|\b(has|have)\s+\w+ed\b", re.I)
# Both the ASCII apostrophe (') and the typographic one (U+2019) mark a
# contraction. Editors and input methods emit U+2019 by default; treating it as
# a plain character let "shouldn't" slip through uncounted (issue #46).
_APOS = r"['\u2019]"
CONTRACTION = re.compile(
    r"\b\w+(n" + _APOS + r"t|" + _APOS + r"ll|" + _APOS + r"re|" + _APOS + r"ve|" + _APOS + r"d)\b"
    r"|\bit" + _APOS + r"s\b|\byou" + _APOS + r"re\b",
    re.I,
)
ING_CLAUSE = re.compile(r",\s*(mak|allow|enabl|ensur|highlight|creat|provid|offer|help|reduc|improv|lead|caus|result)ing\b", re.I)
LATIN = re.compile(r"\b(e\.g\.|i\.e\.|etc\.?)(?=[\s,)]|$)", re.I)
SLOP_CORE = re.compile(
    r"\b(simply|seamlessly|effortlessly|robust|leverag\w*|utiliz\w*|"
    r"comprehensive|powerful|blazingly|streamlin\w*|facilitat\w*|"
    r"performant|plethora|myriad|delve|crucial|pivotal)\b", re.I)
SLOP_TSV = pathlib.Path(__file__).resolve().parent / "slop.tsv"


def slop_pattern():
    """Union of the measured core list and evals/slop.tsv (term, count, swap).

    The TSV is the 69-term LLM-tell lexicon: words named by 8 or more of 122
    published ban lists. Falls back to the core list when the file is absent.
    """
    terms = []
    if SLOP_TSV.exists():
        for line in SLOP_TSV.read_text(encoding="utf-8").splitlines():
            term = line.split("\t")[0].strip().lower()
            if term:
                terms.append(re.escape(term).replace(r"\ ", r"\s+") + r"\w*")
    if not terms:
        return SLOP_CORE
    return re.compile(SLOP_CORE.pattern[:-len(r")\b")] + "|" + "|".join(terms) + r")\b", re.I)


SLOP = slop_pattern()
# Linear scan; lint() checks ">= 4 chars before the match" instead of the old
# prefix pattern, whose backtracking was quadratic on long sentences
# (a punctuation-free 8,000-word input took ~7s; now sub-millisecond).
TRAILING_COND = re.compile(r"\s(if|when)\s", re.I)
# A short lead-in before "if" or "when" keeps the condition first: "First,
# if ...", "For example, when ...", "On Postgres 12+, if ...", "Even when ...".
# A comma lead-in must start with one of these words, because "Run the tests,
# if the build passes." is the trailing condition that the rule exists for.
# The idea comes from PR #60 by mubarak-j, which accepted any short comma
# phrase and so let that sentence pass.
LEAD_IN = re.compile(
    r"^(?:(?:first|second|third|fourth|next|then|finally|also|again|now|here|"
    r"however|otherwise|instead|similarly|likewise|for example|for instance|"
    r"step \d+),"
    r"|(?:in|on|at|with|without|during|after|before|under|by|from|since|until)(?:\s+[^\s,]+){0,2},"
    r"|(?:even|only|but|and|or|so|then|also|just)(?:\s+(?:even|only|then))?)$",
    re.I,
)


def trailing_condition(s):
    """True when an if or when clause comes after the main clause of s."""
    if re.match(r"^(if|when)\b", s, re.I):
        return False
    condition_end = -1
    for m in TRAILING_COND.finditer(s):
        # A second "if" inside a leading condition ("First, if A or if B,
        # ...") belongs to that condition, which ends at its comma.
        if m.start() < condition_end:
            continue
        # The whitespace before "if" may be a newline (a wrapped sentence), but
        # the 4-char prefix must sit on the same line as that whitespace. A
        # heading, a blank line, then "If ..." is condition-first, not trailing.
        line_start = s.rfind("\n", 0, m.start()) + 1
        prefix = s[line_start:m.start()].strip().lstrip("*_>#- ").strip()
        if m.start() - line_start >= 4 and not LEAD_IN.match(prefix):
            return True
        # A leading condition: a later "if" or "when" after its comma can still trail.
        condition_end = s.find(",", m.end())
        if condition_end == -1:
            return False
    return False
DASH = re.compile(r"—|(?<!\d)–(?!\d)|(?<= )--(?= )|(?<=[^\s\d]{2}) - (?=[^\s\d]{2})")
ROTATION_SETS = [
    ("check-verify", re.compile(r"\b(check|verify|confirm|validate|ensure)\w*\b", re.I)),
    ("config-settings", re.compile(r"\b(config|configuration|settings)\b", re.I)),
]
LIMITS = {"procedural": 20, "descriptive": 25}
FENCED_CODE = re.compile(
    r"```.*?```"
    r"|^ {0,3}(?P<tilde>~{3,})(?!~)[^\r\n]*(?:\r?\n|\Z)"
    r".*?(?:^ {0,3}(?P=tilde)~*[ \t]*(?=\r?$)|\Z)",
    re.M | re.S,
)


# What may stand before a fence on its line: indentation, list markers and quote markers.
FENCE_PREFIX = re.compile(r"^\s*(?:(?:[-*+]|\d+[.)]|>)\s*)*$")


def strip_fenced_code(text: str) -> str:
    """Remove fenced code and keep its line breaks, so line numbers stay right."""
    def replace(match: re.Match[str]) -> str:
        # Three backticks after text on the same line are not a fence. The old
        # single space keeps such a span inside its sentence. An indented
        # fence in a list item has only spaces before it and is a fence.
        line_start = text.rfind("\n", 0, match.start()) + 1
        if not FENCE_PREFIX.match(text[line_start:match.start()]):
            return " "
        return " " + re.sub(r"[^\r\n]+", "", match[0])

    return FENCED_CODE.sub(replace, text)


def strip_links(text):
    """A link target is a file name or a path, so it is exempt like code. The link text is still linted."""
    text = re.sub(r"!?\[\[[^\]\n]+\]\]", " LINK ", text)  # Obsidian wiki link or embed
    return re.sub(r"(!?\[[^\]\n]*\])\([^)\n]+\)", r"\1", text)  # Markdown link: keep the text


def strip_code(text):
    text = strip_fenced_code(text)
    text = re.sub(r"`[^`\n]+`", " CODESPAN ", text)  # one word per Rule 8.6
    text = re.sub(r"^#+(?:[ \t\r].*)?$", " ", text, flags=re.M)  # headings exempt (titles, 8.6)
    text = strip_links(text)
    text = re.sub(r"https?://\S+", " URL ", text)
    # [ \t], not \s: \s also matches a newline, and a match that takes the
    # line break with it moves every later line number up.
    text = re.sub(r"^[ \t]*\|[ \t:|-]+\|[ \t\r]*$", " ", text, flags=re.M)  # table separator rows
    text = re.sub(r"^[ \t]*\|(.*)\|[ \t\r]*$", lambda m: ". ".join(c.strip() for c in m.group(1).split("|") if c.strip()) + ". ", text, flags=re.M)  # each cell is its own unit, still linted
    return text


# Quotes, brackets and a tag end may stand between the end mark of a sentence and
# the space after it. A lowercase word after them continues the sentence, as in
# "the tools (grep, sed, etc.) and". A blank line before that word still splits.
CLOSING_MARKS = r"""(?:["')\]>]+(?!\s[a-z]))?"""

# Sentence bounds for the script check: the split of sentences() without the
# colon, plus the CJK full stops, which take no space after them. A colon often
# ends a label such as "- 2026-09-15 — #12:", which has no letters to judge.
SEGMENT_BREAK = re.compile(rf"(\n|(?<=[.!?]){CLOSING_MARKS}[ \t]+|(?<=[。！？]))")
PLACEHOLDER = re.compile(r"\b(CODESPAN|URL)\b")


def is_latin_word(word):
    return all("LATIN" in unicodedata.name(c, "") for c in word if c.isalpha())


def skip_non_latin(body):
    """Blank each sentence whose words are mostly not in the Latin script.

    A word with any letter from another script counts as non-Latin, so a
    Korean particle on an English term (`range를`) marks the word as Korean.
    The blank is spaces of the same length, so offsets and line numbers stay
    the same. Returns the new body and the count of skipped sentences.
    """
    parts = SEGMENT_BREAK.split(body)
    skipped = 0
    for i in range(0, len(parts), 2):
        words = [w for w in PLACEHOLDER.sub(" ", parts[i]).split() if any(c.isalpha() for c in w)]
        other = sum(1 for w in words if not is_latin_word(w))
        if other > len(words) - other:
            parts[i] = " " * len(parts[i])
            skipped += 1
    return "".join(parts), skipped


def sentences(text):
    # Append ". " to each item so items become their own sentence units instead of merging.
    text = re.sub(r"^\s*([-*]|\d+\.)\s+(.*?)([.!?:])?\s*$", lambda m: m.group(2) + (m.group(3) or ".") + " ", text, flags=re.M)
    parts = re.split(rf"(?<=[.!?:]){CLOSING_MARKS}\s+", text)
    return [p.strip() for p in parts if len(p.strip().split()) >= 2]


def lint_detail(text, text_type):
    """Every hit lint() counts, with its matched text and line number.

    strip_code() keeps every original newline (it blanks or rewrites text in
    place, never deletes a line), and skip_non_latin() blanks in place too,
    so a line number counted in the stripped body is the same line number in
    the caller's original text. Locating a
    whole sentence uses its start offset in body, found once per sentence
    with str.find(), which is safe here because sentences() never returns
    the same sentence text twice for two different source positions in a
    single lint pass (each split fragment keeps its surrounding words).
    """
    body = skip_non_latin(strip_code(text))[0]
    limit = LIMITS[text_type]
    hits = []

    def add(category, m, snippet=None):
        line = body.count("\n", 0, m.start()) + 1
        hits.append({"category": category, "text": (snippet or m.group(0)).strip(), "line": line})

    def locate(sentence, search_from):
        """The sentence's start offset in body, at or after search_from.

        sentences() adds a full stop to a list item that has none, so the
        item text is searched without it when the full text is not found.
        """
        for probe in (sentence, sentence.rstrip(".")):
            start = body.find(probe, search_from) if probe else -1
            if start != -1:
                return start
        return search_from

    def add_sentence(category, sentence, start):
        line = body.count("\n", 0, start) + 1
        text_out = sentence if len(sentence) <= 80 else sentence[:80] + "…"
        hits.append({"category": category, "text": text_out, "line": line})

    pos = 0
    for s in sentences(body):
        pos = locate(s, pos)
        n = len(s.split())
        if n > limit:
            add_sentence("sentence_over_limit", s, pos)
        if trailing_condition(s):
            add_sentence("trailing_condition", s, pos)
        pos += max(len(s), 1)

    for m in CONTRACTION.finditer(body):
        add("contraction", m)
    for m in BANNED_MODALS.finditer(body):
        add("banned_modal", m)
    for m in PERFECT.finditer(body):
        add("perfect_tense", m)
    for m in ING_CLAUSE.finditer(body):
        add("ing_clause", m)
    for m in re.finditer(";", body):
        add("semicolon", m)
    for m in DASH.finditer(body):
        add("em_dash", m)
    for m in LATIN.finditer(body):
        add("latin_abbrev", m)
    for m in SLOP.finditer(body):
        add("slop_word", m)
    for name, rx in ROTATION_SETS:
        seen = {}
        for m in rx.finditer(body):
            stem = m.group(1).lower().rstrip("s")
            seen.setdefault(stem, m)
        for m in list(seen.values())[1:]:
            add("synonym_rotation", m, f"{m.group(0)} ({name})")

    return sorted(hits, key=lambda h: h["line"])


def lint(text, text_type):
    body, skipped = skip_non_latin(strip_code(text))
    sents = sentences(body)
    limit = LIMITS[text_type]
    counts = {}
    lengths = [len(s.split()) for s in sents]
    counts["sentence_over_limit"] = sum(1 for n in lengths if n > limit)
    counts["contraction"] = len(CONTRACTION.findall(body))
    counts["banned_modal"] = len(BANNED_MODALS.findall(body))
    counts["perfect_tense"] = len([m for m in PERFECT.finditer(body)])
    counts["ing_clause"] = len(ING_CLAUSE.findall(body))
    counts["semicolon"] = body.count(";")
    counts["em_dash"] = len(DASH.findall(body))
    counts["latin_abbrev"] = len(LATIN.findall(body))
    counts["slop_word"] = len(SLOP.findall(body))
    counts["trailing_condition"] = sum(1 for s in sents if trailing_condition(s))
    rotation = 0
    for _, rx in ROTATION_SETS:
        stems = {m.group(1).lower().rstrip("s") for m in rx.finditer(body)}
        if len(stems) > 1:
            rotation += len(stems) - 1
    counts["synonym_rotation"] = rotation
    words = max(1, len(body.split()))
    total = sum(counts.values())
    return {
        "type": text_type,
        "words": words,
        "sentences": len(sents),
        "skipped_sentences": skipped,
        "mean_sentence_words": round(sum(lengths) / max(1, len(lengths)), 1),
        "longest_sentence_words": max(lengths, default=0),
        "violations": counts,
        "violations_total": total,
        "violations_per_100w": round(100.0 * total / words, 2),
    }


SLOP_FIXTURE = """Leveraging our robust retry mechanism, failed uploads are automatically
reattempted, ensuring data integrity is maintained throughout the entire process which has
been designed from the ground up to gracefully handle even the most challenging network
interruptions. You should verify your credentials; it's also worth checking the settings,
e.g. the timeout config. Contact support if the problem persists."""

CLEAN_FIXTURE = """The system retries a failed upload automatically. This process keeps the data correct.

If failures continue, make sure that your credentials are correct. If the problem continues, contact support."""

TABLE_FIXTURE = """\
| Column A | Column B | Column C |
|----------|----------|----------|
| Cell one that is very long and has many words | Cell two that is also quite long | Cell three |
| More data here in this cell | And more data here too | And even more here |
"""

LIST_FIXTURE = """\
The following items are available:

- First item without a period at the end of the line
- Second item without a period at the end of the line
- Third item without a period at the end of the line

Following prose sentence.
"""

LABEL_LIST_FIXTURE = """\
**Helix owns:**

- Learner authentication and session management
- Identity verification and multi-factor authentication
- Privacy controls and consent management
"""

# Only the first three dashes must be flagged as logic junctions.
DASH_FIXTURE = """The deploy failed — the disk was full.
The upload failed -- the token expired.
The retry failed - the port was closed.
Do not use --force against production.
The window is 5 - 10 minutes.
The range is 5–10 minutes, over the 2024–2025 season.
Write x - y = z on the board.
Use the `--config sqlpipe.yaml` flag.
Remove the panel:
   -   Loosen the four bolts.
"""

# A dash inside a link target is part of a file name. Only the last line has a dash in prose.
LINK_FIXTURE = """Read [[Release Notes - Draft]] first.
Embed ![[Diagram - Shape.png]] here.
Open [the guide](docs/Setup - Linux.md) next.
The [notes - draft](notes.md) link fails.
"""

# The reproduction from issue #41: three hits, all on Korean sentences.
KOREAN_FIXTURE = """# 백업 점검

백업 작업은 매일 새벽에 돌고, 결과는 저장소의 점검 기록과 운영 문서에 함께 남으며, 실패하면 다음 날 아침에 담당자가 원인을 확인하고 다시 실행하는 절차를 따른다 — 이 절차는 지난달에 정했다.

복구 시험은 한 달에 한 번 한다; 결과는 같은 기록에 남긴다.
"""

# Line 1: a Korean sentence around English terms is skipped; the English one is not.
# Line 2: one Korean word does not make an English sentence Korean.
# Line 3: two Chinese sentences with no spaces after the full stops.
# Line 4: a label with no letters before the colon belongs to its Korean sentence.
MIXED_SCRIPT_FIXTURE = """`fs.cp`는 copy_file_range를 먼저 부른다; 그다음 결과를 본다. You should restart it.
Restart the 백업 service; then read the log.
这是一个没有空格的很长的中文句子，规则不适用于它。下一句也是中文。
- 2026-09-15 — #12: upstream 병합 충돌을 해결했다.
"""


BOLD = re.compile(r"\*\*[^*\n]+\*\*")
HEADER = re.compile(r"^#{1,6}\s", re.M)
BULLET = re.compile(r"^\s*([-*+]|\d+[.)])\s", re.M)


def reader_check(text):
    """What a reader sees in a chat reply.

    `sentences` counts list items and table rows as sentences, but it is a report, not a
    limit: the reply register sets no sentence cap, so it is not part of `visible_total`.
    """
    text = text.replace("\r\n", "\n")
    prose = strip_fenced_code(text)
    prose = re.sub(r"`[^`\n]+`", " CODESPAN ", prose)
    prose = strip_links(prose)
    prose_no_md = re.sub(r"^\s*(#{1,6}\s|[-*+]\s|\d+[.)]\s|\|)", "", prose, flags=re.M)
    prose_no_md = re.sub(r"^\s*[\s:|-]+$", "", prose_no_md, flags=re.M)  # table separator rows
    sents = [p for p in re.split(r"(?<=[.!?])[\"')\]]*\s+|\n+", prose_no_md) if len(p.strip().split()) >= 2]
    counts = {
        "sentences": len(sents),
        "em_dash": len(DASH.findall(prose)),
        "bold_spans": len(BOLD.findall(prose)),
        "headers": len(HEADER.findall(prose)),
        "bullets": len(BULLET.findall(prose)),
        "contraction": len(CONTRACTION.findall(prose)),
    }
    words = max(1, len(prose_no_md.split()))
    visible = counts["em_dash"] + counts["bold_spans"] + counts["headers"] + counts["bullets"]
    return {"type": "reply", "words": words, "counts": counts, "visible_total": visible}


REPLY_FIXTURE = """**Yes** — it is bad.

## Why
- Lag grows.
- Users wait.

Check it now. Then scale."""


def self_test():
    slop = lint(SLOP_FIXTURE, "procedural")
    clean = lint(CLEAN_FIXTURE, "procedural")
    dashes = lint(DASH_FIXTURE, "procedural")
    assert slop["violations"]["sentence_over_limit"] >= 1, slop
    assert slop["violations"]["banned_modal"] >= 1, slop
    assert slop["violations"]["contraction"] >= 1, slop
    assert slop["violations"]["perfect_tense"] >= 1, slop
    assert slop["violations"]["ing_clause"] >= 1, slop
    assert slop["violations"]["semicolon"] == 1, slop
    assert slop["violations"]["latin_abbrev"] >= 1, slop
    assert slop["violations"]["slop_word"] >= 2, slop
    assert slop["violations"]["trailing_condition"] >= 1, slop
    assert slop["violations"]["synonym_rotation"] >= 1, slop
    assert clean["violations_total"] == 0, clean
    assert lint("We delve into the landscape.", "descriptive")["violations"]["slop_word"] == 2
    assert dashes["violations"]["em_dash"] == 3, dashes
    assert lint(LINK_FIXTURE, "procedural")["violations"]["em_dash"] == 1, lint(LINK_FIXTURE, "procedural")
    assert reader_check(LINK_FIXTURE)["counts"]["em_dash"] == 1, reader_check(LINK_FIXTURE)
    r = reader_check(REPLY_FIXTURE)["counts"]
    assert (r["sentences"], r["em_dash"], r["bold_spans"], r["headers"], r["bullets"]) == (5, 1, 1, 1, 2), r
    assert reader_check("Yes. It is bad because lag grows. Scale now.")["visible_total"] == 0
    tricky = "He said \"stop now.\" Then (it broke.) All done.\n\n```\n# not a header\n**not bold**\n- not a bullet\n```\n"
    t = reader_check(tricky)["counts"]
    assert (t["sentences"], t["headers"], t["bold_spans"], t["bullets"]) == (3, 0, 0, 0), t
    cell = lint("| Column | Value |\n|---|---|\n| You should restart it | ok |\n", "descriptive")["violations"]
    assert cell["banned_modal"] == 1 and cell["sentence_over_limit"] == 0, cell
    assert sentences("- Loosen the bolts.\n- Then go on") == ["Loosen the bolts.", "Then go on."]
    tag = '<img src="demo.svg" alt="A laptop and a display at the same brightness.">'
    download = (tag + "\n\nYou can also download the app from the latest release page "
                "and then drag the app into the Applications folder.")
    result = lint(download, "descriptive")
    assert result["violations_total"] == 0, result
    assert lint_detail(download, "descriptive") == []
    assert sentences('He said "stop now." Then go on.') == ['He said "stop now.', "Then go on."]
    assert sentences("Wait (it broke.) Then go on.") == ["Wait (it broke.", "Then go on."]
    tools = "Use the tools (grep, sed, etc.) and then restart the server."
    assert sentences(tools) == [tools]
    assert "visible_total" in reader_check("Yes.") and "violations_total" in lint("Yes.", "descriptive")
    # Table rows and list items must not produce false sentence_over_limit hits.
    assert lint(TABLE_FIXTURE, "descriptive")["violations"]["sentence_over_limit"] == 0, \
        "table rows produced false sentence_over_limit"
    assert lint(LIST_FIXTURE, "descriptive")["violations"]["sentence_over_limit"] == 0, \
        "bullet list produced false sentence_over_limit"
    assert lint(LABEL_LIST_FIXTURE, "descriptive")["violations"]["sentence_over_limit"] == 0, \
        "bold label + list produced false sentence_over_limit"
    # A genuine long prose sentence must still flag.
    long_prose = "a " * 30  # 30 repetitions of the same word, one space each
    assert lint(long_prose, "descriptive")["violations"]["sentence_over_limit"] >= 1, \
        "genuine long sentence was not flagged"
    detail = lint_detail(SLOP_FIXTURE, "procedural")
    assert len(detail) == slop["violations_total"], (len(detail), slop["violations_total"])
    assert all(h["line"] >= 1 and h["text"] for h in detail), detail
    detail_counts = Counter(h["category"] for h in detail)
    assert detail_counts == {k: v for k, v in slop["violations"].items() if v}, (detail_counts, slop["violations"])
    tilde = "~~~sh\r\nshould; utilize\r\n~~~~\r\nYou should restart.\r\n"
    assert lint(tilde, "descriptive")["violations_total"] == 1
    assert lint_detail(tilde, "descriptive") == [
        {"category": "banned_modal", "text": "should", "line": 4},
    ]
    assert lint("~~~~sh\n~~~\nshould; utilize\n~~~~\n", "descriptive")["violations_total"] == 0
    assert lint("~~~sh\nshould; utilize", "descriptive")["violations_total"] == 0
    assert lint("~~~md\n```sh\nshould; utilize\n```\n~~~\n", "descriptive")["violations_total"] == 0
    assert lint("```md\n~~~sh\nshould; utilize\n```\n", "descriptive")["violations_total"] == 0
    assert reader_check("~~~md\n**bold** — hidden\n~~~\nPlain reply.")["visible_total"] == 0
    # Sentences in another script are skipped. English results do not change.
    assert slop["skipped_sentences"] == 0 and clean["skipped_sentences"] == 0, (slop, clean)
    korean = lint(KOREAN_FIXTURE, "descriptive")
    assert korean["violations_total"] == 0 and korean["skipped_sentences"] == 2, korean
    quoted = lint('그는 "백업 작업은 매일 새벽에 돌고 결과는 저장소에 남는다." You should restart it.', "descriptive")
    assert quoted["skipped_sentences"] == 1 and quoted["violations"]["banned_modal"] == 1, quoted
    mixed = lint(MIXED_SCRIPT_FIXTURE, "descriptive")
    assert mixed["skipped_sentences"] == 4, mixed
    assert {k: v for k, v in mixed["violations"].items() if v} == {"banned_modal": 1, "semicolon": 1}, mixed
    mixed_detail = [(h["category"], h["line"]) for h in lint_detail(MIXED_SCRIPT_FIXTURE, "descriptive")]
    assert mixed_detail == [("banned_modal", 1), ("semicolon", 2)], mixed_detail
    # Line numbers stay right after a fence, a table, a heading and a list item (issue #46).
    def where(t):
        return [(h["category"], h["line"]) for h in lint_detail(t, "descriptive")]
    assert where(tag + "\n\nRestart it if it fails.") == [("trailing_condition", 3)]
    assert where("# H\n\n```py\nx=1\ny=2\n```\n\nYou should restart.\n") == [("banned_modal", 8)]
    assert where("# Results\n\n\n| Step | Result |\n|---|---|\n| Build | Pass |\n\nThe build leverages the cache.\n") == [("slop_word", 8)]
    assert where("#\nYou should restart.\n") == [("banned_modal", 2)]
    assert where("Intro.\n\n- Restart it if it fails\n") == [("trailing_condition", 3)]
    # A table with CRLF line ends still splits into cells, and three backticks
    # inside a line stay part of the sentence.
    crlf = "| Step | Note |\r\n|---|---|\r\n| " + " ".join(["word"] * 14) + " | " + " ".join(["word"] * 14) + " |\r\n"
    assert lint(crlf, "descriptive")["violations"]["sentence_over_limit"] == 0, lint(crlf, "descriptive")
    assert lint("Restart the server with ```bash\nmake\n``` if the build fails.", "descriptive")["violations"]["trailing_condition"] == 1
    assert where("Steps:\n\n- ```sh\n  make\n  ```\n\nYou should restart.\n") == [("banned_modal", 7)]
    assert where("> ```sh\n> make\n> ```\n\nYou should restart.\n") == [("banned_modal", 5)]
    # A short lead-in keeps the condition first. A command before the comma does not.
    for first in ("First, if several queries arrive, the plugin makes one call.",
                  "Even when a search matches nothing, it returns the response.",
                  "For example, if the key is missing, the run ends.",
                  "On Postgres 12+, if the column is valid, this step is fast.",
                  "**Third, if indexes are not enough**, partition the table.",
                  "First, if the build fails or if the cache is cold, restart the worker."):
        assert lint(first, "descriptive")["violations"]["trailing_condition"] == 0, first
        assert not where(first), first
    for trailing in ("Run the tests, if the build passes.", "Restart the worker, if needed.",
                     "Data loss risk, if lag grows past the retention period.",
                     "The step fails if a monitor alerts.", "Overall, the step fails when the budget runs out.",
                     "Then restart the service, if it hangs.", "Also run the tests, if the build passes.",
                     "By default the service restarts, if it crashes.",
                     "On each node run the cleanup script, when the queue drains.",
                     "Even when the job fails, restart the service if it hangs.",
                     "First, if the build fails, run the tests again if the cache is cold.",
                     "But if the build fails, restart the worker if it hangs."):
        assert lint(trailing, "descriptive")["violations"]["trailing_condition"] == 1, trailing
        assert where(trailing) == [("trailing_condition", 1)], trailing
    # A typographic apostrophe (U+2019), the default from editors and input
    # methods, is the same contraction as a straight one (issue #46). Both
    # forms must count identically; a curly contraction must not slip through.
    curly = "You shouldn\u2019t restart it. I\u2019ll check why we\u2019re ready. It\u2019s fine."
    straight = "You shouldn't restart it. I'll check why we're ready. It's fine."
    c_curly = lint(curly, "descriptive")["violations"]["contraction"]
    c_straight = lint(straight, "descriptive")["violations"]["contraction"]
    assert c_curly == c_straight == 4, ("typographic contractions undercounted", c_curly, c_straight)
    print("self-test OK:", slop["violations_total"], "violations in slop fixture, 0 in clean")


USAGE = "usage: ste_lint.py [--type procedural|descriptive|reply] [--gate] (FILE|-) | --self-test"


def main():
    args = sys.argv[1:]
    if "--self-test" in args:
        self_test()
        return 0
    gate = "--gate" in args
    if gate:
        args.remove("--gate")
    text_type = "descriptive"
    if "--type" in args:
        i = args.index("--type")
        if i + 1 >= len(args):
            sys.exit("missing value after --type\n" + USAGE)
        text_type = args[i + 1]
        del args[i:i + 2]
    if text_type != "reply" and text_type not in LIMITS:
        sys.exit("unknown --type %r (expected procedural or descriptive)\n%s" % (text_type, USAGE))
    if len(args) != 1:
        sys.exit(USAGE)
    src = args[0]
    if src == "-":
        text = sys.stdin.read()
    else:
        try:
            with open(src, encoding="utf-8") as fh:
                text = fh.read()
        except OSError as err:
            sys.exit(str(err))
    report = reader_check(text) if text_type == "reply" else lint(text, text_type)
    print(json.dumps(report, indent=2))
    total = report["visible_total"] if text_type == "reply" else report["violations_total"]
    return 1 if gate and total else 0


if __name__ == "__main__":
    sys.exit(main())
