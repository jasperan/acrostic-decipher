# Acrostic Decipher

Finds messages hidden in the first letters of a text, and tells you how likely each one is to be a coincidence.

![A letter splits into one row per sentence, a frame closes around the first letters, and they read ESCAPE SUNDAY](https://raw.githubusercontent.com/jasperan/acrostic-decipher/main/docs/demo.gif)

[Watch the film, 58 seconds](https://github.com/jasperan/acrostic-decipher/blob/main/docs/film.mp4)

It is meant for people who have to look at text and wonder: investigators and mail screeners, literary scholars, puzzle
and CTF players. It needs Python 3.12 or newer and nothing else, and no text leaves your machine.

![acrostic-decipher finds ESCAPE SUNDAY in the first letters of the sentences of a letter](https://raw.githubusercontent.com/jasperan/acrostic-decipher/main/docs/letter.svg)

Give it the whole of *Through the Looking-Glass* and it finds ALICE PLEASANCE LIDDELL at line 4,065: the real Alice, whose
name Lewis Carroll hid in the last poem.

## Install

With [uv](https://docs.astral.sh/uv/) or [pipx](https://pipx.pypa.io/):

```bash
uv tool install acrostic-decipher
# or
pipx install acrostic-decipher
```

Then try it on the letter above:

```bash
curl -fsSLO https://raw.githubusercontent.com/jasperan/acrostic-decipher/main/examples/letter.txt
acrostic-decipher letter.txt
```

Or run it from a checkout without installing anything:

```bash
git clone --depth 1 https://github.com/jasperan/acrostic-decipher.git
cd acrostic-decipher
python3 src/main.py examples/letter.txt
```

`install.sh` does the clone for you:
`curl -fsSL https://raw.githubusercontent.com/jasperan/acrostic-decipher/main/install.sh | bash`

## Use

```bash
acrostic-decipher letter.txt                 # one file
acrostic-decipher mail/*.txt                 # many files: prints only the ones with a hit
pbpaste | acrostic-decipher                  # standard input
acrostic-decipher --last letter.txt          # also try the last letters
acrostic-decipher --by line,sentence poem.txt
acrostic-decipher --expect "Dan,Oslo" letter.txt
acrostic-decipher --letters letter.txt       # just show the letters
acrostic-decipher --json mail/*.txt          # one JSON object per hit
```

By default it takes the first letter of every word, every line, every sentence and every paragraph. A message can
start and stop anywhere, may be split into words in any way, and may contain names that are in no dictionary.

`--expect` names words you have a reason to look for, such as a suspect or a town. They then need less evidence.
Choose them before you look at the letters, or the odds mean nothing.

`--words FILE` replaces the English vocabulary with your own list, one word per line, most frequent first. That is
also how to search in another language written in the Latin, Greek, Cyrillic, Hebrew or Arabic alphabet.

The exit status is 0 if something was found, 1 if nothing was, and 2 on an error, as with `grep`.

### From Python

```bash
pip install acrostic-decipher
```

```python
from acrostic_decipher import Vocabulary, decipher

text = open("letter.txt", encoding="utf-8").read()
for message in decipher(text):
    print(message.text, message.chance, message.unit, message.positions)

# Options, with their defaults except for the vocabulary. Build a vocabulary once and reuse it.
vocabulary = Vocabulary.english(expected=["Dan", "Oslo"])
decipher(text, by=["word", "line", "sentence", "paragraph"], last=False, threshold=1, vocabulary=vocabulary)
```

## What the odds mean

Any long text spells words by accident. The bundled [`examples/random.txt`](https://github.com/jasperan/acrostic-decipher/blob/main/examples/random.txt) is 1,000 random
words, and its initials contain *had*, *sit*, *die*, *fist* and *gram*. Listing them would tell you nothing.

So each stretch of letters gets two probabilities: that somebody spelled it on purpose, using a model of English words
and names, and that it came about by accident, taking letters at random as often as English words start with them.
Their ratio, corrected for the length of the text and the number of ways it was read, gives an upper estimate of how
many hits this good to expect by coincidence. Hits above 1 are not shown. The derivation is at the top of
[`search.py`](https://github.com/jasperan/acrostic-decipher/blob/main/src/acrostic_decipher/search.py).

Real text is not random letters, which matters in two ways:

- On ordinary prose the odds are far too cautious. In 6,399 innocent pages, 50 had a hit at all and 3 a hit with odds of
  1 in 10 or better.
- On text with a regular structure, such as tables, they can be too bold. The column headers *Jul Aug Sep Oct Nov* spell
  JASON.

The odds are per text. In a thousand innocent letters, expect around eight weak hits; for a batch like that,
`--threshold 0.01` keeps only the strong ones. And no odds can say who did it, or why.

## How well it works

Run `python3 bench/run.py` to reproduce these numbers. It downloads about 20 MB and takes two minutes.
The AcrosticSleuth rows are not part of the script: they are the output of its demo command, scored by the same rule.

**Whole books.** In eleven books, 2.3 million words from *Alice* to all of Shakespeare, it reports nothing. The same
books with their words shuffled: nothing again. It reads roughly 80,000 words per second.

**Known acrostics.** 55 [Wikisource](https://en.wikisource.org) pages come with 70 labelled acrostics. The table counts
one as found if a hit holds at least half of it in one piece, for this tool and for
[AcrosticSleuth](https://github.com/acrostics/acrostic-sleuth), a research tool that chose the pages:

| | Found | Recovered exactly |
|---|---|---|
| This tool, 6 letters or more | 49 of 59 | 29 |
| AcrosticSleuth, 6 letters or more | 48 of 59 | 30 |
| This tool, 5 letters or fewer | 6 of 11 | 0 |
| AcrosticSleuth, 5 letters or fewer | 3 of 11 | 0 |

The misses are short words, unusual names such as CHASTELARD, and names buried in very long pages.

**Length matters most.** Everyday phrases, hidden one letter per word in 160 words of a novel:

| Letters in the message | Found | Recovered exactly |
|---|---|---|
| 5 to 7 | 38% | 38% |
| 8 to 10 | 50% | 35% |
| 11 to 14 | 91% | 53% |
| 15 or more | 100% | 66% |

"Found" again means at least half of it in one piece. A four-letter HELP in a long letter is not
reported, because letters like that turn up by accident all the time. If you suspect one, use `--letters` and your own
judgement.

It does not look for messages written backwards, every *n*th letter, diagonals, or letters inside words. It reads a
text as it is, so HTML tags or a time stamp in front of every line hide a line acrostic: remove them first.

## Related work

[AcrosticSleuth](https://github.com/acrostics/acrostic-sleuth) ranks acrostics in large corpora in English, French,
Russian and Latin. Its [paper](https://aclanthology.org/2025.findings-naacl.414) is the best introduction to the subject
and the source of the idea used here, comparing a language model with chance. Use it for gigabytes of text or for those
languages. This project adds odds you can read, messages spelled by sentences and paragraphs, and the marked-up text
behind each hit.

## Development

```bash
python3 -m unittest discover -s tests
```

The package has no dependencies, and a test keeps it that way. See [CHANGELOG.md](https://github.com/jasperan/acrostic-decipher/blob/main/CHANGELOG.md) for what changed since
0.1, including how to move over.

## Credits and license

Code: [Apache License 2.0](https://github.com/jasperan/acrostic-decipher/blob/main/LICENSE). Word lists, in [`src/acrostic_decipher/data`](https://github.com/jasperan/acrostic-decipher/tree/main/src/acrostic_decipher/data):

- `words.txt`: the free top 5,000 list of [wordfrequency.info](https://www.wordfrequency.info), edited
- `rare_words.txt`: [dwyl/english-words](https://github.com/dwyl/english-words)
- `first_names.txt`, `surnames.txt`: 1990 US Census, public domain
- `pairs.txt`: counted from public domain novels on [Project Gutenberg](https://www.gutenberg.org)

`examples/carroll.txt` is the closing poem of *Through the Looking-Glass* (1871).
