import pandas as pd

from .extensions import db
from .models import Zamowienie
from .services import _zawez


def zamowienia_ramka(region=None, rok=None):
    zapytanie = _zawez(
        db.select(
            Zamowienie.data,
            Zamowienie.region,
            Zamowienie.przychod,
            Zamowienie.koszt,
        ),
        region,
        rok,
    )
    return pd.read_sql(zapytanie, db.engine, parse_dates=["data"])


def przychod_miesiecznie(ramka_zamowien):
    klucze = [pd.Grouper(key="data", freq="MS"), "region"]
    przychod_grup = ramka_zamowien.groupby(klucze)["przychod"]
    return przychod_grup.sum().unstack("region", fill_value=0.0)


def marza_regionow(ramka_zamowien):
    sumy_regionow = ramka_zamowien.groupby("region")[["przychod", "koszt"]].sum()
    return (
        (sumy_regionow["przychod"] - sumy_regionow["koszt"])
        / sumy_regionow["przychod"]
    ).round(4)