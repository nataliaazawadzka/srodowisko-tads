"""Weryfikacja rezultatów ćwiczeń 9 (obsługa danych i ich wizualizacja w aplikacjach Flask).

Plik należy umieścić w katalogu projektu srodowisko-tads (obok katalogu app/)
i uruchamiać przy aktywnym środowisku wirtualnym:

    python weryfikacja.py

Skrypt pracuje na własnej, tymczasowej bazie SQLite: sam stosuje migracje z katalogu
migrations/, tworzy konta testowe, zapisuje własny plik z błędnymi danymi w katalogu
tymczasowym i wstawia własny, niewielki zbiór zamówień. Po zakończeniu usuwa plik bazy.
Plik instance/panel.db oraz pliki projektu (w tym dane/dirty_orders.csv) nie są zmieniane.
Można go uruchamiać po każdym zadaniu — liczba sprawdzeń zgodnych powinna rosnąć.
Nazwy w raporcie zapisano bez znaków diakrytycznych, aby były czytelne w każdej konsoli.
"""

import contextlib
import csv
import importlib
import logging
import os
import re
import shutil
import struct
import sys
import tempfile
import xml.etree.ElementTree as ET
from decimal import Decimal
from pathlib import Path

KORZEN = Path(__file__).resolve().parent
sys.path.insert(0, str(KORZEN))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="replace")

try:  # odpowiednik wczytywania pliku .env przez polecenie flask
    from dotenv import load_dotenv

    load_dotenv(KORZEN / ".env")
except ImportError:
    pass

KATALOG_TYMCZASOWY = tempfile.mkdtemp(prefix="weryfikacja_")
PLIK_BAZY = os.path.join(KATALOG_TYMCZASOWY, "test.db").replace("\\", "/")
os.environ["DATABASE_URL"] = "sqlite:///" + PLIK_BAZY
os.environ.setdefault("SECRET_KEY", "klucz-weryfikacji-cwiczen-9")   # gdy brak pliku .env

HASLA = {"anna": "haslo-anny-123", "ewa": "haslo-ewy-7890"}
ROLE = {"anna": "analityk", "ewa": "czytelnik"}

# Dziesięć wierszy z błędami: ta sama zawartość co plik dane/dirty_orders.csv z opisu ćwiczeń.
WIERSZE_BLEDNE = [
    ["2026-01-08", "PL", "12 500,00", "9 100,00"],
    ["2026-01-15", "de", "18300.00", "13950.00"],
    ["08.01.2026", "PL", "9800.00", "7600.00"],
    ["2026-02-05", "CZ", "brak", "6050.00"],
    ["2026-02-11", "XX", "7100.00", "5900.00"],
    ["2026-02-12", "PL", "-1200.00", "900.00"],
    ["2026-02-20", "DE", "15400.00", "11800.00"],
    ["2026-02-20", "DE", "15400.00", "11800.00"],
    ["2026-03-03", "CZ", "8300.00", ""],
    ["2026-03-14", " PL ", "10100.50", "7900.25"],
]
ODRZUCONE = {4: "niepoprawna data", 5: "brak kwoty", 6: "nieznany region",
             7: "ujemny przychod", 9: "duplikat", 10: "brak kwoty"}
SUMA_PRZYCHODU_POPRAWNYCH = Decimal("56300.50")      # 12500 + 18300 + 15400 + 10100,50
NAGLOWEK = ["data", "region", "przychod", "koszt"]


class Brak(Exception):
    """Brak elementu wymaganego przez sprawdzenie; komunikat trafia do raportu."""


STAN = {"aplikacja": None, "uklad": None, "migracje": None, "konta": None, "klienci": {},
        "analiza": False, "pliki": None}
SPRAWDZENIA = []


def sprawdzenie(zadanie, opis):
    def dekorator(funkcja):
        SPRAWDZENIA.append((zadanie, opis, funkcja))
        return funkcja

    return dekorator


# ---------------------------------------------------------------- narzędzia

@contextlib.contextmanager
def cisza():
    logging.disable(logging.CRITICAL)
    try:
        yield
    finally:
        logging.disable(logging.NOTSET)


def zaladuj_aplikacje():
    try:
        modul_app = importlib.import_module("app")
    except Exception as blad:  # noqa: BLE001 — raport ma wskazać każdą przyczynę
        return None, f"import app: {type(blad).__name__}: {blad}"
    if not hasattr(modul_app, "create_app"):
        return None, "pakiet app nie zawiera funkcji create_app"
    try:
        return modul_app.create_app(), "pakiet app z funkcja create_app"
    except Exception as blad:  # noqa: BLE001
        return None, f"create_app(): {type(blad).__name__}: {blad}"


