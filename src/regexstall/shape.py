"""Turn a pattern into a small machine, and find the places where the same text can be read in more than one way.

Each character position in the pattern is a state. An arrow says which position can come next, with a count of
the different ways to get there. The parser is Python's own, so the pattern means what Python says it means.
"""
import re
import warnings
from collections import deque
from dataclasses import dataclass, field

from re import _constants as C
from re import _parser as P

LETTERS = [chr(i) for i in range(128)] + ["\xe9", "\xc9", "\u0660", "\u2028", "\xa0", "\u4e2d"]
ALL = (1 << len(LETTERS)) - 1
BIT = {c: 1 << n for n, c in enumerate(LETTERS)}
NICE = [ord(c) for c in "a0 A-_./,:;=\"'"]           # shown first when a set allows several letters
MOST_STATES, MOST_STEPS = 400, 60_000


class TooBig(Exception):
    pass


def bits(test):
    return sum(b for c, b in BIT.items() if test(c))


CLASS = {}
for name, src in (("DIGIT", r"\d"), ("SPACE", r"\s"), ("WORD", r"\w")):
    for uni in (True, False):
        r = re.compile(src, 0 if uni else re.ASCII)
        CLASS[name, uni] = bits(lambda c: bool(r.match(c)))


def letter(mask):
    for n in NICE:
        if mask >> n & 1:
            return LETTERS[n]
    for n in range(33, 127):
        if mask >> n & 1:
            return LETTERS[n]
    return LETTERS[(mask & -mask).bit_length() - 1]


@dataclass
class Machine:
    sets: list = field(default_factory=lambda: [ALL])      # state 0 stands for the text before the match
    after: list = field(default_factory=lambda: [{}])      # state -> {next state: ways, at most 2}


class Builder:
    def __init__(self, flags):
        self.m, self.flags = Machine(), flags

    def fold(self, mask):
        if self.flags & re.IGNORECASE:
            for c, b in BIT.items():
                if mask & b:
                    for d in (c.lower(), c.upper()):
                        mask |= BIT.get(d, 0)
        return mask

    def state(self, mask):
        if len(self.m.sets) >= MOST_STATES:
            raise TooBig
        self.m.sets.append(mask)
        self.m.after.append({})
        return len(self.m.sets) - 1

    def category(self, c):
        s = str(c)
        kind = next(k for k in ("DIGIT", "SPACE", "WORD") if k in s)
        mask = CLASS[kind, not self.flags & re.ASCII]
        return ALL & ~mask if "NOT" in s else mask

    def members(self, items):
        mask, flip = 0, False
        for op, v in items:
            if op is C.NEGATE:
                flip = True
            elif op is C.LITERAL:
                mask |= BIT.get(chr(v), 0)
            elif op is C.RANGE:
                mask |= bits(lambda c: v[0] <= ord(c) <= v[1])
            elif op is C.CATEGORY:
                mask |= self.category(v)
        mask = self.fold(mask)
        return ALL & ~mask if flip else mask

    def link(self, a, b):
        for x, n in a.items():
            row = self.m.after[x]
            for y, k in b.items():
                row[y] = min(2, row.get(y, 0) + n * k)

    # Each part gives (entries, exits, can it be empty). Entries and exits are {state: ways}.
    def one(self, mask):
        s = self.state(mask)
        return {s: 1}, {s: 1}, 0

    def seq(self, items):
        first, last, empty = {}, {}, 1
        for it in items:
            f, l, e = self.part(it)
            self.link(last, f)
            if empty:
                add(first, f, empty)
            last = add(dict(l), last, e) if e else dict(l)
            empty = min(2, empty * e)
        return first, last, empty

    def loop(self, sub, low, high):
        few = min(low, 3)
        copies = [self.seq(sub) for _ in range(max(few, 1))]
        endless = high is C.MAXREPEAT or high > 12        # a long counted repeat behaves like an endless one
        if not endless:
            copies += [self.seq(sub) for _ in range(min(high, 4) - len(copies))]
        first, last, empty = {}, {}, 1
        for n, (f, l, e) in enumerate(copies):
            if n == len(copies) - 1 and endless:
                self.link(l, f)
            self.link(last, f)
            if empty:
                add(first, f, empty)
            skip = 1 if n >= few or e else 0
            last = add(dict(l), last, skip) if skip else dict(l)
            empty = 1 if empty and skip else 0
        return first, last, empty

    def part(self, it):
        op, v = it
        if op is C.LITERAL:
            return self.one(self.fold(BIT.get(chr(v), 0)))
        if op is C.NOT_LITERAL:
            return self.one(ALL & ~self.fold(BIT.get(chr(v), 0)))
        if op is C.ANY:
            return self.one(ALL if self.flags & re.DOTALL else ALL & ~BIT["\n"])
        if op is C.IN:
            return self.one(self.members(v))
        if op is C.BRANCH:
            first, last, empty = {}, {}, 0
            for b in v[1]:
                f, l, e = self.seq(b)
                add(first, f)
                add(last, l)
                empty = min(2, empty + e)
            return first, last, empty
        if op is C.SUBPATTERN:
            old = self.flags
            self.flags = (self.flags | v[1]) & ~v[2]
            out = self.seq(v[3])
            self.flags = old
            return out
        if op in (C.MAX_REPEAT, C.MIN_REPEAT):
            low, high, sub = v
            return self.loop(sub, low, high) if high else ({}, {}, 1)
        if op is C.GROUPREF_EXISTS:
            a, b = self.seq(v[1]), self.seq(v[2]) if v[2] else ({}, {}, 1)
            return add(a[0], b[0]), add(a[1], b[1]), min(2, a[2] + b[2])
        if op is getattr(C, "ATOMIC_GROUP", None):
            return self.seq(v)                            # timing decides whether it is safe
        if op is getattr(C, "POSSESSIVE_REPEAT", None):
            return self.loop(v[2], v[0], v[1]) if v[1] else ({}, {}, 1)
        if op is C.GROUPREF:
            s = self.state(ALL)
            self.link({s: 1}, {s: 1})
            return {s: 1}, {s: 1}, 1
        return {}, {}, 1                                  # anchors and look-arounds take no text


