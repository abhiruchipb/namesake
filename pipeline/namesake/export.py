"""Indexes -> static files for the browser: per country, one JSON shard per two-letter prefix
(World's "~" sound rows: "~" + two letters), plus a single manifest.

The browser never repeats the maths: every row holds final, display-ready numbers computed here
with the same Index the CLI uses. Shards live under data/<country>/<content hash>/, so a deploy
can never mix old and new data.
"""
import bisect
import hashlib
import json
import shutil
from itertools import accumulate
from pathlib import Path

from . import births, estimate, india, world
from .build import ROOT
from .index import SOUND, Index

WEB = ROOT / "apps" / "web"
DATA_DIR = WEB / "static" / "data"
MANIFEST = WEB / "src" / "lib" / "generated" / "manifest.json"
TIER_NAMES = [name for _, name in estimate.TIERS] + ["Mythical", "One of One"]
CONFIDENCE = ["low", "medium", "high"]
INDEXES = {"in": india.INDEX, "world": world.INDEX}  # the US, UK and Canada reach the web through World
LABELS = {"in": "India", "world": "World", "us": "United States", **{cc: c.label for cc, c in births.COUNTRIES.items()}}
SPLIT_OVER = 100_000  # bytes: a two-letter shard bigger than this splits by the third letter


def shard_of(key: str, split: frozenset[str] = frozenset()) -> str:
    """Two letters (after World's "~"), or three for prefixes in `split`. Mirrored in apps/web/src/lib/lookup.ts."""
    n = 2 + key.startswith(SOUND)
    return key[:n + 1] if key[:n] in split else key[:n]


def _row(est: estimate.Estimate, rank: int | None, rarer_than: float, population: float) -> list:
    """[count, low, high, confidence, rank, rarer-than per mille, tier]: compact on purpose."""
    return [round(est.count), round(est.low), round(est.high), CONFIDENCE.index(est.confidence),
            rank, round(rarer_than * 1000), TIER_NAMES.index(estimate.tier(est.count, population))]


def _country(idx: Index, out_dir: Path) -> dict:
    p, meta = idx.population, idx.meta
    rows = idx.con.execute(f"SELECT name, {idx.ranked}, {idx.columns} FROM first_names").fetchall()

    # rank = 1 + names strictly more common; rarer_than = their people / P (matches Index.lookup).
    asc = sorted(r[1] for r in rows if r[1] is not None)
    prefix = [0.0, *accumulate(asc)]
    total = prefix[-1]

    def above(x: float) -> tuple[int, float]:
        i = bisect.bisect_right(asc, x)
        return len(asc) - i, total - prefix[i]

    out = {}
    for name, _, *cols in rows:
        est = idx.estimate(tuple(cols))
        out[name] = _row(est, above(cols[0])[0] + 1, above(est.count)[1] / p, p)

    def group(split: frozenset[str]) -> dict[str, str]:
        shards: dict[str, dict] = {}
        for name, row in out.items():
            shards.setdefault(shard_of(name, split), {})[name] = row
        return {k: json.dumps(v, separators=(",", ":"), sort_keys=True) for k, v in sorted(shards.items())}

    split = frozenset(k for k, text in group(frozenset()).items() if len(text) > SPLIT_OVER)
    body = group(split)
    unlisted = idx.unlisted()
    version = hashlib.sha256("".join(body.values()).encode()).hexdigest()[:10]
    (out_dir / version).mkdir(parents=True)
    for k, text in body.items():
        (out_dir / version / f"{k}.json").write_text(text, encoding="utf-8")
    return {
        "label": LABELS[idx.country],
        "version": version,
        "population": p,
        "populationDate": meta["population_date"],
        "shards": sorted(body),
        "split": sorted(split),
        "unlisted": _row(unlisted, None, above(unlisted.count)[1] / p, p),
        "countries": len(meta.get("parts", {idx.country: 0})),  # the page says how many, never which
    }


def export(indexes: dict[str, Path] = INDEXES, data_dir: Path = DATA_DIR, manifest_path: Path = MANIFEST) -> dict:
    built = {cc: path for cc, path in indexes.items() if path.exists()}
    if not built:
        raise FileNotFoundError("No index built. Run `python -m namesake build` first.")
    # Generated output only; old versions are rebuilt, never edited. Empty the folder rather than
    # delete it: on Windows an editor or dev server watching it blocks removing the folder itself.
    for old in data_dir.glob("*"):
        shutil.rmtree(old) if old.is_dir() else old.unlink()
    manifest = {
        "tiers": TIER_NAMES,
        "confidence": CONFIDENCE,
        "countries": {cc: _country(Index(path), data_dir / cc) for cc, path in built.items()},
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest
