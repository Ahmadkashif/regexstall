"""Split the PyPI patterns: 1,000 for design, 1,500 set aside for the one final score.

The random sample timed while choosing this project is left out of both.
"""
import json
import random
import re
import warnings
from pathlib import Path

DATA = Path(__file__).parent.parent / "data"
warnings.simplefilter("ignore")


def usable(p):
    try:
        re.compile(p)
        return True
    except (re.error, OverflowError, RecursionError):
        return False


if __name__ == "__main__":
    rows = [json.loads(line)["pattern"] for line in open(DATA / "x/pypi-uniquePatterns.json")]
    good = sorted({p for p in rows if isinstance(p, str) and usable(p)})
    seen = set()
    if (DATA / "seen.json").exists():
        seen = set(json.loads((DATA / "seen.json").read_text()))
    left = [p for p in good if p not in seen]
    random.Random(60).shuffle(left)
    for name, part in (("design", left[:1000]), ("aside", left[1000:2500])):
        (DATA / f"{name}.json").write_text(json.dumps(part))
    print(len(rows), "patterns,", len(good), "compile in this Python,", len(seen), "seen before,", len(left), "left")
