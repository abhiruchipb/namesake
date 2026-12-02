"""Official name lists + UN WPP ages -> data/build/<cc>.duckdb, one index per country.

Method (docs/methodology.md, "Birth registers and censuses"):
  share(name, year) = babies given the name that year / all babies born that year
  people(name)      = sum over years of share x people that age alive in mid-2025 (UN WPP 2024)
Only years with name lists count, and the population is only the people born in those years, so
"1 in N" compares like with like. A snapshot register (Spain's and Brazil's censuses) counts people
alive on one date instead: its shares apply to the whole population. Registers leave out rare names
(under 3 to 20 a year or per sex); how many people that hides is estimated per list with the US Zipf
fit, checked against Scotland's list, which leaves nothing out. A multi-word given name ("Maria
Carmen") counts under its first word, as the app reads what people type.
"""
import csv
import json
import tempfile
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Callable

import duckdb

from . import estimate, registers
from .build import LOCK, RAW, ROOT, _check
from .india import population
from .normalize import key
from .sources import SOURCES, verify

REF_YEAR = 2025


MAX_COHORT_AGE = 99  # WPP's last age group is 100+, so cohorts aged 100+ can't be told apart


@dataclass(frozen=True)
class Register:
    source: str
    read: Callable[[Path], object]  # path -> (year, sex, spelling, count) rows
    threshold: int                  # names under this count in a year/sex list are left out
    years: tuple[int, int] | None   # years used; None: a snapshot of people alive (year None)
    sexes: str = "MF"               # "X": the list has no sex column


@dataclass(frozen=True)
class Country:
    iso3: str
    label: str
    registers: tuple[Register, ...]
    max_confidence: str = "high"
    total: int | None = None        # known headcount of the people listed or left out: replaces the Zipf estimate


COUNTRIES = {
    # Scotland's list goes back to 1974, but alone it can't stand in for the UK, so it joins from 1996.
    # Its 2024-25 lists aren't loaded: those years' shares come from England, Wales and NI (~92% of births).
    "uk": Country("GBR", "United Kingdom", (
        Register("ons", registers.ons, 3, (1996, 2025)),
        Register("nrs", registers.nrs, 1, (1996, 2023)),
        Register("nisra", registers.nisra, 3, (1997, 2025)))),
    "ca": Country("CAN", "Canada", (Register("statcan", registers.statcan, 5, (1991, 2025)),)),
    "fr": Country("FRA", "France", (Register("insee", registers.insee, 5, (2025 - MAX_COHORT_AGE, 2025)),)),
    "es": Country("ESP", "Spain", (Register("ine", registers.ine, 20, None),)),
    # Argentina's yearly totals don't track births (1990-96 list ~1.7x the births), so shares are
    # trusted but never "high".
    "ar": Country("ARG", "Argentina", (Register("renaper", registers.renaper, 1, (2025 - MAX_COHORT_AGE, 2015), "X"),),
                  "medium"),
    # Brazil's 2022 census. Its 203.1M residents include ~8M imputed without a name, so the census total
    # can't be the denominator; the Zipf fit estimates the names under 20 instead.
    "br": Country("BRA", "Brazil", (Register("ibge2022", registers.ibge2022, 20, None),)),
    # Switzerland lists residents (not births) by birth year, down to 1 per year, but only names with 3+
    # residents: 8.86M of the 9,127,100 STATPOP residents on 31 Dec 2025 (BFS). The Zipf fit would put
    # only 26k outside it, so the real total is used. Austria lists every name given 2+ times since 1984.
    "ch": Country("CHE", "Switzerland", (
        Register("bfs_f", registers.bfs, 1, (2025 - MAX_COHORT_AGE, 2025), "F"),
        Register("bfs_m", registers.bfs, 1, (2025 - MAX_COHORT_AGE, 2025), "M")), total=9_127_100),
    "at": Country("AUT", "Austria", (Register("statat", registers.statat, 1, (1984, 2025)),)),
    "ie": Country("IRL", "Ireland", (
        Register("cso_boys", registers.cso, 3, (1964, 2025), "M"),
        Register("cso_girls", registers.cso, 3, (1964, 2025), "F"))),
    "pl": Country("POL", "Poland", (
        Register("pesel_m", registers.pesel, 2, None, "M"),
        Register("pesel_f", registers.pesel, 2, None, "F"))),
    "fi": Country("FIN", "Finland", (Register("dvv", registers.dvv, 5, None),)),
    # Belgium's 2017 lists drop a name from any of 588 municipalities where under 5 hold it, so a name can
    # hide up to 4 x 588 people per sex. They hold 8.85M of the 11,322,088 legal residents on 1 Jan 2017 (Statbel).
    "be": Country("BEL", "Belgium", (
        Register("statbel_f", registers.statbel, 4 * 588 + 1, None, "F"),
        Register("statbel_m", registers.statbel, 4 * 588 + 1, None, "M")), "medium", total=11_322_088),
    # New Zealand lists names given 10+ times a year, which hides ~45% of recent babies; the Zipf fit
    # overstates them by up to 25% for the 2020s (within 4% for 1950-2010), so medium at most.
    "nz": Country("NZL", "New Zealand", (Register("dia", registers.dia, 10, (2025 - MAX_COHORT_AGE, 2025)),), "medium"),
}


