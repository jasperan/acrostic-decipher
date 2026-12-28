"""Find messages hidden in the first (or last) letters of a text."""

from acrostic_decipher.model import Vocabulary, parse_words
from acrostic_decipher.readings import UNITS, Reading, read
from acrostic_decipher.search import DEFAULT_THRESHOLD, Message, decipher

__version__ = '1.0.1'

__all__ = [
    'DEFAULT_THRESHOLD', 'UNITS', 'Message', 'Reading', 'Vocabulary', 'decipher', 'parse_words', 'read',
]
