# Changelog

## 1.0.1 (2026-12-28)

- Published on PyPI: `pip install acrostic-decipher`. The program is the same as 1.0.0.
- The README has an animation and a film.

## 1.0.0 (2026-12-28)

The tool now reports messages with the odds that they are a coincidence, instead of every dictionary word that
happens to occur.

### Added

- Reads any files you name, or standard input.
- Takes letters by line, sentence and paragraph as well as by word, and last letters with `--last`.
- Finds messages of several words, across sentences, including names that are in no dictionary.
- Shows the text behind every hit.
- `--expect`, `--words`, `--letters`, `--json`, `--threshold`, `--encoding`.
- Reads UTF-8, UTF-16 and Windows-1252 files whatever the locale.
- Can be installed as a command and imported as a Python package.
- A benchmark, `bench/run.py`.

### Changed: moving from 0.1

- `python src/main.py` no longer reads `data/text.txt`. Name the file: `python3 src/main.py my-text.txt`.
  The old sample is `examples/random.txt`.
- To use your own word list, pass `--words my-list.txt` instead of replacing `data/lemmas_and_words.txt`. The order of
  the list now matters: most frequent first.
- The lines `word -> letters ||| Full sentence: ...` are gone. Use `--json` in scripts, or `--letters` for the raw
  letters.
- `process_acrostic()` is replaced by `acrostic_decipher.decipher()`, which returns results instead of printing.
- The exit status is 1 when nothing is found.
- `install.sh` stops with an error when an update fails, instead of reporting success.

### Removed

- `docs/wordFrequency.xlsx` and `data/additional_datasets/`. What the tool needs from them is in the package.

### Fixed

- The README gave the license as MIT. It is the Apache License 2.0, as in `LICENSE`.
- The README command for choosing the install directory set the variable for `curl` instead of `bash`.
