import os
from pathlib import Path

KATALOG = Path(__file__).resolve().parent.parent


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "")
    SCIEZKA_DANYCH = str(KATALOG / "dane" / "zamowienia.csv")
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///panel.db")
    SQLALCHEMY_ECHO=False
    DEBUG = False
    WTF_I18N_ENABLED = False
    MAX_CONTENT_LENGTH = 1024 * 1024
    API_TOKEN_WAZNOSC_S = 3600
    DEBUG = False


class RozwojowaConfig(Config):
    DEBUG = True
    SQLALCHEMY_ECHO = False


KONFIGURACJE = {"rozwojowa": RozwojowaConfig, "produkcyjna": Config}