def wymagana_aplikacja():
    if STAN["aplikacja"] is None:
        raise Brak(f"aplikacja niedostepna: {STAN['uklad']}")


def zastosuj_migracje():
    if STAN["aplikacja"] is None:
        STAN["migracje"] = "aplikacja niedostepna"
        return
    katalog = KORZEN / "migrations"
    if not (katalog / "versions").is_dir() or not list((katalog / "versions").glob("*.py")):
        STAN["migracje"] = "brak migracji w katalogu migrations/versions"
        return
    try:
        from flask_migrate import upgrade

        with cisza(), STAN["aplikacja"].app_context():
            upgrade(directory=str(katalog))
        STAN["migracje"] = "ok"
    except Exception as blad:  # noqa: BLE001
        STAN["migracje"] = f"{type(blad).__name__}: {str(blad).splitlines()[0] if str(blad) else ''}"[:90]


def baza_gotowa():
    wymagana_aplikacja()
    if STAN["migracje"] != "ok":
        raise Brak("migracje nie zostaly zastosowane: " + str(STAN["migracje"]))


def w_kontekscie(funkcja, *args, **kwargs):
    baza_gotowa()
    with STAN["aplikacja"].app_context():
        return funkcja(*args, **kwargs)


def modul(nazwa):
    """Moduł pakietu app; brak pliku lub błąd importu trafia do raportu."""
    if not (KORZEN / "app" / f"{nazwa}.py").is_file():
        raise Brak(f"brak pliku app/{nazwa}.py")
    try:
        return importlib.import_module(f"app.{nazwa}")
    except Exception as blad:  # noqa: BLE001
        raise Brak(f"app/{nazwa}.py: {type(blad).__name__}: {blad}") from blad


def funkcja_modulu(nazwa_modulu, nazwa):
    f = getattr(modul(nazwa_modulu), nazwa, None)
    if not callable(f):
        raise Brak(f"brak funkcji {nazwa} w app/{nazwa_modulu}.py")
    return f


def baza():
    wymagana_aplikacja()
    return importlib.import_module("app.extensions").db


def sql(zapytanie, **parametry):
    from sqlalchemy import text

    return baza().session.execute(text(zapytanie), parametry)


def pandas_():
    try:
        import pandas
    except ImportError as blad:
        raise Brak("pakiet pandas nie jest zainstalowany") from blad
    return pandas


def konta():
    """Tworzy konta testowe przez model studenta (ustaw_haslo); wykonywane jednokrotnie."""
    if STAN["konta"] is None:
        baza_gotowa()
        U = getattr(importlib.import_module("app.models"), "Uzytkownik", None)
        if U is None:
            raise Brak("brak klasy Uzytkownik w app/models.py")
        db = baza()

        def utworz():
            for login, haslo in HASLA.items():
                u = U(login=login, rola=ROLE[login])
                u.ustaw_haslo(haslo)
                db.session.add(u)
            db.session.commit()
            return True

        STAN["konta"] = w_kontekscie(utworz)
    return STAN["konta"]


def zapisz_pliki():
    """Własne pliki CSV skryptu: wersja z przecinkami oraz wersja ze średnikami i znakiem BOM."""
    if STAN["pliki"] is None:
        przecinki = os.path.join(KATALOG_TYMCZASOWY, "bledne.csv")
        srednikowe = os.path.join(KATALOG_TYMCZASOWY, "bledne_srednik.csv")
        with open(przecinki, "w", newline="", encoding="utf-8") as p:
            w = csv.writer(p)
            w.writerow(NAGLOWEK)
            w.writerows(WIERSZE_BLEDNE)
        with open(srednikowe, "w", newline="", encoding="utf-8-sig") as p:
            w = csv.writer(p, delimiter=";")
            w.writerow(NAGLOWEK)
            w.writerows(WIERSZE_BLEDNE)
        STAN["pliki"] = (przecinki, srednikowe)
    return STAN["pliki"]


def zamowienia_testowe():
    """Zamówienia z lat 2025-2026 (15 miesięcy, trzy regiony; CZ pomija trzy miesiące)."""
    wiersze = []
    for m in range(15):
        rok, miesiac = 2025 + m // 12, m % 12 + 1
        for i, region in enumerate(("PL", "DE", "CZ")):
            if region == "CZ" and miesiac in (2, 5, 9):
                continue
            przychod = 1000 * (m + 1) + 100 * (i + 1)
            koszt = round(przychod * (0.70 + 0.05 * i), 2)
            wiersze.append((f"{rok}-{miesiac:02d}-{5 + i:02d}", region, przychod, koszt))
            if region == "PL" and miesiac % 4 == 0:
                wiersze.append((f"{rok}-{miesiac:02d}-20", region, 500, 450))
    return wiersze


