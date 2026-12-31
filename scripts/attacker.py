"""A second, separate attacker, used only for scoring. It knows nothing about regexstall's analysis.

It guesses: letters that appear in the pattern, common letters, and pieces of random texts that the pattern accepts,
each repeated many times.
"""
import random
import re
import string
import warnings
from re import _constants as C
from re import _parser as P

from regexstall.check import attack

COMMON = ["a", "0", " ", "\t", "\n", "A", "_", "-", ".", "/", ",", '"', "'", "<", "=", "(", "a ", "a.", "0.", "a0", " \n", "a=", "aa,", "\\", "{", "[", ":", "#", "*", "$"]
SHOW = string.ascii_lowercase + string.digits + string.ascii_uppercase + string.punctuation + " \t\n"


def sample(tree, rnd, depth=0):
    """A random text the pattern would probably accept."""
    out = ""
    for op, v in tree:
        if op is C.LITERAL:
            out += chr(v)
        elif op is C.NOT_LITERAL:
            out += rnd.choice([c for c in "a0 ;" if ord(c) != v])
        elif op is C.ANY:
            out += rnd.choice("a0 .")
        elif op is C.IN:
            out += member(v, rnd)
        elif op is C.BRANCH:
            out += sample(rnd.choice(v[1]), rnd, depth + 1)
        elif op is C.SUBPATTERN:
            out += sample(v[3], rnd, depth + 1)
        elif op in (C.MAX_REPEAT, C.MIN_REPEAT):
            low, high, sub = v
            for _ in range(min(rnd.randint(low, max(low, min(high, low + 2))), 8)):
                out += sample(sub, rnd, depth + 1)
        if len(out) > 300:
            break
    return out


def member(items, rnd):
    one = P.SubPattern(P.State(), [(C.IN, items)])
    flip = items[0][0] is C.NEGATE
    pool = [chr(v) for op, v in items if op is C.LITERAL] if not flip else []
    for op, v in items:
        if op is C.RANGE and not flip:
            pool.append(chr(rnd.randint(*v)))
        if op is C.CATEGORY and not flip:
            pool.append({"DIGIT": "0", "SPACE": " ", "WORD": "a"}.get(str(v).split("_")[-1], ";") if "NOT" not in str(v) else ";")
    if flip:
        bad = {chr(v) for op, v in items if op is C.LITERAL}
        pool = [c for c in "a0 ;-" if c not in bad]
    return rnd.choice(pool) if pool else "a"


def attacks(pattern, seed=0):
    rnd = random.Random(seed)
    letters = list(dict.fromkeys(c for c in re.sub(r"\\[a-zA-Z]", "", pattern) if c in SHOW))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        tree = P.parse(pattern)
    texts = list(dict.fromkeys(t for _ in range(12) if (t := sample(tree, rnd))))[:8]
    pumps = COMMON[:16] + letters[:12] + texts[:4]
    for t in texts:
        for _ in range(4):
            a = rnd.randrange(len(t))
            pumps.append(t[a:a + rnd.randint(1, 4)])
    pumps = list(dict.fromkeys(pumps + COMMON[16:]))
    starts = ["", *dict.fromkeys(t[:rnd.randint(1, len(t))] for t in texts[:4])]
    out = [(s, p, "\x00") for s in starts for p in pumps]
    rnd.shuffle(out)
    return out


def search(pattern, budget=20.0):
    return attack(pattern, attacks(pattern), budget=budget)
