import random

import pytest

from namesake import estimate as e

P = 100_000_000


@pytest.mark.parametrize("count, expected", [
    (P / 9_999, "Everyday Hero"),
    (P / 10_000, "Familiar Face"),
    (P / 99_999, "Familiar Face"),
    (P / 100_000, "Rare Bloom"),
    (P / 1_000_000, "Unicorn"),
    (P / 10_000_000, "Mythical"),
    (4.9, "One of One"),
])
def test_tier_boundaries(count, expected):
    assert e.tier(count, P) == expected


def test_listed_range():
    est = e.listed(1_200)
    assert (est.low, est.count, est.high) == pytest.approx((1_000, 1_200, 1_440))
    assert est.confidence == "high"


@pytest.mark.parametrize("hidden, confidence", [(0, "high"), (240, "high"), (241, "medium"), (1200, "medium"), (1201, "low")])
def test_listed_confidence_tracks_hidden_births(hidden, confidence):
    assert e.listed(1_200, hidden).confidence == confidence


def test_implied_tail_matches_closed_form():
    # alpha 2, 1000 names >= 100  ->  A = 1000 * 1 / 100^-1 = 100,000 ; tail = A * H(99)
    assert e.implied_tail(2.0, 100, 1000, 99) == pytest.approx(100_000 * sum(1 / c for c in range(1, 100)))


def test_unlisted_is_low_confidence_and_ordered():
    est = e.unlisted(2.0, 600, 1.2)
    assert est.confidence == "low" and 1 <= est.low <= est.count <= est.high <= 600 * 1.2


def test_estimate_clamps_to_one():
    est = e.Estimate.of(0.2, 0.01, 0.5, "low")
    assert (est.count, est.low, est.high) == (1.0, 1.0, 1.0)


def test_fit_recovers_alpha():
    rng = random.Random(7)
    for alpha in (1.6, 2.0, 2.4):
        samples = [100 * rng.paretovariate(alpha - 1) for _ in range(20_000)]
        assert e.fit_zipf_alpha(samples, 100) == pytest.approx(alpha, abs=0.05)


def test_fit_needs_enough_names():
    with pytest.raises(ValueError):
        e.fit_zipf_alpha([200] * 10, 100)


def test_tail_quantiles():
    assert e.tail_quantiles(1.0, 100) == (10, 50, 90)  # alpha 1: every count equally likely
    lo, mid, hi = e.tail_quantiles(2.0, 99)
    assert 1 <= lo <= mid <= hi <= 99
    assert e.tail_quantiles(3.0, 99)[1] < mid  # steeper tail -> smaller names


def test_rolls_never_high_and_widens_with_projection():
    adult = e.rolls(10_000, 5_000, 1_000)
    assert adult.confidence == "medium"
    assert adult.low == pytest.approx(10_000 / 1.5) and adult.high == pytest.approx(11_000 * 1.5)
    mostly_kids = e.rolls(10_000, 5_000, 6_000)
    assert mostly_kids.confidence == "low" and mostly_kids.high == pytest.approx(16_000 * 2.5)
    assert e.rolls(10_000, 500, 0).confidence == "low"  # too few roll entries