def dane_analizy():
    """Czyści tabelę zamówień i wstawia własny zbiór (jednokrotnie, przed zadaniami 2 i 3)."""
    baza_gotowa()
    if not STAN["analiza"]:
        def wstaw():
            sql("DELETE FROM zamowienie")
            for d, r, p, k in zamowienia_testowe():
                sql("INSERT INTO zamowienie (data, region, przychod, koszt) VALUES (:d, :r, :p, :k)",
                    d=d, r=r, p=p, k=k)
            baza().session.commit()

        w_kontekscie(wstaw)
        STAN["analiza"] = True


def tresc(odp):
    return odp.get_data(as_text=True)


def token(klient, adres):
    m = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', tresc(klient.get(adres)))
    return m.group(1) if m else ""


def zaloguj(klient, login, haslo):
    dane = {"login": login, "haslo": haslo, "csrf_token": token(klient, "/logowanie")}
    return klient.post("/logowanie", data=dane)


def klient_goscia():
    wymagana_aplikacja()
    return STAN["aplikacja"].test_client()


def klient_dla(login):
    """Zalogowany klient testowy (jedna sesja na konto)."""
    konta()
    dane_analizy()
    if login not in STAN["klienci"]:
        k = klient_goscia()
        odp = zaloguj(k, login, HASLA[login])
        if odp.status_code != 303:
            raise Brak(f"logowanie konta {login} nie powiodlo sie (kod {odp.status_code})")
        STAN["klienci"][login] = k
    return STAN["klienci"][login]


def liczba_wierszy():
    return sql("SELECT COUNT(*) FROM zamowienie").scalar()


def zliczenie_zatwierdzen(funkcja):
    """Wykonuje funkcję i zwraca (wynik, liczba zatwierdzeń transakcji na poziomie silnika bazy)."""
    from sqlalchemy import event

    silnik = baza().engine
    licznik = []

    def zapamietaj(polaczenie):
        licznik.append(polaczenie)

    event.listen(silnik, "commit", zapamietaj)
    try:
        wynik = funkcja()
    finally:
        event.remove(silnik, "commit", zapamietaj)
    return wynik, len(licznik)


def wynik_importu():
    """((liczba, odrzucone), zatwierdzenia, przyrost) z importuj_tolerancyjnie; wykonywane jednokrotnie."""
    if "import" not in STAN:
        importuj = funkcja_modulu("data_import", "importuj_tolerancyjnie")
        przecinki, _ = zapisz_pliki()

        def wykonaj():
            przed = liczba_wierszy()
            wynik, zatwierdzenia = zliczenie_zatwierdzen(lambda: importuj(przecinki))
            return wynik, zatwierdzenia, liczba_wierszy() - przed

        STAN["import"] = w_kontekscie(wykonaj)
    return STAN["import"]


# ------------------------------------------------------------------ zadanie 1

@sprawdzenie(1, "pandas, matplotlib i pygal zainstalowane, wpisy w requirements.txt")
def _():
    from importlib import metadata

    wersje = {}
    for pakiet in ("pandas", "matplotlib", "pygal"):
        try:
            wersje[pakiet] = metadata.version(pakiet)
        except metadata.PackageNotFoundError:
            return False, f"brak pakietu {pakiet} w srodowisku"
    wpisy = (KORZEN / "requirements.txt").read_text(encoding="utf-8").lower()
    brak = [p for p in wersje if p not in wpisy]
    return not brak, ("brak wpisu: " + ", ".join(brak)) if brak else wersje["pandas"]


@sprawdzenie(1, "app/data_import.py: funkcje wczytaj_i_oczysc i importuj_tolerancyjnie")
def _():
    funkcja_modulu("data_import", "wczytaj_i_oczysc")
    funkcja_modulu("data_import", "importuj_tolerancyjnie")
    return True, "obie funkcje"


@sprawdzenie(1, "wczytaj_i_oczysc zwraca dwie ramki pandas: poprawne i odrzucone wiersze")
def _():
    pd = pandas_()
    wynik = funkcja_modulu("data_import", "wczytaj_i_oczysc")(zapisz_pliki()[0])
    zgodne = isinstance(wynik, tuple) and len(wynik) == 2 and all(isinstance(r, pd.DataFrame) for r in wynik)
    return zgodne, type(wynik).__name__


@sprawdzenie(1, "Poprawne wiersze: 4, kolumny data, region, przychod i koszt")
def _():
    czyste, _ = funkcja_modulu("data_import", "wczytaj_i_oczysc")(zapisz_pliki()[0])
    kolumny = set(czyste.columns)
    return len(czyste) == 4 and {"data", "region", "przychod", "koszt"} <= kolumny, (len(czyste), sorted(kolumny))


