from decimal import Decimal

import pandas as pd

from .extensions import db
from .models import Zamowienie

REGIONY = {"CZ", "DE", "PL"}


def liczba_z_tekstu(kolumna):
    tekst_liczby = (
        kolumna.str.replace(r"\s+", "", regex=True).str.replace(",", ".", regex=False)
    )
    return pd.to_numeric(tekst_liczby, errors="coerce")


def normalizuj(surowe_dane):
    return surowe_dane.assign(
        data=pd.to_datetime(
            surowe_dane["data"], format="%Y-%m-%d", errors="coerce"
        ),
        region=surowe_dane["region"].str.strip().str.upper(),
        przychod=liczba_z_tekstu(surowe_dane["przychod"]),
        koszt=liczba_z_tekstu(surowe_dane["koszt"]),
    )


def powody_odrzucenia(dane):
    reguly = {
        "niepoprawna data": dane["data"].isna(),
        "nieznany region": ~dane["region"].isin(REGIONY),
        "brak kwoty": dane["przychod"].isna() | dane["koszt"].isna(),
        "ujemny przychod": dane["przychod"] < 0,
        "duplikat": dane.duplicated(
            subset=["data", "region", "przychod", "koszt"]
        ),
    }
    powody = pd.Series("", index=dane.index)
    for powod, maska in reguly.items():
        powody = powody.mask((powody == "") & maska, powod)
    return powody


def wczytaj_i_oczysc(sciezka):
    surowe_dane = pd.read_csv(
        sciezka,
        sep=None,
        engine="python",
        encoding="utf-8-sig",
        dtype=str,
        keep_default_na=False,
    )
    surowe_dane.insert(0, "wiersz", range(2, len(surowe_dane) + 2))
    dane = normalizuj(surowe_dane)
    powody = powody_odrzucenia(dane)
    odrzucone_wiersze = dane[powody != ""].assign(powod=powody[powody != ""])
    return (
        dane[powody == ""].drop(columns="wiersz"),
        odrzucone_wiersze[["wiersz", "powod"]],
    )


def importuj_tolerancyjnie(sciezka):
    czyste_dane, odrzucone_wiersze = wczytaj_i_oczysc(sciezka)
    db.session.add_all(
        Zamowienie(
            data=wiersz.data.date(),
            region=wiersz.region,
            przychod=Decimal(str(wiersz.przychod)),
            koszt=Decimal(str(wiersz.koszt)),
        )
        for wiersz in czyste_dane.itertuples()
    )
    db.session.commit()
    return len(czyste_dane), odrzucone_wiersze