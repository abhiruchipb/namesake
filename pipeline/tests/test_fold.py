import json
import re
from pathlib import Path

import pytest
from hypothesis import given, strategies as st

from namesake.fold import fold
from namesake.normalize import key

# Shared with the TypeScript port (apps/web/src/lib/fold.test.ts) so the two never drift.
CASES = json.loads((Path(__file__).parent / "fold_cases.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("raw, expected", CASES)
def test_fold(raw, expected):
    assert fold(raw) == expected


@pytest.mark.parametrize("typed, roll", [
    ("rajesh", "raajes"), ("sanjay", "samjay"), ("paramjit", "paramajeeth"), ("balwinder", "balaviadar"),
    ("mohammed", "moo"), ("pooja", "puujaa"), ("lakshmi", "lakshhmee"), ("mamta", "mamathaa"),
    ("irfan", "iraphaan"), ("afsana", "aphasaanaa"), ("asif", "aasiph"), ("fatima", "phaathimaa"),
])
def test_typed_spelling_finds_roll_spelling(typed, roll):
    assert fold(typed) == fold(roll)


@pytest.mark.parametrize("a, b", [("anil", "neel"), ("aman", "amit"), ("emma", "imaam"), ("aarav", "arab")])
def test_different_names_stay_apart(a, b):
    assert fold(a) != fold(b)


@given(st.text())
def test_fold_is_lowercase_ascii_and_never_empties_a_name(s):
    k = key(s)
    assert re.fullmatch(r"[a-z]*", fold(k))
    assert bool(fold(k)) == bool(k)