@sprawdzenie(1, "Znormalizowane wartosci: region PL/DE wielkimi literami, data jako data, kwoty jako liczby")
def _():
    pd = pandas_()
    czyste, _ = funkcja_modulu("data_import", "wczytaj_i_oczysc")(zapisz_pliki()[0])
    regiony = sorted(czyste["region"].astype(str))
    data_ok = pd.api.types.is_datetime64_any_dtype(czyste["data"])
    liczby = pd.api.types.is_numeric_dtype(czyste["przychod"]) and pd.api.types.is_numeric_dtype(czyste["koszt"])
    kwoty = sorted(float(x) for x in czyste["przychod"])
    zgodne = regiony == ["DE", "DE", "PL", "PL"] and data_ok and liczby and kwoty == [10100.5, 12500.0, 15400.0, 18300.0]
    return zgodne, (regiony, data_ok, liczby)


@sprawdzenie(1, "Raport odrzuceń: 6 wierszy z kolumnami wiersz i powod")
def _():
    _, odrzucone = funkcja_modulu("data_import", "wczytaj_i_oczysc")(zapisz_pliki()[0])
    return len(odrzucone) == 6 and {"wiersz", "powod"} <= set(odrzucone.columns), (len(odrzucone), sorted(odrzucone.columns))


@sprawdzenie(1, "Numery odrzuconych wierszy zgodne z plikiem (naglowek to wiersz 1): 4, 5, 6, 7, 9, 10")
def _():
    _, odrzucone = funkcja_modulu("data_import", "wczytaj_i_oczysc")(zapisz_pliki()[0])
    numery = sorted(int(n) for n in odrzucone["wiersz"])
    return numery == sorted(ODRZUCONE), numery


@sprawdzenie(1, "Powody odrzucenia: data, region, kwota, ujemny przychod i duplikat")
def _():
    _, odrzucone = funkcja_modulu("data_import", "wczytaj_i_oczysc")(zapisz_pliki()[0])
    powody = {int(w): str(p) for w, p in zip(odrzucone["wiersz"], odrzucone["powod"])}
    return powody == ODRZUCONE, powody


@sprawdzenie(1, "Duplikat: pierwsze wystapienie zostaje, drugie jest odrzucone")
def _():
    czyste, odrzucone = funkcja_modulu("data_import", "wczytaj_i_oczysc")(zapisz_pliki()[0])
    pierwsze = int(((czyste["region"] == "DE") & (czyste["przychod"] == 15400)).sum())
    return pierwsze == 1 and 9 in set(int(n) for n in odrzucone["wiersz"]), pierwsze


@sprawdzenie(1, "Plik ze srednikami i znakiem BOM daje ten sam wynik (4 poprawne, 6 odrzuconych)")
def _():
    czyste, odrzucone = funkcja_modulu("data_import", "wczytaj_i_oczysc")(zapisz_pliki()[1])
    numery = sorted(int(n) for n in odrzucone["wiersz"])
    return len(czyste) == 4 and numery == sorted(ODRZUCONE), (len(czyste), numery)


@sprawdzenie(1, "importuj_tolerancyjnie zwraca liczbe zaimportowanych wierszy (4) i raport odrzuceń (6)")
def _():
    (liczba, odrzucone), _, _ = wynik_importu()
    return liczba == 4 and len(odrzucone) == 6, (liczba, len(odrzucone))


@sprawdzenie(1, "Do bazy trafily 4 wiersze, z regionem wielkimi literami i suma przychodu 56300,50")
def _():
    _, _, przyrost = wynik_importu()

    def odczyt():
        suma = sql("SELECT SUM(przychod) FROM zamowienie WHERE data >= '2026-01-01' AND data < '2026-04-01'").scalar()
        regiony = sorted(r[0] for r in sql("SELECT region FROM zamowienie WHERE data >= '2026-01-01'").all())
        return Decimal(str(suma)), regiony

    suma, regiony = w_kontekscie(odczyt)
    return przyrost == 4 and suma == SUMA_PRZYCHODU_POPRAWNYCH and set(regiony) == {"DE", "PL"}, (przyrost, suma)


@sprawdzenie(1, "Zapis w jednej transakcji: dokladnie jedno zatwierdzenie dla czterech wierszy")
def _():
    _, zatwierdzenia, _ = wynik_importu()
    return zatwierdzenia == 1, zatwierdzenia


