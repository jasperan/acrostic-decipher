"""Command line interface."""

import argparse
import codecs
import json
import os
import re
import shutil
import sys
import unicodedata
from collections.abc import Iterable, Sequence
from typing import TextIO

from acrostic_decipher import __version__
from acrostic_decipher.model import Vocabulary, parse_words
from acrostic_decipher.readings import UNITS, Reading, read
from acrostic_decipher.search import DEFAULT_THRESHOLD, Message, decipher

FOUND, NOT_FOUND, FAILED = 0, 1, 2
# A text with at most this many words is short enough to print its letters unasked.
_SHOW_LETTERS = 60
# For such a text, also show the best candidates below the threshold, if they are not hopeless.
_NEAR_MISS = 50
_CHUNK = re.compile(r'\S+')
_EXAMPLES = """\
examples:
  acrostic-decipher letter.txt            read one file
  pbpaste | acrostic-decipher             read standard input
  acrostic-decipher --by line poems/*.txt only try the first letter of every line
  acrostic-decipher --expect "Dan,Oslo" letter.txt
                                          words you have a reason to look for
  acrostic-decipher --letters letter.txt  show the raw letters and judge for yourself

Exit status is 0 if a message was found, 1 if none was, 2 on an error.
"""


class InputError(Exception):
    """A file that cannot be read as text."""


def _complain(message: str) -> None:
    print(f'acrostic-decipher: {_inert(message)}', file=sys.stderr)


def _comma_list(value: str) -> list[str]:
    return [item for part in value.split(',') if (item := part.strip())]


def _units(value: str) -> list[str]:
    units = [item.lower().removesuffix('s') for item in _comma_list(value)]
    for unit in units:
        if unit not in UNITS:
            raise argparse.ArgumentTypeError(f'{unit!r} is not one of {", ".join(UNITS)}')
    if not units:
        raise argparse.ArgumentTypeError(f'expected one or more of {", ".join(UNITS)}')
    return units


def _encoding(value: str) -> str:
    try:
        return codecs.lookup(value).name
    except LookupError:
        raise argparse.ArgumentTypeError(f'unknown encoding {value!r}') from None


def _positive(value: str) -> float:
    try:
        number = float(value)
    except ValueError:
        number = 0
    if not 0 < number < float('inf'):
        raise argparse.ArgumentTypeError(f'{value!r} is not a number greater than 0')
    return number


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog='acrostic-decipher',
        description='Find messages hidden in the first letters of the words, lines, sentences or '
                    'paragraphs of a text, and say how likely each one is to be a coincidence.',
        epilog=_EXAMPLES,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument('files', nargs='*', metavar='FILE', help="text files to read; '-' is standard input")
    parser.add_argument(
        '--by', type=_units, action='extend', metavar='UNIT',
        help=f'take one letter per UNIT: {", ".join(UNITS)} (comma-separated; default: try all)')
    parser.add_argument('--last', action='store_true', help='also try the last letters')
    parser.add_argument(
        '--expect', type=_comma_list, action='extend', default=[], metavar='WORDS',
        help='comma-separated words or names that are likely to be in the message')
    parser.add_argument(
        '--words', metavar='FILE',
        help='replace the English vocabulary with this list: one word per line, most frequent first')
    parser.add_argument(
        '--threshold', type=_positive, default=DEFAULT_THRESHOLD, metavar='N',
        help='report messages expected at most N times per text by coincidence; lower is stricter '
             '(default: %(default)g)')
    parser.add_argument(
        '--encoding', type=_encoding, metavar='NAME',
        help='encoding of the text, such as cp1251 (default: UTF-8, else Windows-1252)')
    output = parser.add_mutually_exclusive_group()
    output.add_argument('--letters', action='store_true', help='print the letters of every reading and stop')
    output.add_argument('--json', action='store_true', help='print one JSON object per message')
    parser.add_argument('--color', choices=('auto', 'always', 'never'), default='auto', help='default: auto')
    parser.add_argument('--version', action='version', version=f'%(prog)s {__version__}')
    return parser


