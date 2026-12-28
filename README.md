# Acrostic Decipher

Finds messages hidden in the first letters of a text, and tells you how likely each one is to be a coincidence.

It is meant for people who have to look at a lot of text and wonder: investigators and mail screeners, literary
scholars, puzzle and CTF players. It needs Python 3.12 or newer and nothing else, and no text leaves your machine.

![acrostic-decipher finds ESCAPE SUNDAY in the first letters of the sentences of a letter](docs/letter.svg)

That letter is [`examples/letter.txt`](examples/letter.txt). Read it normally first: nothing in it looks odd.

## Install

With [uv](https://docs.astral.sh/uv/) or [pipx](https://pipx.pypa.io/):

```bash
uv tool install git+https://github.com/jasperan/acrostic-decipher
pipx install git+https://github.com/jasperan/acrostic-decipher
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
also how to search in another language; any alphabet works.

The exit status is 0 if something was found, 1 if nothing was, and 2 on an error, as with `grep`.

From Python:

```python
from acrostic_decipher import decipher

for message in decipher(open("letter.txt").read()):
    print(message.text, message.chance, message.unit, message.positions)
```

## What the odds mean

Any long text spells words by accident. The bundled [`examples/random.txt`](examples/random.txt) is 1,000 random
words, and its initials contain *had*, *sit*, *die*, *fist* and *gram*. Listing them would tell you nothing.

So each stretch of letters gets two probabilities: that somebody spelled it on purpose, using a model of English words
and names, and that ordinary text produced it, using how often words start with each letter. Their ratio, corrected
for the length of the text and the number of ways it was read, gives an upper estimate of how many hits this good to
expect by coincidence. Hits above 1 are not shown; `--threshold 0.01` is stricter. The derivation is at the top of
[`search.py`](src/acrostic_decipher/search.py).

The odds say that the letters are unlikely to be an accident. They do not say who did it or why, and a text with
regular structure can still fool them: the column headers *Jul Aug Sep Oct Nov* spell JASON.

## How well it works

Run `python3 bench/run.py` to reproduce these numbers. It downloads about 20 MB and takes a minute.

**Whole books.** In eleven books, 2.3 million words from *Alice* to all of Shakespeare, it reports nothing. The same
books with their words shuffled: nothing again. It reads about 115,000 words per second.

**Known acrostics.** On 55 [Wikisource](https://en.wikisource.org) pages with labelled acrostics it finds 51 of the
59 that have six letters or more, and 6 of the 11 shorter ones. The misses are mostly Latin, old spelling, or damaged
by scanning.

**Length matters most.** Everyday phrases, hidden one letter per word in 160 words of a novel:

| Letters in the message | Found | Recovered exactly |
|---|---|---|
| 5 to 7 | 38% | 38% |
| 8 to 10 | 52% | 35% |
| 11 to 14 | 91% | 53% |
| 15 or more | 100% | 66% |

"Found" means at least half of the message was reported in one piece. A four-letter HELP
in a long letter is not reported, because letters like that turn up by accident all the time. If you suspect one, use
`--letters` and your own judgement.

It does not look for every *n*th letter, diagonals, or letters inside words.

## Related work

[AcrosticSleuth](https://github.com/acrostics/acrostic-sleuth) ranks acrostics in large corpora in English, French,
Russian and Latin, and its [paper](https://aclanthology.org/2025.findings-naacl.414) is the best introduction to the
subject. It introduced the idea used here of comparing a language model with chance, and its labelled pages are the
benchmark above. Use it for gigabytes of text or for those languages. This project adds odds you can read,
messages spelled by sentences and paragraphs, and the marked-up text behind each hit.

## Development

```bash
python3 -m unittest discover -s tests
```

The package has no dependencies, and a test keeps it that way. See [CHANGELOG.md](CHANGELOG.md) for what changed since
0.1, including how to move over.

## Credits and license

Code: [Apache License 2.0](LICENSE). Word lists, in [`src/acrostic_decipher/data`](src/acrostic_decipher/data):

- `words.txt`: the free top 5,000 list of [wordfrequency.info](https://www.wordfrequency.info), edited
- `rare_words.txt`: [dwyl/english-words](https://github.com/dwyl/english-words)
- `first_names.txt`, `surnames.txt`: 1990 US Census, public domain
- `pairs.txt`: counted from public domain novels on [Project Gutenberg](https://www.gutenberg.org)

`examples/carroll.txt` is the closing poem of *Through the Looking-Glass* (1871).
