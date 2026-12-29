import re

import pygal
from pygal.style import Style

from .analysis import przychod_miesiecznie
from .charts_mpl import PALETA, zl


def styl(regiony):
    return Style(
        colors=tuple(PALETA[r] for r in regiony),
        font_family="Lato, Arial, sans-serif",
        background="transparent",
        plot_background="transparent",
        opacity="1",
        opacity_hover="1",
    )


def bez_skryptow(svg):
    return re.sub(rb"<script.*?</script>", b"", svg, flags=re.S)


def przychod_liniowy(ramka_zamowien):
    tabela_przychodu = przychod_miesiecznie(ramka_zamowien)
    wykres = pygal.Line(
        style=styl(tabela_przychodu.columns),
        js=[],
        x_label_rotation=40,
        value_formatter=zl,
        legend_at_bottom=True,
        include_x_axis=True,
    )
    wykres.title = "Przychód miesięczny [zł]"
    wykres.x_labels = [
        data.strftime("%Y-%m") for data in tabela_przychodu.index
    ]
    for region in tabela_przychodu.columns:
        wykres.add(region, tabela_przychodu[region].round(0).tolist())
    return bez_skryptow(wykres.render())