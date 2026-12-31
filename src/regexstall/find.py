"""Find the patterns in Python files by reading the code. Nothing is imported or run."""
import ast
import re
from dataclasses import dataclass
from pathlib import Path

CALLS = {"compile", "search", "match", "fullmatch", "findall", "finditer", "sub", "subn", "split"}
USES = CALLS - {"compile"}
FLAG_AT = {"compile": 1, "search": 2, "match": 2, "fullmatch": 2, "findall": 2, "finditer": 2, "sub": 4, "subn": 4, "split": 3}
SKIP = {".git", ".venv", "venv", "node_modules", "__pycache__", "site-packages", ".tox", "build", "dist"}


@dataclass
class Found:
    file: str
    line: int
    pattern: str
    flags: int
    how: str            # search, match or fullmatch
    guess: bool = False # no use seen, so search is assumed


def text(node, names):
    """The value of a plain string, also when it is glued with + or kept in a constant of the same file."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        a, b = text(node.left, names), text(node.right, names)
        return a + b if a is not None and b is not None else None
    if isinstance(node, ast.Name):
        return names.get(node.id)
    return None


def flags(node):
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
        return flags(node.left) | flags(node.right)
    name = node.attr if isinstance(node, ast.Attribute) else node.id if isinstance(node, ast.Name) else ""
    value = getattr(re, name, 0) if name.isupper() else 0
    return int(value) if isinstance(value, re.RegexFlag) else 0


def in_code(source, file=""):
    tree = ast.parse(source)
    mods, funcs = set(), {}
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            mods |= {a.asname or a.name for a in n.names if a.name == "re"}
        elif isinstance(n, ast.ImportFrom) and n.module == "re":
            funcs |= {a.asname or a.name: a.name for a in n.names if a.name in CALLS}
    names, times = {}, {}
    for n in ast.walk(tree):
        if isinstance(n, ast.Assign):
            for t in n.targets:
                if isinstance(t, ast.Name):
                    times[t.id] = times.get(t.id, 0) + 1
    for n in tree.body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) and times[n.targets[0].id] == 1:
            if (s := text(n.value, names)) is not None:
                names[n.targets[0].id] = s
    used, home = {}, {}
    for n in ast.walk(tree):
        if isinstance(n, ast.Attribute) and n.attr in USES:
            v = n.value
            key = v.id if isinstance(v, ast.Name) else v.attr if isinstance(v, ast.Attribute) else None
            used.setdefault(key, set()).add(n.attr)
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call):
            t = n.targets[0]
            home[n.value] = t.id if isinstance(t, ast.Name) else t.attr if isinstance(t, ast.Attribute) else None
    out = []
    for n in ast.walk(tree):
        if not isinstance(n, ast.Call) or not n.args and not n.keywords:
            continue
        f = n.func
        if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id in mods and f.attr in CALLS:
            call = f.attr
        elif isinstance(f, ast.Name) and f.id in funcs:
            call = funcs[f.id]
        else:
            continue
        arg = n.args[0] if n.args else next((k.value for k in n.keywords if k.arg == "pattern"), None)
        s = text(arg, names) if arg else None
        if s is None:
            continue
        flag = next((k.value for k in n.keywords if k.arg == "flags"), n.args[FLAG_AT[call]] if len(n.args) > FLAG_AT[call] else None)
        ways = {call} if call != "compile" else used.get(home.get(n), set())
        how = "match" if ways and ways <= {"match"} else "fullmatch" if ways and ways <= {"fullmatch"} else "search"
        out.append(Found(file, n.lineno, s, flags(flag) if flag else 0, how, not ways))
    return sorted(out, key=lambda x: x.line)


def in_paths(paths):
    """The patterns in files and folders, and the files that could not be read."""
    files, out, bad = [], [], []
    for p in map(Path, paths):
        if p.is_dir():
            files += sorted(f for f in p.rglob("*.py") if not SKIP & set(f.relative_to(p).parts))
        elif p.is_file():
            files.append(p)
        else:
            raise FileNotFoundError(f"{p}: no such file or folder")
    for f in files:
        try:
            out += in_code(f.read_bytes(), str(f))
        except (SyntaxError, ValueError, RecursionError):
            bad.append(str(f))
    return out, bad, len(files)
