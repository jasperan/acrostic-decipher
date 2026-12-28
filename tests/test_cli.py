import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAIN = ROOT / 'src' / 'main.py'
LETTER = str(ROOT / 'examples' / 'letter.txt')
RANDOM = str(ROOT / 'examples' / 'random.txt')


def run(*args, stdin=b'', **env):
    return subprocess.run(
        [sys.executable, str(MAIN), *args], input=stdin, capture_output=True, timeout=60, check=False,
        env={**os.environ, 'PYTHONIOENCODING': 'utf-8', **env}, cwd=tempfile.gettempdir(),
    )


class CliTest(unittest.TestCase):
    def test_exit_status(self):
        self.assertEqual(run(LETTER).returncode, 0)
        self.assertEqual(run(RANDOM).returncode, 1)
        self.assertEqual(run(LETTER, 'missing.txt').returncode, 2)
        self.assertEqual(run('--by', 'page', LETTER).returncode, 2)

    def test_report_shows_the_message_and_the_text_behind_it(self):
        out = run(LETTER).stdout.decode()
        self.assertIn('  ESCAPE SUNDAY\n  First letter of every sentence, lines 3-10.\n', out)
        self.assertIn('\n     3  E  Everything here is fine, so please stop worrying.\n', out)

    def test_word_messages_are_marked_in_the_text(self):
        proc = run(stdin=b'He said: big rain in north Glasgow, my old "new" exhaust yesterday.')
        self.assertIn('[b]ig [r]ain [i]n [n]orth [G]lasgow [m]y [o]ld [n]ew [e]xhaust [y]esterday',
                      proc.stdout.decode())

    def test_a_bad_file_does_not_stop_the_others(self):
        with tempfile.TemporaryDirectory() as directory:
            binary = os.path.join(directory, 'image.png')
            Path(binary).write_bytes(b'\x89PNG\0\0')
            proc = run('missing.txt', binary, directory, LETTER)
        self.assertEqual(proc.returncode, 2)
        self.assertIn(b'ESCAPE SUNDAY', proc.stdout)
        self.assertEqual(len(proc.stderr.splitlines()), 3)
        self.assertNotIn(b'Traceback', proc.stderr)

    def test_json_is_one_object_per_message(self):
        proc = run('--json', LETTER, RANDOM)
        [line] = proc.stdout.splitlines()
        record = json.loads(line)
        self.assertEqual(
            {k: record[k] for k in ('file', 'message', 'unit', 'letter', 'line')},
            {'file': LETTER, 'message': 'ESCAPE SUNDAY', 'unit': 'sentence', 'letter': 'first', 'line': 3})
        text = Path(LETTER).read_text(encoding='utf-8')
        self.assertEqual(''.join(text[p] for p in record['positions']), 'ESCAPESUNDAY')

    def test_encodings(self):
        text = 'Élan\nsome\ncafé\nants\npark\nevery\ntown\nold\nnight\nice\ngold\nhat\nten\n'
        for encoding in 'utf-8', 'utf-8-sig', 'utf-16', 'cp1252':
            with self.subTest(encoding):
                self.assertIn(b'ESCAPE TONIGHT', run('--by', 'lines', stdin=text.encode(encoding)).stdout)

    def test_text_cannot_send_control_sequences_to_the_terminal(self):
        text = Path(LETTER).read_text(encoding='utf-8').replace('fine', '\x1b]52;c;AAAA\x07\u202efine\x9b2J')
        proc = run(stdin=text.encode())
        out = proc.stdout.decode()
        self.assertIn('ESCAPE SUNDAY', out)
        self.assertIn('\\x1b]52;c;AAAA\\x07\\u202efine\\x9b', out)
        self.assertTrue(all(c == '\n' or c.isprintable() for c in out))

    def test_a_short_word_is_found_but_called_weak(self):
        out = run(stdin=b'Hello every lovely person').stdout.decode()
        self.assertIn('  HELP\n', out)
        self.assertIn('Weak. Odds of a coincidence: at most 1 in ', out)

    def test_letters(self):
        out = run('--letters', '--last', '--by', 'word', stdin=b'Ann sees Bob').stdout.decode()
        self.assertEqual([line.split()[-1] for line in out.splitlines()[1:]], ['asb', 'nsb'])

    def test_letters_of_a_short_text_are_shown_when_nothing_is_found(self):
        out = run(stdin=b'Xylophones quietly jam').stdout.decode()
        self.assertIn('no hidden message found in 3 words, 1 line', out)
        self.assertIn('first of every word       xqj\n', out)
        self.assertIn('--letters', run(RANDOM).stdout.decode())
        self.assertIn('no letters to read', run(stdin=b' 12 \n').stdout.decode())

    def test_word_list_option(self):
        with tempfile.TemporaryDirectory() as directory:
            words = os.path.join(directory, 'words.txt')
            Path(words).write_text('zug\nabfahrt\nhund\nkatze\nbaum\nhaus\n', encoding='utf-8')
            proc = run('--words', words, stdin=b'Am Bahnhof fand Anna hinten rechts Tee.')
            Path(words).write_text('', encoding='utf-8')
            empty = run('--words', words, LETTER)
        self.assertIn(b'ABFAHRT', proc.stdout)
        self.assertEqual(empty.returncode, 2)
        self.assertIn(b'the word list is empty', empty.stderr)

    def test_color_only_when_asked_or_on_a_terminal(self):
        self.assertNotIn(b'\x1b', run(LETTER).stdout)
        self.assertIn(b'\x1b[1;32mESCAPE SUNDAY', run('--color', 'always', LETTER).stdout)


if __name__ == '__main__':
    unittest.main()