def _decode(data: bytes, encoding: str | None) -> str:
    if encoding:
        try:
            return data.decode(encoding)
        except UnicodeError as error:
            raise InputError(f'this is not {encoding} text') from error
    # The UTF-32 marks come first, because one of them starts with a UTF-16 mark.
    for marks, name in (
        ((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE), 'utf-32'), ((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE), 'utf-16'),
    ):
        if data.startswith(marks):
            return data.decode(name, errors='replace')
    if b'\0' in data:
        raise InputError('this is not a text file (if it is, name its --encoding)')
    try:
        return data.decode('utf-8-sig')
    except UnicodeDecodeError:
        return data.decode('cp1252', errors='replace')


def _read_text(path: str, encoding: str | None = None) -> str:
    try:
        if path == '-':
            data = sys.stdin.buffer.read()
        else:
            with open(path, 'rb') as file:
                data = file.read()
    except OSError as error:
        raise InputError(error.strerror or str(error)) from error
    return _decode(data, encoding)


def _inert(text: str) -> str:
    """Escape control and invisible formatting characters, so that a text cannot drive the terminal."""
    return ''.join(
        c.encode('unicode_escape').decode('ascii') if unicodedata.category(c) in ('Cc', 'Cf', 'Cs') else c
        for c in text
    )


def _line_number(text: str, at: int) -> int:
    return 1 + text.count('\n', 0, at) + text.count('\r', 0, at) - text.count('\r\n', 0, at)


def _flat(text: str) -> str:
    return _inert(' '.join(text.split()))


def _odds(chance: float) -> str:
    if chance > 1:
        return f'Expect up to {chance:,.0f} as good by coincidence in a text like this.'
    weak = 'Weak. ' if chance > 0.1 else ''
    against = 1 / chance
    if against >= 1e12:
        return 'Odds of a coincidence: less than 1 in a trillion.'
    for size, name in (1e9, ' billion'), (1e6, ' million'), (1, ''):
        if against >= size:
            amount = float(f'{against / size:.2g}')
            return f'{weak}Odds of a coincidence: at most 1 in {amount:,.{0 if amount >= 10 else 1}f}{name}.'
    raise AssertionError('unreachable: chance is at most 1 here')


class _Report:
    def __init__(self, out: TextIO, color: bool):
        self._out = out
        self._color = color
        self._width = max(40, min(100, shutil.get_terminal_size((88, 24)).columns))

    def _style(self, code: str, text: str) -> str:
        return f'\033[{code}m{text}\033[0m' if self._color else text

    def message(self, text: str, message: Message) -> None:
        first_line = _line_number(text, message.positions[0])
        last_line = _line_number(text, message.positions[-1])
        where = f'line {first_line}' if first_line == last_line else f'lines {first_line}-{last_line}'
        end = 'Last' if message.last else 'First'
        print(f'  {self._style("1;32", _inert(message.text))}', file=self._out)
        print(f'  {end} letter of every {message.unit}, {where}.', file=self._out)
        print(f'  {_odds(message.chance)}\n', file=self._out)
        if message.unit == 'word':
            self._passage(text, message)
        else:
            self._table(text, message)

    def _passage(self, text: str, message: Message) -> None:
        """Quote the passage with the letters of the message marked."""
        start, stop = message.spans[0][0], message.spans[-1][1]
        while start and not text[start - 1].isspace():
            start -= 1
        while stop < len(text) and not text[stop].isspace():
            stop += 1
        marked = set(message.positions)
        row, used = '', 0
        for chunk in _CHUNK.finditer(text, start, stop):
            word, size = '', 0
            for at in range(*chunk.span()):
                char = _inert(text[at])
                word += self._style('1;32', f'[{char}]') if at in marked else char
                size += len(char) + 2 * (at in marked)
            if row and used + 1 + size > self._width - 4:
                print(f'    {row}', file=self._out)
                row, used = '', 0
            row += f' {word}' if row else word
            used += size + 1
        print(f'    {row}', file=self._out)

    def _table(self, text: str, message: Message) -> None:
        """List the units, one per row, behind the letter that each of them contributes."""
        number = len(str(_line_number(text, message.positions[-1])))
        room = self._width - number - 9
        for (start, stop), at in zip(message.spans, message.positions):
            line = _line_number(text, start)
            quote = _flat(text[start:stop])
            if len(quote) > room:
                quote = '…' + quote[-room + 1:] if message.last else quote[:room - 1] + '…'
            letter = _inert(text[at].upper())
            print(f'    {self._style("2", f"{line:>{number}}")}  {self._style("1;32", letter)}  {quote}',
                  file=self._out)


