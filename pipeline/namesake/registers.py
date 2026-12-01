"""Readers for official name lists. Each yields (year, sex, spelling, count) for one register:
babies born that year, or for a snapshot (year None) people alive on one date."""
import csv
import tempfile
import zipfile
from pathlib import Path

import duckdb
import openpyxl


def _int(v) -> int | None:
    """Spreadsheet cell -> count; None for suppression markers like '[x]'."""
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def ons(path: Path):
    """ONS, England and Wales 1996+: one row per name, a Rank and a Count column per year."""
    wb = openpyxl.load_workbook(path, read_only=True)
    try:
        for sheet, sex in (("Table_1", "F"), ("Table_2", "M")):
            rows = wb[sheet].iter_rows(values_only=True)
            header = next(r for r in rows if r[0] == "Name")
            years = {i: int(h.split()[0]) for i, h in enumerate(header) if str(h).endswith(" Count")}
            for r in rows:
                for i, y in years.items():
                    if r[0] and (n := _int(r[i])):
                        yield y, sex, str(r[0]), n
    finally:
        wb.close()


def nisra(path: Path):
    """NISRA, Northern Ireland 1997+: per year, a (Name, Number of Babies, Rank) block side by side."""
    wb = openpyxl.load_workbook(path, read_only=True)
    try:
        for sheet, sex in (("Table 1", "M"), ("Table 2", "F")):
            rows = wb[sheet].iter_rows(values_only=True)
            header = next(r for r in rows if str(r[0]).endswith(" Name"))
            years = {i: int(h.split()[0]) for i, h in enumerate(header) if str(h).endswith(" Name")}
            for r in rows:
                for i, y in years.items():
                    if r[i] and (n := _int(r[i + 1])):
                        yield y, sex, str(r[i]), n
    finally:
        wb.close()


def nrs(path: Path):
    """NRS, Scotland 1974+: every first forename, even those given once (yr,sex,FirstForename,number,...)."""
    rows = duckdb.connect().execute(f"""
        SELECT CAST(yr AS INT), CASE sex WHEN 'B' THEN 'M' ELSE 'F' END, FirstForename, CAST(number AS INT)
        FROM read_csv('{path.as_posix()}', header = true, all_varchar = true)
        WHERE FirstForename IS NOT NULL AND CAST(number AS INT) > 0""").fetchall()
    yield from rows


def statcan(path: Path):
    """Statistics Canada table 17-10-0147, 1991+: names given to 5+ babies a year. (Its "Proportion"
    is a share of the listed names only, so it can't recover total births.)"""
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(path) as z:
        z.extract("17100147.csv", tmp)
        con = duckdb.connect()
        con.execute("SET enable_progress_bar = false")
        rows = con.execute(f"""
            SELECT CAST(REF_DATE AS INT), CASE "Sex at birth" WHEN 'Male' THEN 'M' ELSE 'F' END,
                   "First name at birth", CAST(VALUE AS INT)
            FROM read_csv('{Path(tmp).as_posix()}/17100147.csv', header = true, all_varchar = true)
            WHERE GEO = 'Canada' AND Indicator = 'Frequency' AND VALUE <> '' AND CAST(VALUE AS INT) > 0""").fetchall()
        con.close()
    yield from rows


def insee(path: Path):
    """INSEE, France 1900+: babies per name, year and sex (sexe;prenom;periode;valeur;rang), inside a zip.
    Names given fewer than 5 times in a year are left out."""
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(path) as z:
        member = next(m for m in z.namelist() if m.endswith(".csv"))
        z.extract(member, tmp)
        rows = duckdb.connect().execute(f"""
            SELECT CAST(periode AS INT), CASE sexe WHEN '1' THEN 'M' ELSE 'F' END, prenom, CAST(valeur AS INT)
            FROM read_csv('{(Path(tmp) / member).as_posix()}', delim = ';', header = true, all_varchar = true)
            WHERE prenom IS NOT NULL AND CAST(valeur AS INT) > 0""").fetchall()
    yield from rows


def renaper(path: Path):
    """RENAPER via datos.gob.ar, Argentina 1922-2015: every full given name registered per birth year
    (nombre,cantidad,anio), even those given once; no sex column."""
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(path) as z:
        z.extract("historico-nombres.csv", tmp)
        rows = duckdb.connect().execute(f"""
            SELECT CAST(anio AS INT), 'X', nombre, CAST(cantidad AS INT)
            FROM read_csv('{Path(tmp).as_posix()}/historico-nombres.csv', header = true, quote = '"', escape = '"',
                          columns = {{'nombre': 'VARCHAR', 'cantidad': 'VARCHAR', 'anio': 'VARCHAR'}})
            WHERE nombre IS NOT NULL AND CAST(cantidad AS INT) > 0""").fetchall()
    yield from rows


def ine(path: Path):
    """INE, Spain: residents on 1 Jan 2025 per full given name, names held by 20+ people. A snapshot."""
    wb = openpyxl.load_workbook(path, read_only=True)
    try:
        for sheet, sex in (("Hombres", "M"), ("Mujeres", "F")):
            rows = wb[sheet].iter_rows(values_only=True)
            header = next(r for r in rows if "Nombre" in r)
            i, j = header.index("Nombre"), header.index("Frecuencia")
            for r in rows:
                if r[i] and (n := _int(r[j])):
                    yield None, sex, str(r[i]), n
    finally:
        wb.close()


