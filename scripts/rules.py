"""The simple rule people use: a repeat inside a repeated group."""
import re

NESTED = re.compile(r"\([^()]*[+*][^()]*\)[+*{]")


def nested(pattern):
    return bool(NESTED.search(pattern))
