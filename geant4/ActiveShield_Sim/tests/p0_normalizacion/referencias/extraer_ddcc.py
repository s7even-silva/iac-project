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

Requiere xlrd (pip install xlrd). Uso, desde esta carpeta, con los archivos
bajados de la página de DDCC:
    python3 extraer_ddcc.py DDCC-proton.xls DDCC-alpha.xls > ddcc_phits_iso_am.csv
"""
import csv
import sys

import xlrd

# Órgano de DDCC -> nombre en organos_p0.py (acrónimo de ICRP 116).
ORGANS = {"Red bone marrow": "R-marrow", "Breast": "Breast", "Colon": "Colon", "Lungs": "Lungs",
          "Stomach": "St-wall", "Gonads": "Testes", "Liver": "Liver", "Oesophagus": "Oesophagus",
          "Thyroid": "Thyroid", "Urinary bladder": "UB-wall", "Brain": "Brain", "Adrenals": "Adrenals",
          "Kidneys": "Kidneys", "Pancreas": "Pancreas", "Spleen": "Spleen", "Thymus": "Thymus"}
BLOCKS = {"Dose": "D", "Q(L)-based Dose Equivalent": "H"}  # el bloque Q(y) no se usa


def iso_table(path):
    """{bloque: {energía: fila}} y {órgano: columna del valor masculino} de la hoja ISO."""
    sheet = xlrd.open_workbook(path).sheet_by_name("ISO")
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


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    out = csv.writer(sys.stdout, lineterminator="\n")
    print("# DDCC v1.1 (JAEA, PHITS; https://phits.jaea.go.jp/ddcc/): coeficientes de fluencia a dosis,")
    print("# fantoma masculino de ICRP 110, irradiación isótropa (ISO). D = dosis absorbida (pGy cm2),")
    print("# H = dosis equivalente con Q(L) de ICRP 60 (pSv cm2), std en %. Uso no comercial, citando a")
    print("# Sato et al., Phys. Med. Biol. 54:1997 (2009) y 55:2235 (2010). Generado con extraer_ddcc.py.")
    out.writerow(["particula", "energia_mev_por_nucleon", "organo_icrp", "D_pGy_cm2", "std_D_pct",
                  "H_QL_pSv_cm2", "std_H_pct"])
    for particle, path in (("proton", sys.argv[1]), ("alpha", sys.argv[2])):
        blocks, columns = iso_table(path)
        for energy in sorted(blocks["D"]):
            if energy not in blocks["H"]:
                sys.exit(f"{path}: {energy} MeV sin dosis equivalente")
            d, h = blocks["D"][energy], blocks["H"][energy]
            for name, c in columns.items():
                out.writerow([particle, energy, ORGANS[name], d[c], d[c+1], h[c], h[c+1]])


if __name__ == "__main__":
    main()
