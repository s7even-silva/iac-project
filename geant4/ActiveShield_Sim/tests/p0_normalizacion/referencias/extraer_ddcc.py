#!/usr/bin/env python3
"""Extrae de la base DDCC de JAEA (código PHITS) la referencia de la
validación de Q(L) en P0b: protones y alfas, irradiación isótropa (ISO),
fantoma masculino de ICRP 110, en los órganos de organos_p0.py. Escribe la
dosis absorbida (pGy·cm²) y la dosis equivalente con el Q(L) de ICRP 60
(pSv·cm²) por unidad de fluencia, con sus desviaciones estándar en %.

Fuente: https://phits.jaea.go.jp/ddcc/ (versión 1.1, 2017-07-20). Es gratis
para uso no comercial citando a Sato, Endo, Zankl, Petoussi-Henss y Niita,
Phys. Med. Biol. 54:1997 (2009), para protones, y a Sato, Endo y Niita,
Phys. Med. Biol. 55:2235 (2010), para alfas e iones. Son los valores de
PHITS, no los de ICRP 116 ni ICRP 123.

La cabecera de energía de los archivos dice MeV, pero el manual de DDCC da
los alfas en MeV/n, y así coinciden con ICRP 116 (médula roja a 1 y
10 GeV/n, dentro de 4%).

Con DDCC-heavyion.xls agrega los iones de P0 (C12, Si28 y Fe56: los únicos
iones pesados con desviación estándar en DDCC; las de los demás no se
calcularon y serían unas 2 veces las del ion de Z más cercano, según el
manual). La energía de los iones también es por nucleón.

Con --efectiva escribe otra tabla, la de la tarea 3 de la hoja de ruta: la
dosis efectiva (con w_R) y la dosis equivalente efectiva con Q(L), ISO, por
unidad de fluencia, del protón, el alfa y un isótopo por Z de 3 a 28 (el de
DDCC: Li7 ... Ni59).

Requiere xlrd (pip install xlrd). Uso, desde esta carpeta, con los archivos
bajados de la página de DDCC:
    python3 extraer_ddcc.py DDCC-proton.xls DDCC-alpha.xls DDCC-heavyion.xls > ddcc_phits_iso_am.csv
    python3 extraer_ddcc.py --efectiva DDCC-proton.xls DDCC-alpha.xls DDCC-heavyion.xls > ddcc_phits_iso_efectiva.csv
"""
import csv
import re
import sys

import xlrd

# Órgano de DDCC -> nombre en organos_p0.py (acrónimo de ICRP 116).
ORGANS = {"Red bone marrow": "R-marrow", "Breast": "Breast", "Colon": "Colon", "Lungs": "Lungs",
          "Stomach": "St-wall", "Gonads": "Testes", "Liver": "Liver", "Oesophagus": "Oesophagus",
          "Thyroid": "Thyroid", "Urinary bladder": "UB-wall", "Brain": "Brain", "Adrenals": "Adrenals",
          "Kidneys": "Kidneys", "Pancreas": "Pancreas", "Spleen": "Spleen", "Thymus": "Thymus"}
BLOCKS = {"Dose": "D", "Q(L)-based Dose Equivalent": "H"}  # el bloque Q(y) no se usa
P0_IONS = ("C12", "Si28", "Fe56")
SYMBOLS = ("H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni").split()  # Z = 1..28


def iso_table(path, sheet_name="ISO"):
    """{bloque: {energía: fila}} y {órgano: columna del valor masculino} de una hoja ISO (en
    DDCC-heavyion.xls, la hoja de cada ion)."""
    sheet = xlrd.open_workbook(path).sheet_by_name(sheet_name)
    columns = {sheet.cell_value(0, c).strip(): c for c in range(sheet.ncols)
               if sheet.cell_value(0, c).__class__ is str and sheet.cell_value(0, c).strip() in ORGANS}
    if set(columns) != set(ORGANS):
        sys.exit(f"{path}: faltan órganos {sorted(set(ORGANS)-set(columns))}")
    blocks, current = {}, None
    for r in range(sheet.nrows):
        first = sheet.cell_value(r, 0)
        if isinstance(first, str) and first.strip():
            if first.strip() in BLOCKS:
                current = blocks.setdefault(BLOCKS[first.strip()], {})
                # Cada bloque repite los órganos en las mismas columnas.
                if any(sheet.cell_value(r, c).strip() != name for name, c in columns.items()):
                    sys.exit(f"{path}: el bloque {first.strip()} no tiene los órganos en las mismas columnas")
            elif first.strip().startswith("Q(y)"):
                current = None
        elif isinstance(first, float) and current is not None:
            current[first] = [sheet.cell_value(r, c) for c in range(sheet.ncols)]
    if set(blocks) != set(BLOCKS.values()):
        sys.exit(f"{path}: faltan bloques {sorted(set(BLOCKS.values())-set(blocks))}")
    return blocks, columns


