"""How likely is a string of letters to be a message somebody wrote?

A message is modelled as a chain of words, each followed by another with probability `CONTINUE`. A word
is drawn from what usually follows the word before it with probability `FOLLOWS`, and otherwise from the
vocabulary, whose shares below sum to 1. So the probabilities of all possible
messages sum to at most 1. `search.py` relies on that to turn a score into a bound on the odds of a coincidence.
"""

from collections import Counter
from collections.abc import Iterable
from functools import cache, lru_cache
from importlib import resources
from math import log2

from acrostic_decipher.readings import fold_word

CONTINUE = 0.75
FOLLOWS = 0.4
MIN_UNKNOWN = 3

_COMMON, _UNKNOWN = 0.62, 0.07
_FIRST_NAMES, _SURNAMES, _PLACES = 0.10, 0.08, 0.03
_RARE, _EXPECTED = 0.05, 0.05


def parse_words(text: str) -> list[str]:
    """Read a word list: one word per line, '#' starts a comment line."""
    folded = (fold_word(line) for line in text.splitlines() if not line.startswith('#'))
    return list(dict.fromkeys(word for word in folded if word))


def _bundled(name: str) -> list[str]:
    # The bundled lists are already folded and unique, apart from the odd apostrophe.
    text = resources.files('acrostic_decipher').joinpath('data', name).read_text(encoding='utf-8')
    lines = text.replace("'", '').rstrip().split('\n')
    header = next(i for i, line in enumerate(lines) if line[0] != '#')
    return lines[header:]


def _parse_pairs(lines: list[str]) -> dict[str, dict[str, float]]:
    pairs = {}
    for line in lines:
        word, *rest = line.split()
        pairs[word] = {after: int(share) / 1000 for after, share in zip(rest[::2], rest[1::2])}
    return pairs


def _zipf(words: list[str], share: float) -> Iterable[tuple[str, float]]:
    """Spread `share` over a list sorted by frequency, following the Zipf-Mandelbrot law."""
    total = sum(1 / (rank + 2.7) for rank in range(1, len(words) + 1))
    return ((word, share / total / (rank + 2.7)) for rank, word in enumerate(words, 1))


class Vocabulary:
    """The words a message may be made of, with their probabilities in bits (log2)."""

    def __init__(
        self,
        common: list[str],
        first_names: list[str] | None = None,
        surnames: list[str] | None = None,
        places: list[str] | None = None,
        rare: list[str] | None = None,
        expected: Iterable[str] = (),
        pairs: dict[str, dict[str, float]] | None = None,
    ):
        if not common:
            raise ValueError('the word list is empty')
        weights: Counter[str] = Counter()
        self.initials: Counter[str] = Counter()
        """Share of running text that starts with each letter."""
        self.finals: Counter[str] = Counter()
        """Share of running text that ends with each letter."""
        for word, weight in _zipf(common, 1):
            weights[word] += weight * _COMMON
            self.initials[word[0]] += weight
            self.finals[word[-1]] += weight
        for names, share in (first_names, _FIRST_NAMES), (surnames, _SURNAMES), (places, _PLACES):
            for word, weight in _zipf(names or [], share):
                weights[word] += weight

        self._spelling = _Spelling(weights)
        expected = {folded for word in expected if (folded := fold_word(word))}
        for word in expected:
            weights[word] += _EXPECTED / len(expected)

        # There are hundreds of thousands of rare words, so they are kept out of the arithmetic above.
        self.bits = dict.fromkeys(rare, log2(_RARE / len(rare))) if rare else {}
        self.bits.update((word, log2(weight)) for word, weight in weights.items())
        self.pair_bits = {
            before: {
                word: log2((1 - FOLLOWS) * weights[word] + FOLLOWS * share) - log2(1 - FOLLOWS)
                for word, share in after.items() if word in weights
            }
            for before, after in (pairs or {}).items()
        }
        """The same for words that often follow another word; '^' starts a message.

        Both tables leave out the constant `log2(1 - FOLLOWS)`, which is `word_cost`.
        """
        self.word_cost = log2(1 - FOLLOWS) if pairs else 0.0
        self.max_word = max(map(len, self.bits))
        self.prefixes = {word[:3] for word in self.bits if len(word) >= 3}
        self.unknown_start = log2(_UNKNOWN)

    @classmethod
    def english(cls, expected: Iterable[str] = ()) -> 'Vocabulary':
        """The bundled vocabulary: English words, plus common US names and well-known places."""
        return cls(
            _bundled('words.txt'), _bundled('first_names.txt'), _bundled('surnames.txt'),
            _bundled('places.txt'), _bundled('rare_words.txt'), expected, _parse_pairs(_bundled('pairs.txt')),
        )

    def unknown_letter(self, before: str, letter: str) -> float:
        """Bits for `letter` in a word outside the vocabulary, given the two letters before it.

        '^' stands for the start of the word and '$' for its end.
        """
        return self._spelling.bits(before, letter)


@cache
def default_vocabulary() -> Vocabulary:
    """The bundled vocabulary, loaded once per process."""
    return Vocabulary.english()


class _Spelling:
    """A letter trigram model, so that names and misspellings can still be read as words."""

    def __init__(self, words: Iterable[str]):
        self._one: Counter[str] = Counter()
        self._two: Counter[str] = Counter()
        self._three: Counter[str] = Counter()
        self._after_one: Counter[str] = Counter()
        self._after_two: Counter[str] = Counter()
        for word in words:
            if len(word) < MIN_UNKNOWN:
                continue
            padded = f'^^{word}$'
            for i in range(2, len(padded)):
                self._one[padded[i]] += 1
                self._two[padded[i - 1:i + 1]] += 1
                self._after_one[padded[i - 1]] += 1
                self._three[padded[i - 2:i + 1]] += 1
                self._after_two[padded[i - 2:i]] += 1
        self._total = self._one.total()
        # One spare slot covers every letter the vocabulary never uses.
        self._slots = len(self._one) + 1
        self.bits = lru_cache(maxsize=None)(self._bits)

    def _bits(self, before: str, letter: str) -> float:
        one = (self._one[letter] + 0.1) / (self._total + 0.1 * self._slots)
        two = (self._two[before[1] + letter] + 10 * one) / (self._after_one[before[1]] + 10)
        three = (self._three[before + letter] + 5 * two) / (self._after_two[before] + 5)
        return log2(three)
