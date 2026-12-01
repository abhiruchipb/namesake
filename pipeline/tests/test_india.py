"""End-to-end India build on tiny synthetic raw files whose answers can be computed by hand."""
import csv
import gzip
import io
import itertools
import json

import pytest

from namesake import india
from namesake.index import Index
from namesake.sources import SOURCES

REF = 2025
AGES = range(26, 101)                      # on the rolls: born 1925..1999
PER_AGE = 10_000                           # WPP: 10,000 people at every age 0..100
P = PER_AGE * 101
FILLER = ["".join(p) for p in itertools.islice(itertools.permutations("bcdfgklprst", 3), 60)]
T = 3 + sum(range(1, len(FILLER) + 1))     # roll entries per age in the kept states


def gz(path, header, rows):
    buf = io.StringIO()
    csv.writer(buf).writerows([header, *rows])
    path.write_bytes(gzip.compress(buf.getvalue().encode()))


def write_raw(raw):
    raw.mkdir()
    rolls = []
    for a in AGES:
        y = REF - a
        rolls += [("up", y, "raajes", 1, 1, 0, 0.5), ("delhi", y, "rajesh", 0, 1, 0, 0.0),
                  ("maharastra", y, "paateel", 25, 25, 0, 0.5)]
        rolls += [("up", y, f, 0, i + 1, 0, 0.0) for i, f in enumerate(FILLER)]
    rolls.append(("up", 2010, "raajes", 0, 999, 0, 0.0))  # impossible adult: born after 1999
    gz(raw / SOURCES["naampy"].file,
       ["state", "birth_year", "first_name", "n_female", "n_male", "n_third_gender", "prop_female"], rolls)
    wpp = [("1", "356", "", "IND", "IN", "356", "4", "Country", "5501", "India", "2", "Medium", REF, REF, a, a, 1,
            PER_AGE / 2000, PER_AGE / 2000, PER_AGE / 1000) for a in range(101)]
    wpp.append(("2", "1200", "", "", "", "", "", "", "", "African, Caribbean and Pacific (ACP) Group of States",
                "2", "Medium", REF, REF, 0, 0, 1, 1, 1, 2))
    gz(raw / SOURCES["wpp"].file,
       ["SortOrder", "LocID", "Notes", "ISO3_code", "ISO2_code", "SDMX_code", "LocTypeID", "LocTypeName", "ParentID",
        "Location", "VarID", "Variant", "Time", "MidPeriod", "AgeGrp", "AgeGrpStart", "AgeGrpSpan", "PopMale",
        "PopFemale", "PopTotal"], wpp)


@pytest.fixture
def built(tmp_path):
    raw = tmp_path / "raw"
    write_raw(raw)
    meta = india.build(raw, tmp_path / "in.duckdb", tmp_path / "lock.json", ref_year=REF, pop_range=(0, 1e12))
    return meta, Index(tmp_path / "in.duckdb")


def test_population_and_shares(built):
    meta, idx = built
    assert meta["population"] == P and idx.country == "in"
    # raajes (UP) and rajesh (Delhi) are one name: 3 of T entries at every age, adults and children alike.
    r = idx.lookup("rajesh")
    assert r.listed and r.key == "rjis"
    assert r.est.count == pytest.approx(3 / T * P * meta["cover"])
    electors, young = idx.con.execute("SELECT electors, young FROM first_names WHERE name = 'rjis'").fetchone()
    assert electors == 3 * len(AGES)  # the 2010 'adult' is dropped
    assert young == pytest.approx(3 / T * PER_AGE * 26 * meta["cover"])


def test_surname_first_states_are_left_out(built):
    _, idx = built
    assert not idx.lookup("paateel").listed


def test_listed_people_sum_to_covered_population(built):
    meta, idx = built
    total, = idx.con.execute("SELECT sum(people) FROM first_names").fetchone()
    assert total == pytest.approx(P * meta["cover"])
    assert 0 < meta["cover"] < 1


