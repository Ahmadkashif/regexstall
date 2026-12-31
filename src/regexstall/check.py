"""Judge one pattern: find the weak spots, then time them for real."""
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from .shape import TooBig, weak_spots

LIMIT, LONGEST, BUDGET = 0.5, 10_000, 6.0
ENDS = ("\x00", "", "\n!", "!")
RUNNER = Path(__file__).with_name("runner.py")


@dataclass
class Verdict:
    state: str                    # "slow", "looks slow" (weak spot, but no slow run), "fine", "unread"
    kind: str = ""
    length: int = 0
    seconds: float = 0.0
    attack: tuple = ()            # start, text to repeat, end
    stopped: bool = False         # still running when it was stopped


def attack(pattern, attacks, flags=0, how="search", limit=LIMIT, longest=LONGEST, budget=BUDGET):
    """Time the attacks in a process of its own. Returns the first slow run, or the slowest one that stayed under the limit."""
    job = json.dumps({"pattern": pattern, "flags": int(flags), "how": how, "attacks": attacks, "limit": limit, "longest": longest, "budget": max(budget, 3 * limit)})
    p = subprocess.Popen([sys.executable, "-I", "-S", str(RUNNER)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    late = False
    try:
        out, _ = p.communicate(job, timeout=4 * max(budget, 3 * limit) + 5)
    except subprocess.TimeoutExpired:
        p.kill()
        out, _ = p.communicate()
        late = True
    lines = [json.loads(x) for x in out.splitlines() if x.endswith("}")]
    last = lines[-1] if lines else {}
    if "slow" in last:
        return Verdict("slow", "", last["length"], last["seconds"], tuple(attacks[last["slow"]]))
    if "run" in last and (late or p.returncode in (-9, -24)):          # stopped in the middle of a run
        return Verdict("slow", "", last["length"], 2 * limit, tuple(attacks[last["run"]]), True)
    n = last.get("best", 0)
    return Verdict("looks slow", "", last.get("length", 0), last.get("seconds", 0.0), tuple(attacks[n]))


def judge(pattern, flags=0, how="search", limit=LIMIT, longest=LONGEST):
    try:
        re.compile(pattern, flags)
        spots = weak_spots(pattern, flags, how in ("search", "findall", "finditer", "sub", "split"))
    except (re.error, TooBig, RecursionError, OverflowError, ValueError):
        return Verdict("unread")
    if not spots:
        return Verdict("fine")
    tries = [(s.start, s.pump, e) for s in spots for e in ENDS]
    got = attack(pattern, tries, flags, "search" if how in ("findall", "finditer", "sub", "split") else how, limit, longest)
    kinds = {(s.start, s.pump): s.kind for s in spots}
    got.kind = kinds[got.attack[:2]]
    return got
