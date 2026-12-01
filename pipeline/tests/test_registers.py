"""Each register reader on a tiny file laid out like the real download."""
import zipfile

import openpyxl

from namesake import registers


def test_ons_reads_count_columns_and_skips_suppressed(tmp_path):
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for sheet, name in (("Table_1", "Olivia"), ("Table_2", "Noah")):
        ws = wb.create_sheet(sheet)
        ws.append(["Table: names for babies, 1996 to 1997"])
        ws.append(["Name", "1997 Rank", "1997 Count", "1996 Rank", "1996 Count"])
        ws.append([name, 1, 50, "[x]", "[x]"])
        ws.append(["Aabha", "[x]", "[x]", 900, 3])
    wb.save(tmp_path / "ons.xlsx")
    assert sorted(registers.ons(tmp_path / "ons.xlsx")) == [
        (1996, "F", "Aabha", 3), (1996, "M", "Aabha", 3), (1997, "F", "Olivia", 50), (1997, "M", "Noah", 50)]


def test_nisra_reads_side_by_side_year_blocks(tmp_path):
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for sheet in ("Table 1", "Table 2"):
        ws = wb.create_sheet(sheet)
        ws.append(["Contents"])
        ws.append(["1997 Name", "Number of Babies", "Rank", "1998 Name", "Number of Babies", "Rank"])
        ws.append(["Matthew", 410, 1, "Jack", 400, 1])
        ws.append(["Ryan", 381, 2, None, None, None])
    wb.save(tmp_path / "ni.xlsx")
    rows = sorted(registers.nisra(tmp_path / "ni.xlsx"))
    assert rows[:3] == [(1997, "F", "Matthew", 410), (1997, "F", "Ryan", 381), (1997, "M", "Matthew", 410)]
    assert (1998, "M", "Jack", 400) in rows and len(rows) == 6


def test_nrs_reads_every_name(tmp_path):
    (tmp_path / "s.csv").write_text("yr,sex,FirstForename,number,rank,position\n"
                                    "1974,B,Aaron,17,139,139=\n1974,G,Zyra,1,1512,1512=\n")
    assert sorted(registers.nrs(tmp_path / "s.csv")) == [(1974, "F", "Zyra", 1), (1974, "M", "Aaron", 17)]


def test_statcan_reads_frequencies_for_canada_only(tmp_path):
    head = '"REF_DATE","GEO","DGUID","Sex at birth","First name at birth","Indicator","UOM","VALUE"\n'
    body = ('"1991","Canada","x","Male","LIAM","Frequency","Number","120"\n'
            '"1991","Canada","x","Male","LIAM","Proportion (%)","Percent","0.5"\n'
            '"1991","Canada","x","Female","AABAN","Frequency","Number",""\n'
            '"1991","Ontario","x","Female","EMMA","Frequency","Number","70"\n')
    with zipfile.ZipFile(tmp_path / "c.zip", "w") as z:
        z.writestr("17100147.csv", head + body)
    assert list(registers.statcan(tmp_path / "c.zip")) == [(1991, "M", "LIAM", 120)]


def test_insee_reads_zipped_semicolon_csv(tmp_path):
    with zipfile.ZipFile(tmp_path / "fr.zip", "w") as z:
        z.writestr("prenoms-2025-nat.csv", "sexe;prenom;periode;valeur;rang\n1;LÉO;2025;3420;3\n2;ELMIE;1900;5;999\n")
    assert sorted(registers.insee(tmp_path / "fr.zip")) == [(1900, "F", "ELMIE", 5), (2025, "M", "LÉO", 3420)]


def test_renaper_handles_quoted_commas_and_has_no_sex(tmp_path):
    with zipfile.ZipFile(tmp_path / "ar.zip", "w") as z:
        z.writestr("historico-nombres.csv", 'nombre,cantidad,anio\nMaria Luisa,127,1922\n"José,",2,1942\n')
    assert sorted(registers.renaper(tmp_path / "ar.zip")) == [(1922, "X", "Maria Luisa", 127), (1942, "X", "José,", 2)]


def test_ine_reads_both_sheets_as_a_snapshot(tmp_path):
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for sheet, name in (("Hombres", "ANTONIO"), ("Mujeres", "MARIA CARMEN")):
        ws = wb.create_sheet(sheet)
        ws.append(["Frecuencias de nombres"])
        ws.append(["Orden", "Nombre", "Frecuencia", "Edad Media (*)"])
        ws.append([1, name, 590938, 58.7])
    wb.save(tmp_path / "es.xlsx")
    assert sorted(registers.ine(tmp_path / "es.xlsx"), key=str) == [
        (None, "F", "MARIA CARMEN", 590938), (None, "M", "ANTONIO", 590938)]


