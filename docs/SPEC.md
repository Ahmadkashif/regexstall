# regexstall: what it must do

**User:** a developer who wants to know whether a regular expression in their Python project can freeze it.

1. It finds the patterns in Python files by reading the code, with their flags and the way they are used. Nothing is run.
2. It finds the places in a pattern where the same text can be read in more than one way, and builds a text for each.
3. It calls a pattern slow only after a real run was slow. Each pattern runs in its own process with a hard time limit.
4. The command line gives file, line, the length of the text and how to make it, and exit code 1 when a slow pattern was found.
5. `regexstall demo` runs offline in under a minute on a made-up file and writes one page with no outside parts.
6. It is scored once on real patterns set aside, against a separate attacker that doesn't know its analysis, next to the usual text rule.

**Out of scope:** other languages, patterns built while the program runs, rewriting patterns, saying which packages hold a slow pattern.