@sprawdzenie(1, "Polecenie flask import-orders: podsumowanie i odrzucone wiersze z powodem")
def _():
    baza_gotowa()
    przecinki = zapisz_pliki()[0]
    with STAN["aplikacja"].app_context():
        przed = liczba_wierszy()
        wynik = STAN["aplikacja"].test_cli_runner().invoke(args=["import-orders", przecinki])
        po = liczba_wierszy()
    komunikat = wynik.output
    pierwszy = komunikat.splitlines()[0] if komunikat.strip() else ""
    zgodne = (wynik.exit_code == 0 and po - przed == 4 and "4" in pierwszy and "6" in pierwszy
              and all(f"wiersz {n}: {p}" in komunikat for n, p in ODRZUCONE.items()))
    return zgodne, (wynik.exit_code, po - przed)


@sprawdzenie(1, "Polecenie import-orders: nieistniejacy plik konczy sie bledem, baza bez zmian")
def _():
    baza_gotowa()
    with STAN["aplikacja"].app_context():
        przed = liczba_wierszy()
        wynik = STAN["aplikacja"].test_cli_runner().invoke(args=["import-orders", os.path.join(KATALOG_TYMCZASOWY, "brak.csv")])
        po = liczba_wierszy()
    polecenie_istnieje = "No such command" not in wynik.output
    return polecenie_istnieje and wynik.exit_code != 0 and po == przed, wynik.exit_code


# ------------------------------------------------------------------ zadanie 2

def ramka(region=None, rok=None):
    dane_analizy()
    return w_kontekscie(funkcja_modulu("analysis", "zamowienia_ramka"), region, rok)


def liczba_sql(region=None, rok=None):
    warunki, parametry = [], {}
    if region:
        warunki.append("region = :r")
        parametry["r"] = region
    if rok:
        warunki.append("data >= :od AND data < :do")
        parametry.update(od=f"{rok}-01-01", do=f"{rok + 1}-01-01")
    zapytanie = "SELECT COUNT(*) FROM zamowienie" + (" WHERE " + " AND ".join(warunki) if warunki else "")
    return w_kontekscie(lambda: sql(zapytanie, **parametry).scalar())


@sprawdzenie(2, "app/analysis.py: zamowienia_ramka, przychod_miesiecznie i marza_regionow")
def _():
    for nazwa in ("zamowienia_ramka", "przychod_miesiecznie", "marza_regionow"):
        funkcja_modulu("analysis", nazwa)
    return True, "trzy funkcje"


@sprawdzenie(2, "zamowienia_ramka(): ramka z kolumnami data, region, przychod, koszt; tyle wierszy co w bazie")
def _():
    pd = pandas_()
    r = ramka()
    zgodne = isinstance(r, pd.DataFrame) and {"data", "region", "przychod", "koszt"} <= set(r.columns)
    return zgodne and len(r) == liczba_sql() == len(zamowienia_testowe()), (len(r), liczba_sql())


@sprawdzenie(2, "Typy kolumn: data jako data i czas, przychod i koszt jako liczby (nie tekst)")
def _():
    pd = pandas_()
    r = ramka()
    zgodne = (pd.api.types.is_datetime64_any_dtype(r["data"]) and pd.api.types.is_numeric_dtype(r["przychod"])
              and pd.api.types.is_numeric_dtype(r["koszt"]))
    return zgodne, (str(r["data"].dtype), str(r["przychod"].dtype))


@sprawdzenie(2, "Filtry zamowienia_ramka(region, rok): liczby wierszy zgodne z zapytaniem SQL")
def _():
    kryteria = [("PL", None), (None, 2025), ("DE", 2026), ("CZ", 2025)]
    wyniki = [(len(ramka(r, y)), liczba_sql(r, y)) for r, y in kryteria]
    return all(a == b and a > 0 for a, b in wyniki), wyniki


@sprawdzenie(2, "Pusty wynik filtra (region bez zamowien) nie powoduje bledu w trzech funkcjach")
def _():
    pusta = ramka("XX")
    przychod = funkcja_modulu("analysis", "przychod_miesiecznie")(pusta)
    marza = funkcja_modulu("analysis", "marza_regionow")(pusta)
    return len(pusta) == 0 and len(przychod) == 0 and len(marza) == 0, len(pusta)


@sprawdzenie(2, "przychod_miesiecznie: miesiace w wierszach (pierwszy dzien), regiony w kolumnach")
def _():
    pd = pandas_()
    tabela = funkcja_modulu("analysis", "przychod_miesiecznie")(ramka())
    indeks_ok = isinstance(tabela.index, pd.DatetimeIndex) and all(d.day == 1 for d in tabela.index)
    return indeks_ok and sorted(tabela.columns) == ["CZ", "DE", "PL"] and len(tabela) == 15, (len(tabela), sorted(tabela.columns))


