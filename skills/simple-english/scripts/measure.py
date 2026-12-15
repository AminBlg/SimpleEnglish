#!/usr/bin/env python3
"""Sentence-length numbers for a draft and for human samples.

  measure.py profile FILE...
  measure.py check DRAFT --profile PROFILE.json

Standard library only. samples.py and factdiff.py import split_sentences from here
so that all three scripts count sentences the same way.
"""
import argparse
import json
import math
import re
import sys

SHORT = 8   # a sentence is short when it has fewer words than this
LONG = 30   # a sentence is long when it has more words than this

# Words that end in a period without ending the sentence.
ABBREV = {
    "e.g", "i.e", "mr", "mrs", "ms", "dr", "vs", "etc", "prof", "sr", "jr", "st",
    "inc", "ltd", "cf", "al", "approx", "fig", "vol", "viz",
}

WORD_RE = re.compile(r"\w+(?:['’.\-]\w+)*")
HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$")
LIST_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+(.*)$")
FENCE_RE = re.compile(r"^\s*(```|~~~)")
TABLE_RE = re.compile(r"^\s*\|.*\|\s*$|^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)+\|?\s*$")
RULE_RE = re.compile(r"^\s*(?:([-*_])(?:\s*\1){2,}|=+)\s*$")


def count_words(text):
    return len(WORD_RE.findall(text))


def blocks(text):
    """Split text into (kind, text) blocks.

    kind is one of para, heading, list, code, table. Hard-wrapped lines of one
    paragraph are joined. A heading or list item is always its own block, because
    the spec counts it as its own unit.
    """
    out = []
    para = []
    code = None

    def flush():
        if para:
            out.append(("para", " ".join(s.strip() for s in para)))
            para.clear()

    for line in text.splitlines():
        if code is not None:
            code.append(line)
            if FENCE_RE.match(line) and line.strip().startswith(code[0].strip()[:3]) and len(code) > 1:
                out.append(("code", "\n".join(code)))
                code = None
            continue
        if FENCE_RE.match(line):
            flush()
            code = [line]
            continue
        if not line.strip():
            flush()
            continue
        if RULE_RE.match(line):
            flush()
            continue
        if TABLE_RE.match(line):
            flush()
            out.append(("table", line.strip()))
            continue
        m = HEADING_RE.match(line)
        if m:
            flush()
            out.append(("heading", m.group(1)))
            continue
        m = LIST_RE.match(line)
        if m:
            flush()
            out.append(("list", m.group(1)))
            continue
        if line.startswith(("    ", "\t")) and not para:
            # Indented code after a blank line. Continuation lines of a list item
            # are rare in drafts and would be wrongly kept here, which is harmless.
            out.append(("code", line))
            continue
        para.append(line)
    flush()
    if code:
        out.append(("code", "\n".join(code)))
    return out


def clean_inline(s):
    s = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", s)            # image keeps alt text
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)             # link target dropped
    s = re.sub(r"\[([^\]]*)\]\[[^\]]*\]", r"\1", s)            # reference link
    s = re.sub(r"<(https?://[^>]+)>", "", s)                   # bare link target
    s = re.sub(r"<[^>]+>", "", s)                              # inline html
    s = re.sub(r"`+([^`]*)`+", r"\1", s)                       # code span keeps content
    s = re.sub(r"(\*\*|__)(.+?)\1", r"\2", s)                  # bold
    s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"\1", s)
    s = re.sub(r"(?<![\w_])_(?!\s)(.+?)(?<!\s)_(?![\w_])", r"\1", s)
    s = re.sub(r"~~(.+?)~~", r"\1", s)
    return re.sub(r"[ \t]+", " ", s).strip()


def strip_markdown(text):
    """Return plain text. Each unit is a paragraph separated by a blank line."""
    units = []
    for kind, body in blocks(text):
        if kind in ("code", "table"):
            continue
        body = clean_inline(body)
        if kind in ("heading", "list") and count_words(body) < 3:
            continue
        if body:
            units.append(body)
    return "\n\n".join(units)


def _is_abbrev(token):
    t = token.lower().rstrip(".")
    if t in ABBREV:
        return True
    if re.fullmatch(r"[A-Z]", token.rstrip(".")):  # an initial such as "J."
        return True
    return bool(re.fullmatch(r"(?:[A-Za-z]\.){2,}[A-Za-z]?", token))  # e.g. "U.S."


def split_plain(para):
    """Split one paragraph of plain text into sentences."""
    sentences = []
    start = 0
    for m in re.finditer(r"[.!?]+[\"')\]”’]*(?=\s|$)", para):
        end = m.end()
        punct = m.group(0)
        if "." in punct and "!" not in punct and "?" not in punct:
            before = para[start:m.start() + 1].split()
            token = before[-1] if before else ""
            after = para[end:].lstrip()
            if token and _is_abbrev(token):
                # "etc." and "Dr." often end a sentence, but the spec says do not split.
                continue
            if after and after[0].islower():
                continue
            if re.fullmatch(r"\d+\.", token) and after and after[0].isdigit():
                continue
        s = para[start:end].strip()
        if s:
            sentences.append(s)
        start = end
    tail = para[start:].strip()
    if tail:
        sentences.append(tail)
    return sentences


