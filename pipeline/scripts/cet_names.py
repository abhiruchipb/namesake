"""First-name counts from Maharashtra CET Cell CAP Round I allotment lists -> <raw>/mh_cet_first_names.csv.

Usage (from pipeline/): python scripts/cet_names.py ../data/raw [out_dir]   (~1 hour; one request a second)

Privacy: every PDF is read in memory and never saved, and no full name, application ID or other
record is ever written. Full names live in memory only as a hash, to skip a student listed in both
engineering and pharmacy the same year. Output: counts per first name and sex for names held by 5+
students, plus "__total__" rows (all students of each sex), which give the names under 5 their share.

Order: most rows are "SURNAME OWN-NAME FATHER'S-NAME" (on 2024 engineering the 2nd word matches the
student's gender 97% of the time), but many 2025 rows are "OWN-NAME FATHER'S-NAME SURNAME". Each row's
surname end is found with the voter rolls (naampy, outside Maharashtra and Gujarat): a given name
there is common and strongly one gender (Sanjay, Sakshi); a surname is not (Patil, Shaikh). Check:
names shared evenly by girls and boys (surname- or father's-name-like) should stay near 3% of students.
"""
import collections
import concurrent.futures
import csv
import hashlib
import io
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from pypdf import PdfReader

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import duckdb  # noqa: E402

from namesake.fold import fold  # noqa: E402
from namesake.normalize import key  # noqa: E402
from namesake.sources import SOURCES  # noqa: E402

SITES = [("fe2024", 2021, 2024), ("fe2025", 2021, 2025), ("ph2024", 1760, 2024), ("ph2025", 1760, 2025)]
ROW = re.compile(r"\b[A-Z]{2}\d{8}\s+([A-Z][A-Z .'\n-]*?)\s+([MF])\s", re.S)
MIN = 5  # names held by fewer students are only counted in the totals
LIST_LIMIT = 180  # seconds for one list (download + PDF text) before it is skipped


def fetch(url: str) -> bytes:
    for attempt in range(3):  # retry network blips; a 404 (no list for that institute) fails at once
        try:
            return urllib.request.urlopen(url, timeout=120).read()
        except urllib.error.URLError as e:
            if isinstance(e, urllib.error.HTTPError) or attempt == 2:
                raise
            time.sleep(10)


def given_names(raw: Path) -> dict[str, str]:
    """Sounds-alike key -> "F"/"M" for clear given names on the voter rolls: 500+ entries, 85%+ one gender."""
    rows = duckdb.connect().execute(f"""
        SELECT first_name, sum(CAST(n_female AS BIGINT)), sum(CAST(n_male AS BIGINT))
        FROM read_csv('{(raw / SOURCES["naampy"].file).as_posix()}', header = true, quote = '"', all_varchar = true)
        WHERE state NOT IN ('maharastra', 'gujarat') GROUP BY 1""").fetchall()
    by = collections.defaultdict(lambda: [0, 0])
    for s, f, m in rows:
        if s and (k := fold(key(s))):
            by[k][0] += f
            by[k][1] += m
    return {k: "F" if f > m else "M" for k, (f, m) in by.items() if f + m >= 500 and max(f, m) >= 0.85 * (f + m)}


def own_name(words: list[str], sex: str, given: dict[str, str]) -> int:
    """Index of the student's own name: the 2nd word, unless the row reads OWN FATHER SURNAME."""
    if len(words) < 2:
        return 0
    g = [given.get(fold(key(w))) for w in words]
    if len(words) >= 3 and g[0] and not g[-1]:
        return 0  # the surname is at the end
    if sex == "F" and g[0] == "F" and g[1] == "M":
        return 0  # a girl's own name, then her father's
    return 1


def main(raw: Path, out_dir: Path):
    names, seen, stats, total = collections.Counter(), set(), collections.Counter(), collections.Counter()
    given = given_names(raw)
    jobs = []
    for site, did, year in SITES:
        page = fetch(f"https://{site}.mahacet.org/StaticPages/frmInstituteWiseAllotmentList.aspx?did={did}").decode("utf-8", "replace")
        jobs += [(site, year, f) for f in sorted(set(re.findall(r"CAP-I/CAPR-I_\d+\.pdf", page)))]
    print(f"{len(jobs)} lists", flush=True)
    read = lambda url: "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(fetch(url))).pages)  # noqa: E731
    pool = concurrent.futures.ThreadPoolExecutor()
    for i, (site, year, f) in enumerate(jobs, 1):
        try:  # a list that stalls (network or PDF) is skipped after LIST_LIMIT; its thread is abandoned
            text = pool.submit(read, f"https://{site}.mahacet.org/{f}").result(timeout=LIST_LIMIT)
        except Exception as e:
            stats["missing" if isinstance(e, urllib.error.HTTPError) else
                  "stalled" if isinstance(e, concurrent.futures.TimeoutError) else "errors"] += 1
            continue
        for m in ROW.finditer(text):
            words, sex = m.group(1).split(), m.group(2)
            h = hashlib.sha1(f"{year}|{' '.join(words)}|{sex}".encode()).digest()
            if h in seen:
                stats["duplicates"] += 1
                continue
            seen.add(h)
            total[sex] += 1
            own = own_name(words, sex, given)
            stats["own name first"] += own == 0
            if (k := key(words[own])):
                names[(k, sex)] += 1
        if i % 50 == 0 or i == len(jobs):
            print(f"{i}/{len(jobs)} students {len(seen):,} " + " ".join(f"{k} {v:,}" for k, v in stats.items()), flush=True)
        time.sleep(1)  # polite: one request a second
    with open(out_dir / "mh_cet_first_names.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["first_name", "sex", "count"])
        w.writerows(("__total__", s, n) for s, n in sorted(total.items()))
        w.writerows((k, s, n) for (k, s), n in sorted(names.items(), key=lambda x: -x[1]) if n >= MIN)
    by = collections.defaultdict(collections.Counter)
    for (k, s), n in names.items():
        by[k][s] += n
    even = sum(sum(c.values()) for c in by.values() if sum(c.values()) >= 20 and 0.25 <= c["F"] / sum(c.values()) <= 0.75)
    print(f"done: students {len(seen):,}; names shared evenly by girls and boys {even / sum(total.values()):.1%} (want ~3%)")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2] if len(sys.argv) > 2 else sys.argv[1]))
    os._exit(0)  # don't wait for abandoned (stalled) threads
