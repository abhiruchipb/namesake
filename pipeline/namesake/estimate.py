"""Estimation math. Pure functions, no IO: every number the CLI prints flows through here."""
import math
from dataclasses import dataclass

TIERS = (  # upper bound of "1 in N" (exclusive) -> tier
    (10_000, "Everyday Hero"),
    (100_000, "Familiar Face"),
    (1_000_000, "Rare Bloom"),
    (10_000_000, "Unicorn"),
)
ONE_OF_ONE = 5  # fewer namesakes than this
# v0 range half-width (multiplicative) for listed names, until backtesting calibrates it:
# SSA covers US-born SSN holders only, and the life table is a period table.
SPREAD = 1.2


@dataclass(frozen=True)
class Estimate:
    count: float  # people alive in the population
    low: float
    high: float
    confidence: str

    @classmethod
    def of(cls, count: float, low: float, high: float, confidence: str) -> "Estimate":
        # Whoever typed the name exists, so never report fewer than 1.
        return cls(max(count, 1.0), max(low, 1.0), max(high, 1.0), confidence)


def listed(count: float, hidden_max: float = 0.0) -> Estimate:
    """count: from the cells SSA lists. hidden_max: most people the omitted (<5) cells could add.
    Confidence drops when those hidden cells could rival the listed count."""
    confidence = "high" if hidden_max <= 0.2 * count else "medium" if hidden_max <= count else "low"
    return Estimate.of(count, count / SPREAD, (count + hidden_max) * SPREAD, confidence)


ROLLS_MIN = 2_000                          # roll entries behind an Indian name before it earns "medium"
ROLLS_SPREAD = {"medium": 1.5, "low": 2.5}  # wider than SPREAD: see rolls()


def rolls(people: float, electors: float, young: float) -> Estimate:
    """India, from electoral-roll shares. Never "high": the rolls are a 2017 snapshot of adults in
    most (not all) states, and everyone born after 1999 (`young` of `people`) is projected from
    adults born 1985-98. Children's names can't be checked against anything, so a name that is
    mostly projection is "low", and the range allows up to twice the projected children.
    Names that only became popular after 2000 (Aarav) are undercounted (see docs/methodology.md)."""
    confidence = "medium" if electors >= ROLLS_MIN and young <= 0.5 * people else "low"
    s = ROLLS_SPREAD[confidence]
    return Estimate.of(people, people / s, (people + young) * s, confidence)


def unlisted(alpha: float, c_max: float, scale: float) -> Estimate:
    lo, mid, hi = tail_quantiles(alpha, c_max)
    return Estimate.of(mid * scale, lo * scale, hi * scale, "low")


def tier(count: float, population: float) -> str:
    if count < ONE_OF_ONE:
        return "One of One"
    one_in = population / count
    return next((name for limit, name in TIERS if one_in < limit), "Mythical")


def fit_zipf_alpha(counts, x_min: float) -> float:
    """MLE exponent of the frequency-of-frequencies power law n(c) ~ c^-alpha for c >= x_min
    (continuous estimator, Clauset, Shalizi & Newman 2009)."""
    tail = [c for c in counts if c >= x_min]
    if len(tail) < 50:
        raise ValueError(f"only {len(tail)} names >= {x_min}; too few to fit a tail")
    return 1 + len(tail) / sum(math.log(c / x_min) for c in tail)


def implied_tail(alpha: float, x_min: float, n_at_or_above: int, c_max: float) -> float:
    """People below the threshold implied by extending the fitted power law down to c = 1.
    Compared with the known unlisted mass, it validates the tail fit."""
    a = n_at_or_above * (alpha - 1) / x_min ** (1 - alpha)
    return a * sum(c ** (1 - alpha) for c in range(1, int(c_max) + 1))


def tail_quantiles(alpha: float, c_max: float, qs=(0.1, 0.5, 0.9)) -> tuple[int, ...]:
    """Bearer count of a randomly chosen *person* whose name falls below the publication threshold.

    Names below the threshold follow n(c) ~ c^-alpha, and a person is c times more likely to hold
    a name with c bearers, so P(c) ~ c^(1-alpha) for c = 1..c_max.
    """
    weights = [c ** (1 - alpha) for c in range(1, max(1, int(c_max)) + 1)]
    total, acc, cdf = sum(weights), 0.0, []
    for w in weights:
        acc += w
        cdf.append(acc / total)
    return tuple(next(i + 1 for i, p in enumerate(cdf) if p >= q - 1e-12) for q in qs)