def split_sentences(text, markdown=False):
    """Sentences of text. With markdown=True the text is stripped first.

    Without it, headings and list items are still their own units, and code and
    table blocks stay whole, so that factdiff can compare the raw text.
    """
    if markdown:
        text = strip_markdown(text)
        paras = [p for p in text.split("\n\n") if p.strip()]
        out = []
        for p in paras:
            out.extend(split_plain(p))
        return out
    out = []
    for kind, body in blocks(text):
        if kind in ("code", "table"):
            out.append(body)
        else:
            out.extend(split_plain(body))
    return out


def plain_sentences(text):
    """Sentences for counting: plain text from a sample file or a stripped draft."""
    out = []
    for p in re.split(r"\n\s*\n", text):
        p = " ".join(p.split())
        if p:
            out.extend(split_plain(p))
    return out


def percentile(sorted_vals, q):
    if not sorted_vals:
        return 0.0
    k = (len(sorted_vals) - 1) * q
    lo = math.floor(k)
    hi = math.ceil(k)
    if lo == hi:
        return float(sorted_vals[lo])
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (k - lo)


def stats(sentences):
    lens = [count_words(s) for s in sentences]
    lens = [n for n in lens if n > 0]
    n = len(lens)
    if n == 0:
        return {"sentences": 0}
    mean = sum(lens) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in lens) / n)  # population sd
    srt = sorted(lens)
    b = (sd - mean) / (sd + mean) if (sd + mean) else 0.0
    return {
        "sentences": n,
        "mean_words": round(mean, 2),
        "sd_words": round(sd, 2),
        "p10": round(percentile(srt, 0.10), 2),
        "p90": round(percentile(srt, 0.90), 2),
        "burstiness_B": round(b, 3),
        "share_under_8": round(sum(1 for x in lens if x < SHORT) / n, 3),
        "share_over_30": round(sum(1 for x in lens if x > LONG) / n, 3),
    }


def build_profile(named_texts):
    """named_texts: list of (name, text). Returns the profile dict."""
    per = []
    pooled = []
    for name, text in named_texts:
        sents = plain_sentences(text)
        pooled.extend(sents)
        d = {"file": name}
        d.update(stats(sents))
        per.append(d)
    return {"combined": stats(pooled), "samples": per}


def short_runs(sentences, min_run=3):
    runs = []
    cur = []
    for s in sentences:
        if 0 < count_words(s) < SHORT:
            cur.append(s)
        else:
            if len(cur) >= min_run:
                runs.append(cur)
            cur = []
    if len(cur) >= min_run:
        runs.append(cur)
    return runs


def verdict(draft, samples):
    lows = [s["burstiness_B"] for s in samples if s.get("sentences")]
    highs = [s["share_under_8"] for s in samples if s.get("sentences")]
    if draft["burstiness_B"] < min(lows):
        return "flatter than the samples"
    if draft["share_under_8"] > max(highs):
        return "more short sentences than the samples"
    return "within the samples' range"


def cmd_profile(args):
    named = []
    for f in args.files:
        with open(f, encoding="utf-8", errors="replace") as fh:
            named.append((f, fh.read()))
    print(json.dumps(build_profile(named), indent=2))
    return 0


def fmt_row(label, key, draft, prof):
    comb = prof["combined"]
    per = [s[key] for s in prof["samples"] if s.get("sentences")]
    rng = f"{min(per)} to {max(per)}" if per else "n/a"
    return f"{label}: draft {draft[key]}, samples together {comb.get(key)}, single samples {rng}"


def cmd_check(args):
    if args.draft == "-":
        # A draft on standard input needs no file, so the script also works on a read-only file system.
        raw = sys.stdin.read()
    else:
        with open(args.draft, encoding="utf-8", errors="replace") as fh:
            raw = fh.read()
    with open(args.profile, encoding="utf-8") as fh:
        prof = json.load(fh)
    plain = strip_markdown(raw)
    sents = plain_sentences(plain)
    d = stats(sents)
    if not d["sentences"] or not any(s.get("sentences") for s in prof["samples"]):
        print("Nothing to measure: the draft or the profile has no sentences.")
        return 2
    print(f"Draft sentences: {d['sentences']}. Sample sentences together: {prof['combined'].get('sentences')}.")
    print(fmt_row("Mean words per sentence", "mean_words", d, prof))
    print(fmt_row("Standard deviation", "sd_words", d, prof))
    print(fmt_row("10th percentile", "p10", d, prof))
    print(fmt_row("90th percentile", "p90", d, prof))
    print(fmt_row("Burstiness B", "burstiness_B", d, prof))
    print(fmt_row("Share under 8 words", "share_under_8", d, prof))
    print(fmt_row("Share over 30 words", "share_over_30", d, prof))
    runs = short_runs(sents)
    if runs:
        print(f"Runs of 3 or more short sentences in a row: {len(runs)}")
        for i, run in enumerate(runs, 1):
            print(f"  Run {i}: " + " / ".join(f'"{s}"' for s in run))
    else:
        print("Runs of 3 or more short sentences in a row: none")
    print("Verdict: " + verdict(d, prof["samples"]))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("profile")
    p.add_argument("files", nargs="+")
    c = sub.add_parser("check")
    c.add_argument("draft")
    c.add_argument("--profile", required=True)
    args = ap.parse_args(argv)
    return cmd_profile(args) if args.cmd == "profile" else cmd_check(args)


if __name__ == "__main__":
    sys.exit(main())
