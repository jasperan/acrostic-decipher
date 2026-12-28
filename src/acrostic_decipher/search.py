"""Find the stretches of a reading that look written rather than accidental.

Every stretch of letters is scored by a likelihood ratio, in bits:

    log2 P(letters | somebody wrote a message) - log2 P(letters | ordinary text)

Ordinary text is taken to be letters drawn independently, at the rate at which words start with them.
By Markov's inequality, such text reaches a ratio of R at any given starting point with probability
at most 1/R. With n starting points and k readings of the same text, a stretch with ratio R is therefore
expected at most k * n / R times by accident. That number is `Message.chance`, and it is what the
threshold applies to. Real text is not random letters. On prose the estimate is far too high, which is
the safe side (`bench/run.py` measures it); on text with a regular structure it can be too low.
"""

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from math import log2

from acrostic_decipher.model import CONTINUE, MIN_UNKNOWN, Vocabulary, default_vocabulary
from acrostic_decipher.readings import UNITS, Reading, read

DEFAULT_THRESHOLD = 1.0

_ONE_MORE_WORD = log2(CONTINUE)
_NO_MORE_WORDS = log2((1 - CONTINUE) / CONTINUE)
# Words at either edge of a message must earn this many bits, or they are cut as accidental.
_EDGE_BITS = 2
# A message ends where continuing would lose this many bits. Without a limit, a strong message would run
# through the ordinary text behind it and swallow the next message.
_MAX_DROP = 6
# How many letters of typical English the letter counts of the text itself are weighed against.
_PRIOR_LETTERS = 400
# Shorter readings cannot hold anything convincing; searching them would only dilute the odds.
_MIN_LETTERS = 4
_NEVER = float('-inf')


@dataclass(frozen=True, slots=True)
class Message:
    """A hidden message, and where it was found."""

    text: str
    """The message in capitals, split into words."""
    chance: float
    """Upper estimate of how many messages this convincing the text would hold by accident."""
    unit: str
    """What each letter was taken from: 'word', 'line', 'sentence' or 'paragraph'."""
    last: bool
    """Whether it is spelled by last letters instead of first letters."""
    positions: tuple[int, ...]
    """Offset in the text of each letter of the message."""
    spans: tuple[tuple[int, int], ...]
    """Offsets in the text of the unit behind each letter."""


def _surprise(letters: str, typical: Counter[str]) -> list[float]:
    """Running total of -log2 P(letter) for ordinary text.

    A letter is as likely as its overall frequency, or as its frequency after the two letters before it
    if that is higher. The second part keeps patterns such as alternating speaker names in a play,
    sorted lists and refrains from passing for messages.
    """
    counts = Counter(letters)
    total = len(letters) + _PRIOR_LETTERS + 0.2 * len(counts)
    overall = {
        letter: (count + _PRIOR_LETTERS * typical[letter] + 0.2) / total for letter, count in counts.items()
    }
    seen: Counter[str] = Counter()
    running = [0.0]
    for i, letter in enumerate(letters):
        before = letters[max(0, i - 2):i]
        plain = overall[letter]
        # `before + '.'` counts how often `before` was seen; '.' itself is never a letter.
        repeated = (seen[before + letter] + 2 * plain) / (seen[before + '.'] + 2)
        seen[before + letter] += 1
        seen[before + '.'] += 1
        running.append(running[-1] - log2(max(plain, repeated)))
    return running


def _best_words(letters: str, surprise: list[float], vocabulary: Vocabulary) -> tuple[list[float], list[int]]:
    """For every end point: the best score of a message ending there, and where its last word starts."""
    size = len(letters)
    bits, pair_bits = vocabulary.bits, vocabulary.pair_bits
    prefixes, max_word = vocabulary.prefixes, vocabulary.max_word
    one_more_word = _ONE_MORE_WORD + vocabulary.word_cost
    spell = vocabulary.unknown_letter
    score = [0.0] * (size + 1)
    peak = [0.0] * (size + 1)
    word_start = [-1] * (size + 1)
    unknown, unknown_from = _NEVER, 0

    for i in range(size + 1):
        if i - unknown_from >= MIN_UNKNOWN:
            total = unknown + spell(letters[i - 2:i], '$')
            if total > score[i] and total > peak[unknown_from] - _MAX_DROP:
                score[i], word_start[i] = total, unknown_from
                peak[i] = max(total, peak[unknown_from])
        if i == size:
            break

        before = letters[word_start[i]:i] if word_start[i] >= 0 else '^'
        follows = pair_bits.get(before, {})
        lowest = peak[i] - _MAX_DROP
        here = score[i] + one_more_word - surprise[i]
        longest = min(max_word, size - i) if letters[i:i + 3] in prefixes else min(2, size - i)
        for end in range(i + 1, i + longest + 1):
            word = letters[i:end]
            if word not in bits:
                continue
            total = here + follows.get(word, bits[word]) + surprise[end]
            if total > score[end] and total > lowest:
                score[end], word_start[end], peak[end] = total, i, max(total, peak[i])

        # An unknown word either starts here or carries on from an earlier letter.
        letter, gain = letters[i], surprise[i + 1] - surprise[i]
        started = score[i] + one_more_word + vocabulary.unknown_start + spell('^^', letter) + gain
        if unknown > _NEVER:
            unknown += spell(letters[max(unknown_from, i - 2):i].rjust(2, '^'), letter) + gain
        if started >= unknown:
            unknown, unknown_from = started, i
    return score, word_start


