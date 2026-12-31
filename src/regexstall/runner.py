"""Runs in its own process. Tries attack texts of growing length on one pattern and times each run.

It prints a line before each run, so if the system stops the process the parent knows which run was the slow one.
"""
import json
import re
import sys
import time
import warnings

LENGTHS = (20, 26, 34, 50, 100, 300, 800, 2000, 4500, 10000)


def fill(start, pump, end, length):
    room = max(length - len(start) - len(end), 0)
    return start + pump * (room // len(pump)) + end


def main():
    job = json.loads(sys.stdin.read())
    warnings.simplefilter("ignore")
    try:
        import resource
        top = int(job["budget"]) + 1
        resource.setrlimit(resource.RLIMIT_CPU, (top, top))
        resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    except (ImportError, ValueError, OSError):
        pass                                     # the parent still stops this process by the clock
    run = getattr(re.compile(job["pattern"], job["flags"]), job["how"])
    limit, say = job["limit"], lambda x: print(json.dumps(x), flush=True)
    began, best = time.process_time(), {"seconds": 0.0, "length": 0, "best": 0}
    for n, (start, pump, end) in enumerate(job["attacks"]):
        for length in LENGTHS:
            if length > job["longest"]:
                break
            text = fill(start, pump, end, length)
            if time.process_time() - began > job["budget"] - 2 * limit:
                return say({"done": "budget", **best})
            say({"run": n, "length": len(text)})
            t = time.process_time()
            for _ in run(text) if job["how"] == "finditer" else [run(text)]:
                pass
            t = time.process_time() - t
            if t >= limit:
                return say({"slow": n, "length": len(text), "seconds": round(t, 3)})
            if t > best["seconds"]:
                best = {"seconds": round(t, 3), "length": len(text), "best": n}
            if length >= 2000 and t < limit / 300 or length >= 4500 and t < limit / 20:
                break                            # far too quick to reach the limit at the longest text
    say({"done": "all", **best})


main()
