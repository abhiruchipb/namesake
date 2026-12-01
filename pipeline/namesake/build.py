"""Raw SSA files -> data/build/us.duckdb, the US first-name lookup index."""
import html
import json
import re
import tempfile
import zipfile
from datetime import date
from pathlib import Path

import duckdb

from . import estimate
from .sources import SOURCES, verify

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
LOCK = ROOT / "data" / "sources.lock.json"
INDEX = ROOT / "data" / "build" / "us.duckdb"

POPULATION = 341_784_857  # US resident population, 1 Jul 2025 (Census Vintage 2025)
REF_YEAR = 2025           # ages are measured to the population date
SSA_THRESHOLD = 5         # SSA omits name/sex/year cells with fewer births
ALIVE_MIN = 200e6         # sanity floor for living US-born SSN holders; a build below it fails


def _numeric_rows(text: str, width: int):
    """Rows of an HTML table that have `width` cells, all numeric."""
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", text, re.S | re.I):
        cells = [html.unescape(re.sub(r"<[^>]+>", "", c)).replace(",", "").strip()
                 for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S | re.I)]
        if len(cells) == width:
            try:
                yield [float(c) for c in cells]
            except ValueError:
                pass


def life_table(path: Path) -> list[tuple[int, str, float]]:
    """SSA period life table -> (age, sex, share of births surviving to that age)."""
    rows = [r for r in _numeric_rows(path.read_text("utf-8", "replace"), 7) if r[0].is_integer()]
    if len(rows) < 101 or [int(r[0]) for r in rows] != list(range(len(rows))):
        raise ValueError(f"{path.name}: expected contiguous ages 0..100+, found {len(rows)} rows")
    out = []
    for sex, col in (("M", 2), ("F", 5)):
        lives = [r[col] for r in rows]
        if any(b > a for a, b in zip(lives, lives[1:])):
            raise ValueError(f"{path.name}: survivors increase with age for {sex}")
        out += [(age, sex, n / lives[0]) for age, n in enumerate(lives)]
    return out


def births(path: Path) -> list[tuple[int, str, float]]:
    """SSA card holders born in the US by year and sex: the full denominator of the names files."""
    out = []
    for year, male, female, total in _numeric_rows(path.read_text("utf-8", "replace"), 4):
        if year.is_integer() and 1880 <= year <= 2100:
            if abs(male + female - total) > 1:
                raise ValueError(f"{path.name}: {int(year)} male + female != total")
            out += [(int(year), "M", male), (int(year), "F", female)]
    if not out:
        raise ValueError(f"{path.name}: no birth rows found")
    return out


def _check(ok: bool, msg: str):
    if not ok:
        raise ValueError(f"validation failed: {msg}")


