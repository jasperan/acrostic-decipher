import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
MAIN = os.path.join(ROOT, 'src', 'main.py')

sys.path.insert(0, os.path.join(ROOT, 'src'))

from main import process_acrostic  # noqa: E402


def _run(words, text):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        process_acrostic(words, text)
    return buf.getvalue()


def _run_script(script, cwd):
    return subprocess.run(
        [sys.executable, script], check=False, cwd=cwd, capture_output=True,
        encoding='utf-8', errors='replace', timeout=60,
    )


class AcrosticTest(unittest.TestCase):
    def test_acrostic_is_the_first_letter_of_each_word(self):
        self.assertEqual(
            _run(['ski'], 'Soft kittens inspire me'),
            'ski -> Skim ||| Full sentence: Soft kittens inspire me\n',
        )

    def test_text_is_split_into_sentences_on_period_space(self):
        # Unsplit, the two acrostics would join into 'AbCd' and contain 'abc'.
        self.assertEqual(_run(['abc'], 'Aa bb. Cc dd'), '')
        # A period without a following space does not end the sentence.
        self.assertEqual(
            _run(['abd'], 'Aa bb.Cc dd'),
            'abd -> Abd ||| Full sentence: Aa bb.Cc dd\n',
        )

    def test_match_is_a_case_insensitive_substring_of_the_acrostic(self):
        out = _run(['SKI', 'kim', 'smi'], 'Soft kittens inspire me')
        self.assertEqual(out.splitlines(), [
            'SKI -> Skim ||| Full sentence: Soft kittens inspire me',
            'kim -> Skim ||| Full sentence: Soft kittens inspire me',
        ])

    def test_words_shorter_than_three_characters_are_ignored(self):
        out = _run(['sk', 'ki', 'ski'], 'Soft kittens inspire me')
        self.assertEqual(out.splitlines(), ['ski -> Skim ||| Full sentence: Soft kittens inspire me'])

    def test_blank_tokens_contribute_no_letter(self):
        self.assertEqual(
            _run(['ski'], 'Soft   kittens \t inspire \n me'),
            'ski -> Skim ||| Full sentence: Soft   kittens \t inspire \n me\n',
        )

    def test_every_matching_sentence_is_reported_with_its_full_sentence(self):
        out = _run(['kim', 'ski'], 'Soft kittens inspire me. Sleepy kids in bed. Tigers hunt')
        self.assertEqual(out.splitlines(), [
            'kim -> Skim ||| Full sentence: Soft kittens inspire me',
            'ski -> Skim ||| Full sentence: Soft kittens inspire me',
            'ski -> Skib ||| Full sentence: Sleepy kids in bed',
        ])


class ScriptTest(unittest.TestCase):
    def test_shipped_sample_runs_from_any_working_directory(self):
        with tempfile.TemporaryDirectory() as cwd:
            proc = _run_script(MAIN, cwd)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.splitlines()[:2], ['Loaded words OK', 'Loaded text OK'])

    def test_script_reads_the_data_directory_next_to_src(self):
        with tempfile.TemporaryDirectory() as project, tempfile.TemporaryDirectory() as cwd:
            os.mkdir(os.path.join(project, 'src'))
            os.mkdir(os.path.join(project, 'data'))
            shutil.copy(MAIN, os.path.join(project, 'src', 'main.py'))
            files = {
                'lemmas_and_words.txt': 'ski\nzzz\n',
                'text.txt': 'Soft kittens inspire me. Tigers hunt.',
            }
            for name, content in files.items():
                with open(os.path.join(project, 'data', name), 'w', encoding='utf-8') as f:
                    f.write(content)
            proc = _run_script(os.path.join(project, 'src', 'main.py'), cwd)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(
            proc.stdout,
            'Loaded words OK\nLoaded text OK\nski -> Skim ||| Full sentence: Soft kittens inspire me\n',
        )


if __name__ == '__main__':
    unittest.main()
