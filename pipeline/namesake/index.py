"""Read side: look up first names in a built index (US, India, UK, Canada or World)."""
from __future__ import annotations  # Index.estimate shadows the module name in the class body

import json
from dataclasses import dataclass
from pathlib import Path

import duckdb

from . import estimate
from .build import INDEX
from .fold import fold

SOUND = "~"  # World: prefix of rows keyed by sounds-alike name (see world.py)


@dataclass(frozen=True)
class Result:
    key: str
    listed: bool
    est: estimate.Estimate
    rank: int | None
    rarer_than: float  # share of the population whose first name is more common


class Index:
    def __init__(self, path: Path = INDEX):
        if not path.exists():
            raise FileNotFoundError(f"No index at {path}. Run `python -m namesake build` first.")
        self.con = duckdb.connect(str(path), read_only=True)
        self.meta = json.loads(self.con.execute("SELECT json FROM meta").fetchone()[0])
        self.population = self.meta["population"]
        self.country = self.meta.get("country", "us")

    def name_keys(self, key: str) -> list[str]:
        """normalize.key -> the keys to try, in order: sounds-alike for India; exact, then sound, for World."""
        if self.country == "world":
            return [key, SOUND + fold(key)]
        return [fold(key) if self.country == "in" else key]

    @property
    def ranked(self) -> str:
        """Column of people per name that counts everyone once, for rank and rarer-than (see world.py)."""
        return "ranked" if self.country == "world" else "people"

    def estimate(self, row: tuple) -> estimate.Estimate:
        if self.country == "world":
            return estimate.Estimate.of(*row)
        if self.country == "in":
            return estimate.rolls(*row)
        e = estimate.listed(*row)
        if e.confidence == "high" and self.meta.get("max_confidence", "high") != "high":
            return estimate.Estimate(e.count, e.low, e.high, self.meta["max_confidence"])
        return e

    @property
    def columns(self) -> str:
        return {"in": "people, electors, young", "world": "people, low, high, confidence"}.get(
            self.country, "people, hidden_max")

    def unlisted(self) -> estimate.Estimate:
        """A name in none of the source lists."""
        if "unlisted" in self.meta:
            return estimate.Estimate.of(*self.meta["unlisted"], "low")
        t = self.meta["tail"]
        return estimate.unlisted(t["alpha"], t["c_max"], self.meta["scale"])

    def lookup(self, key: str) -> Result:
        keys = self.name_keys(key)
        k, row = next(((k, r) for k in keys if (r := self.con.execute(
            f"SELECT {self.columns} FROM first_names WHERE name = ?", [k]).fetchone())), (keys[0], None))
        if row:
            est = self.estimate(row)
            rank = self.con.execute(f"SELECT count(*) + 1 FROM first_names WHERE {self.ranked} > ?",
                                    [row[0]]).fetchone()[0]
        else:
            est, rank = self.unlisted(), None
        above = self.con.execute(f"SELECT coalesce(sum({self.ranked}), 0) FROM first_names WHERE {self.ranked} > ?",
                                 [est.count]).fetchone()[0]
        return Result(k, row is not None, est, rank, above / self.population)