def add(into, other, times=1):
    for s, n in other.items():
        into[s] = min(2, into.get(s, 0) + n * times)
    return into


def looks(tree):
    """The patterns inside look-arounds, which Python runs on their own."""
    for op, v in tree:
        if op in (C.ASSERT, C.ASSERT_NOT):
            yield v[1]
            yield from looks(v[1])
        elif op is C.BRANCH:
            for b in v[1]:
                yield from looks(b)
        elif op is C.SUBPATTERN:
            yield from looks(v[3])
        elif op in (C.MAX_REPEAT, C.MIN_REPEAT):
            yield from looks(v[2])


def machines(pattern, flags=0, search=True):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        tree = P.parse(pattern, flags)
    flags = tree.state.flags
    for n, t in enumerate([tree, *looks(tree)]):
        b = Builder(flags)
        first, _, _ = b.seq(t)
        b.link({0: 1}, first)
        pinned = any(op is C.AT and (v is C.AT_BEGINNING_STRING or v is C.AT_BEGINNING and not flags & re.MULTILINE) for op, v in list(t)[:1])
        if (search or n) and not pinned:
            b.m.after[0][0] = 1
        yield b.m


@dataclass(frozen=True)
class Weak:
    kind: str           # "explodes" or "crawls"
    start: str          # text that leads to the weak spot
    pump: str           # text to repeat


def path(m, start, goals, limit=4000):
    """Shortest text from one state to any of the goals."""
    if start in goals:
        return ""
    back, todo = {start: None}, deque([start])
    while todo and len(back) < limit:
        s = todo.popleft()
        for t in m.after[s]:
            if t not in back and m.sets[t]:
                back[t] = s
                if t in goals:
                    out = []
                    while back[t] is not None:
                        out.append(letter(m.sets[t]))
                        t = back[t]
                    return "".join(reversed(out))
                todo.append(t)
    return None