@sprawdzenie(2, "przychod_miesiecznie: wartosci zgodne z SUM ... GROUP BY w SQL, brak danych jako 0 (nie NaN)")
def _():
    tabela = funkcja_modulu("analysis", "przychod_miesiecznie")(ramka())
    wiersze = w_kontekscie(lambda: sql("SELECT substr(data, 1, 7), region, SUM(przychod) FROM zamowienie GROUP BY 1, 2").all())
    oczekiwane = {(m, r): float(s) for m, r, s in wiersze}
    niezgodne = []
    for data in tabela.index:
        for region in tabela.columns:
            wartosc = float(tabela.loc[data, region])
            if wartosc != wartosc or abs(wartosc - oczekiwane.get((data.strftime("%Y-%m"), region), 0.0)) > 0.005:
                niezgodne.append((data.strftime("%Y-%m"), region))
    return not niezgodne, niezgodne[:2]


@sprawdzenie(2, "Suma przychodu z tabeli miesiecznej rowna sumie z SQL")
def _():
    tabela = funkcja_modulu("analysis", "przychod_miesiecznie")(ramka())
    suma_sql = w_kontekscie(lambda: sql("SELECT SUM(przychod) FROM zamowienie").scalar())
    suma = float(tabela.to_numpy().sum())
    return abs(suma - float(suma_sql)) < 0.01, (suma, float(suma_sql))


@sprawdzenie(2, "marza_regionow: Series wg regionu, (przychod - koszt) / przychod, 4 miejsca po przecinku")
def _():
    pd = pandas_()
    marza = funkcja_modulu("analysis", "marza_regionow")(ramka())
    sumy = w_kontekscie(lambda: sql("SELECT region, SUM(przychod), SUM(koszt) FROM zamowienie GROUP BY region").all())
    oczekiwane = {r: round((float(p) - float(k)) / float(p), 4) for r, p, k in sumy}
    zgodne = isinstance(marza, pd.Series) and set(marza.index) == set(oczekiwane) and all(
        abs(float(marza[r]) - oczekiwane[r]) < 1e-9 for r in oczekiwane)
    return zgodne, {r: round(float(v), 4) for r, v in marza.items()} if isinstance(marza, pd.Series) else type(marza).__name__


@sprawdzenie(2, "Marza dla filtra region=PL, rok=2025 zgodna z obliczeniem z SQL")
def _():
    marza = funkcja_modulu("analysis", "marza_regionow")(ramka("PL", 2025))
    p, k = w_kontekscie(lambda: sql("SELECT SUM(przychod), SUM(koszt) FROM zamowienie WHERE region = 'PL' "
                                    "AND data >= '2025-01-01' AND data < '2026-01-01'").one())
    oczekiwane = round((float(p) - float(k)) / float(p), 4)
    return list(marza.index) == ["PL"] and abs(float(marza["PL"]) - oczekiwane) < 1e-9, (round(float(marza["PL"]), 4), oczekiwane)


# ------------------------------------------------------------------ zadanie 3

ADRESY_WYKRESOW = ("/wykresy/revenue.png", "/wykresy/margin.png", "/wykresy/revenue.svg")


def pobierz(adres, login="anna", **opcje):
    return klient_dla(login).get(adres, **opcje)


def szerokosc_png(dane):
    if dane[:8] != b"\x89PNG\r\n\x1a\n":
        raise Brak("odpowiedz nie jest plikiem PNG")
    return struct.unpack(">I", dane[16:20])[0]


@sprawdzenie(3, "Strona /wykresy wymaga logowania: gosc jest przekierowany do /logowanie (takze wykresy i eksport)")
def _():
    k = klient_goscia()
    adresy = ("/wykresy",) + ADRESY_WYKRESOW + ("/eksport/orders.csv",)
    odp = [k.get(a) for a in adresy]
    zgodne = all(o.status_code == 302 and "/logowanie" in o.headers.get("Location", "") for o in odp)
    return zgodne, [o.status_code for o in odp]


@sprawdzenie(3, "Zalogowany analityk i czytelnik: /wykresy zwraca kod 200 i HTML")
def _():
    kody = [pobierz("/wykresy", login) for login in ("anna", "ewa")]
    zgodne = all(o.status_code == 200 and "text/html" in o.content_type for o in kody)
    return zgodne, [o.status_code for o in kody]


@sprawdzenie(3, "Strona zawiera 3 obrazy, kazdy z niepustym opisem alt i trzema roznymi adresami wykresow")
def _():
    html = tresc(pobierz("/wykresy"))
    obrazy = re.findall(r"<img\b[^>]*>", html)
    alt_ok = all(re.search(r'alt="[^"]{5,}"', o) for o in obrazy)
    zrodla = {re.search(r'src="([^"]+)"', o).group(1).split("?")[0] for o in obrazy if 'src="' in o}
    return len(obrazy) == 3 and alt_ok and zrodla == set(ADRESY_WYKRESOW), (len(obrazy), sorted(zrodla))


