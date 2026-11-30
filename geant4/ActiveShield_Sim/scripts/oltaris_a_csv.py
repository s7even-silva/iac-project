#!/usr/bin/env python3
"""Convierte un export de OLTARIS (Boundary Flux, GCR con «Select Specific
Ion») al CSV de data/sources/oltaris/ (tarea 3 de la hoja de ruta, iones de
Z = 3 a 28).

El .dat trae una plantilla de 59 especies (isótopos) y 125 energías (de
0.01 a 10⁶ MeV/n). Con «Select Specific Ion», el espectro del ion cae en el
bloque de un isótopo de ese Z, con su etiqueta: en el export de Li del
2026-11-30, el bloque 7, «Li7». La regla anterior («el bloque de índice Z»,
deducida de H y He en 2026-09) no vale para Z ≥ 3. El script exige
exactamente un bloque con datos y que su etiqueta sea de un isótopo de --z;
si el export trae más (por ejemplo, sin «Select Specific Ion»), los lista y
no escribe nada.

Con --todos, el export es uno sin «Select Specific Ion» (todos los iones,
un isótopo por Z): se toma el único bloque con datos de un isótopo de --z.
Así se obtienen V (Z = 23, que la lista de iones de OLTARIS no ofrece) y Ni
(Z = 28). El 2026-11-30 los exports de un solo ion (Z = 1–22 y 24–27)
coincidieron cifra por cifra con los bloques del export de todos.

Uso:
    python3 scripts/oltaris_a_csv.py RAW.dat --z 26 --fase min > data/sources/oltaris/gcr_Z26_solarmin.csv
    python3 scripts/oltaris_a_csv.py RAW_TODOS.dat --todos --z 23 --fase min > data/sources/oltaris/gcr_Z23_solarmin.csv
"""
import argparse
import re
import sys
from pathlib import Path

N_SPECIES, N_ENERGIES = 59, 125
NO_DATA = 1e-19  # OLTARIS escribe 0 o 1e-20 donde no hay dato
SYMBOLS = ("H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni").split()  # Z = 1..28
# Plantilla de isótopos del Boundary Flux de OLTARIS (export de Li, 2026-11-30); la usan los tests.
TEMPLATE = (
    "neutron", "proton", "deuteron", "triton", "helion", "alpha", "Li6", "Li7", "Be8", "Be9", "B10", "B11",
    "C12", "C13", "N14", "N15", "O16", "O17", "F18", "F19", "Ne20", "Ne21", "Ne22", "Na23", "Mg24", "Mg25",
    "Mg26", "Al27", "Si28", "P29", "S30", "S31", "S32", "Cl33", "Ar34", "Cl35", "Ar36", "K37", "Ar38", "K39",
    "Ca40", "Ca41", "Ca42", "Sc43", "Ti44", "Ti45", "Ti46", "Ti47", "V48", "V49", "Cr50", "Cr51", "Cr52",
    "Mn53", "Mn54", "Fe55", "Fe56", "Co57", "Ni58")
LIGHT = {"neutron": 0, "proton": 1, "deuteron": 1, "triton": 1, "helion": 2, "alpha": 2}


def z_of(label):
    """Z de una etiqueta de la plantilla («Li7», «alpha», ...), o None."""
    if label in LIGHT:
        return LIGHT[label]
    m = re.fullmatch(r"([A-Z][a-z]?)(\d+)", label)
    return SYMBOLS.index(m[1])+1 if m and m[1] in SYMBOLS else None


def sections(text):
    """[(título, [líneas])] de los bloques «... dimensions and data» del .dat."""
    out, current = [], None
    for line in text.splitlines():
        if line.startswith("C\t") or line.rstrip() == "C":  # comentario; no «C12 C13 ...» sin sangría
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


def convert(text, z, phase, all_ions=False):
    energies, names, blocks = parse(text)
    with_data = [i for i, b in enumerate(blocks) if max(float(v) for v in b) > NO_DATA]
    if all_ions:
        with_data = [i for i in with_data if z_of(names[i]) == z]
    if len(with_data) != 1 or z_of(names[with_data[0]]) != z:
        listed = ", ".join(f"{i} ({names[i]})" for i in with_data) or "ninguno"
        raise ValueError(f"bloques con datos: {listed}; se esperaba uno solo, de un isótopo de Z = {z}")
    k = with_data[0]
    header = [l for l in text.splitlines() if l.startswith("C") and ("Created" in l or "Job Name" in l)]
    how = "export de todos los iones" if all_ions else "export con Select Specific Ion"
    lines = [f"# OLTARIS Badhwar-O'Neill 2020, Free Space 1AU (fase {phase}); {how}, Z={z}",
             *[f"# {l[1:].strip()}" for l in header],
             f"# Bloque {k} del .dat, isótopo {names[k]}; convertido con oltaris_a_csv.py",
             "# Unidad de energia: MeV/amu. Unidad de flujo: particles/(MeV/amu * day * cm2) (Boundary Flux)",
             "# energia_MeV_amu,flujo_diferencial"]
    return "\n".join(lines+[f"{e},{f}" for e, f in zip(energies, blocks[k])])+"\n"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("raw", type=Path)
    p.add_argument("--z", type=int, required=True, choices=range(1, 29), metavar="Z")
    p.add_argument("--fase", choices=("min", "max"), required=True)
    p.add_argument("--todos", action="store_true", help="el export es de todos los iones (sin Select Specific Ion)")
    a = p.parse_args()
    try:
        sys.stdout.write(convert(a.raw.read_text(errors="replace"), a.z, a.fase, a.todos))
    except ValueError as e:
        sys.exit(f"{a.raw}: {e}")


if __name__ == "__main__":
    main()
