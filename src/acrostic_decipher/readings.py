"""Turn a text into the letter sequences an acrostic could be hiding in."""

import re
import unicodedata
from bisect import bisect_left
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from functools import lru_cache

UNITS = ('word', 'line', 'sentence', 'paragraph')

# A run of letters, allowing inner apostrophes and hyphens ("don't", "well-known"),
# accents and vowel points (Latin, Hebrew, Arabic), and the invisible characters that word processors leave behind.
_WORD = re.compile(
    r"[^\W\d_](?:[^\W\d_]|[\u0300-\u036f\u0591-\u05c7\u064b-\u065f\u0670\u00ad\u200b-\u200d\u2060]"
    r"|['\u2019-](?=[^\W\d_]))*"
)
_SPELLED_OUT = 3
_LINE = re.compile(r'[^\n\r\u2028]+')
_NEWLINE = r'(?:\r\n|\r(?!\n)|\n)'
_PARAGRAPH_BREAK = re.compile(rf'{_NEWLINE}[^\S\r\n]*{_NEWLINE}\s*|\u2029')
# The lookbehind keeps a long run of dots from being tried again from each of its dots.
_SENTENCE_END = re.compile(r'(?<![.!?\u2026\u061f])[.!?\u2026\u061f]+["\'\u201d\u2019)\]]*(?=\s)')
_NEXT_CHAR = re.compile(r'\S')
_ABBREVIATIONS = frozenset(
    ['mr', 'mrs', 'ms', 'dr', 'prof', 'st', 'rev', 'hon', 'capt', 'col', 'gen', 'lt', 'sgt', 'jr', 'sr', 'vs', 'etc', 'no', 'vol', 'pp', 'fig', 'ed', 'al', 'inc', 'ltd', 'co']
)
# Letters that Unicode does not decompose into a base letter plus an accent.
_BASE_LETTER = {'æ': 'a', 'œ': 'o', 'ø': 'o', 'ł': 'l', 'đ': 'd', 'ð': 'd', 'þ': 't', 'ı': 'i'}


@dataclass(frozen=True, slots=True)
class Reading:
    """One way of reading a text: a letter taken from every word, line, sentence or paragraph."""

    unit: str
    last: bool
    letters: str
    """The letters in order, lowercased and without accents."""
    positions: list[int]
    """Offset in the text of each letter."""
    spans: list[tuple[int, int]]
    """Offsets in the text of the unit each letter was taken from."""


@lru_cache(maxsize=4096)
def fold(char: str) -> str:
    """Lowercase a letter and drop its accent."""
    base = unicodedata.normalize('NFD', char.casefold())[0]
    return _BASE_LETTER.get(base, base)


def fold_word(word: str) -> str:
    """Reduce a word to the letters it would contribute to an acrostic."""
    return ''.join(fold(c) for c in word if c.isalpha())


def _paragraphs(text: str) -> Iterator[tuple[int, int]]:
    start = 0
    for gap in _PARAGRAPH_BREAK.finditer(text):
        yield start, gap.start()
        start = gap.end()
    yield start, len(text)


def _ends_sentence(text: str, end: re.Match[str]) -> bool:
    if not end.group().startswith('.') or end.group().startswith('..'):
        return True
    following = _NEXT_CHAR.search(text, end.end())
    if following and following.group().islower():
        return False
    start = end.start()
    while start and text[start - 1].isalpha():
        start -= 1
    word = text[start:end.start()]
    is_initial = len(word) == 1 and word.isupper() and word != 'I'
    return not is_initial and word.lower() not in _ABBREVIATIONS


def _sentences(text: str) -> Iterator[tuple[int, int]]:
    for start, stop in _paragraphs(text):
        for end in _SENTENCE_END.finditer(text, start, stop):
            if _ends_sentence(text, end):
                yield start, end.end()
                start = end.end()
        yield start, stop


def _drop_spelled_out(words: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Drop runs of one-letter words: "C H A P T E R" is letter-spaced print, not an acrostic."""
    kept: list[tuple[int, int]] = []
    singles: list[tuple[int, int]] = []
    for span in words:
        if span[1] - span[0] == 1:
            singles.append(span)
            continue
        if len(singles) < _SPELLED_OUT:
            kept += singles
        singles.clear()
        kept.append(span)
    return kept + singles if len(singles) < _SPELLED_OUT else kept


def read(text: str, by: Iterable[str] = UNITS, *, last: bool = False) -> list[Reading]:
    """Read `text` once per unit in `by`, taking the first letters, or the last ones."""
    words = [m.span() for m in _WORD.finditer(text)]
    word_starts = [start for start, _ in words]
    readings = []
    for unit in by:
        if unit == 'word':
            chunks = _drop_spelled_out(words)
        elif unit == 'line':
            chunks = [m.span() for m in _LINE.finditer(text)]
        elif unit == 'sentence':
            chunks = list(_sentences(text))
        elif unit == 'paragraph':
            chunks = list(_paragraphs(text))
        else:
            raise ValueError(f'unknown unit {unit!r}: expected one of {", ".join(UNITS)}')

        letters, positions, spans = [], [], []
        first = 0
        for start, stop in chunks:
            # Units without a letter in them (blank lines, "***", page numbers) are skipped.
            first = bisect_left(word_starts, start, first)
            if first == len(words) or word_starts[first] >= stop:
                continue
            if last:
                end = min(words[bisect_left(word_starts, stop, first) - 1][1], stop)
                position = next(i for i in range(end - 1, -1, -1) if text[i].isalpha())
            else:
                position = word_starts[first]
            letters.append(fold(text[position]))
            positions.append(position)
            spans.append((word_starts[first], stop))
        readings.append(Reading(unit, last, ''.join(letters), positions, spans))
    return readings
