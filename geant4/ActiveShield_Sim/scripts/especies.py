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


def spectrum(case, phase):
    """(partícula, energías por nucleón, flujo o fluencia diferencial, modelo) del caso."""
    particle, filename, model = CASES[(case, phase)]
    energies, fluxes = energy_bins.load_spectrum(SPECTRA/filename)
    return particle, energies, fluxes, model
