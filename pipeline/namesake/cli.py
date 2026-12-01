"""python -m namesake build [us|in|uk|ca|world] | python -m namesake export | python -m namesake [--country world] "Priya" """
import argparse
import math
import sys
from functools import partial

import duckdb

from . import births, build, estimate, india, normalize, world
from .index import Index
from .sources import SourceError

# Build order matters: World reads every other index.
BUILDERS = {
    "us": (build.build, build.report, build.INDEX),
    "in": (india.build, india.report, india.INDEX),
    **{cc: (partial(births.build, cc), births.report, births.index_path(cc)) for cc in births.COUNTRIES},
    "world": (world.build, world.report, world.INDEX),
}
WHERE = {"us": "United States", "in": "India", **{cc: c.label for cc, c in births.COUNTRIES.items()},
         "world": f"World: {len(world.PARTS)} countries"}


def sig(x: float) -> str:
    """Two significant figures for display; precision stays in the data."""
    if x < 100:
        return f"{round(x):,}"
    step = 10 ** (int(math.log10(x)) - 1)
    return f"{round(x / step) * step:,.0f}"


def lookup(raw: str, country: str = "us") -> str:
    name = normalize.parse(raw)
    idx = Index(BUILDERS[country][2])
    p = idx.population
    r = idx.lookup(name.key)
    e = r.est
    rank = f"rank #{r.rank:,}" if r.rank else "not in the source lists (too rare to be published)"
    note = [f"  (skipped the initial '{name.skipped_initial}' and used '{name.display}')"] if name.skipped_initial else []
    return "\n".join(note + [
        f"{name.display}  ({WHERE[country]}, people alive {idx.meta['population_date']})",
        f"  ~{sig(e.count)} people ({sig(e.low)}-{sig(e.high)}) | 1 in {sig(p / e.count)}",
        f"  {rank} | rarer than {r.rarer_than:.0%} of people | confidence: {e.confidence}",
        f"  Tier: {estimate.tier(e.count, p)}",
    ])


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["build"]:
        ap = argparse.ArgumentParser(prog="namesake build")
        ap.add_argument("country", nargs="?", choices=[*BUILDERS, "all"], default="all")
        ap.add_argument("--accept-new-data", action="store_true", help="re-pin raw files whose checksum changed")
        args = ap.parse_args(argv[1:])
        for cc in BUILDERS if args.country == "all" else [args.country]:
            run, report, _ = BUILDERS[cc]
            try:
                print(report(run(accept_new=args.accept_new_data)))
            except (SourceError, ValueError, duckdb.Error) as e:
                print(f"{WHERE[cc]}: {e}", file=sys.stderr)
                return 1
        return 0
    if argv[:1] == ["export"]:
        from .export import DATA_DIR, export
        try:
            m = export()
        except FileNotFoundError as e:
            print(e, file=sys.stderr)
            return 1
        for cc, c in m["countries"].items():
            print(f"Exported {c['label']}: {len(c['shards'])} shards to {DATA_DIR / cc / c['version']}")
        return 0
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0 if argv else 2
    ap = argparse.ArgumentParser(prog="namesake")
    ap.add_argument("--country", choices=list(BUILDERS), default="us")
    ap.add_argument("name", nargs="+")
    args = ap.parse_args(argv)
    try:
        print(lookup(" ".join(args.name), args.country))
    except (ValueError, FileNotFoundError) as e:
        print(e, file=sys.stderr)
        return 1
    return 0
