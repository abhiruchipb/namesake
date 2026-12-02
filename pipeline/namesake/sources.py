"""Raw dataset registry and checksum pinning (data/sources.lock.json)."""
import hashlib
import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path


@dataclass(frozen=True)
class Source:
    file: str
    url: str
    how: str


SOURCES = {
    "ssa_names": Source(
        "ssa_names.zip", "https://www.ssa.gov/oact/babynames/names.zip", "download the zip"),
    "ssa_life_table": Source(
        "ssa_life_table.html", "https://www.ssa.gov/oact/STATS/table4c6.html",
        "save page as 'Webpage, HTML only'"),
    "ssa_births": Source(
        "ssa_births.html", "https://www.ssa.gov/oact/babynames/numberUSbirths.html",
        "save page as 'Webpage, HTML only'"),
    # India: aggregated first-name counts from electoral rolls (no individual records), CC0.
    "naampy": Source(
        "naampy_v2_x100.csv.gz", "https://dataverse.harvard.edu/api/access/datafile/4965696",
        "download the file (Harvard Dataverse doi:10.7910/DVN/WZGJBM)"),
    # Derived, aggregate only: first-name counts from Maharashtra CET Cell CAP allotment lists,
    # made by pipeline/scripts/cet_names.py (no names or records are ever saved). Optional.
    "mh_cet": Source(
        "mh_cet_first_names.csv", "https://fe2025.mahacet.org/StaticPages/frmInstituteWiseAllotmentList.aspx?did=2021",
        "run `python scripts/cet_names.py ../data/raw` from pipeline/"),
    # Derived, aggregate only: first-name counts from Delhi's EWS/DG/CWSN and freeship admission
    # lotteries, made by pipeline/scripts/dl_ews_names.py (no names or records are ever saved). Optional.
    "dl_ews": Source(
        "dl_ews_first_names.csv", "https://ewsadmissions.delhi.gov.in/circular",
        "run `python scripts/dl_ews_names.py ../data/raw` from pipeline/"),
    # Derived, aggregate only: first-name counts from UP's NEET-UG counselling merit lists (DGME UP),
    # made by pipeline/scripts/neet_names.py (no names or records are ever saved). Optional.
    "neet_up": Source(
        "neet_up_first_names.csv", "https://upneet.gov.in/",
        "run `python scripts/neet_names.py up ../data/raw` from pipeline/"),
    "neet_mp": Source(
        "neet_mp_first_names.csv", "https://dme.mponline.gov.in/Portal/Services/DMEMP/DMEUG/NotificationPage.aspx",
        "run `python scripts/neet_names.py mp ../data/raw` from pipeline/"),
    "neet_jh": Source(
        "neet_jh_first_names.csv", "https://jceceb.jharkhand.gov.in/Links/download.aspx",
        "run `python scripts/neet_names.py jh ../data/raw` from pipeline/"),
    "neet_tn": Source(
        "neet_tn_first_names.csv", "https://tnmedicalselection.net/",
        "run `python scripts/neet_names.py tn ../data/raw` from pipeline/"),
    "neet_rj": Source(
        "neet_rj_first_names.csv", "https://ug.neetrajasthan.com/",
        "run `python scripts/neet_names.py rj ../data/raw` from pipeline/"),
    "neet_gj": Source(
        "neet_gj_first_names.csv", "https://medadmgujarat.org/ug/home.aspx",
        "run `python scripts/neet_names.py gj ../data/raw` from pipeline/"),
    "neet_pb": Source(
        "neet_pb_first_names.csv", "https://admission.bfuhsonline.ac.in/mbbs_bds/mbbsbds.asp",
        "run `python scripts/neet_names.py pb ../data/raw` from pipeline/"),
    "neet_hr": Source(
        "neet_hr_first_names.csv", "https://uhsrugcounselling.com/Notice",
        "run `python scripts/neet_names.py hr ../data/raw` from pipeline/"),
    "neet_ap": Source(
        "neet_ap_first_names.csv", "https://drntr.uhsap.in/index/Notifications",
        "run `python scripts/neet_names.py ap ../data/raw` from pipeline/"),
    "neet_tg": Source(
        "neet_tg_first_names.csv", "https://www.knruhs.telangana.gov.in/admission-notification/",
        "run `python scripts/neet_names.py tg ../data/raw` from pipeline/"),
    "wpp": Source(
        "wpp2024_single_age_2024_2100.csv.gz",
        "https://population.un.org/wpp/assets/Excel%20Files/1_Indicator%20(Standard)/CSV_FILES/"
        "WPP2024_PopulationBySingleAgeSex_Medium_2024-2100.csv.gz",
        "download the file"),
    # UK and Canada: official birth-register name lists, all download directly.
    "ons": Source(
        "ons_babynames_1996_2025.xlsx",
        "https://www.ons.gov.uk/file?uri=/peoplepopulationandcommunity/birthsdeathsandmarriages/livebirths/"
        "datasets/babynamesinenglandandwalesfrom1996/1996to2025/babynames1996to2025.xlsx",
        "download the file (ONS, Baby names in England and Wales)"),
    "nrs": Source(
        "nrs_babynames_1974_2023.csv", "https://nrscotland.gov.uk/media/mbmjzs2q/full-list-1974-2023.csv",
        "download the file (NRS, Babies' first names 2023: full list 1974-2023)"),
    "nisra": Source(
        "nisra_babynames_1997_2025.xlsx",
        "https://www.nisra.gov.uk/files/nisra/documents/2026-04/Full_Name_List_NI_97_25.xlsx",
        "download the file (NISRA, Baby names 2025: full names list)"),
    "statcan": Source(
        "statcan_17100147.zip", "https://www150.statcan.gc.ca/n1/tbl/csv/17100147-eng.zip",
        "download the file (Statistics Canada table 17-10-0147-01)"),
    "insee": Source(
        "insee_prenoms_2025_nat.zip", "https://www.insee.fr/fr/statistiques/fichier/8595130/prenoms-2025-nat_csv.zip",
        "download the file (INSEE, Fichier des prénoms, national)"),
    "ine": Source(
        "ine_nombres_por_edad_media.xlsx", "https://www.ine.es/daco/daco42/nombyapel/nombres_por_edad_media.xlsx",
        "download the file (INE, Nombres y apellidos: nombres por edad media)"),
    "renaper": Source(
        "renaper_historico_nombres.zip",
        "https://infra.datos.gob.ar/catalog/otros/dataset/2/distribution/2.1/download/historico-nombres.zip",
        "download the file (datos.gob.ar, Histórico de nombres)"),
    "ibge2022": Source(
        "ibge_nomes_2022.csv", "https://servicodados.ibge.gov.br/api/v3/nomes/2022/localidade/0/ranking/nome",
        "run `python scripts/ibge_names.py ../data/raw` from pipeline/ (IBGE Nomes no Brasil, Censo 2022)"),
    "bfs_f": Source(
        "bfs_vornamen_f_2025.xlsx", "https://dam-api.bfs.admin.ch/hub/api/dam/assets/36752509/master",
        "download the file (BFS, Weibliche Vornamen der Bevölkerung nach Jahrgang, 2025)"),
    "bfs_m": Source(
        "bfs_vornamen_m_2025.xlsx", "https://dam-api.bfs.admin.ch/hub/api/dam/assets/36752507/master",
        "download the file (BFS, Männliche Vornamen der Bevölkerung nach Jahrgang, 2025)"),
    "pesel_m": Source(
        "pesel_imiona_m_2026.xlsx",
        "https://api.dane.gov.pl/resources/1159669,lista-imion-meskich-w-rejestrze-pesel-stan-na-20012026-imie-pierwsze/file",
        "download the file (dane.gov.pl, Lista imion występujących w rejestrze PESEL, men, first name)"),
    "pesel_f": Source(
        "pesel_imiona_f_2026.xlsx",
        "https://api.dane.gov.pl/resources/1159670,lista-imion-zenskich-w-rejestrze-pesel-stan-na-20012026-imie-pierwsze/file",
        "download the file (dane.gov.pl, Lista imion występujących w rejestrze PESEL, women, first name)"),
    "dvv": Source(
        "dvv_etunimet_2026-08-04.xlsx",
        "https://avoindata.suomi.fi/data/dataset/57282ad6-3ab1-48fb-983a-8aba5ff8d29a/resource/"
        "08c89936-a230-42e9-a9fc-288632e234f5/download/etunimitilasto-2026-08-04-dvv.xlsx",
        "download the file (DVV, Etunimitilasto, avoindata.fi)"),
    "statat": Source(
        "statat_vornamen_1984_2025.csv", "https://data.statistik.gv.at/data/OGDEXT_VORNAMEN_1.csv",
        "download the file (Statistik Austria, OGDEXT_VORNAMEN_1)"),
    "cso_boys": Source(
        "cso_vsa50_boys.csv", "https://ws.cso.ie/public/api.restful/PxStat.Data.Cube_API.ReadDataset/VSA50/CSV/1.0/en",
        "download the file (CSO table VSA50)"),
    "cso_girls": Source(
        "cso_vsa60_girls.csv", "https://ws.cso.ie/public/api.restful/PxStat.Data.Cube_API.ReadDataset/VSA60/CSV/1.0/en",
        "download the file (CSO table VSA60)"),
    # Behind a bot check: fetch in a browser.
    "statbel_f": Source(
        "TA_POP_2017_F.xlsx", "https://statbel.fgov.be/en/open-data/first-names-total-population-municipality",
        "download the 2017 women's file in a browser (Statbel, First names of the total population by municipality)"),
    "statbel_m": Source(
        "TA_POP_2017_M.xlsx", "https://statbel.fgov.be/en/open-data/first-names-total-population-municipality",
        "download the 2017 men's file in a browser (Statbel, First names of the total population by municipality)"),
    "dia": Source(
        "baby-names-1900-to-2025.csv", "https://catalogue.data.govt.nz/dataset/baby-name-popularity-over-time",
        "download the CSV under 'Data and Resources' in a browser (DIA, Baby name popularity over time)"),
}
US = ("ssa_names", "ssa_life_table", "ssa_births")
IN = ("naampy", "wpp")


