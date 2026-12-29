import logging
import time
from datetime import date
from flask import Flask, g
from .config import KONFIGURACJE
from .converters import RegionConverter
from .errors import zarejestruj_obsluge_bledow
from .filters import zarejestruj_filtry
from .services import dostepne_regiony
from flask_wtf.csrf import CSRFProtect
from .extensions import db, migrate, login_manager
from .commands import zarejestruj_polecenia


csrf=CSRFProtect()

def create_app(nazwa_konfiguracji="rozwojowa"):
    app = Flask(__name__)
    app.config.from_object(KONFIGURACJE[nazwa_konfiguracji])
    db.init_app(app)
    login_manager.init_app(app)
    migrate.init_app(app, db, render_as_batch=True)
    from . import models  
    app.logger.setLevel(logging.INFO)
    zarejestruj_filtry(app)

    @app.context_processor
    def dane_wspolne():
        return {
            "regiony": dostepne_regiony(),
            "dzisiaj": date.today(),
            "rok_biezacy": date.today().year,
        }
            

    app.url_map.converters["region"] = RegionConverter

    from .routes_api import api_bp
    from .routes_panel import panel_bp
    from .auth import auth_bp
    from .charts import wykresy_bp

    app.register_blueprint(wykresy_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(panel_bp)
    app.register_blueprint(api_bp, url_prefix="/api")
    
    app.register_blueprint(api_bp, url_prefix="/api/v2", name="api_v2")

    from .api_v3 import api_v3_bp
    app.register_blueprint(api_v3_bp, url_prefix="/api/v3")
    csrf.exempt(api_v3_bp)

    @app.before_request
    def przed_zapytaniem():
        g.start = time.perf_counter()

    @app.after_request
    def po_zapytaniu(response):
        if hasattr(g, "start"):
            czas_ms = (time.perf_counter() - g.start) * 1000
            response.headers["X-Czas-Ms"] = f"{czas_ms:.2f}"
        return response

    zarejestruj_obsluge_bledow(app)
    zarejestruj_polecenia(app)
    csrf.init_app(app)
    app.json.ensure_ascii = False

    return app
