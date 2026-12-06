#!/usr/bin/env python3
"""List the facts that one text has and the other lacks.

  factdiff.py SOURCE REWRITE
  factdiff.py --unchanged BEFORE AFTER --allowed 3,7

The first form prints places to read again. It finds candidates, not proof of a
change, and it always exits 0. The second form exits 1 when a sentence outside
the allowed set changed, or when a sentence was added outside the allowed set.
"""
import argparse
import os
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from measure import split_sentences  # noqa: E402

NUM_WORDS = {w: str(i) for i, w in enumerate(
    "one two three four five six seven eight nine ten eleven twelve".split(), 1)}

UNIT_ALIASES = {
    "s": "second", "sec": "second", "secs": "second", "second": "second", "seconds": "second",
    "ms": "ms", "millisecond": "ms", "milliseconds": "ms",
    "min": "minute", "mins": "minute", "minute": "minute", "minutes": "minute",
    "h": "hour", "hr": "hour", "hrs": "hour", "hour": "hour", "hours": "hour",
    "day": "day", "days": "day", "week": "week", "weeks": "week",
    "month": "month", "months": "month", "year": "year", "years": "year",
    "kb": "kb", "kilobyte": "kb", "kilobytes": "kb", "mb": "mb", "megabyte": "mb", "megabytes": "mb",
    "gb": "gb", "gigabyte": "gb", "gigabytes": "gb", "tb": "tb", "terabyte": "tb", "terabytes": "tb",
    "kib": "kib", "mib": "mib", "gib": "gib", "byte": "byte", "bytes": "byte",
    "%": "%", "percent": "%", "px": "px", "hz": "hz", "khz": "khz", "mhz": "mhz", "ghz": "ghz",
    "request": "request", "requests": "request", "connection": "connection", "connections": "connection",
    "retry": "retry", "retries": "retry", "attempt": "attempt", "attempts": "attempt",
    "file": "file", "files": "file", "user": "user", "users": "user", "thread": "thread",
    "threads": "thread", "worker": "worker", "workers": "worker", "item": "item", "items": "item",
    "line": "line", "lines": "line", "node": "node", "nodes": "node", "core": "core", "cores": "core",
    "process": "process", "processes": "process", "character": "character", "characters": "character",
    "word": "word", "words": "word", "time": "time", "times": "time", "step": "step", "steps": "step",
}
UNIT_RE = "|".join(sorted((re.escape(u) for u in UNIT_ALIASES if u != "%"), key=len, reverse=True))
# "one" is also a pronoun ("no one", "one can"), so it counts as a number only before a unit.
WORD_NUM_RE = "|".join(w for w in NUM_WORDS if w != "one")

NUMBER_RE = re.compile(
    r"(?<![\w.$/-])(?P<cur>\$)?(?P<num>v?\d[\d,]*(?:\.\d+)*|(?:%s)\b|one(?=\s+(?:%s)\b))"
    r"(?:\s*(?P<unit>%%|(?:%s)\b))?" % (WORD_NUM_RE, UNIT_RE, UNIT_RE),
    re.IGNORECASE,
)

URL_RE = re.compile(r"https?://[^\s<>\"')\]]+")
PATH_RE = re.compile(
    r"(?<![\w/.-])(?:~|\.{1,2})?/(?:[\w.@+-]+/?)+|"          # /etc/x, ./x, ~/x
    r"(?<![\w/.-])[\w.-]+(?:/[\w.@+-]+)+/?|"                   # src/a.py
    r"(?<![\w/.-])[\w-]+\.(?:py|js|ts|md|json|ya?ml|toml|txt|cfg|ini|sh|c|h|go|rs|rb|java|conf|log|lock|html|css)\b"
)
FLAG_RE = re.compile(r"(?<![\w-])--?[A-Za-z][\w-]*(?:=[^\s,;]+)?")
CODE_RE = re.compile(r"`+([^`\n]+)`+")
NAME_RE = re.compile(r"\b[A-Z][A-Za-z0-9]*(?:[ -][A-Z][A-Za-z0-9]*)*\b")

NEGATIONS = ["not", "no", "never", "none", "without"]
CONDITIONS = ["if", "unless", "only", "except", "before", "after", "until", "when",
              "at least", "at most", "up to"]
MODALS = ["must", "may", "might", "can", "could", "will", "probably", "usually",
          "should", "would", "shall"]

CONTRACTION = {"can't": ["can", "not"], "won't": ["will", "not"], "shan't": ["shall", "not"],
               "cannot": ["can", "not"]}


