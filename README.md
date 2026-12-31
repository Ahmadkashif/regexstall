# regexstall

One small text-search pattern can freeze a whole app when someone sends it the wrong text. regexstall finds those patterns in a Python project, and proves each one with a real run and the text that caused it.

![Six patterns from a made-up form, with the time each one took](demo/screenshot.png)

## Quick start

```sh
uv run regexstall demo                 # a made-up file, writes demo/index.html
uv run regexstall my_project/          # exit code 1 when a slow pattern is found
uv run regexstall --pattern '^(\w+\s?)*$'
```

`--limit` sets how many seconds count as slow (0.5 by default), `--longest` sets the longest text to try (10,000 characters), and `--all` also lists patterns that slow down but stay under the limit.

## How it works

1. **Find.** It reads the Python code without running it, and collects the patterns given to `re`, their flags, and whether they are used with `search`, `match` or `fullmatch`.
2. **Look for weak spots.** It turns each pattern into a small machine and looks for places where the same text can be read in more than one way. For each one it writes a text: a start, a piece to repeat, and an end that makes the match fail.
3. **Time it.** Each pattern gets a process of its own, with a hard limit on time and memory. The texts get longer until one run is slow or all are done. Nothing is called slow without a slow run.

No dependencies, no language model, no training.

## Measured results

The data is 63,352 patterns from published Python packages. 1,000 were used for design and 1,500 were set aside. The code was frozen (`study/frozen.sha256`) and the 1,500 were scored once. "Slow" means at least 0.5 seconds of processor time on a text of at most 10,000 characters, used with `re.search`.

regexstall found 177 slow patterns. To see what it misses, a separate attacker (`scripts/attacker.py`) tried a few hundred guessed texts on every pattern, without knowing anything of regexstall's analysis. Both use the same code to time a text. It slowed down 165.

| Way of finding them | Found, of the ones the separate attacker slowed down |
|---|---|
| regexstall | 130 of 165 |
| A repeat inside a repeat (text rule) | 9 of 165 |

- Either way of attacking showed 212 slow patterns. There were 35 that it missed. It had marked all 35 as "slows down, but stayed under the limit", and 30 of them came to 0.34 seconds or more. For three, its own texts caused no slowdown at all.
- No pattern that it called free of weak spots was slowed down by the separate attacker.
- The weak spots alone, without timing, are not enough: 212 of 654 patterns with a weak spot were shown to be slow. That is why it times them.
- The text rule flagged 26 patterns, and 10 of those were slow.
- Only 8 of the 177 were slow at 100 characters or fewer. Most need thousands of characters.

## Limits

- Good open tools for this problem already exist. regexstall was not compared with them, only with the text rule and the separate attacker.
- The time depends on your machine and Python version. A pattern near the limit can fall on either side.
- A slow pattern only matters if someone else can send it long text. The tool doesn't know where the text comes from.
- When it sees no direct use of a compiled pattern, it assumes `re.search` and says so. With `re.match` some of those are harmless.
- Patterns built while the program runs, and the `regex` package, are not checked. Patterns with more than 400 parts are not checked either (6 of 1,500 could not be read).
- Back-references and look-arounds are handled roughly in the analysis. The timing uses the real pattern.
- The separate attacker also misses some, so the true number of slow patterns is not known.
- The memory and processor limits need Linux or macOS. On Windows only the clock stops a run.

## Data

The patterns come from the artifact of "The Impact of Regular Expression Denial of Service (ReDoS) in Practice" (2018), CC BY 4.0. None are in this repository. See [DATA_LICENSES.md](DATA_LICENSES.md).

## Repeat the study

```sh
mkdir -p data/x && curl -L -o data/fse18.zip "https://zenodo.org/api/records/1294301/files/FSE18Artifact-DavisCoghlanServantLee.zip/content"
unzip -p data/fse18.zip '*uniquePatterns.tgz' | tar xz -C data/x
python3 scripts/data.py && python3 scripts/study.py      # about ten minutes
```

A random sample of 1,200 patterns that was timed while choosing this project was left out of both parts. Without that list (`data/seen.json`) the split comes out differently: make it with `random.seed(0)` and `random.sample(patterns, 1200)`.

MIT licence for the code.
