#!/usr/bin/env python3
"""Convierte un export de OLTARIS (Boundary Flux, GCR con «Select Specific
Ion») al CSV de data/sources/oltaris/ (tarea 3 de la hoja de ruta, iones de
Z = 3 a 28).

El .dat trae una plantilla de 59 especies y 125 energías (de 0.01 a 10⁶
MeV/n); con «Select Specific Ion», el espectro del ion cae en el bloque de
índice Z (0 = neutrón), aunque la etiqueta de ese bloque sea otra (así se
verificó con H y He, docs/checklist_espectros_reales.md). El script exige
exactamente un bloque con datos, y que sea el de índice --z: si el export
trae más (por ejemplo, sin «Select Specific Ion»), los lista y no escribe
nada, porque esa disposición no está verificada.

Uso:
    python3 scripts/oltaris_a_csv.py RAW.dat --z 26 --fase min > data/sources/oltaris/gcr_Z26_solarmin.csv
"""
import argparse
import re
import sys
from pathlib import Path

N_SPECIES, N_ENERGIES = 59, 125
NO_DATA = 1e-19  # OLTARIS escribe 0 o 1e-20 donde no hay dato


def sections(text):
    """[(título, [líneas])] de los bloques «... dimensions and data» del .dat."""
    out, current = [], None
    for line in text.splitlines():
        if line.startswith("C"):
            if "dimensions and data" in line:
                current = (line, [])
                out.append(current)
            else:
                current = None if current and current[1] else current
            continue
        if current is not None and line.strip():
            current[1].append(line)
    return out


def parse(text):
    """(energías como texto, nombres de la plantilla, [bloque de 125 flujos como texto por especie])."""
    found = {}
    for title, lines in sections(text):
        words = " ".join(lines[1:]).split()  # la primera línea son las dimensiones
        kind = "energia" if "Energy array" in title else "particula" if "Particle array" in title else "datos"
        found.setdefault(kind, []).extend(words)
    energies, names, data = found.get("energia", []), found.get("particula", []), found.get("datos", [])
    if len(energies) != N_ENERGIES or len(names) != N_SPECIES or len(data) != N_SPECIES*N_ENERGIES:
        raise ValueError(f"se esperaban {N_ENERGIES} energías, {N_SPECIES} especies y {N_SPECIES*N_ENERGIES} "
                         f"flujos; hay {len(energies)}, {len(names)} y {len(data)}: el formato del .dat cambió")
    return energies, names, [data[i*N_ENERGIES:(i+1)*N_ENERGIES] for i in range(N_SPECIES)]


def convert(text, z, phase):
    energies, names, blocks = parse(text)
    with_data = [i for i, b in enumerate(blocks) if max(float(v) for v in b) > NO_DATA]
    if with_data != [z]:
        listed = ", ".join(f"{i} ({names[i]})" for i in with_data) or "ninguno"
        raise ValueError(f"bloques con datos: {listed}; se esperaba solo el de índice Z = {z}")
    header = [l for l in text.splitlines() if l.startswith("C") and ("Created" in l or "Job Name" in l)]
    lines = [f"# OLTARIS Badhwar-O'Neill 2020, Free Space 1AU (fase {phase}); export con Select Specific Ion, Z={z}",
             *[f"# {l[1:].strip()}" for l in header],
             f"# Bloque de índice {z} del .dat (etiqueta de la plantilla: {names[z]}); oltaris_a_csv.py",
             "# Unidad de energia: MeV/amu. Unidad de flujo: particles/(MeV/amu * day * cm2) (Boundary Flux)",
             "# energia_MeV_amu,flujo_diferencial"]
    return "\n".join(lines+[f"{e},{f}" for e, f in zip(energies, blocks[z])])+"\n"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("raw", type=Path)
    p.add_argument("--z", type=int, required=True, choices=range(1, 29), metavar="Z")
    p.add_argument("--fase", choices=("min", "max"), required=True)
    a = p.parse_args()
    try:
        sys.stdout.write(convert(a.raw.read_text(errors="replace"), a.z, a.fase))
    except ValueError as e:
        sys.exit(f"{a.raw}: {e}")


if __name__ == "__main__":
    main()