def test_unlisted_name_is_low_confidence(built):
    _, idx = built
    r = idx.lookup("zzyzx")
    assert not r.listed and r.rank is None and r.est.confidence == "low"


def test_export_matches_cli_lookup(built, tmp_path):
    from namesake.export import CONFIDENCE, TIER_NAMES, export
    from namesake.estimate import tier
    _, idx = built
    m = export({"in": tmp_path / "in.duckdb"}, tmp_path / "data", tmp_path / "manifest.json")
    c = m["countries"]["in"]
    assert c["label"] == "India" and c["population"] == P
    shard = json.loads((tmp_path / "data" / "in" / c["version"] / "rj.json").read_text())
    r = idx.lookup("rajesh")
    assert shard["rjis"] == [round(r.est.count), round(r.est.low), round(r.est.high),
                             CONFIDENCE.index(r.est.confidence), r.rank, round(r.rarer_than * 1000),
                             TIER_NAMES.index(tier(r.est.count, P))]



def test_maharashtra_under_25s_come_from_the_cet_lists(tmp_path):
    raw = tmp_path / "raw"
    write_raw(raw)
    (raw / SOURCES["mh_cet"].file).write_text(
        "first_name,sex,count\n__total__,F,100\n__total__,M,200\nSanskruti,F,10\nRajesh,M,20\n", encoding="utf-8")
    meta = india.build(raw, tmp_path / "in.duckdb", tmp_path / "lock.json", ref_year=REF, pop_range=(0, 1e12))
    idx = Index(tmp_path / "in.duckdb")
    mh = india.REGIONS["mh_cet"][0]
    young = PER_AGE * 26                      # ages 0-25, half of them girls in this WPP file
    s = idx.lookup("sanskruti")               # on no roll: all of her comes from the CET share
    assert meta["regions"] == {"mh_cet": 2} and s.listed
    assert s.est.count == pytest.approx(10 / 100 * young / 2 * mh)
    r = idx.lookup("rajesh")                  # rolls (adults + other states' kids) + 10% of MH boys
    assert r.est.count == pytest.approx(3 / T * P * meta["cover"] - 3 / T * young * mh * meta["cover"]
                                        + 20 / 200 * young / 2 * mh)


def test_delhi_children_come_from_the_lottery_lists_alongside_maharashtra(tmp_path):
    raw = tmp_path / "raw"
    write_raw(raw)
    (raw / SOURCES["mh_cet"].file).write_text(
        "first_name,sex,count\n__total__,F,100\n__total__,M,200\nRajesh,M,20\n", encoding="utf-8")
    (raw / SOURCES["dl_ews"].file).write_text(
        "first_name,sex,count\n__total__,*,1000\nShivansh,*,50\nRajesh,*,10\n", encoding="utf-8")
    meta = india.build(raw, tmp_path / "in.duckdb", tmp_path / "lock.json", ref_year=REF, pop_range=(0, 1e12))
    idx = Index(tmp_path / "in.duckdb")
    mh, dl = india.REGIONS["mh_cet"][0], india.REGIONS["dl_ews"][0]
    young, kids = PER_AGE * 26, PER_AGE * 14  # MH stands for ages 0-25, Delhi's lists for 0-13
    assert meta["regions"] == {"mh_cet": 1, "dl_ews": 2}
    # Unsexed list: 5% of every Delhi child aged 0-13, girls and boys alike.
    assert idx.lookup("shivansh").est.count == pytest.approx(50 / 1000 * kids * dl)
    r = idx.lookup("rajesh")                  # projection skips both states' measured ages
    assert r.est.count == pytest.approx(3 / T * P * meta["cover"] - 3 / T * (young * mh + kids * dl) * meta["cover"]
                                        + 20 / 200 * young / 2 * mh + 10 / 1000 * kids * dl)
