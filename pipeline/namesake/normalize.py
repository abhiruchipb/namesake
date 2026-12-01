"""Raw user input -> first-name lookup key matching SSA spellings (lowercase a-z only)."""
import re
import unicodedata
from dataclasses import dataclass

MAX_LEN = 100
# Latin letters that NFKD does not decompose into base letter + accent.
TRANSLIT = str.maketrans({"ø": "o", "æ": "ae", "œ": "oe", "ł": "l", "đ": "d", "ð": "d", "þ": "th", "ı": "i"})
TITLES = frozenset("mr mrs ms mx miss dr prof smt".split())
SOFT_TITLES = frozenset("shri sri kumari kum km sir".split())  # also real given names: strip only from 3+ tokens
SUFFIXES = frozenset("jr sr ii iii iv phd md esq".split())


def key(token: str) -> str:
    """Case-folded, accent-stripped, letters a-z only. 'José' -> 'jose', "Mary-Jo" -> 'maryjo'."""
    folded = unicodedata.normalize("NFKD", token.casefold().translate(TRANSLIT))
    return "".join(c for c in folded if "a" <= c <= "z")


@dataclass(frozen=True)
class FirstName:
    key: str
    display: str
    skipped_initial: str | None = None  # 'J' in "J. Smith": the caller should say what it did


def _tokens(part: str) -> list[str]:
    return [t for t in re.split(r"[\s.]+", part) if key(t) and key(t) not in SUFFIXES]


def parse(raw: str) -> FirstName:
    """Pick the first name out of whatever was typed.

    'Emma Johnson' and 'Johnson, Emma' -> emma; titles and suffixes are dropped; initials are
    skipped ('K. Subramanian' -> subramanian, where the initial is a father's or village name).
    """
    text = unicodedata.normalize("NFKC", raw)[:MAX_LEN]
    parts = [t for t in (_tokens(p) for p in text.split(",")) if t]
    tokens = parts[1] + parts[0] if len(parts) == 2 else [t for p in parts for t in p]

    while len(tokens) > 1 and (key(tokens[0]) in TITLES or (key(tokens[0]) in SOFT_TITLES and len(tokens) > 2)):
        tokens.pop(0)
    initial = tokens[0].upper() if tokens and len(key(tokens[0])) == 1 else None
    tokens = [t for t in tokens if len(key(t)) > 1]  # initials carry no frequency signal
    if not tokens:
        raise ValueError("No first name found. Type a full first name in Latin script (initials alone don't count).")
    return FirstName(key(tokens[0]), tokens[0], initial)
