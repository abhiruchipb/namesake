"""naampy electoral-roll first names + UN WPP ages -> data/build/in.duckdb, the India lookup index.

Method (docs/methodology.md, "India"):
  share(name, age) = roll entries with that name and age / all roll entries of that age
  people(name)     = sum over ages on the rolls of share x Indians of that age alive in 2025
                   + share among adults born 1985-98 x Indians aged 0-25 (born too late for the rolls),
                     except where a state's own list (REGIONS) measures its young instead
  then scaled by listed / (listed + Zipf-implied unlisted), so the rare spellings naampy omits
  keep their share. Names are matched by their sounds-alike key (fold.py), never exact spelling.

naampy also publishes a native-script file that keeps rarer spellings (>10 a state), but its machine
transliteration loses common names people type (Vikas -> "vicks", Mohammed's "Mo." rows dropped), so
this Latin-script file is used (docs/methodology.md, "Why this file").
"""
import csv
import json
import tempfile
from datetime import date
from pathlib import Path

import duckdb

from . import estimate
from .build import LOCK, RAW, ROOT, _check
from .fold import fold
from .normalize import key
from .sources import IN, SOURCES, verify

INDEX = ROOT / "data" / "build" / "in.duckdb"
REF_YEAR = 2025
EXCLUDE = ("maharastra", "gujarat")  # these rolls put the surname in the first-name column
LAST_COHORT = 1999                   # youngest adults on the 2017 rolls; later years are data errors
YOUNG = (1985, 1998)                 # cohorts that stand in for everyone born after LAST_COHORT
OLDEST = 100                         # WPP's last single-age group is 100+
NAAMPY_MIN = 101                     # naampy omits spellings with 100 or fewer roll entries nationally
POP_RANGE = (1.3e9, 1.6e9)           # sanity bounds for India's 2025 population
CENSUS_2011 = 1_210_854_977
# States whose young take their names from their own lists instead of being projected from other
# states' adults: source -> (state's share of India, Census 2011; ages the list stands for, None = up
# to the rolls). Maharashtra: CET allotment lists, students born ~2005-07. Delhi: EWS/DG/freeship
# admission lotteries, children aged ~2-13 in 2025. UP, MP, Jharkhand, Tamil Nadu, Rajasthan, Gujarat, Punjab, Haryana, Andhra Pradesh, Telangana: NEET-UG counselling merit lists, born ~2000-08.
REGIONS = {
    "mh_cet": (112_374_333 / CENSUS_2011, (0, None)),
    "dl_ews": (16_787_941 / CENSUS_2011, (0, 13)),
    "neet_up": (199_812_341 / CENSUS_2011, (0, None)),
    "neet_mp": (72_626_809 / CENSUS_2011, (0, None)),
    "neet_jh": (32_988_134 / CENSUS_2011, (0, None)),
    "neet_tn": (72_147_030 / CENSUS_2011, (0, None)),
    "neet_rj": (68_548_437 / CENSUS_2011, (0, None)),
    "neet_gj": (60_439_692 / CENSUS_2011, (0, None)),
    "neet_pb": (27_743_338 / CENSUS_2011, (0, None)),
    "neet_hr": (25_351_462 / CENSUS_2011, (0, None)),
    "neet_ap": (49_386_799 / CENSUS_2011, (0, None)),  # residual Andhra Pradesh (Telangana split off in 2014)
    "neet_tg": (35_003_674 / CENSUS_2011, (0, None)),
}


def young_shares(path: Path) -> dict[str, tuple[float, float]]:
    """Sounds-alike name -> (share of the list's girls, share of its boys) holding it. Shares are of
    all children of that sex (the "__total__" rows), so the names under 5 keep their share out. A list
    without sex ("*") gives one share for both."""
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    total = {r["sex"]: float(r["count"]) for r in rows if r["first_name"] == "__total__"}
    _check(set(total) in ({"F", "M"}, {"*"}), f"{path.name}: needs __total__ rows for F and M, or for *")
    shares: dict[str, list[float]] = {}
    for r in rows:
        if r["first_name"] != "__total__" and (k := fold(key(r["first_name"]))):
            share = float(r["count"]) / total[r["sex"]]
            for i in (0, 1) if r["sex"] == "*" else (int(r["sex"] == "M"),):
                shares.setdefault(k, [0.0, 0.0])[i] += share
    return {k: (f, m) for k, (f, m) in shares.items()}


