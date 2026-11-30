#!/usr/bin/env python3
"""Tarea 3 de docs/bitacora/hoja_de_ruta.md: cuánto pesa cada Z del GCR en la
dosis en espacio libre, para decidir si se agregan iones pesados al barrido
o el resultado se restringe a H + He.

Para cada fase del ciclo solar y cada Z con espectro:
    H_Z = ∫ Φ_Z(E) h_Z(E) dE   [pSv/día]
con Φ_Z el flujo diferencial de BON2020 (OLTARIS, Boundary Flux, en
partículas/(MeV/n·día·cm²), el mismo de la normalización del barrido) y h_Z
el coeficiente de fluencia a dosis de DDCC (PHITS, irradiación isótropa,
ISO), interpolado log-log en la energía por nucleón. Se calcula para la
dosis equivalente efectiva con Q(L) (el resultado principal, D2) y, como
comparación, para la dosis efectiva con w_R. La integral es la trapezoidal
lineal de energy_bins (la misma que usa el resto del proyecto con estos
espectros).

DDCC cubre de 1 MeV/n a 100 GeV/n. Fuera de ese rango se usa el coeficiente
del borde: debajo de 1 MeV/n es una cota superior (el coeficiente cae con la
energía), y arriba de 100 GeV/n una aproximación (ahí es casi plano). Las dos
colas se informan aparte; si alguna pesa más de 1% del total del Z, el
número de ese Z se lee con cuidado.

Es espacio libre: no dice cuánto pesan los iones dentro de la nave, donde el
casco los fragmenta, pero acota el peso posible y dice qué Z dominan.

Espectros (data/sources/oltaris/): gcr_proton_solar<fase>.csv (Z = 1),
gcr_alpha_solar<fase>.csv (Z = 2) y gcr_Z<Z>_solar<fase>.csv (Z = 3–28,
convertidos con scripts/oltaris_a_csv.py). Coeficientes:
tests/p0_normalizacion/referencias/ddcc_phits_iso_efectiva.csv.

Uso: python3 scripts/peso_iones.py [--fases min max] [--json salida.json]
"""
import argparse
import csv
import json
import math
import sys
from pathlib import Path

import energy_bins

PROJECT = Path(__file__).resolve().parents[1]
SPECTRA = PROJECT/"data"/"sources"/"oltaris"
DDCC = PROJECT/"tests"/"p0_normalizacion"/"referencias"/"ddcc_phits_iso_efectiva.csv"
QUANTITIES = {"HE_QL": "HE_QL_pSv_cm2", "E": "E_pSv_cm2"}  # dosis equivalente efectiva con Q(L); con w_R


def spectrum_file(z, phase, spectra=SPECTRA):
    name = {1: "proton", 2: "alpha"}.get(z, f"Z{z}")
    return Path(spectra)/f"gcr_{name}_solar{phase}.csv"


def coefficients(path=DDCC):
    """{Z: {"particula", "energias", "HE_QL": [...], "E": [...]}} de la tabla de DDCC."""
    out = {}
    with open(path) as f:
        for r in csv.DictReader(l for l in f if not l.startswith("#")):
            c = out.setdefault(int(r["Z"]), {"particula": r["particula"], "energias": [],
                                              **{q: [] for q in QUANTITIES}})
            c["energias"].append(float(r["energia_mev_por_nucleon"]))
            for q, column in QUANTITIES.items():
                c[q].append(float(r[column]))
    return out


def loglog(xs, ys, x):
    """Interpolación log-log dentro de la tabla; afuera, el valor del borde."""
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    i = next(k for k in range(1, len(xs)) if xs[k] >= x)
    x0, x1, y0, y1 = xs[i-1], xs[i], ys[i-1], ys[i]
    if y0 <= 0 or y1 <= 0:
        return y0+(y1-y0)*(x-x0)/(x1-x0)
    return math.exp(math.log(y0)+(math.log(y1)-math.log(y0))*math.log(x/x0)/math.log(x1/x0))


