"""The demo: check a made-up file for real, and put the timings on one page."""
import argparse
import json
from html import escape
from importlib.resources import files
from pathlib import Path

from .cli import judge_all, short, tell
from .find import in_code

CSS = """
:root{--ice:#e9f3fb;--deep:#0b2239;--mid:#4f6d88;--line:#b9d0e3;--hot:#d4351c}
*{box-sizing:border-box}body{margin:0;background:var(--ice);color:var(--deep);font:17px/1.5 "Trebuchet MS",Verdana,sans-serif}
header{background:var(--deep);color:#fff;padding:44px 20px 40px}header>div,main{max-width:980px;margin:auto}main{padding:10px 20px 70px}
h1{font-size:50px;margin:0;line-height:1.05}header p{font-size:21px;max-width:620px;margin:12px 0 0;color:#cfe2f1}h2{font-size:26px;margin:46px 0 6px}p{max-width:700px;margin:8px 0}.dim{color:var(--mid);font-size:15px}
code,pre{font-family:ui-monospace,Menlo,Consolas,monospace}.row{display:grid;grid-template-columns:minmax(0,1fr) 190px;gap:4px 24px;padding:18px 0;border-bottom:1px solid var(--line)}
.row code{font-size:17px;overflow-wrap:anywhere}.row .t{font-size:34px;line-height:1;text-align:right;font-weight:700}.slow .t{color:var(--hot)}.row .l{text-align:right;font-size:14px;color:var(--mid)}
.typed{grid-column:1/-1;margin:8px 0 0;padding:9px 12px;background:#fff;border-left:5px solid var(--line);font-size:14px;overflow-wrap:anywhere;white-space:pre-wrap}.slow .typed{border-color:var(--hot)}
.big{display:grid;grid-template-columns:repeat(3,1fr);gap:20px;margin:18px 0}.big div{border-top:4px solid var(--deep);padding-top:8px}.big b{display:block;font-size:40px;line-height:1.1}
@media(max-width:640px){.row{grid-template-columns:minmax(0,1fr)}.row .t,.row .l{text-align:left}.big{grid-template-columns:1fr}h1{font-size:40px}}
"""


def typed(v):
    """The attack text itself when it is short, otherwise how it is made."""
    start, pump, end = v.attack
    whole = start + pump * ((v.length - len(start) - len(end)) // len(pump)) + end
    seen = lambda s: "".join(c if c.isprintable() else {"\n": "\u21b5", "\x00": "\u2400"}.get(c, "\ufffd") for c in s).replace(" ", "\u00b7")
    return escape(seen(whole)) if len(whole) <= 200 else escape(seen(whole[:90])) + f" ... and so on, {v.length:,} characters"


def row(f, v):
    if not v.attack:
        return f'<div class="row"><code>{escape(f.pattern)}</code><div><div class="t">fine</div><div class="l">line {f.line}, no weak spot</div></div></div>'
    time = f"{'over ' if v.stopped else ''}{v.seconds:.2f} s"
    return (f'<div class="row {"slow" if v.state == "slow" else ""}"><code>{escape(f.pattern)}</code><div><div class="t">{time}</div><div class="l">line {f.line}, {v.length:,} characters</div></div>'
            f'<pre class="typed">{typed(v)}</pre></div>')


def build(rows, r):
    order = sorted(rows, key=lambda x: (x[1].state != "slow", x[1].length or 1e9))
    pct = lambda a, b: f"{100 * a / b:.0f}%"
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>regexstall</title><style>{CSS}</style></head><body>
<header><div><h1>regexstall</h1><p>One small text-search pattern can freeze a whole app. This finds the patterns that will, and shows the text that does it.</p></div></header><main>
<h2>Six patterns from a made-up sign-up form</h2><p class="dim">Timed on the machine that made this page. The box holds the text that was used. \u00b7 is a space and \u2400 is a character the pattern does not accept.</p>
{"".join(row(f, v) for f, v in order)}
<p class="dim">The two name checks accept the same kind of names. Only one of them can read a name in more than one way.</p>
<h2>On {r["patterns"]:,} real patterns it had never seen</h2>
<p>The patterns come from published Python packages. "Slow" means half a second or more on a text of at most 10,000 characters, measured by a real run.</p>
<div class="big"><div><b>{r["regexstall"]}</b>shown to be slow by regexstall</div><div><b>{pct(r["other_found_and_regexstall_too"], r["other_attacker"])}</b>of the {r["other_attacker"]} that a separate guessing attacker slowed down, regexstall slowed too</div><div><b>{pct(r["nested_rule_found_of_other"], r["other_attacker"])}</b>of those same {r["other_attacker"]} are caught by the usual rule, a repeat inside a repeat</div></div>
<p class="dim">Most of the slow ones need thousands of characters. {r["slow_at_100_characters"]} of the {r["regexstall"]} were slow at 100 characters or fewer. A pattern only matters if strangers can send it long text.</p>
</main></body></html>"""


def demo(argv=()):
    ap = argparse.ArgumentParser(prog="regexstall demo")
    ap.add_argument("--out", default="demo/index.html")
    a = ap.parse_args(argv)
    data = files("regexstall").joinpath("data")
    rows = judge_all(in_code(data.joinpath("made-up/signup.py").read_text(), "signup.py"))
    print("A made-up file, checked for real:\n")
    for f, v in rows:
        print(f"line {f.line}  {short(f.pattern)}\n  {tell(v)}")
    r = json.loads(data.joinpath("result.json").read_text())
    print(f"\nRecorded on {r['patterns']:,} real patterns set aside, {r['other_attacker']} of them slowed down by a separate attacker:")
    print(f"  regexstall also slowed    {r['other_found_and_regexstall_too']}\n  repeat-inside-repeat rule {r['nested_rule_found_of_other']}")
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build(rows, r))
    print(f"\nPage: {out}")
    return 0