def population(path: Path, ref_year: int = REF_YEAR, iso3: str = "IND") -> dict[int, float]:
    """UN WPP 2024 medium variant: a country's population by single year of age, mid ref_year."""
    rows = duckdb.connect().execute(f"""
        SELECT CAST(AgeGrpStart AS INT), CAST(PopTotal AS DOUBLE) * 1000
        FROM read_csv('{path.as_posix()}', header = true, quote = '"', all_varchar = true)
        WHERE ISO3_code = '{iso3}' AND Time = '{ref_year}' AND Variant = 'Medium'""").fetchall()
    ages = dict(rows)
    _check(sorted(ages) == list(range(OLDEST + 1)), f"WPP: expected {iso3} ages 0..{OLDEST}, got {len(ages)} rows")
    return ages


def female_share(path: Path, ref_year: int, lo: int, hi: int) -> float:
    """UN WPP: share of Indians aged lo..hi who are female."""
    f, t = duckdb.connect().execute(f"""
        SELECT sum(CAST(PopFemale AS DOUBLE)), sum(CAST(PopTotal AS DOUBLE))
        FROM read_csv('{path.as_posix()}', header = true, quote = '"', all_varchar = true)
        WHERE ISO3_code = 'IND' AND Time = '{ref_year}' AND Variant = 'Medium'
          AND CAST(AgeGrpStart AS INT) BETWEEN {lo} AND {hi}""").fetchone()
    return f / t


