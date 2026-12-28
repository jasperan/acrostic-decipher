"""Measure what the tool finds and what it wrongly reports: python bench/run.py

Positives: the demo pages of AcrosticSleuth (Wikisource, public domain), with the labels of its
Acrostic Identification Dataset. Controls: whole books from Project Gutenberg, plus the same books
with their words shuffled. Length test: everyday phrases hidden, one letter per word, in the middle of
160 words of a novel. Everything is downloaded once into bench/.cache.
"""

import csv
import html
import io
import random
import sys
import tarfile
import time
import urllib.request
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / 'src'))

from acrostic_decipher import Vocabulary, decipher

CACHE = ROOT / '.cache'
PAGES = 'https://codeload.github.com/acrostics/acrostic-sleuth/tar.gz/10c90b04bcf20a6442c85f1d8f4f709c3ba6870b'
LABELS = (
    'https://raw.githubusercontent.com/acrostics/acrostic-identification-dataset/3f529996895514a061661824eac3707a892a8e13/labels/en.tsv'
)
BOOKS = {
    11: "Alice's Adventures in Wonderland", 98: 'A Tale of Two Cities', 100: 'Complete Works of Shakespeare',
    1041: "Shakespeare's Sonnets", 1322: 'Leaves of Grass', 1342: 'Pride and Prejudice',
    1661: 'Adventures of Sherlock Holmes', 2701: 'Moby Dick', 3207: 'Leviathan', 4300: 'Ulysses',
    8800: 'The Divine Comedy',
}

PHRASES = '''
help us; trust me; not guilty; stay away; he did it; run now; look up; go home; sell now; no exit;
i miss you; bring cash; lies again; meet at ten; wake up now; he is a thief; stop the vote; i hate this job;
hide the knife; pay me friday; leave him alone; they know my name; nobody is safe; follow the river; call my lawyer;
do not come back; watch the back door; the doctor is lying; wait until sunday; send more people;
the money is buried here; my brother has the keys; we leave before sunrise; tell my wife i love her;
nothing they say is true; the guard sleeps at three; look behind the old painting; they took my passport away;
this company is a fraud; meet me under the bridge
'''


def fetch(url: str, name: str) -> bytes:
    path = CACHE / name
    if not path.exists():
        CACHE.mkdir(exist_ok=True)
        print(f'downloading {url}', file=sys.stderr)
        with urllib.request.urlopen(url, timeout=120) as response:
            path.write_bytes(response.read())
    return path.read_bytes()


def book(number: int) -> str:
    url = f'https://www.gutenberg.org/cache/epub/{number}/pg{number}.txt'
    return fetch(url, f'pg{number}.txt').decode('utf-8-sig').replace('\r\n', '\n')


def labelled_pages() -> list[tuple[str, str, list[str]]]:
    """(page, text, acrostics labelled on it) for every demo page that has a label."""
    labels: dict[str, list[str]] = {}
    rows = csv.reader(io.StringIO(fetch(LABELS, 'labels.tsv').decode()), delimiter='\t', quoting=csv.QUOTE_NONE)
    next(rows)
    for _, acrostic, page in rows:
        name = html.unescape(page).removeprefix('Page:').replace('/', '')
        labels.setdefault(name, []).append(acrostic.replace('\u2581', ''))
    pages = []
    with tarfile.open(fileobj=io.BytesIO(fetch(PAGES, 'pages.tar.gz'))) as archive:
        for member in archive:
            if '/data/demo/' in member.name and member.isfile():
                name = html.unescape(Path(member.name).name.removesuffix('.txt'))
                if name in labels:
                    pages.append((name, archive.extractfile(member).read().decode('utf-8'), labels[name]))
    return sorted(pages)


def matches(found: str, label: str) -> bool:
    """A label counts as found if one hit holds at least half of it in one piece."""
    found = found.replace(' ', '').lower()
    block = SequenceMatcher(None, found, label, autojunk=False).find_longest_match()
    return 2 * block.size >= len(label)


