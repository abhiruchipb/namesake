"""Brazil's 2022-census first names, per sex, from IBGE's public names API -> <raw>/ibge_nomes_2022.csv.

Usage (from pipeline/): python scripts/ibge_names.py ../data/raw   (~1 hour; resumes from its cache)

Source: https://servicodados.ibge.gov.br/api/v3/nomes/2022/localidade/0/ranking/nome?sexo=F|M
(IBGE, Nomes no Brasil, Censo Demográfico 2022: residents on 1 Aug 2022). Aggregate counts only;
IBGE publishes names held by 20+ people nationally. The API serves 30 names a page, so every page is
fetched once, 4 at a time, and cached under <raw>/.ibge_cache/ so a rerun only fetches what's missing.
Output: sex,name,count.
"""
import csv
import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

API = "https://servicodados.ibge.gov.br/api/v3/nomes/2022/localidade/0/ranking/nome?sexo={sex}&page={page}"
WORKERS = 4  # requests in flight; the API answers in ~2 s


def page(sex: str, n: int, cache: Path) -> dict:
    f = cache / f"{sex}-{n}.json"
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):  # not fetched yet, or cut off mid-write
        pass
    req = urllib.request.Request(API.format(sex=sex, page=n), headers={"User-Agent": "namesake-research (aggregate name counts)"})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = json.load(r)
            break
        except OSError:
            if attempt == 4:
                raise
            time.sleep(5 * 2 ** attempt)
    f.write_text(json.dumps(data), encoding="utf-8")
    return data


def main(raw: Path):
    cache = raw / ".ibge_cache"
    cache.mkdir(parents=True, exist_ok=True)
    rows = []
    for sex in "FM":
        first = page(sex, 1, cache)
        total = first["totalPages"]
        with ThreadPoolExecutor(WORKERS) as pool:
            for n, data in enumerate(pool.map(lambda n: page(sex, n, cache), range(1, total + 1)), 1):
                rows += [(sex, i["nome"], i["frequencia"]) for i in data["items"]]
                if n % 100 == 0 or n == total:
                    print(f"{time.strftime('%H:%M:%S')} {sex}: page {n}/{total}", flush=True)
        names = sum(1 for r in rows if r[0] == sex)
        if names != first["count"]:
            sys.exit(f"{sex}: got {names} names, the API reports {first['count']}")
    with open(raw / "ibge_nomes_2022.csv", "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([("sex", "name", "count"), *rows])
    print(f"wrote {len(rows):,} rows, {sum(r[2] for r in rows):,} people")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
