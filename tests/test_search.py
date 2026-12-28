import random
import sys
import unittest
from itertools import product
from math import log2
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))

from acrostic_decipher import Vocabulary, decipher, parse_words, read
from acrostic_decipher.model import CONTINUE
from acrostic_decipher.search import _surprise

ENGLISH = Vocabulary.english()
FILLER = {
    'a': 'apples', 'b': 'bread', 'c': 'cold', 'd': 'dogs', 'e': 'every', 'f': 'from', 'g': 'green', 'h': 'horses',
    'i': 'into', 'j': 'just', 'k': 'keep', 'l': 'little', 'm': 'many', 'n': 'never', 'o': 'over', 'p': 'people',
    'q': 'quite', 'r': 'rain', 's': 'some', 't': 'the', 'u': 'under', 'v': 'very', 'w': 'with', 'x': 'xenon',
    'y': 'yellow', 'z': 'zebras',
}


def spell(message, separator=' '):
    return separator.join(FILLER[c] for c in message.lower() if c.isalpha())


def find(text, **options):
    return [m.text for m in decipher(text, **{'vocabulary': ENGLISH, **options})]


class SearchTest(unittest.TestCase):
    def test_every_unit(self):
        for unit, separator in ('word', ' '), ('line', '\n'), ('sentence', '. '), ('paragraph', '\n\n'):
            with self.subTest(unit):
                text = spell('meet me at the station', separator).title()
                found = decipher(text, by=[unit], vocabulary=ENGLISH)
                self.assertEqual([(m.text, m.unit) for m in found], [('MEET ME AT THE STATION', unit)])

    def test_examples(self):
        for name, expected in ('letter', ['ESCAPE SUNDAY']), ('carroll', ['ALICE PLEASANCE LIDDELL']), ('random', []):
            with self.subTest(name):
                self.assertEqual(find((ROOT / 'examples' / f'{name}.txt').read_text(encoding='utf-8')), expected)

    def test_message_in_the_middle_of_ordinary_text(self):
        before = 'It was a bright cold day in April, and the clocks were striking thirteen. '
        text = before + spell('bring the money tonight') + ', he wrote, and left the room without a word.'
        found = decipher(text, vocabulary=ENGLISH)
        self.assertEqual([m.text for m in found], ['BRING THE MONEY TONIGHT'])
        self.assertEqual(''.join(text[p] for p in found[0].positions), 'bringthemoneytonight')

    def test_chance_is_the_score_of_the_reported_words_alone(self):
        # "wait" is cut from the front, so "until" must be scored as the first word, not as one that follows.
        rng = random.Random(0)
        letters, weights = zip(*ENGLISH.initials.items())
        checked = 0
        for phrase in ('wait until sunday', 'stay away', 'they took my passport away', 'meet me tonight') * 10:
            noise = [spell(''.join(rng.choices(letters, weights, k=80))) for _ in range(2)]
            text = f'{noise[0]} {spell(phrase)} {noise[1]}'
            [reading] = read(text, ['word'])
            surprise = _surprise(reading.letters, ENGLISH.initials)
            for message in decipher(text, by=['word'], vocabulary=ENGLISH):
                words = message.text.lower().split()
                if any(word not in ENGLISH.bits for word in words):
                    continue
                start = reading.positions.index(message.positions[0])
                score = surprise[start + len(message.positions)] - surprise[start] + log2(1 - CONTINUE)
                score += (len(words) - 1) * log2(CONTINUE)
                for before, word in zip(['^', *words], words):
                    score += ENGLISH.word_cost + ENGLISH.pair_bits.get(before, {}).get(word, ENGLISH.bits[word])
                self.assertAlmostEqual(log2(message.chance), log2(len(reading.letters)) - score, places=6)
                checked += 1
        self.assertGreater(checked, 20)

    def test_two_messages_close_together(self):
        text = f"{spell('they are watching the station')} quiet zebras jump. {spell('meet me tonight')}"
        self.assertEqual(sorted(find(text, by=['word'])), ['MEET ME TONIGHT', 'THEY ARE WATCHING THE STATION'])

    def test_last_letters_only_on_request(self):
        text = 'web car hi man bag alarm else spoon camp'
        self.assertEqual(find(text), [])
        text = 'club air ski ban big atom ego open eye sky'
        self.assertEqual(find(text, last=True), ['BRING MONEY'])

    def test_a_name_outside_the_vocabulary(self):
        self.assertNotIn('chastelard', ENGLISH.bits)
        self.assertEqual(find(spell('for chastelard with love', '\n')), ['FOR CHASTELARD WITH LOVE'])

    def test_expected_words_make_a_short_message_convincing(self):
        text = 'We walked home. On Sunday Lena ordered tea and we read the paper until dark.'
        self.assertEqual(find(text), [])
        self.assertEqual(find(text, vocabulary=Vocabulary.english(['Os-lo'])), ['OSLO'])

    def test_custom_vocabulary_in_another_alphabet(self):
        vocabulary = Vocabulary(parse_words('# comment\nя\nтебя\nлюблю\nочень\nдом\nкот\nмир\nсад\n'))
        text = 'Ясно тогда ели белые яблоки люди юга близ леса юные'
        self.assertEqual([m.text for m in decipher(text, vocabulary=vocabulary)], ['ТЕБЯ ЛЮБЛЮ'])

    def test_same_letters_are_reported_once(self):
        self.assertEqual(len(find(spell('thanksgiving', '.\n').title())), 1)

    def test_repeating_structure_is_not_a_message(self):
        play = '\n\n'.join(f'{name}. Good day.' for name in ['ROMEO', 'ORSINO'] * 60)
        index = '\n'.join(sorted(FILLER.values())) + '\n' + '\n'.join(sorted(FILLER.values()))
        self.assertEqual(find(play), [])
        self.assertEqual(find(index), [])

    def test_chance_bounds_the_false_alarms_in_random_letters(self):
        rng = random.Random(1)
        letters, weights = zip(*ENGLISH.initials.items())
        texts, hits = 300, 0
        for _ in range(texts):
            text = spell(''.join(rng.choices(letters, weights, k=300)))
            hits += len(find(text, by=['word'], threshold=1))
        self.assertLess(hits, texts * 0.1)

    def test_more_text_and_more_readings_make_a_hit_less_convincing(self):
        message = spell('meet me tonight')
        ordinary = (ROOT / 'examples' / 'random.txt').read_text(encoding='utf-8')
        alone = decipher(message, vocabulary=ENGLISH)[0].chance
        buried = decipher(message + ' ' + ordinary, vocabulary=ENGLISH, by=['word'])[0].chance
        # Words and sentences: the text has too few lines and paragraphs to search those.
        buried_in_two = decipher(message + ' ' + ordinary, vocabulary=ENGLISH)[0].chance
        self.assertLess(alone, buried)
        self.assertAlmostEqual(buried_in_two / buried, 2)

    def test_texts_without_enough_letters(self):
        for text in '', ' \n', '123 456', 'One', 'Two words':
            self.assertEqual(find(text), [])

    def test_threshold_must_be_positive(self):
        with self.assertRaises(ValueError):
            decipher('text', threshold=0, vocabulary=ENGLISH)


class VocabularyTest(unittest.TestCase):
    def test_probabilities_of_all_words_sum_to_at_most_one(self):
        known = sum(2 ** bits for bits in Vocabulary.english(['escape', 'larson']).bits.values())
        self.assertLessEqual(known + 2 ** ENGLISH.unknown_start, 1 + 1e-9)

    def test_spelling_probabilities_sum_to_at_most_one(self):
        alphabet = 'abcdefghijklmnopqrstuvwxyz$'
        for before in ('^^', '^q', 'th', 'zx', *map(''.join, product('ae', 'ns'))):
            self.assertLessEqual(sum(2 ** ENGLISH.unknown_letter(before, c) for c in alphabet), 1 + 1e-9)

    def test_empty_word_list(self):
        with self.assertRaises(ValueError):
            Vocabulary([])


if __name__ == '__main__':
    unittest.main()