@sprawdzenie(3, "revenue.png i margin.png: kod 200, typ image/png, poprawny plik PNG (matplotlib)")
def _():
    wyniki = []
    for adres in ADRESY_WYKRESOW[:2]:
        odp = pobierz(adres)
        wyniki.append((odp.status_code, odp.mimetype, szerokosc_png(odp.data) if odp.status_code == 200 else 0))
    zgodne = all(k == 200 and t == "image/png" and s >= 300 for k, t, s in wyniki)
    return zgodne, wyniki


@sprawdzenie(3, "revenue.svg: kod 200, typ image/svg+xml, poprawny XML z elementem svg (Pygal)")
def _():
    odp = pobierz("/wykresy/revenue.svg")
    try:
        korzen = ET.fromstring(odp.data)
    except ET.ParseError as blad:
        return False, f"niepoprawny XML: {blad}"
    zgodne = odp.status_code == 200 and odp.mimetype == "image/svg+xml" and korzen.tag.endswith("svg") and b"pygal" in odp.data
    return zgodne, (odp.status_code, odp.mimetype)


@sprawdzenie(3, "SVG bez skryptow: brak elementu script, atrybutow onload/onclick i odwolan do plikow .js")
def _():
    odp = pobierz("/wykresy/revenue.svg")
    if odp.status_code != 200:
        return False, f"kod {odp.status_code}"
    svg = odp.data.lower()
    zle = [w.decode() for w in (b"<script", b"onload=", b"onclick=", b".js", b"javascript:") if w in svg]
    return not zle, zle


@sprawdzenie(3, "Os pionowa wykresu SVG zaczyna sie od zera (etykieta 0)")
def _():
    svg = pobierz("/wykresy/revenue.svg").data.decode("utf-8")
    etykiety = re.findall(r"<text[^>]*>([^<]*)</text>", svg)
    return "0" in [e.strip() for e in etykiety], etykiety[:3]


@sprawdzenie(3, "Wykresy nie uzywaja pyplot (rysunki z klasy Figure, bez globalnego stanu)")
def _():
    kody = [pobierz(adres).status_code for adres in ADRESY_WYKRESOW]
    uzyty = "matplotlib.pyplot" in sys.modules
    if kody != [200, 200, 200]:
        return False, f"wykresy niedostepne: {kody}"
    return not uzyty, "pyplot zaimportowany" if uzyty else "brak pyplot"


@sprawdzenie(3, "Filtry zmieniaja wykresy: region i rok dają inne obrazy niz brak filtra")
def _():
    wszystkie = pobierz("/wykresy/revenue.png").data
    zawezone = [pobierz("/wykresy/revenue.png?region=PL").data, pobierz("/wykresy/revenue.png?rok=2026").data]
    svg_wszystkie = pobierz("/wykresy/revenue.svg").data
    svg_zawezony = pobierz("/wykresy/revenue.svg?region=DE&rok=2025").data
    zgodne = all(z != wszystkie for z in zawezone) and svg_zawezony != svg_wszystkie
    return zgodne, "obrazy rozne" if zgodne else "obrazy identyczne"


@sprawdzenie(3, "Niepoprawne filtry: nieznany region i rok spoza zakresu daja kod 422, nieznany wykres 404")
def _():
    kody = [pobierz("/wykresy/revenue.png?region=XX").status_code, pobierz("/wykresy/margin.png?rok=1800").status_code,
            pobierz("/wykresy/nieznany.png").status_code]
    return kody == [422, 422, 404], kody


@sprawdzenie(3, "Formularz filtrow (metoda GET): pole region z lista regionow i pole rok")
def _():
    html = tresc(pobierz("/wykresy"))
    formularze = [f for f in re.findall(r"<form\b.*?</form>", html, flags=re.S) if 'name="region"' in f]
    if not formularze:
        return False, "brak formularza z polem region"
    otwarcie = re.match(r"<form\b[^>]*>", formularze[0]).group(0).lower()
    zgodne = ("post" not in otwarcie and 'name="rok"' in formularze[0]
              and all(f">{r}<" in formularze[0] for r in ("PL", "DE", "CZ")))
    return zgodne, otwarcie[:30]