def ibge(path: Path):
    """IBGE 2010 census via brasil.io, Brazil: people per first name and sex, 20+ per sex. A snapshot."""
    rows = duckdb.connect().execute(f"""
        SELECT first_name, CAST(frequency_female AS INT), CAST(frequency_male AS INT)
        FROM read_csv('{path.as_posix()}', header = true, all_varchar = true)""").fetchall()
    for name, female, male in rows:
        for sex, n in (("F", female), ("M", male)):
            if name and n:
                yield None, sex, name, n


def _sheet(path: Path, sheet: str | None, first: str):
    """Rows of one sheet (None: the first) after the header row whose first cell is `first`."""
    wb = openpyxl.load_workbook(path, read_only=True)
    try:
        rows = (wb[sheet] if sheet else wb.worksheets[0]).iter_rows(values_only=True)
        next(r for r in rows if r[0] == first)
        yield from rows
    finally:
        wb.close()


def bfs(path: Path):
    """BFS STATPOP, Switzerland: residents on 31 Dec per first name and birth year, one file per sex.
    Names held by 3+ residents nationally; every year's count, even 1, is shown."""
    wb = openpyxl.load_workbook(path, read_only=True)
    try:
        rows = wb["Schweiz"].iter_rows(values_only=True)
        sex = "F" if next(rows)[0].startswith("Weiblich") else "M"
        header = next(r for r in rows if r[0] == "firstname")
        years = {i: int(h[2:]) for i, h in enumerate(header) if str(h).startswith("J_")}
        for r in rows:
            for i, y in years.items():
                if r[0] and (n := _int(r[i])):
                    yield y, sex, str(r[0]), n
    finally:
        wb.close()


def pesel(path: Path):
    """PESEL register, Poland: living people per first given name, one file per sex; 2+ bearers. A snapshot."""
    for name, sex, n in _sheet(path, None, "IMIĘ_PIERWSZE"):
        if name and (n := _int(n)):
            yield None, "M" if sex == "MĘŻCZYZNA" else "F", str(name), n


def dvv(path: Path):
    """DVV, Finland: living Finnish citizens per first given name ("ens" sheets); 5+ bearers. A snapshot."""
    for sheet, sex in (("Miehet ens", "M"), ("Naiset ens", "F")):
        for name, n, *_ in _sheet(path, sheet, "Etunimi"):
            if name and (n := _int(n)):
                yield None, sex, str(name), n


def statat(path: Path):
    """Statistik Austria, 1984+: babies per first name, year, sex and district (names given 2+ times
    since 1984, so a year can list a name once). 1984-2009 count Austrian citizens only."""
    rows = duckdb.connect().execute(f"""
        SELECT CAST("C-JAHR-0" AS INT), CASE "C-GESCHLECHT-0" WHEN '1' THEN 'M' ELSE 'F' END,
               "F-VORNAME_NORMALISIERT", CAST(sum(CAST("F-ANZAHL_LGEB" AS INT)) AS INT)
        FROM read_csv('{path.as_posix()}', delim = ';', header = true, all_varchar = true)
        WHERE "F-VORNAME_NORMALISIERT" IS NOT NULL GROUP BY ALL HAVING sum(CAST("F-ANZAHL_LGEB" AS INT)) > 0""").fetchall()
    yield from rows


def cso(path: Path):
    """CSO, Ireland 1964+ (VSA50 boys, VSA60 girls): babies per first name and year, 3+ a year.
    Each name has a count row (statistic ...C01) and a rank row (...C02); blank: under 3."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = csv.reader(f)
        next(rows)
        for stat, _, _, year, _, name, _, value in rows:
            if stat.endswith("C01") and name and (n := _int(value)):
                yield int(year), "M" if stat.startswith("VSA50") else "F", name, n


DIA_FIXES = {"Bj÷rn": "Björn", "EsmÚ": "Esmé", "ZoÚ": "Zoé", "KÅwhai": "Kōwhai"}  # Latin-1 / macron bytes read as cp850


def dia(path: Path):
    """DIA, New Zealand 1900+: babies per first name, year and sex (Year,Sex,Name,Count), 10+ a year.
    Saved in code page 850; a few rows carry other encodings, mended in DIA_FIXES."""
    with open(path, encoding="cp850", newline="") as f:
        rows = csv.reader(f)
        next(rows)
        for year, sex, name, n in rows:
            if name and (n := _int(n)):
                yield int(year), sex, DIA_FIXES.get(name, name), n


def statbel(path: Path):
    """Statbel, Belgium: residents on 1 Jan 2017 per first name and municipality, one file per sex
    (sheet TA_POP_2017_F / _M). A name is left out of any municipality where under 5 hold it. A snapshot."""
    wb = openpyxl.load_workbook(path, read_only=True)
    try:
        ws = wb.worksheets[0]
        sex = ws.title[-1]
        totals: dict[str, int] = {}
        for r in ws.iter_rows(min_row=2, max_col=5, values_only=True):
            if r[3] and (n := _int(r[4])):
                totals[str(r[3])] = totals.get(str(r[3]), 0) + n
    finally:
        wb.close()
    for name, n in totals.items():
        yield None, sex, name, n
