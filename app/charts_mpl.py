import io

from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter

from .analysis import marza_regionow, przychod_miesiecznie

PALETA = {"PL": "#0072B2", "DE": "#E69F00", "CZ": "#009E73"}


def zl(wartosc, pozycja=None):
    return f"{wartosc:,.0f}".replace(",", " ")


def na_png(rysunek):
    bufor_png = io.BytesIO()
    rysunek.savefig(bufor_png, format="png", bbox_inches="tight")
    return bufor_png.getvalue()


def przychod_liniowy(ramka_zamowien):
    tabela_przychodu = przychod_miesiecznie(ramka_zamowien)
    rysunek = Figure(figsize=(8, 4), dpi=110)
    osie = rysunek.subplots()
    for region in tabela_przychodu.columns:
        osie.plot(
            tabela_przychodu.index,
            tabela_przychodu[region],
            marker="o",
            label=region,
            color=PALETA[region],
        )
    osie.set_ylabel("Przychód [zł]")
    osie.yaxis.set_major_formatter(FuncFormatter(zl))
    osie.set_ylim(bottom=0)
    osie.grid(axis="y", alpha=0.3)
    osie.legend(title="Region")
    rysunek.autofmt_xdate()
    return na_png(rysunek)


def marza_slupkowy(ramka_zamowien):
    marza = marza_regionow(ramka_zamowien) * 100
    rysunek = Figure(figsize=(5.2, 3.6), dpi=110)
    osie = rysunek.subplots()
    slupki = osie.bar(
        marza.index, marza.values, color=[PALETA[r] for r in marza.index]
    )
    osie.bar_label(
        slupki, labels=[f"{v:.1f}%".replace(".", ",") for v in marza.values]
    )
    osie.set_ylim(bottom=0)
    osie.set_ylabel("Marża [%]")
    osie.spines[["top", "right"]].set_visible(False)
    return na_png(rysunek)