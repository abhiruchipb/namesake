"""End-to-end build on tiny synthetic raw files whose answers can be computed by hand."""
import itertools
import string
import zipfile

import pytest

from namesake import build as b
from namesake.index import Index
from namesake.sources import SOURCES, SourceError

P = 1_000_000
REF = 2025
# Survival: everyone alive to age 24, half alive from 25. Born 2000 -> age 25 (s=.5); 2001 -> 24 (s=1).
S = {2000: 0.5, 2001: 1.0}
FILLER = ["".join(p) for p in itertools.islice(itertools.product(string.ascii_lowercase, repeat=3), 120)]
SSA = {
    2000: [("Emma", "F", 10), ("John", "M", 20)],
    2001: [("Emma", "F", 30)] + [(n.title(), "M", 1000 + 37 * i) for i, n in enumerate(FILLER)],
}
EXTRA = 50  # unlisted (rare-name) births in each year and sex


def listed(year, sex):
    return sum(c for _, s, c in SSA[year] if s == sex)


def write_raw(raw, max_age=119):
    raw.mkdir()
    with zipfile.ZipFile(raw / SOURCES["ssa_names"].file, "w") as z:
        for year, rows in SSA.items():
            z.writestr(f"yob{year}.txt", "\r\n".join(f"{n},{s},{c}" for n, s, c in rows) + "\r\n")
    life = "".join(
        f"<tr><td>{a}</td><td>0.001</td><td>{l:,}</td><td>70.1</td><td>0.001</td><td>{l:,}</td><td>75.2</td></tr>"
        for a, l in ((a, 100_000 if a < 25 else 50_000) for a in range(max_age + 1)))
    (raw / SOURCES["ssa_life_table"].file).write_text(
        f"<table><tr><th>Exact age</th><th>q</th><th>l</th><th>e</th><th>q</th><th>l</th><th>e</th></tr>{life}</table>")
    births = "".join(
        f"<tr><td>{y}</td><td>{listed(y, 'M') + EXTRA:,}</td><td>{listed(y, 'F') + EXTRA:,}</td>"
        f"<td>{listed(y, 'M') + listed(y, 'F') + 2 * EXTRA:,}</td></tr>" for y in S)
    (raw / SOURCES["ssa_births"].file).write_text(
        f"<table><tr><th>Year</th><th>M</th><th>F</th><th>Total</th></tr>{births}</table>")


def run(raw, tmp_path):
    return b.build(raw, tmp_path / "us.duckdb", tmp_path / "lock.json", population=P, ref_year=REF, alive_min=0)


@pytest.fixture
def built(tmp_path):
    raw = tmp_path / "raw"
    write_raw(raw)
    meta = run(raw, tmp_path)
    return raw, meta, Index(tmp_path / "us.duckdb")


def test_living_counts_scale_to_population(built):
    _, meta, idx = built
    all_alive = sum((listed(y, s) + EXTRA) * S[y] for y in S for s in "MF")
    scale = P / all_alive
    assert meta["all_alive"] == pytest.approx(all_alive)
    assert meta["tail"]["c_max"] == pytest.approx(4 * 2 * sum(S.values()))
    emma = idx.lookup("emma")
    assert emma.listed and emma.est.count == pytest.approx((10 * 0.5 + 30 * 1.0) * scale)
    assert idx.lookup("john").est.count == pytest.approx(20 * 0.5 * scale)


def test_range_covers_births_hidden_below_threshold(built):
    _, meta, idx = built
    # Emma is listed in (2000, F) and (2001, F); every other cell could hide up to 4 births.
    hidden = (meta["tail"]["c_max"] - 4 * (S[2000] + S[2001])) * meta["scale"]
    emma = idx.lookup("emma").est
    assert emma.high == pytest.approx((emma.count + hidden) * 1.2)


def test_life_table_to_age_120(tmp_path):
    raw = tmp_path / "raw"
    write_raw(raw, max_age=120)
    run(raw, tmp_path)


def test_html_saved_as_zip_is_explained(tmp_path):
    raw = tmp_path / "raw"
    write_raw(raw)
    (raw / SOURCES["ssa_names"].file).write_text("<html>Access denied</html>")
    with pytest.raises(ValueError, match="not a zip"):
        run(raw, tmp_path)


def test_rank_and_rarer_than(built):
    *_, idx = built
    emma, john = idx.lookup("emma"), idx.lookup("john")
    counts = [idx.lookup(n).est.count for n in ["emma"] + FILLER]
    assert john.rarer_than == pytest.approx(sum(c for c in counts if c > john.est.count) / P)
    assert john.rank == 1 + sum(c > john.est.count for c in counts)
    assert john.rank > emma.rank


def test_unlisted_name_gets_a_tail_range(built):
    *_, idx = built
    r = idx.lookup("zzyzx")
    assert not r.listed and r.rank is None and r.est.confidence == "low"
    assert 1 <= r.est.low <= r.est.count <= r.est.high


def test_export_matches_cli_lookup(built, tmp_path):
    import json
    from namesake.export import CONFIDENCE, TIER_NAMES, export
    from namesake.estimate import tier
    *_, idx = built
    m = export({"us": tmp_path / "us.duckdb"}, tmp_path / "data", tmp_path / "manifest.json")["countries"]["us"]
    for name in ["emma", "john"] + FILLER:
        shard = json.loads((tmp_path / "data" / "us" / m["version"] / f"{name[:2]}.json").read_text())
        r = idx.lookup(name)
        assert shard[name] == [round(r.est.count), round(r.est.low), round(r.est.high),
                               CONFIDENCE.index(r.est.confidence), r.rank, round(r.rarer_than * 1000),
                               TIER_NAMES.index(tier(r.est.count, P))]
    r = idx.lookup("zzyzx")
    assert m["unlisted"][:3] == [round(r.est.count), round(r.est.low), round(r.est.high)]
    assert m["unlisted"][4] is None and m["unlisted"][5] == round(r.rarer_than * 1000)


def test_lock_pins_checksums(built, tmp_path):
    raw, *_ = built
    assert (tmp_path / "lock.json").exists()
    (raw / SOURCES["ssa_births"].file).write_text("changed")
    with pytest.raises(SourceError, match="changed since pinning"):
        run(raw, tmp_path)


def test_missing_raw_lists_download_urls(tmp_path):
    with pytest.raises(SourceError, match="ssa.gov/oact/babynames/names.zip"):
        b.build(tmp_path, tmp_path / "x.duckdb", tmp_path / "lock.json")


def test_birth_totals_below_listed_fail(tmp_path):
    raw = tmp_path / "raw"
    write_raw(raw)
    (raw / SOURCES["ssa_births"].file).write_text(
        "<table><tr><td>2000</td><td>1</td><td>1</td><td>2</td></tr><tr><td>2001</td><td>1</td><td>1</td><td>2</td></tr></table>")
    with pytest.raises(ValueError, match="more names than births"):
        run(raw, tmp_path)
