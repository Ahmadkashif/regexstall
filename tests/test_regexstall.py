import json
import re
import time
from pathlib import Path

import pytest

from regexstall.check import attack, judge
from regexstall.cli import main
from regexstall.find import in_code, in_paths
from regexstall.shape import shorten, weak_spots

ROOT = Path(__file__).parent.parent


# C1: patterns are found by reading the code
def test_finds_patterns_flags_and_use():
    code = '''
import re as r
from re import sub
WORD = "a+"
NAME = r.compile(WORD + "b", r.I | r.M)
def f(x):
    raise SystemExit("this never runs")
    return NAME.match(x), sub(r"\\s+$", "", x), r.search("(x)", x, flags=r.S), r.compile(x)
'''
    got = {f.pattern: f for f in in_code(code)}
    assert set(got) == {"a+b", r"\s+$", "(x)"}
    assert got["a+b"].flags == re.I | re.M and got["a+b"].how == "match" and not got["a+b"].guess
    assert got["(x)"].flags == re.S and got[r"\s+$"].how == "search"


def test_search_is_assumed_when_no_use_is_seen():
    f, = in_code('import re\nX = re.compile("a")')
    assert f.how == "search" and f.guess


def test_other_things_named_match_are_not_patterns():
    assert in_code('import foo\nfoo.match("a+")') == []


def test_a_name_with_two_values_is_not_guessed():
    assert in_code('import re\nP = "a"\nP = "b"\nre.compile(P)') == []


# C2: weak spots
@pytest.mark.parametrize("p", [r"(a+)+$", r"(a|a)*b", r"^(a*)*$", r"(?:x{1,50}){1,50}y", r"(?=(a+)+$)b", r"([a-z]+\d*)+!"])
def test_exploding_patterns(p):
    assert weak_spots(p)[0].kind == "explodes"


@pytest.mark.parametrize("p,search", [("abc", True), (r"^\s+$", True), (r"\s+$", False), (r"^(\d+)-(\d+)$", True), (r"^[a-z]+(?:-[a-z]+)*$", True), (r"[0-9]{4} ?[A-Z]{2}", True)])
def test_safe_patterns(p, search):
    assert weak_spots(p, 0, search) == []


def test_the_same_pattern_is_weak_in_a_search():
    assert weak_spots(r"\s+$")[0].kind == "crawls"


# C3: every "slow" is a real run, in its own process, with a hard stop
def test_a_frozen_pattern_is_stopped():
    t = time.time()
    v = attack(r"(a|a)*b", [("", "a", "!")], limit=0.2, budget=1)
    assert v.state == "slow" and v.length <= 100 and time.time() - t < 12


def test_reported_text_is_really_slow():
    v = judge(r"^(\w+\s?)*$", limit=0.2)
    assert v.state == "slow"
    if not v.stopped:
        t = time.process_time()
        start, pump, end = v.attack
        re.search(r"^(\w+\s?)*$", start + pump * ((v.length - len(start) - len(end)) // len(pump)) + end)
        assert time.process_time() - t > 0.05


def test_a_weak_spot_without_a_slow_run_is_not_called_slow():
    assert judge(r"\s+$", limit=30).state == "looks slow"


def test_unreadable_patterns():
    assert judge("(").state == "unread" and judge("ab" * 300).state == "unread"


# Hard case: the slow text needs a letter that both halves of the pattern accept, after a start that must match first.
def test_hidden_overlap():
    p = r"^id=[a-f]+x?[e-k]*[d-e]+;$"
    s = weak_spots(p)[0]
    assert s.start.startswith("id=") and set(s.pump) <= set("def")
    assert judge(p, limit=0.05).state == "slow"


def test_shorten():
    assert shorten("abab") == "ab" and shorten("aba") == "aba"


# C4: command line
def test_command_line(tmp_path, capsys):
    (tmp_path / "a.py").write_text('import re\nre.search(r"(a+)+$", x)\nre.match("abc", x)\n')
    (tmp_path / "bad.py").write_text("def (")
    assert main([str(tmp_path), "--limit", "0.2"]) == 1
    out = capsys.readouterr()
    assert "a.py:2" in out.out and "2 patterns" in out.out and "bad.py" in out.err
    (tmp_path / "a.py").write_text('import re\nre.match("abc", x)\n')
    assert main([str(tmp_path)]) == 0
    assert main([str(tmp_path / "gone")]) == 2


def test_json(capsys):
    assert main(["--pattern", "abc", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)[0]["state"] == "fine"


# C5 and C6: the demo and the written numbers
def test_demo(tmp_path, capsys):
    assert main(["demo", "--out", str(tmp_path / "p.html")]) == 0
    page = (tmp_path / "p.html").read_text()
    assert "made-up" in page and not re.search(r'(?:src|href)="|https?://|@import', page)


def test_readme_numbers_match_the_record():
    readme = (ROOT / "README.md").read_text()
    r = json.loads((ROOT / "src/regexstall/data/result.json").read_text())
    for row in (f"| regexstall | {r['other_found_and_regexstall_too']} of {r['other_attacker']} |", f"| A repeat inside a repeat (text rule) | {r['nested_rule_found_of_other']} of {r['other_attacker']} |",
                f"{r['regexstall']} slow patterns", f"{r['missed_by_regexstall']} that it missed", f"{r['weak_spot_flags_slow']} of {r['weak_spot_flags']}"):
        assert row in readme, row


def test_folders_are_skipped(tmp_path):
    (tmp_path / ".venv").mkdir()
    (tmp_path / ".venv/x.py").write_text('import re\nre.search("a", x)')
    assert in_paths([tmp_path])[0] == []