def norm_num(tok):
    t = tok.lower().lstrip("v") if re.match(r"v\d+\.", tok.lower()) else tok.lower()
    if t in NUM_WORDS:
        return NUM_WORDS[t]
    return t.replace(",", "")


def normalize_item(s):
    return re.sub(r"\s+", " ", s.strip().strip("`").rstrip(".,;:)")).strip()


def strip_code(text):
    """Remove code spans, URLs and paths so that their words are not read as prose."""
    t = CODE_RE.sub(" ", text)
    t = URL_RE.sub(" ", t)
    t = PATH_RE.sub(" ", t)
    return t


def numbers(text):
    t = strip_code(text)
    out = Counter()
    for m in NUMBER_RE.finditer(t):
        num = norm_num(m.group("num"))
        unit = (m.group("unit") or "").lower()
        unit = UNIT_ALIASES.get(unit, unit) if unit != "%" else "%"
        cur = "$" if m.group("cur") else ""
        item = (cur + num + (" " + unit if unit else "")).strip()
        out[item] += 1
    return out


def code_items(text):
    items = set()
    for m in CODE_RE.finditer(text):
        items.add(normalize_item(m.group(1)))
    plain = CODE_RE.sub(lambda m: " " + m.group(1) + " ", text)
    for m in URL_RE.finditer(plain):
        items.add(normalize_item(m.group(0)))
    no_url = URL_RE.sub(" ", plain)
    for m in PATH_RE.finditer(no_url):
        items.add(normalize_item(m.group(0)))
    for m in FLAG_RE.finditer(no_url):
        items.add(normalize_item(m.group(0)))
    items.discard("")
    return items


def names(text, sentences):
    t = strip_code(text)
    found = set()
    for sent in split_sentences(t):
        for m in NAME_RE.finditer(sent):
            tok = m.group(0)
            if m.start() == 0 or tok == "I":
                # Sentence starts are skipped, because every sentence starts with a capital.
                # A multi-word name that begins the sentence keeps its later words.
                rest = tok.split(" ", 1)
                if m.start() == 0 and len(rest) == 2 and " " in tok:
                    found.add(rest[1])
                continue
            found.add(tok)
    return found


def word_counts(text, vocab):
    t = strip_code(text).lower()
    t = t.replace("’", "'")
    counts = Counter()
    # Contractions first, so that "can't" counts as "can" and "not".
    def contraction(m):
        w = m.group(0)
        parts = CONTRACTION.get(w)
        if parts is None:
            parts = ["not"] if w.endswith("n't") else [w]
        for p in parts:
            counts[p] += 1
        return " "
    t = re.sub(r"\b\w+n't\b|\bcannot\b", contraction, t)
    for phrase in [v for v in vocab if " " in v]:
        counts[phrase] += len(re.findall(r"\b%s\b" % re.escape(phrase), t))
        t = re.sub(r"\b%s\b" % re.escape(phrase), " ", t)
    for w in re.findall(r"[a-z']+", t):
        if w in vocab:
            counts[w] += 1
    return counts


def sentences_with(sentences, word, other_sentences):
    """Sentences that hold the word and do not appear unchanged in the other text."""
    other = {" ".join(s.split()) for s in other_sentences}
    hits = []
    for s in sentences:
        if " ".join(s.split()) in other:
            continue
        if word_counts(s, [word])[word]:
            hits.append(s)
    return hits


def quote(s, limit=220):
    s = " ".join(s.split())
    return '"' + (s if len(s) <= limit else s[:limit - 3] + "...") + '"'


def diff_words(title, vocab, src, rew, src_sents, rew_sents, lines):
    vocab = list(vocab)
    a = word_counts(src, vocab)
    b = word_counts(rew, vocab)
    for w in vocab:
        if a[w] > b[w]:
            lines.append(f"{title}: '{w}' lost in rewrite (source {a[w]}, rewrite {b[w]})")
            for s in sentences_with(src_sents, w, rew_sents)[:3]:
                lines.append(f"    source sentence: {quote(s)}")
        elif b[w] > a[w]:
            lines.append(f"{title}: '{w}' new in rewrite (source {a[w]}, rewrite {b[w]})")
            for s in sentences_with(rew_sents, w, src_sents)[:3]:
                lines.append(f"    rewrite sentence: {quote(s)}")