@sprawdzenie(3, "Wybrane filtry trafiaja do adresow obrazow (region=PL, rok=2025) i zaznaczaja pola formularza")
def _():
    html = tresc(pobierz("/wykresy?region=PL&rok=2025"))
    zrodla = [m.replace("&amp;", "&") for m in re.findall(r'<img\b[^>]*src="([^"]+)"', html)]
    zgodne = len(zrodla) == 3 and all("region=PL" in s and "rok=2025" in s for s in zrodla)
    zaznaczone = re.search(r'<option[^>]*value="PL"[^>]*selected|<option[^>]*selected[^>]*value="PL"', html) is not None
    return zgodne and zaznaczone and 'value="2025"' in html, (len(zrodla), zaznaczone)


@sprawdzenie(3, "Odsylacz do eksportu CSV na stronie, z biezacymi filtrami")
def _():
    html = tresc(pobierz("/wykresy?region=DE&rok=2026")).replace("&amp;", "&")
    odnosniki = re.findall(r'<a\b[^>]*href="([^"]*eksport/orders\.csv[^"]*)"', html)
    zgodne = len(odnosniki) == 1 and "region=DE" in odnosniki[0] and "rok=2026" in odnosniki[0]
    return zgodne, odnosniki


@sprawdzenie(3, "Eksport CSV: zalacznik, znak BOM, separator srednik, naglowek data;region;przychod;koszt")
def _():
    odp = pobierz("/eksport/orders.csv")
    naglowek = odp.headers.get("Content-Disposition", "")
    tekst = odp.data.decode("utf-8")
    zgodne = (odp.status_code == 200 and odp.mimetype == "text/csv" and "attachment" in naglowek and ".csv" in naglowek
              and tekst.startswith("﻿") and tekst.lstrip("﻿").splitlines()[0] == "data;region;przychod;koszt")
    return zgodne, (odp.status_code, naglowek[:24])


@sprawdzenie(3, "Eksport CSV z filtrami (PL, 2025): tyle wierszy co w bazie, wartosci z przecinkiem dziesietnym")
def _():
    odp = pobierz("/eksport/orders.csv?region=PL&rok=2025")
    wiersze = odp.data.decode("utf-8").lstrip("﻿").splitlines()[1:]
    pola = [w.split(";") for w in wiersze]
    zgodne = (odp.status_code == 200 and len(wiersze) == liczba_sql("PL", 2025) > 0
              and all(p[1] == "PL" and p[0].startswith("2025") for p in pola)
              and all("." not in p[2] and "." not in p[3] for p in pola))
    return zgodne, (len(wiersze), liczba_sql("PL", 2025))


@sprawdzenie(3, "Menu: odsylacz Wykresy dla zalogowanego, wczesniejsze strony i interfejsy dzialaja")
def _():
    start = pobierz("/")
    kpi = pobierz("/kpi")
    docs = klient_goscia().get("/api/v3/docs")
    menu = 'href="/wykresy"' in tresc(start)
    return menu and start.status_code == kpi.status_code == docs.status_code == 200, (start.status_code, kpi.status_code, docs.status_code)


# --------------------------------------------------------------------- raport

def main():
    STAN["aplikacja"], STAN["uklad"] = zaladuj_aplikacje()
    zastosuj_migracje()

    print("Weryfikacja cwiczen 9")
    print(f"Katalog: {KORZEN}")
    print(f"Uklad aplikacji: {STAN['uklad']}")
    print(f"Baza tymczasowa: migracje {'zastosowane' if STAN['migracje'] == 'ok' else 'niezastosowane (' + str(STAN['migracje']) + ')'}")
    razem = {}
    biezace = None
    for numer, opis, funkcja in SPRAWDZENIA:
        if numer != biezace:
            print("-" * 74)
            biezace = numer
        try:
            zgodne, szczegol = funkcja()
        except Exception as blad:  # noqa: BLE001 — każdy wyjątek to wynik niezgodny
            zgodne = False
            szczegol = str(blad) if isinstance(blad, Brak) else f"{type(blad).__name__}: {blad}"
        zgodne = bool(zgodne)
        szczegol = str(szczegol).replace("\n", " ")[:40]
        print(f"[{'OK  ' if zgodne else 'BLAD'}] Z{numer} {opis:78.78s} {szczegol}")
        razem.setdefault(numer, []).append(zgodne)
    print("-" * 74)
    for numer in sorted(razem):
        print(f"Zadanie {numer}: {sum(razem[numer])}/{len(razem[numer])}")
    zgodne = sum(sum(w) for w in razem.values())
    wszystkie = sum(len(w) for w in razem.values())
    print(f"Sprawdzenia zakonczone powodzeniem: {zgodne}/{wszystkie}")
    shutil.rmtree(KATALOG_TYMCZASOWY, ignore_errors=True)
    return 0 if zgodne == wszystkie else 1


if __name__ == "__main__":
    sys.exit(main())
