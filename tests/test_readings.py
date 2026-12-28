import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))

from acrostic_decipher import read


def letters(text, unit, last=False):
    return read(text, [unit], last=last)[0].letters


class ReadingsTest(unittest.TestCase):
    def test_words(self):
        self.assertEqual(letters("Don't stop — well-known 'quotes', 42 times", 'word'), 'dswqt')

    def test_lines_skip_blank_and_letterless_ones(self):
        self.assertEqual(letters('Ann\n\n  * bee\r\n***\n12. "Cat"\rdog', 'line'), 'abcd')

    def test_sentences(self):
        self.assertEqual(letters('One. Two! "Three?" Four… Five', 'sentence'), 'ottff')

    def test_sentences_do_not_end_at_abbreviations_initials_or_decimals(self):
        self.assertEqual(letters('Ask Mr. Hill or J. Smith, e.g. today. It cost 3.50 then.', 'sentence'), 'ai')

    def test_the_word_i_can_end_a_sentence(self):
        self.assertEqual(letters('So do I. Then go.', 'sentence'), 'st')

    def test_a_blank_line_ends_a_sentence(self):
        self.assertEqual(letters('Dear Mum,\n\nAll is well.', 'sentence'), 'da')

    def test_paragraphs(self):
        for newline in '\n', '\r\n', '\r':
            text = 'Ann\nate\n \nBob\n\nCat'.replace('\n', newline)
            self.assertEqual(letters(text, 'paragraph'), 'abc')
            self.assertEqual(letters(text, 'line'), 'aabc')

    def test_last_letters(self):
        text = "The end, (really)!\nIt's café 9."
        self.assertEqual(letters(text, 'word', last=True), 'edyse')
        self.assertEqual(letters(text, 'line', last=True), 'ye')

    def test_accents_are_dropped_whether_composed_or_not(self):
        self.assertEqual(letters('Élan e\u0301tude Øre Straße ñu', 'word'), 'eeosn')

    def test_other_alphabets(self):
        self.assertEqual(letters('Привет Ёжик', 'word'), 'пе')

    def test_vowel_points_do_not_split_words(self):
        self.assertEqual(letters('שָׁלוֹם עוֹלָם', 'word'), 'שע')
        self.assertEqual(letters('كِتَابٌ جَدِيدٌ', 'word'), 'كج')

    def test_a_long_run_of_dots_is_read_in_linear_time(self):
        started = time.perf_counter()
        self.assertEqual(letters('One ' + '.' * 200_000 + 'x two. Three', 'sentence'), 'ot')
        self.assertLess(time.perf_counter() - started, 5)

    def test_letter_spaced_print_is_not_read_as_words(self):
        self.assertEqual(letters('C H A P T E R one', 'word'), 'o')
        self.assertEqual(letters('So I a car buy', 'word'), 'siacb')

    def test_positions_point_at_the_letters(self):
        text = '  "Ann" ate.\n\nBob  did.'
        for unit in 'word', 'line', 'sentence', 'paragraph':
            for last in False, True:
                reading = read(text, [unit], last=last)[0]
                self.assertEqual(''.join(text[p].lower() for p in reading.positions), reading.letters)
                for (start, stop), position in zip(reading.spans, reading.positions):
                    self.assertTrue(start <= position < stop)

    def test_unknown_unit(self):
        with self.assertRaisesRegex(ValueError, "'page'"):
            read('text', ['page'])


if __name__ == '__main__':
    unittest.main()