def ions(path):
    """[(hoja, Z, A)] de los iones de Z = 3 a 28 de DDCC-heavyion.xls."""
    out = []
    for name in xlrd.open_workbook(path).sheet_names():
        m = re.fullmatch(r"([A-Z][a-z]?)(\d+)", name)
        if m and m[1] in SYMBOLS[2:]:
            out.append((name, SYMBOLS.index(m[1])+1, int(m[2])))
    if [z for _, z, _ in out] != list(range(3, 29)):
        sys.exit(f"{path}: se esperaba un ion por Z de 3 a 28, hay {[n for n, _, _ in out]}")
    return out


def effective(paths):
    """Tabla de la tarea 3: E (con w_R) y la dosis equivalente efectiva con Q(L), ISO."""
    out = csv.writer(sys.stdout, lineterminator="\n")
    print("# DDCC v1.1 (JAEA, PHITS; https://phits.jaea.go.jp/ddcc/), irradiación isótropa (ISO), promedio de")
    print("# los fantomas de ICRP 110 (ICRP 103). E = dosis efectiva con w_R (pSv cm2); HE = dosis equivalente")
    print("# efectiva con Q(L) de ICRP 60 (pSv cm2); std en % (vacía donde DDCC no la calculó). Energía por")
    print("# nucleón. Uso no comercial, citando a Sato et al., Phys. Med. Biol. 54:1997 (2009) y 55:2235")
    print("# (2010). Generado con extraer_ddcc.py --efectiva.")
    out.writerow(["particula", "Z", "A", "energia_mev_por_nucleon", "E_pSv_cm2", "std_E_pct", "HE_QL_pSv_cm2",
                  "std_HE_pct"])
    proton, alpha, heavy = paths
    for (name, z, a), path, sheet in [(("proton", 1, 1), proton, "ISO"), (("alpha", 2, 4), alpha, "ISO")] + \
            [((n, z, a), heavy, n) for n, z, a in ions(heavy)]:
        blocks, _ = iso_table(path, sheet)
        for energy in sorted(blocks["D"]):
            d, h = blocks["D"][energy], blocks["H"][energy]
            std = (lambda x: x) if name in ("proton", "alpha", *P0_IONS) else (lambda x: "")  # 0.0: no calculada
            out.writerow([name, z, a, energy, d[1], std(d[2]), h[1], std(h[2])])


def main():
    if sys.argv[1:2] == ["--efectiva"] and len(sys.argv) == 5:
        return effective(sys.argv[2:])
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__)
    out = csv.writer(sys.stdout, lineterminator="\n")
    print("# DDCC v1.1 (JAEA, PHITS; https://phits.jaea.go.jp/ddcc/): coeficientes de fluencia a dosis,")
    print("# fantoma masculino de ICRP 110, irradiación isótropa (ISO), energía por nucleón (también la de los")
    print("# iones C12, Si28 y Fe56). D = dosis absorbida (pGy cm2),")
    print("# H = dosis equivalente con Q(L) de ICRP 60 (pSv cm2), std en %. Uso no comercial, citando a")
    print("# Sato et al., Phys. Med. Biol. 54:1997 (2009) y 55:2235 (2010). Generado con extraer_ddcc.py.")
    out.writerow(["particula", "energia_mev_por_nucleon", "organo_icrp", "D_pGy_cm2", "std_D_pct",
                  "H_QL_pSv_cm2", "std_H_pct"])
    sources = [("proton", sys.argv[1], "ISO"), ("alpha", sys.argv[2], "ISO")]
    sources += [(ion, sys.argv[3], ion) for ion in P0_IONS] if len(sys.argv) == 4 else []
    for particle, path, sheet in sources:
        blocks, columns = iso_table(path, sheet)
        for energy in sorted(blocks["D"]):
            if energy not in blocks["H"]:
                sys.exit(f"{path}: {energy} MeV sin dosis equivalente")
            d, h = blocks["D"][energy], blocks["H"][energy]
            for name, c in columns.items():
                out.writerow([particle, energy, ORGANS[name], d[c], d[c+1], h[c], h[c+1]])


if __name__ == "__main__":
    main()