def index_path(cc: str) -> Path:
    return ROOT / "data" / "build" / f"{cc}.duckdb"


def omitted(counts: list[int], threshold: int) -> float:
    """Babies one year/sex list leaves out (names under `threshold`), from the Zipf fit of the names it lists."""
    if threshold <= 1:
        return 0.0
    alpha = estimate.fit_zipf_alpha(counts, threshold)
    return estimate.implied_tail(alpha, threshold, sum(c >= threshold for c in counts), threshold - 1)


def zipf_check(cells: dict[tuple, list[int]], threshold: int = 3) -> float:
    """On complete lists: Zipf-predicted / actual babies with names under `threshold`."""
    actual = sum(c for cs in cells.values() for c in cs if c < threshold)
    return sum(omitted(cs, threshold) for cs in cells.values()) / actual


def build(cc: str, raw: Path = RAW, out: Path | None = None, lock: Path = LOCK, accept_new: bool = False,
          ref_year: int = REF_YEAR) -> dict:
    c = COUNTRIES[cc]
    out = out or index_path(cc)
    pins = verify(raw, lock, accept_new, (*(r.source for r in c.registers), "wpp"))
    ages = population(raw / SOURCES["wpp"].file, ref_year, c.iso3)

    babies = []                                   # (cell, name key, count); cell = (register, year, sex)
    cells: dict[tuple, list[int]] = defaultdict(list)  # cell -> count per listed spelling
    snapshot = {r.years is None for r in c.registers}
    _check(len(snapshot) == 1, "a country can't mix snapshot and yearly lists")
    for r in c.registers:
        years = [None] if r.years is None else range(r.years[0], r.years[1] + 1)
        _check(all(y is None or 0 <= ref_year - y <= MAX_COHORT_AGE for y in years),
               f"{r.source}: years must be within {MAX_COHORT_AGE} years before {ref_year}")
        for y, s, spelling, n in r.read(raw / SOURCES[r.source].file):
            if y in years and (words := spelling.split()) and (k := key(words[0])):
                babies.append(((r.source, y, s), k, n))
                cells[(r.source, y, s)].append(n)
        got = {(y, s) for src, y, s in cells if src == r.source}
        want = {(y, s) for y in years for s in r.sexes}
        _check(got == want, f"{r.source}: missing year/sex lists {sorted(want - got, key=str)[:5]}")

    threshold = {r.source: r.threshold for r in c.registers}
    omit = {cell: omitted(cs, threshold[cell[0]]) for cell, cs in cells.items()}
    if c.total:  # known headcount: share the people outside the lists over their cells by size
        listed = {cell: sum(cs) for cell, cs in cells.items()}
        n = sum(listed.values())
        _check(c.total >= n, f"{cc}: lists hold more people than its total")
        omit = {cell: (c.total - n) * k / n for cell, k in listed.items()}
    births = defaultdict(float)                   # everyone on the lists' year (or snapshot), listed or not
    for cell, cs in cells.items():
        births[cell[1]] += sum(cs) + omit[cell]
    alive = lambda y: sum(ages.values()) if y is None else ages[ref_year - y]  # noqa: E731
    # People alive per listed person, for each cell: everyone that age today, shared over that year's list.
    w = {cell: alive(cell[1]) / births[cell[1]] for cell in cells}
    P = sum(alive(y) for y in births)

    people, seen = defaultdict(float), defaultdict(set)
    for cell, k, n in babies:
        people[k] += n * w[cell]
        seen[k].add(cell)
    # hidden_max: the most people a name's omitted cells could add (threshold - 1 babies in each).
    hid = {cell: (threshold[cell[0]] - 1) * w[cell] for cell in cells}
    cap = sum(hid.values())
    unlisted_alive = sum(omit[cell] * w[cell] for cell in cells)
    _check(abs(sum(people.values()) + unlisted_alive - P) < 1e-6 * P, "shares don't add up to the population")

    out.parent.mkdir(parents=True, exist_ok=True)
    staging = out.with_suffix(".staging")
    staging.unlink(missing_ok=True)
    con = duckdb.connect(str(staging))
    with tempfile.TemporaryDirectory() as tmp:
        rows = Path(tmp) / "names.csv"
        with open(rows, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows([("name", "people", "hidden_max")] +
                                    [(k, p, cap - sum(hid[x] for x in seen[k])) for k, p in people.items()])
        con.execute(f"""CREATE TABLE first_names AS SELECT name, CAST(people AS DOUBLE) AS people,
                        CAST(hidden_max AS DOUBLE) AS hidden_max
                        FROM read_csv('{rows.as_posix()}', header = true, quote = '"', all_varchar = true)
                        ORDER BY name""")

    sizes = list(people.values())
    # A complete list (Argentina) hides nobody: an unlisted name then means at most one person.
    c_max = max(cap, 1.0)
    alpha = estimate.fit_zipf_alpha(sizes, c_max)
    years = [y for y in births if y is not None]
    meta = {
        "country": cc,
        "built": date.today().isoformat(),
        "population": round(P),  # people born in the covered years (or everyone, for a snapshot), alive now
        "population_full": round(sum(ages.values())),
        "population_date": f"{ref_year}-07-01",
        "cohorts": [min(years), max(years)] if years else None,
        "max_confidence": c.max_confidence,
        "registers": {r.source: {"years": r.years and list(r.years), "threshold": r.threshold,
                                 "listed": sum(sum(cs) for cell, cs in cells.items() if cell[0] == r.source),
                                 "omitted": sum(o for cell, o in omit.items() if cell[0] == r.source)}
                      for r in c.registers},
        "sources": {n: pins[n] for n in (*(r.source for r in c.registers), "wpp")},
        "names": len(people),
        "scale": 1.0,  # people throughout
        "tail": {"alpha": alpha, "c_max": c_max, "unlisted_alive": unlisted_alive,
                 "implied_unlisted": estimate.implied_tail(alpha, c_max, sum(a >= c_max for a in sizes), c_max)},
    }
    if "nrs" in threshold:  # Scotland omits nothing, so it tests the omitted-births estimate
        meta["zipf_check"] = zipf_check({cell: cs for cell, cs in cells.items() if cell[0] == "nrs"})
    con.execute("CREATE TABLE meta AS SELECT ? AS json", [json.dumps(meta)])
    con.close()
    staging.replace(out)
    lock.write_text(json.dumps(pins, indent=2) + "\n")
    return meta


def report(meta: dict) -> str:
    regs, t = meta["registers"], meta["tail"]
    born = f"born {meta['cohorts'][0]}-{meta['cohorts'][1]}" if meta["cohorts"] else "a census snapshot"
    check = (f"({t['implied_unlisted'] / t['unlisted_alive']:.2f}x)" if t["unlisted_alive"] else "(lists are complete)")
    lines = [
        f"Built {meta['country']}.duckdb: {meta['names']:,} names, {born}; confidence at most {meta['max_confidence']}",
        f"  {meta['population']:,} people covered, alive {meta['population_date']} "
        f"({meta['population'] / meta['population_full']:.0%} of {meta['population_full']:,}, UN WPP 2024)",
        *(f"  {src}: {'-'.join(map(str, r['years'])) if r['years'] else 'snapshot'}, {r['listed']:,} listed, "
          f"~{r['omitted']:,.0f} omitted (names under {r['threshold']} per list)" for src, r in regs.items()),
        f"  tail: alpha {t['alpha']:.3f}; an unlisted name has at most {t['c_max']:,.0f} people",
        f"  tail check: unlisted people {t['unlisted_alive']:,.0f} vs Zipf-implied {t['implied_unlisted']:,.0f} {check}",
    ]
    if "zipf_check" in meta:
        lines.append(f"  omitted-births check on Scotland's complete lists: {meta['zipf_check']:.2f}x actual")
    return "\n".join(lines)
