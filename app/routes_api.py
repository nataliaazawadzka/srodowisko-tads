from flask import Blueprint, abort, current_app, jsonify, request
from app.validators import parametr_int
from app.decorators import wymagany_parametr
from .services import dostepne_regiony, policz_wskazniki, raporty_roku
from decimal import Decimal
from flask_login import login_required

api_bp = Blueprint("api", __name__)
def _jako_liczby(slownik):
    return {
        k: float(v) if isinstance(v, Decimal) else v
        for k, v in slownik.items()
    }

@api_bp.get("/kpi")
@login_required
def kpi():
    region = request.args.get("region")
    rok = request.args.get("rok", type=int)
    regiony = dostepne_regiony()

    if region is not None and region not in regiony:
        abort(404, description=f"Nieznany region: {region}")

    wskazniki = policz_wskazniki(region, rok)
    return jsonify(_jako_liczby(wskazniki))

@api_bp.get("/raporty")
@login_required
@wymagany_parametr("rok")
def raporty():
    rok = parametr_int("rok", 2020, 2030)
    return jsonify(rok=rok, raporty=raporty_roku(rok))