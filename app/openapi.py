from apispec import APISpec
from apispec.ext.marshmallow import MarshmallowPlugin
from apispec_webframeworks.flask import FlaskPlugin
from flask import current_app

from .schemas import LogowanieApiSchema, ZamowienieSchema

POZA_DOKUMENTACJA = {"api_v3.dokumentacja", "api_v3.openapi_json"}


def odpowiedz(opis, schemat):
    adres = f"#/components/schemas/{schemat}"
    return {
        "description": opis,
        "content": {"application/json": {"schema": {"$ref": adres}}},
    }


def zarejestruj_komponenty(spec):
    spec.components.security_scheme(
        "bearerAuth", {"type": "http", "scheme": "bearer"}
    )
    spec.components.schema("Zamowienie", schema=ZamowienieSchema)
    spec.components.schema("Logowanie", schema=LogowanieApiSchema)
    spec.components.schema(
        "Blad",
        {
            "type": "object",
            "properties": {
                "blad": {"type": "string"},
                "kod": {"type": "integer"},
            },
            "required": ["blad", "kod"],
        },
    )
    spec.components.schema(
        "BladWalidacji",
        {
            "type": "object",
            "properties": {
                "blad": {"type": "string"},
                "kod": {"type": "integer"},
                "pola": {
                    "type": "object",
                    "additionalProperties": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                },
            },
            "required": ["blad", "kod", "pola"],
        },
    )
    spec.components.schema(
        "Token",
        {
            "type": "object",
            "properties": {
                "token": {"type": "string"},
                "typ": {"type": "string"},
                "wygasa_za_s": {"type": "integer"},
            },
            "required": ["token", "typ", "wygasa_za_s"],
        },
    )
    spec.components.schema(
        "StronaZamowien",
        {
            "type": "object",
            "properties": {
                "dane": {
                    "type": "array",
                    "items": {"$ref": "#/components/schemas/Zamowienie"},
                },
                "strona": {"type": "integer"},
                "na_strone": {"type": "integer"},
                "razem": {"type": "integer"},
                "stron": {"type": "integer"},
            },
            "required": ["dane", "strona", "na_strone", "razem", "stron"],
        },
    )
    spec.components.parameter(
        "IdZamowienia",
        "path",
        {
            "name": "id_zamowienia",
            "in": "path",
            "required": True,
            "schema": {"type": "integer"},
            "description": "Identyfikator zamówienia",
        },
    )
    spec.components.response("BrakTokenu", odpowiedz("Brak lub zły token", "Blad"))
    spec.components.response("BrakUprawnien", odpowiedz("Brak uprawnień", "Blad"))
    spec.components.response(
        "BrakNaglowka", odpowiedz("Brak nagłówka Content-Type", "Blad")
    )
    spec.components.response(
        "NiepoprawneDane", odpowiedz("Niepoprawne dane", "BladWalidacji")
    )


def zarejestruj_widoki(spec):
    for regula in current_app.url_map.iter_rules():
        if (
            regula.endpoint.startswith("api_v3.")
            and regula.endpoint not in POZA_DOKUMENTACJA
        ):
            spec.path(view=current_app.view_functions[regula.endpoint])


def zbuduj_specyfikacje():
    spec = APISpec(
        title="Interfejs zamówień v3",
        version="3.0.0",
        openapi_version="3.0.3",
        plugins=[FlaskPlugin(), MarshmallowPlugin()],
    )
    zarejestruj_komponenty(spec)
    zarejestruj_widoki(spec)
    return spec