def build(raw: Path = RAW, out: Path = INDEX, lock: Path = LOCK, accept_new: bool = False,
          ref_year: int = REF_YEAR, pop_range: tuple[float, float] = POP_RANGE) -> dict:
    regions = [r for r in REGIONS if (raw / SOURCES[r].file).exists()]
    sources = (*IN, *regions)
    pins = verify(raw, lock, accept_new, sources)
    ages = population(raw / SOURCES["wpp"].file, ref_year)
    P = sum(ages.values())
    _check(pop_range[0] < P < pop_range[1], f"India population {P:,.0f} outside {pop_range[0]:,.0f}..{pop_range[1]:,.0f}")
    youngest_on_rolls = ref_year - LAST_COHORT

    out.parent.mkdir(parents=True, exist_ok=True)
    staging = out.with_suffix(".staging")
    staging.unlink(missing_ok=True)
    con = duckdb.connect(str(staging))
    con.execute("SET enable_progress_bar = false")
    con.execute(f"""
        CREATE TEMP TABLE rolls AS
        SELECT first_name AS spelling, least({ref_year} - CAST(birth_year AS INT), {OLDEST}) AS age,
               sum(n_female + n_male + n_third_gender) AS n
        FROM read_csv('{(raw / SOURCES["naampy"].file).as_posix()}', header = true, quote = '"')
        WHERE state NOT IN {EXCLUDE} AND birth_year BETWEEN 1900 AND {LAST_COHORT} AND first_name IS NOT NULL
        GROUP BY ALL""")
    _check(con.execute("SELECT count(*) FROM rolls").fetchone()[0] > 0, "no usable rows in the naampy file")

    # Fold every spelling to its sounds-alike key in Python (the same code the CLI uses).
    spellings = [s for (s,) in con.execute("SELECT DISTINCT spelling FROM rolls").fetchall()]
    with tempfile.TemporaryDirectory() as tmp:
        folds = Path(tmp) / "folds.csv"
        with open(folds, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows([("spelling", "name")] + [(s, k) for s in spellings if (k := fold(key(s)))])
        con.execute(f"CREATE TEMP TABLE folds AS SELECT * FROM read_csv('{folds.as_posix()}', header = true, all_varchar = true)")

    con.execute("CREATE TEMP TABLE pop(age INT, p DOUBLE)")
    con.executemany("INSERT INTO pop VALUES (?, ?)", list(ages.items()))
    con.execute("CREATE TEMP TABLE named AS SELECT name, age, sum(n) AS n FROM rolls JOIN folds USING (spelling) GROUP BY ALL")
    con.execute("CREATE TEMP TABLE age_tot AS SELECT age, sum(n) AS t FROM named GROUP BY age")
    missing = con.execute(f"SELECT count(*) FROM pop LEFT JOIN age_tot USING (age) WHERE age >= {youngest_on_rolls} AND t IS NULL").fetchone()[0]
    _check(missing == 0, f"{missing} ages {youngest_on_rolls}..{OLDEST} have no roll entries")

    # Zipf tail over raw spellings: how many roll entries hide in the spellings naampy omits.
    totals = [t for (t,) in con.execute("SELECT sum(n) FROM rolls JOIN folds USING (spelling) GROUP BY spelling").fetchall()]
    listed = sum(totals)
    alpha = estimate.fit_zipf_alpha(totals, NAAMPY_MIN)
    n_head = sum(t >= NAAMPY_MIN for t in totals)
    hidden = estimate.implied_tail(alpha, NAAMPY_MIN, n_head, NAAMPY_MIN - 1)
    cover = listed / (listed + hidden)

    young_pop = sum(p for a, p in ages.items() if a < youngest_on_rolls)
    y_lo, y_hi = ref_year - YOUNG[1], ref_year - YOUNG[0]
    # The young of REGIONS states, at the ages their lists stand for: each name's share among the
    # list's girls applied to that state's girls, boys to boys (the CET lists are 2/3 boys). Everyone
    # else under the rolls' age is projected from adults born 1985-98.
    measured: dict[str, float] = {}
    carved, names_per_region = 0.0, {}
    for r in regions:
        frac, (lo, hi) = REGIONS[r]
        hi = youngest_on_rolls - 1 if hi is None else hi
        _check(0 <= lo <= hi < youngest_on_rolls, f"{r}: ages {lo}..{hi} must be younger than the rolls")
        pop = sum(ages[a] for a in range(lo, hi + 1))
        girls = pop * female_share(raw / SOURCES["wpp"].file, ref_year, lo, hi)
        shares = young_shares(raw / SOURCES[r].file)
        for k, (f, m) in shares.items():
            measured[k] = measured.get(k, 0.0) + frac * (f * girls + m * (pop - girls))
        carved += frac * pop
        names_per_region[r] = len(shares)
    con.execute("CREATE TEMP TABLE measured(name VARCHAR, people DOUBLE)")
    if measured:
        con.executemany("INSERT INTO measured VALUES (?, ?)", list(measured.items()))
    con.execute(f"""
        CREATE TABLE first_names AS
        WITH cohort AS (
            SELECT name, sum(n / t * p) AS adults, sum(n) AS electors,
                   coalesce(sum(n) FILTER (WHERE age BETWEEN {y_lo} AND {y_hi}), 0) AS recent
            FROM named JOIN age_tot USING (age) JOIN pop USING (age) GROUP BY name),
        kids AS (
            SELECT name, coalesce(adults, 0) AS adults, coalesce(electors, 0) AS electors,
                   coalesce(recent, 0) / (SELECT sum(t) FROM age_tot WHERE age BETWEEN {y_lo} AND {y_hi})
                       * {young_pop - carved} * {cover} AS projected,
                   coalesce(people, 0) AS measured
            FROM cohort FULL JOIN measured USING (name))
        SELECT name, adults * {cover} + projected + measured AS people, electors, projected + measured AS young
        FROM kids ORDER BY name""")
    people_total, names = con.execute("SELECT sum(people), count(*) FROM first_names").fetchone()
    expected = P * cover - carved * cover + sum(measured.values())
    _check(abs(people_total - expected) < 1e-6 * P, f"listed people {people_total:,.0f} != {expected:,.0f}")

    meta = {
        "country": "in",
        "built": date.today().isoformat(),
        "population": round(P),
        "population_date": f"{ref_year}-07-01",
        "roll_cohorts": [1900, LAST_COHORT],
        "excluded_states": list(EXCLUDE),
        "sources": {n: pins[n] for n in sources},
        "regions": names_per_region,  # source -> names it lists; {}: every under-25 projected
        "names": names,
        "spellings": len(spellings),
        "listed_entries": listed,
        "young_share": young_pop / P,
        "cover": cover,
        "scale": P / (listed + hidden),  # people per roll entry, for names naampy omits
        "tail": {"alpha": alpha, "c_max": NAAMPY_MIN - 1, "implied_unlisted": hidden},
    }
    con.execute("CREATE TABLE meta AS SELECT ? AS json", [json.dumps(meta)])
    con.close()
    staging.replace(out)
    lock.write_text(json.dumps(pins, indent=2) + "\n")
    return meta


def report(meta: dict) -> str:
    return "\n".join([
        f"Built {INDEX.name}: {meta['names']:,} sounds-alike names from {meta['spellings']:,} roll spellings",
        f"  scaled to {meta['population']:,} people ({meta['population_date']}, UN WPP 2024)",
        f"  {meta['listed_entries']:,} roll entries; states left out: {', '.join(meta['excluded_states'])}",
        f"  aged 0-25 (not on the rolls): {meta['young_share']:.0%} of the population; measured from state lists: "
        + (", ".join(f"{r} ({n:,} names)" for r, n in meta["regions"].items()) or "none, all projected"),
        f"  tail: alpha {meta['tail']['alpha']:.3f}; omitted spellings hold ~{1 - meta['cover']:.1%} of people",
    ])