def compare(source, rewrite):
    """Return a list of flag lines. Detail lines start with spaces and are not flags."""
    lines = []
    src_sents = split_sentences(source)
    rew_sents = split_sentences(rewrite)

    na, nb = numbers(source), numbers(rewrite)
    for item in sorted((na - nb).elements()):
        lines.append(f"Number or version: '{item}' lost in rewrite")
    for item in sorted((nb - na).elements()):
        lines.append(f"Number or version: '{item}' new in rewrite")

    ca, cb = code_items(source), code_items(rewrite)
    for item in sorted(ca - cb):
        if item not in rewrite:
            lines.append(f"Code, path, URL or flag: '{item}' lost in rewrite")
    for item in sorted(cb - ca):
        if item not in source:
            lines.append(f"Code, path, URL or flag: '{item}' new in rewrite")

    pa, pb = names(source, src_sents), names(rewrite, rew_sents)
    for item in sorted(pa - pb):
        # A name that moved to the start of a sentence is still present.
        if not re.search(r"\b%s\b" % re.escape(item), rewrite):
            lines.append(f"Name: '{item}' lost in rewrite")
    for item in sorted(pb - pa):
        if not re.search(r"\b%s\b" % re.escape(item), source):
            lines.append(f"Name: '{item}' new in rewrite")

    diff_words("Negation", NEGATIONS, source, rewrite, src_sents, rew_sents, lines)
    diff_words("Condition or limit", CONDITIONS, source, rewrite, src_sents, rew_sents, lines)
    diff_words("Modal strength", MODALS, source, rewrite, src_sents, rew_sents, lines)
    return lines


def report(source, rewrite):
    lines = compare(source, rewrite)
    flags = sum(1 for ln in lines if not ln.startswith(" "))
    out = []
    if not lines:
        out.append("No places to read again.")
    else:
        out.append("Places to read again:")
        out.extend(lines)
    out.append(f"Total flags: {flags}")
    return "\n".join(out), flags


def parse_allowed(s):
    out = set()
    for part in (s or "").split(","):
        part = part.strip()
        if part:
            out.add(int(part))
    return out


def unchanged(before, after, allowed):
    """Compare BEFORE and AFTER sentence by sentence.

    Return the 1-based indexes of BEFORE sentences that did not survive in
    order, the BEFORE sentences, and the AFTER sentences that were added. An
    AFTER sentence counts as added when it sits between two kept sentences
    and no BEFORE sentence sat there, because then it rewrites nothing and
    can only carry a new fact. Sentences next to a repaired sentence are not
    checked, because a repair can split one sentence into several. So a new
    sentence placed next to a repaired one passes this check.
    """
    b = [" ".join(s.split()) for s in split_sentences(before)]
    a = [" ".join(s.split()) for s in split_sentences(after)]
    changed = []
    kept = []  # (BEFORE index, AFTER index) of each sentence that survived
    j = 0
    for i, sent in enumerate(b, 1):
        # A repaired sentence is not searched for: its old text can appear
        # again later, and a match there would skip the sentences between.
        if i in allowed:
            continue
        k = j
        while k < len(a) and a[k] != sent:
            k += 1
        if k == len(a):
            changed.append(i)
        else:
            kept.append((i, k))
            j = k + 1
    added = []
    prev_b, prev_a = 0, -1
    for bi, ai in kept + [(len(b) + 1, len(a))]:
        if bi - prev_b == 1:
            added.extend(a[prev_a + 1:ai])
        prev_b, prev_a = bi, ai
    return changed, b, added


def read(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        return fh.read()


def read_pair(one, two):
    # Both texts on standard input need no files, so the script also works on a
    # read-only file system and leaves no draft files in a project.
    if one == "-" and two in (None, "-"):
        parts = re.split(r"(?m)^={5,}[ \t]*$", sys.stdin.read(), maxsplit=1)
        if len(parts) != 2:
            raise SystemExit("standard input needs the two texts with a line of ===== between them")
        return parts[0].strip() + "\n", parts[1].strip() + "\n"
    if two is None:
        raise SystemExit("give two files, or - to read both texts from standard input")
    return read(one), read(two)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--unchanged", action="store_true")
    ap.add_argument("--allowed", default="")
    ap.add_argument("one")
    ap.add_argument("two", nargs="?")
    args = ap.parse_args(argv)
    first, second = read_pair(args.one, args.two)
    if args.unchanged:
        changed, b, added = unchanged(first, second, parse_allowed(args.allowed))
        if not changed and not added:
            print("Every sentence outside the allowed set is unchanged, and no sentence was added.")
            return 0
        for i in changed:
            print(f"Changed sentence {i}: {quote(b[i - 1])}")
        for s in added:
            print(f"Added sentence: {quote(s)}")
        print(f"Changed sentences: {len(changed)}. Added sentences: {len(added)}.")
        return 1
    text, _ = report(first, second)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