def fold(energies, fluxes, coef, quantity):
    """(total, cola debajo de la tabla, cola arriba de la tabla) de ∫ Φ h dE en pSv/día."""
    values = [phi*loglog(coef["energias"], coef[quantity], e) for e, phi in zip(energies, fluxes)]
    lo, hi = coef["energias"][0], coef["energias"][-1]
    total = energy_bins.integral_between(energies, values, energies[0], energies[-1])
    below = energy_bins.integral_between(energies, values, energies[0], lo) if energies[0] < lo else 0.0
    above = energy_bins.integral_between(energies, values, hi, energies[-1]) if energies[-1] > hi else 0.0
    return total, below, above


def weights(phase, spectra=SPECTRA, ddcc=DDCC):
    """{"por_Z": {Z: {...}}, "faltan": [Z], fracciones de Z >= 3} de una fase."""
    table = coefficients(ddcc)
    by_z, missing = {}, []
    for z in sorted(table):
        path = spectrum_file(z, phase, spectra)
        if not path.is_file():
            missing.append(z)
            continue
        energies, fluxes = energy_bins.load_spectrum(path)
        entry = {"particula": table[z]["particula"], "espectro": path.name}
        for q in QUANTITIES:
            total, below, above = fold(energies, fluxes, table[z], q)
            entry[q] = {"uSv_dia": total*1e-6, "cola_baja": below/total if total else 0.0,
                        "cola_alta": above/total if total else 0.0}
        by_z[z] = entry
    out = {"fase": phase, "por_Z": by_z, "faltan": missing}
    for q in QUANTITIES:
        total = sum(e[q]["uSv_dia"] for e in by_z.values())
        heavy = sum(e[q]["uSv_dia"] for z, e in by_z.items() if z >= 3)
        for e in by_z.values():
            e[q]["fraccion"] = e[q]["uSv_dia"]/total if total else 0.0
        out[f"total_{q}_uSv_dia"] = total
        out[f"fraccion_Z3_28_{q}"] = heavy/total if total else 0.0
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--fases", nargs="+", choices=("min", "max"), default=["min", "max"])
    p.add_argument("--spectra-dir", type=Path, default=SPECTRA)
    p.add_argument("--json", type=Path)
    a = p.parse_args()
    results = [weights(phase, a.spectra_dir) for phase in a.fases]
    for r in results:
        print(f"GCR, fase {r['fase']} (espacio libre, ISO; µSv/día):")
        print(f"  {'Z':>2} {'partícula':9} {'H_E con Q(L)':>13} {'fracción':>8} {'E con w_R':>11} {'fracción':>8} "
              f"{'colas (Q(L))':>13}")
        for z, e in r["por_Z"].items():
            h, w = e["HE_QL"], e["E"]
            print(f"  {z:>2} {e['particula']:9} {h['uSv_dia']:13.1f} {h['fraccion']:8.1%} {w['uSv_dia']:11.1f} "
                  f"{w['fraccion']:8.1%} {h['cola_baja']:6.1%}/{h['cola_alta']:.1%}")
        print(f"  total: {r['total_HE_QL_uSv_dia']:.1f} µSv/día con Q(L), {r['total_E_uSv_dia']:.1f} con w_R; "
              f"Z = 3–28: {r['fraccion_Z3_28_HE_QL']:.1%} y {r['fraccion_Z3_28_E']:.1%}")
        if r["faltan"]:
            print(f"  INCOMPLETO: faltan los espectros de Z = {r['faltan']} (exportarlos de OLTARIS, "
                  "docs/checklist_espectros_reales.md); las fracciones son solo de los Z presentes")
    if a.json:
        a.json.write_text(json.dumps(results, indent=2)+"\n")
    sys.exit(0)


if __name__ == "__main__":
    main()
