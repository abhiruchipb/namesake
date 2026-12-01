import json
import re
from pathlib import Path

import pytest
from hypothesis import given, strategies as st

from namesake.normalize import key, parse


# Shared with the TypeScript port (apps/web/src/lib/normalize.test.ts) so the two never drift.
CASES = json.loads((Path(__file__).parent / "normalize_cases.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("raw, expected, initial", CASES)
def test_parse(raw, expected, initial):
    if expected is None:
        with pytest.raises(ValueError):
            parse(raw)
    else:
        n = parse(raw)
        assert (n.key, n.skipped_initial) == (expected, initial)


def test_display_keeps_spelling():
    assert parse("Dr. José García").display == "José"


def test_long_input_is_truncated():
    assert parse("a" * 5000).key == "a" * 100


@given(st.text())
def test_key_is_lowercase_ascii(s):
    assert re.fullmatch(r"[a-z]*", key(s))


@given(st.text())
def test_key_is_idempotent(s):
    assert key(key(s)) == key(s)


@given(st.text())
def test_parse_returns_usable_key_or_value_error(s):
    try:
        n = parse(s)
    except ValueError:
        return
    assert re.fullmatch(r"[a-z]{2,}", n.key)


@given(st.text(alphabet="abcdefghijklmnopqrstuvwxyz ,.'-", max_size=40))
def test_parse_ignores_case(s):
    try:
        lower = parse(s).key
    except ValueError:
        with pytest.raises(ValueError):
            parse(s.upper())
        return
    assert parse(s.upper()).key == lower
