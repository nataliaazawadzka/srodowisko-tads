import csv
import io
from pathlib import Path


def wczytaj_zamowienia(sciezka):
    """Wczytuje zamowienia z pliku CSV."""
    zamowienia = []
    sciezka_pliku = Path(sciezka)
    if not sciezka_pliku.is_file():
        return zamowienia

    with open(sciezka_pliku, mode="r", encoding="utf-8") as plik:
        czytnik = csv.DictReader(plik)
        for wiersz in czytnik:
            zamowienia.append(
                {
                    "data": wiersz["data"].strip(),
                    "region": wiersz["region"].strip(),
                    "przychod": float(wiersz["przychod"]),
                    "koszt": float(wiersz["koszt"]),
                }
            )
    return zamowienia


def dostepne_regiony(sciezka):
    """Zwraca posortowana liste unikalnych regionow."""
    zamowienia = wczytaj_zamowienia(sciezka)
    regiony = sorted(list({z["region"] for z in zamowienia}))
    return regiony


def policz_wskazniki(sciezka, region=None, rok=None):
    zamowienia = wczytaj_zamowienia(sciezka)

    if region is not None:
        zamowienia = [z for z in zamowienia if z["region"] == region]

    if rok is not None:
        zamowienia = [z for z in zamowienia if z["data"].startswith(str(rok))]

    liczba_zamowien = len(zamowienia)
    przychod = round(sum(z["przychod"] for z in zamowienia), 2)
    koszt = round(sum(z["koszt"] for z in zamowienia), 2)

    if przychod == 0.0:
        marza = 0.0
    else:
        marza = round((przychod - koszt) / przychod, 4)

    return {
        "region": region,
        "liczba_zamowien": liczba_zamowien,
        "przychod": przychod,
        "koszt": koszt,
        "marza": marza,
    }

lista_RAPORTY = []

def zapisz_raport(rok, region, uwagi=""):
    raport = {"rok": rok, "region": region, "uwagi":uwagi}
    if raport not in lista_RAPORTY:
        lista_RAPORTY.append(raport)
    return raport
def wykaz_raportow():
    return lista_RAPORTY

def raporty_roku(rok):
    return [r for r in lista_RAPORTY if r["rok"] == rok]

def zestawienie_regionow(sciezka):
    regiony = sorted(dostepne_regiony(sciezka))
    return [policz_wskazniki(sciezka, region) for region in regiony]

WYMAGANE_KOLUMNY = {"data", "region", "przychod", "koszt"}

def wczytaj_zbior(strumien):
    raw = strumien.read()
    if isinstance(raw, bytes):
        tekst = raw.decode("utf-8")  
    else:
        tekst = raw

    reader = csv.DictReader(io.StringIO(tekst))
    pola = set(reader.fieldnames or [])
    brakujace = sorted(WYMAGANE_KOLUMNY - pola)
    if brakujace:
        raise ValueError(f"brak kolumn: {', '.join(brakujace)}")

    wiersze = [
        wiersz for wiersz in reader
        if any(wiersz.values())
    ]
    return len(wiersze)