from flask import Blueprint, abort, current_app, request, redirect, url_for, render_template, flash
from .services import dostepne_regiony, policz_wskazniki, zapisz_raport, raporty_roku, zestawienie_regionow, wykaz_raportow, wczytaj_zbior 
from datetime import date
from app.forms import FiltrForm, RaportForm, ZbiorForm
from werkzeug.utils import secure_filename

panel_bp = Blueprint("panel", __name__)

ROK_DOMYSLNY = 2026


@panel_bp.get("/")
def index():
    return "Panel wskaźników"


@panel_bp.get("/kpi")
def kpi():
    sciezka = current_app.config["SCIEZKA_DANYCH"]
    formularz = FiltrForm(request.args)  
    
    # Pobieramy poprawne, czyste nazwy regionów za pomocą dostepne_regiony
    regiony = dostepne_regiony(sciezka)
    formularz.region.choices = [("", "wszystkie")] + [(r, r) for r in regiony]

    region = rok = None
    if formularz.validate():
        region = formularz.region.data or None
        rok = formularz.rok.data or None
    else:
        # Jeśli parametry są w URL, ale walidacja (np. zakres roku) nie przeszła,
        # wyciągamy surowe dane, aby zachować wpisaną wartość w formularzu i tytule
        region = request.args.get("region") or None
        rok_str = request.args.get("rok")
        rok = int(rok_str) if rok_str and rok_str.isdigit() else None
        
        # Komunikat flash dajemy tylko przy realnym błędzie/pominięciu
        if request.args:
            flash("Kryteria zawężenia zostały pominięte", "warning")

    wskazniki = policz_wskazniki(sciezka, region, rok)
    
    return render_template(
        "panel.html",
        formularz=formularz,
        wskazniki=wskazniki,
        zestawienie=zestawienie_regionow(sciezka),
        dzisiaj=date.today()
    )
@panel_bp.get("/regiony/<region:kod>")
def region(kod):
    sciezka = current_app.config["SCIEZKA_DANYCH"]
    regiony = dostepne_regiony(sciezka)

    if kod not in regiony:
        abort(404, description=f"Nieznany region: {kod}")

    wskazniki = policz_wskazniki(sciezka, kod)

    return render_template(
        "panel.html",
        wskazniki=wskazniki,
        zestawienie=zestawienie_regionow(sciezka),
        dzisiaj=date.today()
    )


@panel_bp.get("/raporty/", defaults={"rok": ROK_DOMYSLNY})
@panel_bp.get("/raporty/<int(min=2020, max=2030):rok>")
def raport(rok):
    zapisane = raporty_roku(rok)
    return render_template("report.html", rok=rok, zapisane=zapisane)


@panel_bp.route("/raporty/nowy", methods=["GET", "POST"])
def nowy_raport():
    sciezka = current_app.config["SCIEZKA_DANYCH"]
    regiony = dostepne_regiony(sciezka)

    istniejace = {(r["rok"], r["region"]) for r in wykaz_raportow()}
    formularz = RaportForm(istniejace=istniejace)
    formularz.region.choices = [("", "-- wybierz region --")] + [(r, r) for r in regiony]

    if formularz.validate_on_submit():
        zapisz_raport(
            rok=formularz.rok.data,
            region=formularz.region.data,
            uwagi=formularz.uwagi.data
        )
        flash(f"Raport za rok {formularz.rok.data} zapisany", "success")
        return redirect(url_for("panel.raport", rok=formularz.rok.data), 303)

    status = 422 if formularz.errors else 200
    return render_template("new_report.html", formularz=formularz), status


@panel_bp.get("/stary-panel")
def stary_panel():
    return redirect(url_for("panel.kpi"), 301)

@panel_bp.route("/wczytaj", methods=["GET", "POST"])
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