import csv
from datetime import date, timedelta

import numpy as np

generator = np.random.default_rng(42)

PROFIL = {
    "PL": (60, 1.9, 0.25),
    "DE": (70, 1.0, 0.24),
    "CZ": (50, 0.7, 0.18),
}

wiersze = []
for rok in (2025, 2026):
    for miesiac in range(1, 13):
        if rok == 2026 and miesiac > 10:
            break
        indeks = (rok - 2025) * 12 + miesiac - 1
        sezon = (
            1.2 if miesiac >= 10 else (0.9 if miesiac in (7, 8) else 1.0)
        )
        for region, (baza, wzrost, marza) in PROFIL.items():
            liczba = int(baza * (1 + (wzrost - 1) * indeks / 22) * sezon)
            for _ in range(liczba // 3):
                dzien = date(rok, miesiac, 1) + timedelta(
                    days=int(generator.integers(0, 28))
                )
                przychod = round(float(generator.lognormal(9.1, 0.45)), 2)
                koszt = round(
                    przychod * (1 - marza + float(generator.normal(0, 0.04))), 2
                )
                wiersze.append(
                    (
                        dzien.isoformat(),
                        region,
                        f"{przychod:.2f}",
                        f"{koszt:.2f}",
                    )
                )

wiersze.sort()

with open(
    "dane/orders_2025_2026.csv", "w", newline="", encoding="utf-8"
) as plik:
    zapis_csv = csv.writer(plik)
    zapis_csv.writerow(["data", "region", "przychod", "koszt"])
    zapis_csv.writerows(wiersze)

print(len(wiersze), "wierszy")