class SourceError(Exception):
    pass


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify(raw: Path, lock: Path, accept_new: bool = False, names: tuple[str, ...] = US) -> dict:
    """Return the pin set with `names` checked. Raises if any are missing, or changed since pinning
    (unless accept_new). The caller writes the pins only after a successful build."""
    sources = {n: SOURCES[n] for n in names}
    missing = [s for s in sources.values() if not (raw / s.file).exists()]
    if missing:
        steps = "\n".join(f"  {s.url}\n    -> {raw / s.file}   ({s.how})" for s in missing)
        raise SourceError(f"Missing raw data. Some hosts block scripted downloads; fetch in a browser:\n{steps}")

    pins = json.loads(lock.read_text()) if lock.exists() else {}
    changed = []
    for name, s in sources.items():
        path = raw / s.file
        digest = sha256(path)
        old = pins.get(name)
        if old and old["sha256"] != digest and not accept_new:
            changed.append(s.file)
        elif not old or old["sha256"] != digest:
            pins[name] = {"file": s.file, "url": s.url, "sha256": digest,
                          "bytes": path.stat().st_size, "pinned": date.today().isoformat()}
    if changed:
        raise SourceError(f"Raw data changed since pinning: {', '.join(changed)}. "
                          "Re-run with --accept-new-data, then compare the build report.")
    return pins
