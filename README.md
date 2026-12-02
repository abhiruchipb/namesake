# Namesake

How unique is your first name? Type it and see roughly how many people alive share it.

Status: **First names, India and World (15 countries, 2.29B people): command line + pixel-garden web app with share cards.** Method: [docs/methodology.md](docs/methodology.md).
Data: [data/SOURCES.md](data/SOURCES.md).

## Setup

```sh
cd pipeline
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev]"     # .venv/bin/python on macOS/Linux
```

## Get the raw data (once)

Put these in `data/raw/`. SSA blocks scripted downloads, so fetch those in a browser; the rest
download fine with `curl -L <url> -o <file>`.

| URL | Save as |
|---|---|
| https://www.ssa.gov/oact/babynames/names.zip | `ssa_names.zip` |
| https://www.ssa.gov/oact/STATS/table4c6.html | `ssa_life_table.html` (Save page as → Webpage, HTML only) |
| https://www.ssa.gov/oact/babynames/numberUSbirths.html | `ssa_births.html` (Save page as → Webpage, HTML only) |
| https://dataverse.harvard.edu/api/access/datafile/4965696 | `naampy_v2_x100.csv.gz` (India voter-roll name counts, 123 MB) |
| https://population.un.org/wpp/assets/Excel%20Files/1_Indicator%20(Standard)/CSV_FILES/WPP2024_PopulationBySingleAgeSex_Medium_2024-2100.csv.gz | `wpp2024_single_age_2024_2100.csv.gz` (UN population by age, 67 MB) |
| https://www.ons.gov.uk/file?uri=/peoplepopulationandcommunity/birthsdeathsandmarriages/livebirths/datasets/babynamesinenglandandwalesfrom1996/1996to2025/babynames1996to2025.xlsx | `ons_babynames_1996_2025.xlsx` (England and Wales) |
| https://nrscotland.gov.uk/media/mbmjzs2q/full-list-1974-2023.csv | `nrs_babynames_1974_2023.csv` (Scotland) |
| https://www.nisra.gov.uk/files/nisra/documents/2026-04/Full_Name_List_NI_97_25.xlsx | `nisra_babynames_1997_2025.xlsx` (Northern Ireland) |
| https://www150.statcan.gc.ca/n1/tbl/csv/17100147-eng.zip | `statcan_17100147.zip` (Canada, 42 MB) |
| https://www.insee.fr/fr/statistiques/fichier/8595130/prenoms-2025-nat_csv.zip | `insee_prenoms_2025_nat.zip` (France) |
| https://www.ine.es/daco/daco42/nombyapel/nombres_por_edad_media.xlsx | `ine_nombres_por_edad_media.xlsx` (Spain) |
| https://infra.datos.gob.ar/catalog/otros/dataset/2/distribution/2.1/download/historico-nombres.zip | `renaper_historico_nombres.zip` (Argentina, 58 MB) |
| (made by a script, ~1 hour) | `ibge_nomes_2022.csv`: from `pipeline/`, `python scripts/ibge_names.py ../data/raw` (Brazil, 2022 census names via IBGE's API) |
| https://dam-api.bfs.admin.ch/hub/api/dam/assets/36752509/master | `bfs_vornamen_f_2025.xlsx` (Switzerland, women) |
| https://dam-api.bfs.admin.ch/hub/api/dam/assets/36752507/master | `bfs_vornamen_m_2025.xlsx` (Switzerland, men) |
| https://data.statistik.gv.at/data/OGDEXT_VORNAMEN_1.csv | `statat_vornamen_1984_2025.csv` (Austria, 28 MB) |
| https://ws.cso.ie/public/api.restful/PxStat.Data.Cube_API.ReadDataset/VSA50/CSV/1.0/en | `cso_vsa50_boys.csv` (Ireland, 38 MB) |
| https://ws.cso.ie/public/api.restful/PxStat.Data.Cube_API.ReadDataset/VSA60/CSV/1.0/en | `cso_vsa60_girls.csv` (Ireland, 51 MB) |
| https://api.dane.gov.pl/resources/1159669,lista-imion-meskich-w-rejestrze-pesel-stan-na-20012026-imie-pierwsze/file | `pesel_imiona_m_2026.xlsx` (Poland, men) |
| https://api.dane.gov.pl/resources/1159670,lista-imion-zenskich-w-rejestrze-pesel-stan-na-20012026-imie-pierwsze/file | `pesel_imiona_f_2026.xlsx` (Poland, women) |
| https://avoindata.suomi.fi/data/dataset/57282ad6-3ab1-48fb-983a-8aba5ff8d29a/resource/08c89936-a230-42e9-a9fc-288632e234f5/download/etunimitilasto-2026-08-04-dvv.xlsx | `dvv_etunimet_2026-08-04.xlsx` (Finland) |
| https://statbel.fgov.be/en/open-data/first-names-total-population-municipality (2017, in a browser) | `TA_POP_2017_F.xlsx`, `TA_POP_2017_M.xlsx` (Belgium) |
| https://catalogue.data.govt.nz/dataset/baby-name-popularity-over-time (CSV, in a browser) | `baby-names-1900-to-2025.csv` (New Zealand) |
| (made by a script, ~1 hour) | `mh_cet_first_names.csv`: from `pipeline/`, `pip install -e ".[cet]"`, then `python scripts/cet_names.py ../data/raw` (Maharashtra under-25 first names; optional) |
| (made by a script, a few minutes) | `dl_ews_first_names.csv`: from `pipeline/`, with the same `[cet]` extra, `python scripts/dl_ews_names.py ../data/raw` (Delhi first names, ages 0-13; optional) |
| (made by a script, ~10 minutes) | `neet_up_first_names.csv`: from `pipeline/`, with the `[cet]` extra, `python scripts/neet_names.py up ../data/raw` (UP under-25 first names from NEET counselling lists; optional). Same for MP, Jharkhand, Tamil Nadu, Rajasthan, Gujarat, Punjab, Haryana, Andhra Pradesh and Telangana: `neet_names.py mp` / `jh` / `tn` / `rj` / `gj` / `pb` / `hr` / `ap` / `tg` -> `neet_<state>_first_names.csv`. Lists without sex are split by name; `neet_names.py resplit <file> ../data/raw` redoes that on an existing file |

## Build and query

```sh
python -m namesake build                    # us, in, uk, ca, fr, es, ar, br, ch, at, ie, pl, fi, be, nz, then world (or one: `build fr`); pins checksums
python -m namesake Emma                     # US (also --country in / uk / ca / fr / es / ar / br / ch / at / ie / pl / fi / be / nz / world)
python -m namesake --country world Priya    # all 15 countries; the web app shows India and World
# Another country with an official name list: a reader in registers.py, a line in births.COUNTRIES,
# a Source in sources.py. World, the CLI, export and the page's "across N countries" pick it up.
python -m pytest             # real-data anchors run once the index is built
python -m namesake export    # writes browser data into apps/web
```

## Web app (Node 22.17+)

```sh
cd apps/web
npm install
npm run dev        # http://localhost:5173
npm test           # vitest; shares name-parsing and sounds-alike cases with the Python tests
npm run check      # types
npm run build      # static site in apps/web/build
npm run og         # redraws static/og.png (link-preview image); needs Chrome
```

## Deploy

Live at https://namesake-bhb.pages.dev (Cloudflare Pages project `namesake`, direct upload of the
static build). After `python -m namesake export` or any app change, from `apps/web`:

```sh
npx wrangler login   # once
npm run deploy       # vite build + wrangler pages deploy build --branch main
```

Don't run `wrangler deploy` or `wrangler pages project create` without `--force`: newer Wrangler
tries to auto-convert the project to a Cloudflare Workers app (it swaps in adapter-cloudflare,
rewrites scripts and adds wrangler.jsonc). The site is static and needs none of that.

The public address lives in `src/lib/site.ts`: it is printed on share cards and used in the
link-preview tags. If it changes, update it, run `npm run og`, and rebuild.

Run tests from `D:\` (uppercase drive): on this Windows setup, vitest started from a lowercase
`d:\` working directory fails every file with "reading 'config'".

Run `python -m namesake export` first: the app reads its data from `static/data/<country>/<version>/`.
