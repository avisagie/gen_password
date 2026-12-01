#!/usr/bin/env python3
"""Generate the adjective / noun / verb lists used by `gen_password -sentence`.

The committed lists were generated with:

    uv run --no-project --with nltk --with inflect make_pos_lists.py --max-adj 2048 --max-noun 3072

Other examples (from the repo root):

    uv run --with nltk --with inflect make_pos_lists.py   # no caps, ~78 bits
    uv run --with nltk --with inflect --with wordfreq make_pos_lists.py --source wordfreq --top 50000

Outputs (committed, embedded in the Go binary):
    adjectives.txt   one word per line
    verbs.txt        one word per line (base form, takes a direct object)
    nouns.txt        singular<TAB>plural

Each word is assigned to exactly one list (its dominant part of speech), so the
lists never overlap and the entropy of a sentence is simply the sum of
log2(len(list)) over its slots.
"""

import argparse
import math
import re
from pathlib import Path

import inflect
import nltk
from nltk.corpus import wordnet as wn

HERE = Path(__file__).resolve().parent
WORD_RE = re.compile(r"^[a-z]{3,9}$")
# WordNet verb frame ids: 8 = "Somebody ----s something", 9 = "Somebody ----s somebody"
TRANSITIVE_FRAME_IDS = {8, 9}


def ensure_wordnet() -> None:
    try:
        wn.ensure_loaded()
    except LookupError:
        nltk.download("wordnet", quiet=True)
        wn.ensure_loaded()


def source_words(args) -> list[str]:
    if args.source == "wordfreq":
        from wordfreq import top_n_list

        return top_n_list("en", args.top)
    return (HERE / args.words_file).read_text().split()


def load_blocklist(path: Path) -> set[str]:
    if not path.exists():
        return set()
    return {
        line.strip().lower()
        for line in path.read_text().splitlines()
        if line.strip() and not line.startswith("#")
    }


def dominant_pos(word: str) -> str | None:
    """Return 'n', 'v' or 'a' for the most used part of speech, or None."""
    score: dict[str, list[int]] = {}
    for lemma in wn.lemmas(word):
        # WordNet matches case-insensitively; requiring the exact lowercase
        # spelling drops proper nouns (Japan, Jerry) and inflected forms.
        if lemma.name() != word:
            continue
        pos ="a" if lemma.synset().pos() in ("a", "s") else lemma.synset().pos()
        if pos not in ("n", "v", "a"):
            continue
        s = score.setdefault(pos, [0, 0])
        s[0] += lemma.count()  # usage count in the WordNet sense-tagged corpus
        s[1] += 1  # number of senses (tie-break / fallback when counts are 0)
    if not score:
        return None
    return max(score, key=lambda p: tuple(score[p]))


def is_transitive(word: str) -> bool:
    for lemma in wn.lemmas(word, pos="v"):
        if lemma.name() != word:
            continue
        if TRANSITIVE_FRAME_IDS.intersection(lemma.frame_ids()):
            return True
    return False


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--source", choices=["words", "wordfreq"], default="words")
    ap.add_argument("--words-file", default="words.txt")
    ap.add_argument("--top", type=int, default=50000, help="wordfreq: how many words")
    ap.add_argument("--max-adj", type=int, default=0, help="0 = no cap")
    ap.add_argument("--max-noun", type=int, default=0)
    ap.add_argument("--max-verb", type=int, default=0)
    ap.add_argument("--no-transitive-filter", action="store_true")
    ap.add_argument("--blocklist", default="blocklist.txt")
    ap.add_argument("--outdir", default=".")
    args = ap.parse_args()

    ensure_wordnet()
    p = inflect.engine()
    blocked = load_blocklist(HERE / args.blocklist)
    outdir = (HERE / args.outdir).resolve()

    caps = {"a": args.max_adj, "n": args.max_noun, "v": args.max_verb}
    adjs: list[str] = []
    nouns: list[tuple[str, str]] = []
    verbs: list[str] = []
    seen: set[str] = set()

    for word in source_words(args):
        if word in seen or not WORD_RE.match(word) or word in blocked:
            continue
        seen.add(word)

        pos = dominant_pos(word)
        if pos is None:
            continue
        if caps[pos] and len({"a": adjs, "n": nouns, "v": verbs}[pos]) >= caps[pos]:
            continue
        # base forms only ("years" -> "year" is rejected, "year" is kept)
        if wn.morphy(word, {"a": wn.ADJ, "n": wn.NOUN, "v": wn.VERB}[pos]) != word:
            continue

        if pos == "a":
            adjs.append(word)
        elif pos == "v":
            if args.no_transitive_filter or is_transitive(word):
                verbs.append(word)
        else:
            plural = p.plural_noun(word)
            if plural and plural != word and plural.isalpha():
                nouns.append((word, plural.lower()))

    (outdir / "adjectives.txt").write_text("".join(f"{w}\n" for w in adjs))
    (outdir / "verbs.txt").write_text("".join(f"{w}\n" for w in verbs))
    (outdir / "nouns.txt").write_text("".join(f"{s}\t{pl}\n" for s, pl in nouns))

    for name, n in (("adjectives", len(adjs)), ("nouns", len(nouns)), ("verbs", len(verbs))):
        print(f"{name:11s} {n:6d}  {math.log2(n):5.2f} bits")


if __name__ == "__main__":
    main()