def build(raw: Path = RAW, out: Path = INDEX, lock: Path = LOCK, accept_new: bool = False,
          population: int = POPULATION, ref_year: int = REF_YEAR, alive_min: float = ALIVE_MIN) -> dict:
    pins = verify(raw, lock, accept_new)
    out.parent.mkdir(parents=True, exist_ok=True)
    staging = out.with_suffix(".staging")
    staging.unlink(missing_ok=True)

    zip_path = raw / SOURCES["ssa_names"].file
    if not zipfile.is_zipfile(zip_path):
        raise ValueError(f"{zip_path.name} is not a zip file; the browser may have saved an error page instead")
    life = life_table(raw / SOURCES["ssa_life_table"].file)
    max_age = max(age for age, _, _ in life)

    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(zip_path) as z:
            members = [m for m in z.namelist() if re.fullmatch(r"yob\d{4}\.txt", Path(m).name)]
            _check(bool(members), "no yobYYYY.txt files in the SSA zip")
            z.extractall(tmp, members)
        con = duckdb.connect(str(staging))
        con.execute("CREATE TABLE surv(age INT, sex VARCHAR, s DOUBLE)")
        con.executemany("INSERT INTO surv VALUES (?, ?, ?)", life)
        con.execute("CREATE TABLE births(year INT, sex VARCHAR, n DOUBLE)")
        con.executemany("INSERT INTO births VALUES (?, ?, ?)", births(raw / SOURCES["ssa_births"].file))
        con.execute(f"""
            CREATE TEMP TABLE ssa AS
            SELECT lower(name) AS name, sex, count,
                   CAST(regexp_extract(filename, 'yob(\\d{{4}})', 1) AS INT) AS year
            FROM read_csv('{Path(tmp).as_posix()}/**/yob*.txt', header = false, filename = true,
                          columns = {{'name': 'VARCHAR', 'sex': 'VARCHAR', 'count': 'BIGINT'}})""")

        y0, y1 = con.execute("SELECT min(year), max(year) FROM ssa").fetchone()
        over = con.execute("""
            SELECT count(*) FROM (SELECT year, sex, sum(count) AS listed FROM ssa GROUP BY ALL) l
            LEFT JOIN births b USING (year, sex) WHERE b.n IS NULL OR l.listed > b.n""").fetchone()[0]
        _check(over == 0, f"{over} year/sex cells list more names than births, or have no birth total")

        # Weight each birth cohort by the share still alive at its age on the population date.
        alive = f"surv.sex = {{t}}.sex AND surv.age = least(greatest({ref_year} - {{t}}.year, 0), {max_age})"
        listed_alive, = con.execute(f"SELECT sum(count * s) FROM ssa JOIN surv ON {alive.format(t='ssa')}").fetchone()
        # all_alive: everyone SSA covers, listed or not. first_cmax: most living people an unlisted
        # name can have (SSA_THRESHOLD - 1 births in every year and sex).
        all_alive, first_cmax = con.execute(f"""
            SELECT sum(n * s), sum({SSA_THRESHOLD - 1} * s) FROM births JOIN surv ON {alive.format(t='births')}
            WHERE year BETWEEN {y0} AND {y1}""").fetchone()
        _check(alive_min < all_alive < population,
               f"living SSA population {all_alive:,.0f} outside {alive_min:,.0f}..{population:,}")

        scale = population / all_alive
        # Listed cells give a lower bound: each year/sex cell SSA omits for this name could hide up to
        # SSA_THRESHOLD - 1 births. hidden_max is that ceiling, in living people.
        con.execute(f"""
            CREATE TABLE first_names AS
            SELECT name, sum(count) AS births,
                   CAST(sum(count * s) AS DOUBLE) * {scale} AS people,
                   ({first_cmax} - sum({SSA_THRESHOLD - 1} * s)) * {scale} AS hidden_max
            FROM ssa JOIN surv ON {alive.format(t='ssa')}
            GROUP BY name ORDER BY name""")
        alive_by_name = [r[0] / scale for r in con.execute("SELECT people FROM first_names").fetchall()]

        meta = {
            "country": "us",
            "built": date.today().isoformat(),
            "population": population,
            "population_date": f"{ref_year}-07-01",
            "ssa_years": [y0, y1],
            "sources": pins,
            "names": len(alive_by_name),
            "listed_alive": listed_alive,
            "all_alive": all_alive,
            "scale": scale,
        }
        alpha = estimate.fit_zipf_alpha(alive_by_name, first_cmax)
        n_head = sum(a >= first_cmax for a in alive_by_name)
        meta["tail"] = {"alpha": alpha, "c_max": first_cmax, "unlisted_alive": all_alive - listed_alive,
                        "implied_unlisted": estimate.implied_tail(alpha, first_cmax, n_head, first_cmax)}
        con.execute("CREATE TABLE meta AS SELECT ? AS json", [json.dumps(meta)])
        con.close()

    staging.replace(out)
    lock.write_text(json.dumps(pins, indent=2) + "\n")
    return meta


def report(meta: dict) -> str:
    return "\n".join([
        f"Built {INDEX.name}: {meta['names']:,} first names, SSA {meta['ssa_years'][0]}-{meta['ssa_years'][1]}",
        f"  scaled to {meta['population']:,} people ({meta['population_date']})",
        f"  alive SSA population {meta['all_alive']:,.0f}; listed names cover "
        f"{meta['listed_alive'] / meta['all_alive']:.1%}",
        f"  tail: alpha {meta['tail']['alpha']:.3f}; an unlisted name has at most "
        f"{meta['tail']['c_max'] * meta['scale']:,.0f} living bearers",
        f"  tail check: unlisted living people {meta['tail']['unlisted_alive']:,.0f} vs Zipf-implied "
        f"{meta['tail']['implied_unlisted']:,.0f} ({meta['tail']['implied_unlisted'] / meta['tail']['unlisted_alive']:.2f}x)",
    ])
