from flask import Blueprint, abort, current_app, request, redirect, url_for, render_template, flash
from .services import dostepne_regiony, policz_wskazniki, zapisz_raport, raporty_roku, zestawienie_regionow, wykaz_raportow, wczytaj_zbior, raport_dostepny 
from datetime import date
from app.forms import FiltrForm, RaportForm, ZbiorForm
from werkzeug.utils import secure_filename
from flask_login import current_user, login_required 
from .decorators import rola_wymagana

panel_bp = Blueprint("panel", __name__)

ROK_DOMYSLNY = 2026


@panel_bp.get("/")
def index():
    return render_template("index.html")


@panel_bp.get("/kpi")
@login_required
def kpi():
    region = request.args.get("region")
    rok = request.args.get("rok", type=int)
    regiony = dostepne_regiony()

    if region is not None and region not in regiony:
        abort(404, description=f"Nieznany region: {region}")

    wskazniki = policz_wskazniki(region, rok)
    current_app.logger.info("Obliczono wskaźniki dla regionu %s", wskazniki["region"])

    return render_template(
        "panel.html",
        wskazniki=wskazniki,
        zestawienie=zestawienie_regionow(),
    )
@panel_bp.get("/regiony/<region:kod>")
@login_required
def region(kod):
    regiony = dostepne_regiony()

    if kod not in regiony:
        abort(404, description=f"Nieznany region: {kod}")

    wskazniki = policz_wskazniki(kod)

    return render_template(
        "panel.html",
        wskazniki=wskazniki,
        zestawienie=zestawienie_regionow(),
    )


@panel_bp.get("/raporty/", defaults={"rok": ROK_DOMYSLNY})
@panel_bp.get("/raporty/<int(min=2020, max=2030):rok>")
@login_required
def raport(rok):
    zapisane = raporty_roku(rok)
    return render_template("report.html", rok=rok, zapisane=zapisane)


@panel_bp.route("/raporty/nowy", methods=["GET", "POST"])
@rola_wymagana("analityk", "kierownik")
def nowy_raport():
    istniejace = {(r.rok, r.region) for r in wykaz_raportow()}
    formularz = RaportForm(istniejace=istniejace)
    formularz.region.choices = [(k, k) for k in dostepne_regiony()]

    if formularz.validate_on_submit():
        raport = zapisz_raport(
            formularz.rok.data,
            formularz.region.data,
            formularz.uwagi.data or "",
            formularz.szczegoly.data,
            autor_id=current_user.id
        )
        if raport is not None:
            flash(f"Raport za rok {formularz.rok.data} zapisany", "success")
            return redirect(url_for("panel.raport", rok=formularz.rok.data), 303)
        formularz.rok.errors.append("Raport za ten rok i region już istnieje")

    status = 422 if formularz.errors else 200
    return render_template("new_report.html", formularz=formularz), status


@panel_bp.get("/stary-panel")
def stary_panel():
    return redirect(url_for("panel.kpi"), 301)

@panel_bp.route("/wczytaj", methods=["GET", "POST"])
@rola_wymagana("kierownik")
def wczytaj():
    formularz = ZbiorForm()
    if formularz.validate_on_submit():
        plik = formularz.plik.data
        nazwa = secure_filename(plik.filename or "")
        try:
            liczba = wczytaj_zbior(plik.stream)
        except ValueError as blad:
            formularz.plik.errors.append(f"Niepoprawna zawartość: {blad}")
        else:
            flash(f"Wczytano {liczba} zamówień z pliku {nazwa}", "success")
            return redirect(url_for("panel.wczytaj"), 303)

    status = 422 if formularz.errors else 200
    return render_template("upload.html", formularz=formularz), status
@panel_bp.get("/raporty/<int:id_raportu>/szczegoly")
@login_required
def szczegoly_raportu(id_raportu):
    raport = raport_dostepny(id_raportu, current_user)
    if raport is None:
        abort(404)
    return render_template("report_details.html", raport=raport)