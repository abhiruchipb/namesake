"""Regression anchors on the real US build. Skipped until `python -m namesake build` has run."""
import pytest

from namesake.build import INDEX
from namesake.index import Index

pytestmark = pytest.mark.skipif(not INDEX.exists(), reason="real index not built")


@pytest.fixture(scope="module")
def idx():
    return Index()


def test_ssa_coverage(idx):
    assert 0.85 < idx.meta["listed_alive"] / idx.meta["all_alive"] < 1.0


@pytest.mark.parametrize("name, lo, hi", [("james", 3e6, 6e6), ("mary", 1.5e6, 4.5e6), ("emma", 5e5, 2e6)])
def test_common_names(idx, name, lo, hi):
    assert lo < idx.lookup(name).est.count < hi


def test_zipf_tail_predicts_unlisted_mass(idx):
    t = idx.meta["tail"]
    assert 0.8 < t["implied_unlisted"] / t["unlisted_alive"] < 1.25


def test_sparse_listed_name_is_not_high_confidence(idx):
    assert idx.lookup("zzyzx").est.confidence != "high"


def test_unlisted_names_are_rare_not_zero(idx):
    r = idx.lookup("zzyzxqa")
    assert not r.listed and 1 <= r.est.low <= r.est.count <= r.est.high < 2_000


# India: plausible ranges for well-known names, and the known blind spot stays visible.
from namesake import india  # noqa: E402
from namesake.normalize import parse  # noqa: E402


@pytest.fixture(scope="module")
def in_idx():
    if not india.INDEX.exists():
        pytest.skip("India index not built")
    return Index(india.INDEX)


@pytest.mark.parametrize("name, lo, hi", [
    ("Rajesh", 3e6, 12e6), ("Sunita", 4e6, 15e6), ("Priya", 4e5, 3e6), ("Arjun", 5e5, 4e6), ("Gurpreet", 3e5, 3e6)])
def test_india_common_names(in_idx, name, lo, hi):
    assert lo < in_idx.lookup(parse(name).key).est.count < hi


def test_india_spellings_agree(in_idx):
    assert in_idx.lookup("mohammed").est == in_idx.lookup("muhammad").est


def test_india_is_never_high_confidence(in_idx):
    assert in_idx.con.execute("SELECT count(*) FROM first_names").fetchone()[0] > 50_000
    assert in_idx.lookup(parse("Rajesh").key).est.confidence == "medium"


# UK and Canada: people born since 1996 (UK) / 1991 (Canada), from birth registers.
from namesake import births, world  # noqa: E402


def _index(path):
    if not path.exists():
        pytest.skip(f"{path.name} not built")
    return Index(path)


@pytest.fixture(scope="module")
def uk_idx():
    return _index(births.index_path("uk"))


@pytest.fixture(scope="module")
def ca_idx():
    return _index(births.index_path("ca"))


@pytest.fixture(scope="module")
def world_idx():
    return _index(world.INDEX)


def test_omitted_births_estimate_holds_on_scotlands_complete_lists(uk_idx):
    assert 0.8 < uk_idx.meta["zipf_check"] < 1.25


@pytest.mark.parametrize("name, lo, hi", [("jack", 1.5e5, 4e5), ("olivia", 1e5, 3e5), ("muhammad", 5e4, 2e5)])
def test_uk_common_names(uk_idx, name, lo, hi):
    assert lo < uk_idx.lookup(name).est.count < hi


@pytest.mark.parametrize("name, lo, hi", [("liam", 3e4, 1.2e5), ("emma", 4e4, 1.5e5), ("mathieu", 1e4, 5e4)])
def test_canada_common_names(ca_idx, name, lo, hi):
    assert lo < ca_idx.lookup(name).est.count < hi


def test_cohort_populations_are_partial(uk_idx, ca_idx):
    assert 0.3 < uk_idx.population / uk_idx.meta["population_full"] < 0.4
    assert 0.35 < ca_idx.population / ca_idx.meta["population_full"] < 0.5


def test_world_keeps_western_spellings_apart(world_idx):
    # "pul" is a West-led sound: Paula gets its Western people plus only a share of India's Paul/Paula/Phool.
    west = sum(_index(p).lookup("paula").est.count for cc, p in world.PARTS.items() if cc != "in")
    india_pul = _index(world.PARTS["in"]).lookup("paul").est.count
    assert west < world_idx.lookup("paula").est.count < west + 0.5 * india_pul


def test_world_indian_spellings_agree(world_idx):
    # India's whole count goes to each spelling; they differ only by their small Western counts.
    for a, b in (("priyaa", "priya"), ("raajes", "rajesh")):
        assert world_idx.lookup(a).est.count == pytest.approx(world_idx.lookup(b).est.count, rel=0.02)


def test_world_top_name_and_population(world_idx):
    # Mohammed and Maria are within ~1% of each other; which leads is noise (docs/methodology.md, India).
    assert {world_idx.lookup("mohammed").rank, world_idx.lookup("maria").rank} == {1, 2}
    assert 2.1e9 < world_idx.population < 2.3e9


@pytest.mark.parametrize("cc, name, lo, hi", [
    ("fr", "lucas", 1e5, 3e5), ("fr", "marie", 5e5, 1.5e6), ("es", "maria", 3e6, 7e6), ("es", "jose", 1.5e6, 3e6),
    ("ar", "maria", 1e6, 3e6), ("br", "maria", 9e6, 1.6e7), ("br", "jose", 4e6, 8e6)])
def test_more_countries_common_names(cc, name, lo, hi):
    assert lo < _index(births.index_path(cc)).lookup(name).est.count < hi


def test_snapshot_and_capped_countries():
    br, ar = _index(births.index_path("br")), _index(births.index_path("ar"))
    assert br.meta["cohorts"] is None and br.population == br.meta["population_full"]
    assert br.meta["registers"]["ibge2022"]["listed"] == 190_041_904  # IBGE 2022 names held by 20+ people
    assert ar.lookup("maria").est.confidence != "high"
