"""Every country index -> data/build/world.duckdb: India, the US, the UK and Canada as one population.

The US, UK and Canada publish exact spellings; India's rolls only match by sound (fold.py). Whichever
side holds more people with a sound decides whether spelling matters for it:
  - India's (Priya, Rajesh, Mohammed): spellings are transliterations, so every spelling gets all of
    India's people with that sound, as in India mode. Priya and Priyaa both get every Indian Priya.
  - the West's (Paul/Paula, Mary/Maria): spelling tells names apart, so India's people with that sound
    are shared out over the Western spellings in proportion to their Western counts.
Rows keyed by spelling hold US + UK + Canada + India; rows keyed "~" + sounds-alike key hold India
alone, for spellings no Western list has (Raajes). A country that doesn't list a name adds 0 to the
count but its unlisted ceiling to the high end of the range.

Full shares overlap (an Indian Priya counts for Priya and Priyaa), so rank and rarer-than use
`ranked`, where every Indian sound is shared out by Western counts and each person counts exactly once.
"""
import csv
import json
import tempfile
from collections import defaultdict
from datetime import date
from pathlib import Path

import duckdb

from . import births, build as us, india
from .build import ROOT, _check
from .estimate import Estimate
from .fold import fold
from .index import Index

INDEX = ROOT / "data" / "build" / "world.duckdb"
PARTS = {"in": india.INDEX, "us": us.INDEX, **{cc: births.index_path(cc) for cc in births.COUNTRIES}}
SOUND = "~"  # prefix of rows keyed by sounds-alike name


class Sum:
    """Running count/low/high, with the confidence of the largest part."""
    def __init__(self):
        self.count = self.low = self.high = self.top = 0.0
        self.confidence = "low"

    def add(self, e: Estimate, share: float = 1.0) -> "Sum":
        self.count += e.count * share
        self.low += e.low * share
        self.high += e.high * share
        if e.count * share > self.top:
            self.top, self.confidence = e.count * share, e.confidence
        return self


def build(parts: dict[str, Path] = PARTS, out: Path = INDEX, **_) -> dict:
    missing = [cc for cc, p in parts.items() if not p.exists()]
    _check(not missing, f"build {', '.join(missing)} first")
    west = [cc for cc in parts if cc != "in"]

    indian: dict[str, Estimate] = {}
    spellings: dict[str, Sum] = defaultdict(Sum)              # exact spelling -> US + UK + Canada
    listed_in: dict[str, set] = defaultdict(set)              # exact spelling -> countries listing it
    unlisted, about = {}, {}
    for cc, path in parts.items():
        idx = Index(path)
        unlisted[cc] = idx.unlisted()
        about[cc] = {"population": idx.population, "names": idx.meta["names"]}
        for name, *cols in idx.con.execute(f"SELECT name, {idx.columns} FROM first_names").fetchall():
            e = idx.estimate(tuple(cols))
            if cc == "in":
                indian[name] = e
            else:
                spellings[name].add(e)
                listed_in[name].add(cc)
        idx.con.close()

    by_sound: dict[str, list[str]] = defaultdict(list)
    for k in spellings:
        by_sound[fold(k)].append(k)

    rows = []  # (name, people, low, high, confidence, ranked)
    for k, w in spellings.items():
        f = fold(k)
        s = Sum().add(Estimate(w.count, w.low, w.high, w.confidence))
        ranked = w.count
        if f in indian:
            west_sound = sum(spellings[x].count for x in by_sound[f])
            share = w.count / west_sound
            s.add(indian[f], 1.0 if indian[f].count > west_sound else share)
            ranked += indian[f].count * share
        ceiling = sum(unlisted[cc].high for cc in west if cc not in listed_in[k])
        ceiling += 0 if f in indian else unlisted["in"].high
        rows.append((k, s.count, s.low, s.high + ceiling, s.confidence, ranked))
    west_ceiling = sum(unlisted[cc].high for cc in west)
    for f, e in indian.items():
        rows.append((SOUND + f, e.count, e.low, e.high + west_ceiling, e.confidence,
                     "" if f in by_sound else e.count))  # "": already shared out over Western spellings

    population = sum(a["population"] for a in about.values())
    ranked = sum(r[5] for r in rows if r[5] != "")
    listed = sum(e.count for e in indian.values()) + sum(w.count for w in spellings.values())
    _check(abs(ranked - listed) < 1e-6 * listed, f"ranked rows hold {ranked:,.0f} people, not {listed:,.0f}")

    out.parent.mkdir(parents=True, exist_ok=True)
    staging = out.with_suffix(".staging")
    staging.unlink(missing_ok=True)
    con = duckdb.connect(str(staging))
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "names.csv"
        with open(path, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows([("name", "people", "low", "high", "confidence", "ranked"), *rows])
        con.execute(f"""CREATE TABLE first_names AS
                        SELECT name, CAST(people AS DOUBLE) AS people, CAST(low AS DOUBLE) AS low,
                               CAST(high AS DOUBLE) AS high, confidence, CAST(nullif(ranked, '') AS DOUBLE) AS ranked
                        FROM read_csv('{path.as_posix()}', header = true, quote = '"', all_varchar = true)
                        ORDER BY name""")
    meta = {
        "country": "world",
        "built": date.today().isoformat(),
        "population": population,
        "population_date": "2025-07-01",
        "parts": about,
        "names": sum(r[5] != "" for r in rows),
        # In no list anywhere: each country's unlisted estimate, added up.
        "unlisted": [sum(getattr(u, f) for u in unlisted.values()) for f in ("count", "low", "high")],
    }
    con.execute("CREATE TABLE meta AS SELECT ? AS json", [json.dumps(meta)])
    con.close()
    staging.replace(out)
    return meta


def report(meta: dict) -> str:
    parts = ", ".join(f"{cc} {a['population'] / 1e6:,.0f}M" for cc, a in meta["parts"].items())
    return (f"Built {INDEX.name}: {meta['names']:,} names over {meta['population']:,} people ({parts})\n"
            f"  a name in no list: ~{meta['unlisted'][0]:,.0f} people ({meta['unlisted'][1]:,.0f}-{meta['unlisted'][2]:,.0f})")
