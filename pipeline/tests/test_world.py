"""World on tiny hand-made country indexes: spelling vs sound, the ranked partition, ceilings, export."""
import json

import duckdb
import pytest

from namesake import estimate, world
from namesake.index import Index

TAIL = {"alpha": 2.0, "c_max": 40.0}
IN = {"pul": 100, "priy": 1000, "rjis": 5000}                      # sounds-alike keys
WEST = {"us": {"paul": 300, "paula": 100, "priya": 10}, "uk": {"paul": 100}, "ca": {"priyaa": 5}}


def make(path, cc, rows):
    con = duckdb.connect(str(path))
    if cc == "in":
        con.execute("CREATE TABLE first_names(name VARCHAR, people DOUBLE, electors DOUBLE, young DOUBLE)")
        con.executemany("INSERT INTO first_names VALUES (?, ?, 5000, 0)", list(rows.items()))
    else:
        con.execute("CREATE TABLE first_names(name VARCHAR, people DOUBLE, hidden_max DOUBLE)")
        con.executemany("INSERT INTO first_names VALUES (?, ?, 0)", list(rows.items()))
    meta = {"country": cc, "population": 10_000, "population_date": "2025-07-01", "names": len(rows),
            "scale": 1.0, "tail": TAIL}
    con.execute("CREATE TABLE meta AS SELECT ? AS json", [json.dumps(meta)])
    con.close()


@pytest.fixture
def idx(tmp_path):
    parts = {}
    for cc, rows in [("in", IN), *WEST.items()]:
        parts[cc] = tmp_path / f"{cc}.duckdb"
        make(parts[cc], cc, rows)
    world.build(parts, tmp_path / "world.duckdb")
    return Index(tmp_path / "world.duckdb")


def est(cc, n):
    return estimate.rolls(n, 5000, 0) if cc == "in" else estimate.listed(n, 0)


UNLISTED = estimate.unlisted(TAIL["alpha"], TAIL["c_max"], 1.0)


def test_west_led_sound_is_shared_by_western_counts(idx):
    # pul: 500 Western people (Paul 400, Paula 100) outnumber India's 100, so spelling matters.
    assert idx.lookup("paul").est.count == pytest.approx(400 + 100 * 400 / 500)
    paula = idx.lookup("paula").est
    assert paula.count == pytest.approx(100 + 100 * 100 / 500)
    # Paula is missing from the UK and Canada lists: their unlisted ceilings widen the high end only.
    assert paula.high == pytest.approx(est("us", 100).high + est("in", 100).high * 0.2 + 2 * UNLISTED.high)


def test_india_led_sound_goes_whole_to_every_spelling(idx):
    assert idx.lookup("priya").est.count == pytest.approx(10 + 1000)
    assert idx.lookup("priyaa").est.count == pytest.approx(5 + 1000)


def test_spelling_no_western_list_has_falls_back_to_india(idx):
    r = idx.lookup("raajes")
    assert r.listed and r.key == "~rjis" and r.est.count == pytest.approx(5000) and r.rank == 1


def test_ranked_rows_count_everyone_once(idx):
    total, = idx.con.execute("SELECT sum(ranked) FROM first_names").fetchone()
    assert total == pytest.approx(sum(IN.values()) + sum(sum(r.values()) for r in WEST.values()))
    assert idx.population == 40_000
    # Priya (1,010) is beaten only by ~rjis (5,000) in the ranked partition.
    r = idx.lookup("priya")
    assert r.rank == 2 and r.rarer_than == pytest.approx(5000 / 40_000)


def test_unknown_name_sums_every_countrys_unlisted_estimate(idx):
    r = idx.lookup("zzyzx")
    assert not r.listed and r.rank is None
    assert r.est.count == pytest.approx(4 * UNLISTED.count) and r.est.confidence == "low"


def test_export_matches_cli_lookup(idx, tmp_path):
    from namesake.export import CONFIDENCE, TIER_NAMES, export
    m = export({"world": tmp_path / "world.duckdb"}, tmp_path / "data", tmp_path / "manifest.json")
    c = m["countries"]["world"]
    assert c["label"] == "World" and c["population"] == 40_000 and "~rj" in c["shards"]
    for key, shard in (("priya", "pr"), ("raajes", "~rj")):
        r = idx.lookup(key)
        rows = json.loads((tmp_path / "data" / "world" / c["version"] / f"{shard}.json").read_text())
        assert rows[r.key] == [round(r.est.count), round(r.est.low), round(r.est.high),
                               CONFIDENCE.index(r.est.confidence), r.rank, round(r.rarer_than * 1000),
                               TIER_NAMES.index(estimate.tier(r.est.count, 40_000))]


def test_big_shards_split_by_third_letter(idx, tmp_path, monkeypatch):
    from namesake import export as ex
    monkeypatch.setattr(ex, "SPLIT_OVER", 10)
    c = ex.export({"world": tmp_path / "world.duckdb"}, tmp_path / "data", tmp_path / "manifest.json")["countries"]["world"]
    assert {"pr", "~rj"} <= set(c["split"]) and "pri" in c["shards"] and "pr" not in c["shards"]
    rows = json.loads((tmp_path / "data" / "world" / c["version"] / "pri.json").read_text())
    assert set(rows) == {"priya", "priyaa"} and ex.shard_of("~rjis", frozenset(c["split"])) == "~rji"