def test_ibge_splits_sexes_and_skips_missing(tmp_path):
    (tmp_path / "br.csv").write_text("first_name,frequency_female,frequency_male,frequency_total\n"
                                     "MARIA,11694738,39391,11734129\nAARAO,,281,281\n")
    assert sorted(registers.ibge(tmp_path / "br.csv"), key=str) == [
        (None, "F", "MARIA", 11694738), (None, "M", "AARAO", 281), (None, "M", "MARIA", 39391)]


def test_bfs_reads_birth_year_columns_and_sex_from_title(tmp_path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Schweiz"
    ws.append(["Weibliche Vornamen der Bevölkerung nach Jahrgang, Schweiz, 2025"])
    ws.append(["Quelle: STATPOP"])
    ws.append(["firstname", "Total", "J_1926", "J_2025"])
    ws.append(["Živka", 3, 1, 2])
    ws.append(["Mia", 9, None, 9])
    wb.create_sheet("Deutsches Sprachgebiet").append(["firstname", "Total", "J_2025"])
    wb.save(tmp_path / "ch.xlsx")
    assert sorted(registers.bfs(tmp_path / "ch.xlsx")) == [(1926, "F", "Živka", 1), (2025, "F", "Mia", 9), (2025, "F", "Živka", 2)]


def test_pesel_reads_first_sheet_with_sex_column(tmp_path):
    wb = openpyxl.Workbook()
    wb.active.title = "8 - Wykaz imion męskich"
    for r in (["IMIĘ_PIERWSZE", "PŁEĆ", "LICZBA_WYSTĄPIEŃ"], ["PIOTR", "MĘŻCZYZNA", 682516], ["ŽANAS", "MĘŻCZYZNA", 2]):
        wb.active.append(r)
    wb.save(tmp_path / "pl.xlsx")
    assert list(registers.pesel(tmp_path / "pl.xlsx")) == [(None, "M", "PIOTR", 682516), (None, "M", "ŽANAS", 2)]


def test_dvv_reads_only_first_given_name_sheets(tmp_path):
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for sheet, name in (("Miehet kaikki", "Juhani"), ("Miehet ens", "Juha"), ("Naiset ens", "Anne"), ("Naiset muut", "Maria")):
        ws = wb.create_sheet(sheet)
        ws.append(["Etunimi", "Lukumäärä"])
        ws.append([name, 100])
    wb.save(tmp_path / "fi.xlsx")
    assert list(registers.dvv(tmp_path / "fi.xlsx")) == [(None, "M", "Juha", 100), (None, "F", "Anne", 100)]


def test_statat_sums_districts(tmp_path):
    (tmp_path / "at.csv").write_text("C-JAHR-0;C-WOHNBEZIRK-0;C-GESCHLECHT-0;F-VORNAME_NORMALISIERT;F-ANZAHL_LGEB\n"
                                     "1984;101;1;Andreas;4\n1984;102;1;Andreas;3\n2025;101;2;Jasmin;1\n", encoding="utf-8")
    assert sorted(registers.statat(tmp_path / "at.csv")) == [(1984, "M", "Andreas", 7), (2025, "F", "Jasmin", 1)]


def test_cso_keeps_counts_not_ranks_and_skips_blanks(tmp_path):
    head = '﻿"STATISTIC","Statistic Label","TLIST(A1)","Year","C02514V04120","Girls Names","UNIT","VALUE"\n'
    body = ('"VSA60C01","Count","2025","2025","1","Éabha","Number","294"\n'
            '"VSA60C02","Rank","2025","2025","1","Éabha","Number","2"\n'
            '"VSA60C01","Count","1964","1964","1","Éabha","Number",""\n')
    (tmp_path / "ie.csv").write_text(head + body, encoding="utf-8")
    assert list(registers.cso(tmp_path / "ie.csv")) == [(2025, "F", "Éabha", 294)]


def test_statbel_sums_municipalities_and_takes_sex_from_sheet(tmp_path):
    wb = openpyxl.Workbook()
    wb.active.title = "TA_POP_2017_F"
    for r in (["CD_REFNIS", "TX_MUNTY_DESCR_FR", "TX_MUNTY_DESCR_NL", "TX_FST_NAME", "MS_FREQUENCY", None],
              ["11001", "Aartselaar", "Aartselaar", "Maria", 286, None],
              ["93090", "Viroinval", "Viroinval", "Maria", 5, None],
              ["93090", "Viroinval", "Viroinval", "Séverine", 5, None], [None] * 6):
        wb.active.append(r)
    wb.save(tmp_path / "be.xlsx")
    assert sorted(registers.statbel(tmp_path / "be.xlsx")) == [(None, "F", "Maria", 291), (None, "F", "Séverine", 5)]


def test_dia_reads_cp850_and_mends_mixed_encodings(tmp_path):
    (tmp_path / "nz.csv").write_bytes("Year,Sex,Name,Count\r\n2006,F,Amélie,17\r\n2020,M,KÅwhai,10\r\n".encode("cp850"))
    assert list(registers.dia(tmp_path / "nz.csv")) == [(2006, "F", "Amélie", 17), (2020, "M", "Kōwhai", 10)]
