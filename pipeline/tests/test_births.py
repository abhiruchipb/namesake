"""End-to-end Canada-style build on tiny synthetic raw files; every number recomputed by hand."""
import zipfile

import pytest

from namesake import births
from namesake.index import Index
from namesake.sources import SOURCES
from test_india import gz

REF = 2025
YEARS = (2023, 2024, 2025)
POP = {0: 30_000, 1: 20_000, 2: 10_000}  # WPP people by age; other ages hold 999 but aren't covered
FILLER = [f"name{chr(97 + i // 26)}{chr(97 + i % 26)}" for i in range(80)]
LIAM = {2023: 50, 2024: 60, 2025: 70}


def babies():
    for y in YEARS:
        for s in "MF":
            yield from ((y, s, n, 5 + 3 * i) for i, n in enumerate(FILLER))
        yield y, "M", "LIAM", LIAM[y]
    yield 2025, "F", "RAREONE", 5


def write_raw(raw):
    raw.mkdir()
    head = '"REF_DATE","GEO","DGUID","Sex at birth","First name at birth","Indicator","UOM","VALUE"\n'
    body = "".join(f'"{y}","Canada","x","{"Male" if s == "M" else "Female"}","{n}","Frequency","Number","{c}"\n'
                   for y, s, n, c in babies())
    with zipfile.ZipFile(raw / SOURCES["statcan"].file, "w") as z:
        z.writestr("17100147.csv", head + body)
    wpp = [("1", "124", "", "CAN", "CA", "124", "4", "Country", "1", "Canada", "2", "Medium", REF, REF, a, a, 1,
            0, 0, POP.get(a, 999) / 1000) for a in range(101)]
    gz(raw / SOURCES["wpp"].file,
       ["SortOrder", "LocID", "Notes", "ISO3_code", "ISO2_code", "SDMX_code", "LocTypeID", "LocTypeName", "ParentID",
        "Location", "VarID", "Variant", "Time", "MidPeriod", "AgeGrp", "AgeGrpStart", "AgeGrpSpan", "PopMale",
        "PopFemale", "PopTotal"], wpp)


@pytest.fixture
def ca(monkeypatch):
    reg = births.Register("statcan", births.registers.statcan, 5, (YEARS[0], YEARS[-1]))
    monkeypatch.setitem(births.COUNTRIES, "ca", births.Country("CAN", "Canada", (reg,)))


@pytest.fixture
def built(tmp_path, ca):
    write_raw(tmp_path / "raw")
    meta = births.build("ca", tmp_path / "raw", tmp_path / "ca.duckdb", tmp_path / "lock.json", ref_year=REF)
    return meta, Index(tmp_path / "ca.duckdb")


def all_births(y):
    cells = {}
    for yy, s, _, c in babies():
        if yy == y:
            cells.setdefault(s, []).append(c)
    return sum(sum(cs) + births.omitted(cs, 5) for cs in cells.values())


def test_population_is_only_the_covered_cohorts(built):
    meta, idx = built
    assert meta["population"] == sum(POP.values()) and meta["cohorts"] == [2023, 2025]
    assert meta["population_full"] == sum(POP.values()) + 98 * 999


def test_people_are_shares_of_each_age(built):
    _, idx = built
    want = sum(LIAM[y] / all_births(y) * POP[REF - y] for y in YEARS)
    r = idx.lookup("liam")
    assert r.listed and r.est.count == pytest.approx(want) and r.est.confidence == "high"


def test_hidden_max_counts_the_cells_a_name_is_missing_from(built):
    _, idx = built
    cap = sum(4 * POP[REF - y] / all_births(y) for y in YEARS for _ in "MF")
    hidden, = idx.con.execute("SELECT hidden_max FROM first_names WHERE name = 'rareone'").fetchone()
    assert hidden == pytest.approx(cap - 4 * POP[0] / all_births(2025))
    assert idx.lookup("rareone").est.confidence == "low"


def test_listed_and_omitted_people_add_up_to_the_population(built):
    meta, idx = built
    listed, = idx.con.execute("SELECT sum(people) FROM first_names").fetchone()
    assert listed + meta["tail"]["unlisted_alive"] == pytest.approx(meta["population"])


def test_unlisted_name_is_low_confidence(built):
    _, idx = built
    r = idx.lookup("zzyzx")
    assert not r.listed and r.est.confidence == "low" and r.est.high <= idx.meta["tail"]["c_max"]


def test_missing_year_fails(tmp_path, ca, monkeypatch):
    write_raw(tmp_path / "raw")
    reg = births.Register("statcan", births.registers.statcan, 5, (2022, 2025))
    monkeypatch.setitem(births.COUNTRIES, "ca", births.Country("CAN", "Canada", (reg,)))
    with pytest.raises(ValueError, match="missing year/sex"):
        births.build("ca", tmp_path / "raw", tmp_path / "ca.duckdb", tmp_path / "lock.json", ref_year=REF)


def test_snapshot_uses_known_total_and_first_word(tmp_path, monkeypatch):
    raw = tmp_path / "raw"
    write_raw(raw)  # for the WPP file
    rows = [(None, s, n, 20 + 3 * i) for s in "MF" for i, n in enumerate(FILLER)]
    rows += [(None, "F", "MARIA CARMEN", 600), (None, "F", "Maria", 400)]
    total = sum(r[3] for r in rows) * 1.25
    reg = births.Register("statcan", lambda _: iter(rows), 20, None)
    monkeypatch.setitem(births.COUNTRIES, "zz", births.Country("CAN", "Test", (reg,), "medium", total=total))
    meta = births.build("zz", raw, tmp_path / "zz.duckdb", tmp_path / "lock.json", ref_year=REF)
    idx = Index(tmp_path / "zz.duckdb")
    P = sum(POP.values()) + 98 * 999
    assert meta["cohorts"] is None and meta["population"] == P
    r = idx.lookup("maria")  # MARIA CARMEN and Maria are one first name
    assert r.est.count == pytest.approx(1000 / total * P) and r.est.confidence == "medium"