def loops(m):
    """States that can come back to themselves, and for each state what it can reach."""
    reach = []
    for s in range(len(m.sets)):
        seen, todo = set(), [s]
        while todo:
            for t in m.after[todo.pop()]:
                if t not in seen and m.sets[t]:
                    seen.add(t)
                    todo.append(t)
        reach.append(seen)
    return [s for s in range(len(m.sets)) if s in reach[s]], reach


def twice(m, s, reach, budget):
    """A text that leads from s back to s in two different ways."""
    begin = (s, s, False)
    back, todo = {begin: None}, deque([begin])
    while todo and budget[0] > 0:
        at = todo.popleft()
        a, b, split = at
        for x, nx in m.after[a].items():
            if s not in reach[x]:
                continue
            for y, ny in m.after[b].items():
                budget[0] -= 1
                both = m.sets[x] & m.sets[y]
                if not both or s not in reach[y]:
                    continue
                t = (x, y, split or x != y or nx > 1)
                if t in back:
                    continue
                back[t] = (at, both)
                if t == (s, s, True):
                    return spell(back, t)
                todo.append(t)
    return None


def slide(m, p, q, reach, budget):
    """A text that loops at p, loops at q, and also leads from p to q."""
    begin = (p, p, q)
    back, todo = {begin: None}, deque([begin])
    while todo and budget[0] > 0:
        at = todo.popleft()
        for x in m.after[at[0]]:
            if x != p and p not in reach[x]:
                continue
            for z in m.after[at[2]]:
                both = m.sets[x] & m.sets[z]
                if not both or (z != q and q not in reach[z]):
                    continue
                for y in m.after[at[1]]:
                    budget[0] -= 1
                    all3 = both & m.sets[y]
                    if not all3 or (y != q and q not in reach[y]):
                        continue
                    t = (x, y, z)
                    if t in back:
                        continue
                    back[t] = (at, all3)
                    if t == (p, q, q):
                        return spell(back, t)
                    todo.append(t)
    return None


def spell(back, t):
    """The masks along the way, first to last."""
    out = []
    while back[t]:
        t, mask = back[t]
        out.append(mask)
    return out[::-1]


def texts(masks, named):
    """Texts that fit: with few different letters, with letters the pattern names, and with everyday letters."""
    few, left = [None] * len(masks), set(range(len(masks)))
    while left:
        count = {n: sum(masks[i] >> n & 1 for i in left) for n in range(len(LETTERS))}
        top = max(count.values())
        c = letter(sum(1 << n for n, k in count.items() if k == top))
        for i in [i for i in left if masks[i] & BIT[c]]:
            few[i] = c
            left.discard(i)
    return list(dict.fromkeys(shorten("".join(x)) for x in (few, [letter(k & named or k) for k in masks], map(letter, masks))))


def shorten(w):
    """abab becomes ab."""
    return next(w[:n] for n in range(1, len(w) + 1) if w == w[:n] * (len(w) // n))


def weak_spots(pattern, flags=0, search=True, most=16):
    """Places to attack, the worst kind first."""
    out = []
    for m in machines(pattern, flags, search):
        named = 0
        for k in m.sets:
            named |= k if k & (k - 1) == 0 else 0
        budget = [MOST_STEPS]
        round_, reach = loops(m)
        for s in round_:
            if s and (w := twice(m, s, reach, budget)):
                lead = path(m, 0, {s})
                if lead is not None:
                    out += [Weak("explodes", lead, x) for x in texts(w, named)]
        budget = [MOST_STEPS * 3]
        for q in round_:
            for p in round_:
                if p != q and q in reach[p] and p not in reach[q] and (w := slide(m, p, q, reach, budget)):
                    lead = "" if p == 0 else path(m, 0, {p})
                    if lead is not None:
                        out += [Weak("crawls", lead, x) for x in texts(w, named)]
    seen, short = set(), []
    for w in sorted(dict.fromkeys(out), key=lambda w: (w.kind != "explodes", len(w.pump) + len(w.start))):
        if (w.pump, w.start) not in seen:
            seen.add((w.pump, w.start))
            short.append(w)
    return short[:most]
