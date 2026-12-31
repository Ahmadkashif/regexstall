"""A made-up sign-up form, written for this demo."""
import re

# People type their names here.
NAME = re.compile(r"^([A-Za-z]+[ '-]?)+$")
# The same check, written so that text can be read in one way only.
NAME_FIXED = re.compile(r"^[A-Za-z]+(?:[ '-][A-Za-z]+)*[ '-]?$")
TAGS = re.compile(r"^(\w+,?\s*)*;$")
POSTCODE = re.compile(r"[0-9]{4} ?[A-Z]{2}")


def clean(comment):
    comment = re.sub(r"\s+$", "", comment)
    return re.sub(r"<!--.*?-->", "", comment, flags=re.S)


def check(name, tags, code):
    return NAME.match(name) and NAME_FIXED.match(name) and TAGS.match(tags) and POSTCODE.fullmatch(code)