def length_test(vocabulary: Vocabulary) -> None:
    novel = book(1661).split()
    rng = random.Random(0)
    results: dict[str, list[int]] = {}
    for phrase in ' '.join(PHRASES.split()).split('; '):
        letters = phrase.replace(' ', '')
        size = len(letters)
        group = '5-7' if size < 8 else '8-10' if size < 11 else '11-14' if size < 15 else '15 or more'
        tally = results.setdefault(group, [0, 0, 0])
        for _ in range(5):
            at = rng.randrange(5000, 90000)
            text = ' '.join([*novel[at:at + 80], *(f'{c}xx' for c in letters), *novel[at + 100:at + 180]])
            found = [m.text.replace(' ', '').lower() for m in decipher(text, vocabulary=vocabulary)]
            tally[0] += any(matches(message, letters) for message in found)
            tally[1] += letters in found
            tally[2] += 1
    print('\nphrases hidden in 160 words of prose')
    for group, (hits, exact, count) in results.items():
        print(f'  {group:>10} letters: found {hits / count:4.0%}, exactly {exact / count:4.0%}, of {count}')


def calibration(vocabulary: Vocabulary) -> None:
    levels = (1, 0.1, 0.01)
    chances = []
    texts = 0
    for number in BOOKS:
        text = book(number)
        # Whole paragraphs, collected until there are about as many words as in a one-page letter.
        letter: list[str] = []
        for paragraph in text.split('\n\n'):
            letter.append(paragraph)
            if sum(len(p.split()) for p in letter) >= 300:
                texts += 1
                chances += [m.chance for m in decipher('\n\n'.join(letter), vocabulary=vocabulary)]
                letter = []
    print(f'\nfalse alarms in {texts:,} pages of the books, 300 words or more each')
    for level in levels:
        print(f'  odds of {level:g} or less: {sum(c <= level for c in chances)}, where the odds allow {texts * level:,.0f}')


def main() -> None:
    started = time.perf_counter()
    vocabulary = Vocabulary.english()
    print(f'vocabulary loaded in {time.perf_counter() - started:.2f} s\n')

    total = {'6 letters or more': [0, 0, 0], '5 letters or fewer': [0, 0, 0]}
    missed, spurious = [], []
    pages = labelled_pages()
    for name, text, labels in pages:
        found = [m.text for m in decipher(text, vocabulary=vocabulary)]
        for label in labels:
            hit = any(matches(message, label) for message in found)
            group = total['6 letters or more' if len(label) >= 6 else '5 letters or fewer']
            group[0] += hit
            group[1] += 1
            group[2] += label in (message.replace(' ', '').lower() for message in found)
            if not hit:
                missed.append(f'{label.upper()} ({name})')
        spurious += [f'{m} ({name})' for m in found if not any(matches(m, label) for label in labels)]
    print(f'{len(pages)} pages with a labelled acrostic')
    for group, (hits, count, exact) in total.items():
        print(f'  found {hits} of {count} acrostics of {group}, {exact} exactly')
    print('  missed: ' + '\n          '.join(missed))
    print('  other hits: ' + ('\n              '.join(spurious) or 'none'))

    length_test(vocabulary)

    calibration(vocabulary)

    words = false_alarms = shuffled_alarms = 0
    spent = 0.0
    print('\nbooks')
    for number, title in BOOKS.items():
        text = book(number)
        started = time.perf_counter()
        found = decipher(text, vocabulary=vocabulary)
        elapsed = time.perf_counter() - started
        tokens = text.split(' ')
        random.Random(number).shuffle(tokens)
        shuffled = decipher(' '.join(tokens), vocabulary=vocabulary)
        words += (count := len(text.split()))
        spent += elapsed
        false_alarms += len(found)
        shuffled_alarms += len(shuffled)
        hits = ', '.join(f'{m.text} ({m.chance:.2g})' for m in found + shuffled) or 'nothing'
        print(f'  {title:34}{count:>9,} words {elapsed:6.1f} s   {hits}')
    print(f'{words:,} words, {words / spent:,.0f} words per second')
    print(f'hits: {false_alarms} in the books, {shuffled_alarms} in the shuffled books')


if __name__ == '__main__':
    main()
