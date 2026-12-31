"""Time patterns with regexstall and with the separate attacker. "design" uses the design patterns, otherwise the ones set aside."""
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
import attacker
from regexstall.check import judge
from rules import nested


def one(p):
    t = time.time()
    v = judge(p)
    mid = time.time()
    try:
        o = attacker.search(p)
    except Exception as e:
        o = None
        print("attacker", type(e).__name__, repr(p)[:80], file=sys.stderr)
    return {"pattern": p, "tool": v.state, "kind": v.kind, "length": v.length, "seconds": v.seconds, "stopped": v.stopped, "attack": v.attack,
            "other": bool(o and o.state == "slow"), "other_length": o.length if o else 0, "other_seconds": o.seconds if o else 0, "other_attack": o.attack if o else (), "nested": nested(p), "took": round(mid - t, 2)}


def tell(R):
    slow = [r for r in R if r["tool"] == "slow" or r["other"]]
    other = [r for r in R if r["other"]]
    tool = [r for r in R if r["tool"] == "slow"]
    flag = [r for r in R if r["tool"] in ("slow", "looks slow")]
    nest = [r for r in R if r["nested"]]
    n = lambda rows, k: sum(bool(k(r)) for r in rows)
    return {"patterns": len(R), "slow_by_either": len(slow), "regexstall": len(tool), "other_attacker": len(other),
            "other_found_and_regexstall_too": n(other, lambda r: r["tool"] == "slow"), "missed_by_regexstall": len(slow) - len(tool), "missed_but_warned": n(slow, lambda r: r["tool"] == "looks slow"),
            "weak_spot_flags": len(flag), "weak_spot_flags_slow": n(flag, lambda r: r in slow), "nested_rule_flags": len(nest), "nested_rule_flags_slow": n(nest, lambda r: r in slow),
            "nested_rule_found_of_other": n(other, lambda r: r["nested"]), "unread": n(R, lambda r: r["tool"] == "unread"),
            "explodes": n(tool, lambda r: r["kind"] == "explodes"), "slow_at_100_characters": n(tool, lambda r: r["length"] <= 100), "median_seconds_per_pattern": sorted(r["took"] for r in R)[len(R) // 2]}


if __name__ == "__main__":
    name = "design" if "design" in sys.argv else "aside"
    P = json.loads((ROOT / f"data/{name}.json").read_text())
    if sys.argv[-1].isdigit():
        P = P[:int(sys.argv[-1])]
    with ThreadPoolExecutor(5) as pool:
        R = list(pool.map(one, P))
    (ROOT / f"data/runs-{name}.json").write_text(json.dumps(R))
    if name == "aside":
        (ROOT / "src/regexstall/data/result.json").write_text(json.dumps(tell(R), indent=1) + "\n")
    print(json.dumps(tell(R), indent=1))
