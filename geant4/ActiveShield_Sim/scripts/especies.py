"""Registro de partículas y casos del barrido v2 (plan_barrido.md, secciones 3
y 7).

Lo caro, la respuesta R(E) por primario, depende de la partícula, la energía
por nucleón, la configuración, la posición y el sexo. El espectro de cada
caso entra solo en los pesos del post-proceso (posproceso.py). Por eso una
corrida de protones a una energía sirve para GCR_H y para SEP_p, y los
trabajos se identifican por partícula y energía, no por especie y fase.

Agregar una especie es agregar su partícula aquí (y en el generador de
Geant4) y sus casos con sus espectros.
"""
from pathlib import Path

import energy_bins

SPECTRA = Path(__file__).resolve().parents[1]/"data"/"sources"/"oltaris"

# Z, A y la /gun/species que la produce en el generador actual.
PARTICLES = {"proton": {"Z": 1, "A": 1, "species": "GCR_H"},
             "alpha": {"Z": 2, "A": 4, "species": "GCR_He"}}

# Iones del GCR de Z = 3 a 28, todavía fuera del barrido (decisión pendiente; la
# tarea 3 de la hoja de ruta, scripts/peso_iones.py, da el dato): un isótopo por
# Z, el de DDCC, que es la referencia de P0 para iones, con la /gun/species que
# lo produce. El generador tiene la misma tabla (kIons en
# src/ICRP110PhantomPrimaryGeneratorAction.cc; tests/python/test_peso_iones.py
# comprueba que coincidan). Para sumar uno al barrido: pasarlo a PARTICLES, con
# sus casos (espectros gcr_Z<Z>_solar<fase>.csv) y su grilla.
IONS = {f"{symbol}{a}": {"Z": z, "A": a, "species": f"GCR_{symbol}"} for symbol, z, a in (
    ("Li", 3, 7), ("Be", 4, 9), ("B", 5, 11), ("C", 6, 12), ("N", 7, 14), ("O", 8, 16), ("F", 9, 19),
    ("Ne", 10, 20), ("Na", 11, 23), ("Mg", 12, 24), ("Al", 13, 27), ("Si", 14, 28), ("P", 15, 31),
    ("S", 16, 32), ("Cl", 17, 35), ("Ar", 18, 40), ("K", 19, 39), ("Ca", 20, 40), ("Sc", 21, 45),
    ("Ti", 22, 48), ("V", 23, 51), ("Cr", 24, 52), ("Mn", 25, 55), ("Fe", 26, 56), ("Co", 27, 59),
    ("Ni", 28, 59))}

# (caso, fase) -> partícula, espectro (energía por nucleón) y modelo: GCR es
# un flujo por día (dosis por día) y SEP la fluencia del evento (dosis por
# evento); no se suman.
CASES = {
    ("GCR_H", "min"): ("proton", "gcr_proton_solarmin.csv", "GCR"),
    ("GCR_H", "max"): ("proton", "gcr_proton_solarmax.csv", "GCR"),
    ("GCR_He", "min"): ("alpha", "gcr_alpha_solarmin.csv", "GCR"),
    ("GCR_He", "max"): ("alpha", "gcr_alpha_solarmax.csv", "GCR"),
    ("SEP_p", "min"): ("proton", "sep_proton_solarmin.csv", "SEP"),
    ("SEP_p", "max"): ("proton", "sep_proton_solarmax.csv", "SEP"),
}


# Grilla candidata de energías por nucleón (MeV/n) de cada partícula, para
# P3, P4 y P6 (plan_piloto.md); P4 la valida. Protones: dos puntos bajo el
# corte del casco (~65 MeV), 12 entre 65 y 300 MeV (donde actúa el escudo y
# pesa el SEP) y 7 hasta 100 GeV (GCR). Helio: una grilla gruesa con la misma
# forma. Para agregar puntos, ponerlos al final de la lista: el orden fija
# las semillas de los pilotos; los cálculos usan la grilla ordenada.
GRID = {
    "proton": [30, 50, 65, 74.7, 85.8, 98.6, 113, 130, 150, 172, 197, 227, 261, 300,
               500, 1000, 2000, 5000, 10000, 30000, 100000],
    "alpha": [30, 65, 80, 100, 150, 300, 1000, 3000, 10000, 100000],
}


def spectrum(case, phase):
    """(partícula, energías por nucleón, flujo o fluencia diferencial, modelo) del caso."""
    particle, filename, model = CASES[(case, phase)]
    energies, fluxes = energy_bins.load_spectrum(SPECTRA/filename)
    return particle, energies, fluxes, model
