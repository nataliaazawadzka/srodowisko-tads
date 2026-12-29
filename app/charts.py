from flask import Blueprint, Response, abort, render_template, request
from flask_login import login_required

from . import charts_mpl, charts_svg
from .analysis import marza_regionow, zamowienia_ramka
from .forms import FiltrForm
from .services import dostepne_regiony

wykresy_bp = Blueprint("wykresy", __name__)

RYSUNKI = {
    "revenue.png": (charts_mpl.przychod_liniowy, "image/png"),
    "margin.png": (charts_mpl.marza_slupkowy, "image/png"),
    "revenue.svg": (charts_svg.przychod_liniowy, "image/svg+xml"),
}


def formularz_filtrow():
    formularz = FiltrForm(request.args)
    formularz.region.choices = [("", "wszystkie")] + [
        (kod, kod) for kod in dostepne_regiony()
    ]
    return formularz


def filtry():
    formularz = formularz_filtrow()
    if not formularz.validate():
        abort(422, description="Niepoprawne kryteria filtrowania")
    return formularz.region.data or None, formularz.rok.data


@wykresy_bp.get("/wykresy")
@login_required
def panel():
    formularz = formularz_filtrow()
    formularz.validate()
    ramka_zamowien = zamowienia_ramka(
        formularz.region.data or None, formularz.rok.data
    )
    marza = marza_regionow(ramka_zamowien)
    return render_template("charts.html", formularz=formularz, marza=marza)


@wykresy_bp.get("/wykresy/<nazwa>")
@login_required
def rysunek(nazwa):
    if nazwa not in RYSUNKI:
        abort(404, description="Nieznany wykres")
    funkcja_rysujaca, typ_mime = RYSUNKI[nazwa]
    region, rok = filtry()
    ramka_zamowien = zamowienia_ramka(region, rok)
    return Response(funkcja_rysujaca(ramka_zamowien), mimetype=typ_mime)


@wykresy_bp.get("/eksport/orders.csv")
@login_required
def eksport():
    region, rok = filtry()
    tresc_csv = zamowienia_ramka(region, rok).to_csv(
        sep=";", decimal=",", index=False, date_format="%Y-%m-%d"
    )
    nazwa_pliku = f"orders_{region or 'all'}_{rok or 'all'}.csv"
    return Response(
        "\ufeff" + tresc_csv,
        mimetype="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{nazwa_pliku}"'},
    )