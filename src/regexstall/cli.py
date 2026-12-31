"""regexstall: find the regular expressions that can freeze a Python program."""
import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor

from .check import LIMIT, LONGEST, judge
from .find import Found, in_paths

WHY = {"explodes": "each extra character can double the time", "crawls": "twice the text takes four times as long, or worse"}


def judge_all(found, limit=LIMIT, longest=LONGEST, jobs=2):
    """A verdict for each pattern. The same pattern is judged once."""
    keys = list(dict.fromkeys((f.pattern, f.flags, f.how) for f in found))
    with ThreadPoolExecutor(jobs) as pool:
        got = dict(zip(keys, pool.map(lambda k: judge(*k, limit, longest), keys)))
    return [(f, got[f.pattern, f.flags, f.how]) for f in found]


def short(s, n=70):
    r = repr(s)
    return r if len(r) <= n else r[:n - 3] + "..."


def recipe(v):
    start, pump, end = v.attack
    return " + ".join(x for x in (short(start, 40) if start else "", f"{short(pump, 40)} repeated", short(end) if end else "") if x)


def tell(v):
    if v.state == "slow":
        took = f"was still running after {v.seconds:.1f} s" if v.stopped else f"took {v.seconds:.2f} s"
        return f"SLOW: a text of {v.length:,} characters {took}; {WHY[v.kind]}"
    if v.state == "looks slow":
        return f"slows down, but stayed under the limit: {v.seconds:.2f} s at {v.length:,} characters"
    return {"fine": "no weak spot found", "unread": "could not be read, so it was not checked"}[v.state]


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["demo"]:
        from .page import demo
        return demo(argv[1:])
    ap = argparse.ArgumentParser(prog="regexstall", description=__doc__, epilog="'regexstall demo' checks a made-up file. Exit code 1 means a slow pattern was found.")
    ap.add_argument("paths", nargs="*", help="Python files or folders")
    ap.add_argument("--pattern", help="check one pattern, used with re.search")
    ap.add_argument("--limit", type=float, default=LIMIT, help=f"seconds that count as slow (default {LIMIT})")
    ap.add_argument("--longest", type=int, default=LONGEST, help=f"longest text to try, in characters (default {LONGEST})")
    ap.add_argument("--all", action="store_true", help="also list the patterns that only slow down a little, and the unread ones")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if bool(a.paths) == (a.pattern is not None):
        ap.error("give files or folders, or --pattern")
    if a.limit <= 0 or a.longest < 20:
        ap.error("--limit must be above 0 and --longest at least 20")
    try:
        found, bad, files = in_paths(a.paths) if a.paths else ([Found("", 0, a.pattern, 0, "search")], [], 0)
    except OSError as e:
        print(e, file=sys.stderr)
        return 2
    for f in bad:
        print(f"{f}: not readable as Python, skipped", file=sys.stderr)
    rows = judge_all(found, a.limit, a.longest)
    slow = [r for r in rows if r[1].state == "slow"]
    if a.json:
        print(json.dumps([{"file": f.file, "line": f.line, "pattern": f.pattern, "used_with": f.how, "assumed": f.guess, "state": v.state, "kind": v.kind, "length": v.length, "seconds": v.seconds, "stopped": v.stopped, "attack": v.attack} for f, v in rows], indent=1))
        return int(bool(slow))
    for f, v in rows:
        if v.state == "slow" or a.all and v.state != "fine" or a.pattern is not None:
            print((f"{f.file}:{f.line}  " if f.file else "") + short(f.pattern, 110))
            print(f"  {tell(v)}")
            if v.attack:
                print(f"  text: {recipe(v)}")
            if f.guess and v.attack:
                print("  no direct use of it was seen, so re.search is assumed")
            print()
    count = lambda s: sum(v.state == s for _, v in rows)
    print(f"{len(rows)} patterns{f' in {files} files' if files else ''}: {len(slow)} slow, {count('looks slow')} slow down but stay under {a.limit} s, {count('fine')} with no weak spot, {count('unread')} not checked")
    return int(bool(slow))


if __name__ == "__main__":
    sys.exit(main())