def _readings(text: str, by: Iterable[str], last: bool) -> list[Reading]:
    return read(text, by) + (read(text, by, last=True) if last else [])


def _letters(readings: Iterable[Reading]) -> str:
    return '\n'.join(
        f'  {f"{'last' if r.last else 'first'} of every {r.unit}":26}{_inert(r.letters)}' for r in readings)


def _nothing_found(name: str, readings: list[Reading], near: list[Message]) -> str:
    if not any(reading.letters for reading in readings):
        return f'{_inert(name)}: there are no letters to read.'
    counts = {reading.unit: len(reading.letters) for reading in readings}
    tried = ', '.join(f'{count:,} {unit}{"" if count == 1 else "s"}' for unit, count in counts.items())
    summary = f'{_inert(name)}: no hidden message found in {tried}.\n'
    if max(counts.values()) == 1:
        return summary.rstrip()
    if max(counts.values()) > _SHOW_LETTERS:
        return summary + 'Add --letters to see the letters and judge for yourself.'
    summary += 'Judge for yourself:\n' + _letters(r for r in readings if len(r.letters) > 1)
    for message in near[:3]:
        summary += (f'\nClosest: {message.text}, {"last" if message.last else "first"} letter of every {message.unit}. '
                    + _odds(message.chance))
    return summary


def _as_json(name: str, text: str, message: Message) -> dict[str, object]:
    return {
        'file': name,
        'message': message.text,
        'chance': message.chance,
        'letter': 'last' if message.last else 'first',
        'unit': message.unit,
        'line': _line_number(text, message.positions[0]),
        'positions': message.positions,
    }


def _vocabulary(words_file: str | None, expected: Iterable[str]) -> Vocabulary:
    if words_file is None:
        return Vocabulary.english(expected)
    try:
        return Vocabulary(parse_words(_read_text(words_file)), expected=expected)
    except (InputError, ValueError) as error:
        raise InputError(f'{words_file}: {error}') from error


def _run(args: argparse.Namespace) -> int:
    by = args.by or UNITS
    use_color = args.color == 'always' or (
        args.color == 'auto' and sys.stdout.isatty() and not os.environ.get('NO_COLOR')
        and os.environ.get('TERM') != 'dumb')
    report = _Report(sys.stdout, use_color)
    vocabulary = None if args.letters else _vocabulary(args.words, args.expect)
    texts = hits = 0
    failed = False

    for path in args.files or ['-']:
        name = '(standard input)' if path == '-' else path
        try:
            text = _read_text(path, args.encoding)
        except InputError as error:
            _complain(f'{name}: {error}')
            failed = True
            continue
        texts += 1

        if args.letters:
            print(f'{_inert(name)}\n{_letters(_readings(text, by, args.last))}')
            continue

        messages = decipher(text, by=by, last=args.last, threshold=args.threshold, vocabulary=vocabulary)
        hits += bool(messages)
        if args.json:
            for message in messages:
                print(json.dumps(_as_json(name, text, message)))
        elif messages:
            print(f'{_inert(name)}\n')
            for message in messages:
                report.message(text, message)
                print()
        elif len(args.files) <= 1:
            readings = _readings(text, by, args.last)
            near = []
            if max(len(reading.letters) for reading in readings) <= _SHOW_LETTERS:
                near = decipher(text, by=by, last=args.last, threshold=_NEAR_MISS, vocabulary=vocabulary)
            print(_nothing_found(name, readings, near))

    if args.letters:
        return FAILED if failed else FOUND
    if len(args.files) > 1 and not args.json:
        print(f'{hits} of {texts} texts hold a hidden message.')
    return FAILED if failed else FOUND if hits else NOT_FOUND


def main(argv: Sequence[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if not args.files and sys.stdin.isatty():
        parser.print_usage(sys.stderr)
        _complain('no text given: name a file or pipe one in (see --help)')
        return FAILED
    for stream in sys.stdout, sys.stderr:
        stream.reconfigure(errors='backslashreplace')
    try:
        status = _run(args)
        sys.stdout.flush()
        return status
    except InputError as error:
        _complain(str(error))
        return FAILED
    except KeyboardInterrupt:
        return 130
    except BrokenPipeError:
        # The reader (head, less) went away. Point stdout elsewhere so the exit flush stays quiet.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 141