def _gain(letters: str, surprise: list[float], vocabulary: Vocabulary, before: str, start: int, end: int) -> float:
    """Bits that the word at `start:end` adds to a message, coming after the word `before`."""
    word = letters[start:end]
    bits = vocabulary.pair_bits.get(before, {}).get(word) or vocabulary.bits.get(word, _NEVER)
    if len(word) >= MIN_UNKNOWN:
        padded = f'^^{word}$'
        spelled = sum(vocabulary.unknown_letter(padded[i - 2:i], padded[i]) for i in range(2, len(padded)))
        bits = max(bits, vocabulary.unknown_start + spelled)
    return bits + _ONE_MORE_WORD + vocabulary.word_cost + surprise[end] - surprise[start]


def _search(reading: Reading, vocabulary: Vocabulary, readings: int, threshold: float) -> list[Message]:
    letters = reading.letters
    surprise = _surprise(letters, vocabulary.finals if reading.last else vocabulary.initials)
    score, word_start = _best_words(letters, surprise, vocabulary)

    needed = log2(readings * len(letters) / threshold) - _NO_MORE_WORDS
    ends = [end for end, start in enumerate(word_start) if start >= 0 and score[end] >= needed]
    ends.sort(key=score.__getitem__, reverse=True)
    taken = bytearray(len(letters))
    found = []
    for end in ends:
        words = []
        start = end
        while word_start[start] >= 0:
            words.append((word_start[start], start))
            start = word_start[start]
        words.reverse()
        if any(taken[start:end]):
            continue

        def gain(before: str, word: tuple[int, int]) -> float:
            return _gain(letters, surprise, vocabulary, before, *word)

        gains = [score[stop] - score[begin] for begin, stop in words]
        while len(words) > 1 and gains[0] < _EDGE_BITS:
            del words[0], gains[0]
            gains[0] = gain('^', words[0])  # It now starts the message instead of following a word.
        while len(words) > 1 and gains[-1] < _EDGE_BITS:
            del words[-1], gains[-1]
        total = sum(gains)
        if total < needed:
            continue
        start, end = words[0][0], words[-1][1]
        taken[start:end] = b'\1' * (end - start)
        found.append(Message(
            text=' '.join(letters[begin:stop] for begin, stop in words).upper(),
            chance=readings * len(letters) * 2 ** -(total + _NO_MORE_WORDS),
            unit=reading.unit,
            last=reading.last,
            positions=tuple(reading.positions[start:end]),
            spans=tuple(reading.spans[start:end]),
        ))
    return found


def decipher(
    text: str,
    *,
    by: Iterable[str] = UNITS,
    last: bool = False,
    threshold: float = DEFAULT_THRESHOLD,
    vocabulary: Vocabulary | None = None,
) -> list[Message]:
    """Return the messages hidden in `text`, most convincing first.

    by: the units to take letters from, any of 'word', 'line', 'sentence', 'paragraph'.
    last: also try the last letter of every unit.
    threshold: report messages whose `chance` is at most this.
    vocabulary: the words to look for; bundled English words and names by default.
    """
    if not threshold > 0:
        raise ValueError('threshold must be greater than 0')
    by = list(dict.fromkeys(by))
    readings = read(text, by) + (read(text, by, last=True) if last else [])
    # A poem with one sentence per line reads the same both ways; count and report it once.
    distinct = list({(r.last, r.letters): r for r in readings if len(r.letters) >= _MIN_LETTERS}.values())
    vocabulary = vocabulary or default_vocabulary()
    found = [m for r in distinct for m in _search(r, vocabulary, len(distinct), threshold)]
    found.sort(key=lambda m: m.chance)
    # Lines and sentences often start together. Keep the better of two hits on the same letters.
    kept: list[Message] = []
    for message in found:
        if not any(set(message.positions) <= set(other.positions) for other in kept):
            kept.append(message)
    return kept
