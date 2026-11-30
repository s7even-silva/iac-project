"""Tarea 3: plegado de los espectros de GCR con DDCC (scripts/peso_iones.py) y
conversión de los exports de OLTARIS (scripts/oltaris_a_csv.py)."""
import shutil
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2]/"scripts"
sys.path.insert(0, str(SCRIPTS))
import energy_bins  # noqa: E402
import oltaris_a_csv  # noqa: E402
import peso_iones  # noqa: E402


def test_fold_with_a_flat_coefficient_is_the_integrated_flux():
    energies, fluxes = energy_bins.load_spectrum(peso_iones.spectrum_file(1, "min"))
    coef = {"energias": [1.0, 1e5], "HE_QL": [2.0, 2.0]}
    total, below, above = peso_iones.fold(energies, fluxes, coef, "HE_QL")
    assert total == pytest.approx(2.0*energy_bins.integral_between(energies, fluxes, energies[0], energies[-1]))
    assert below == pytest.approx(2.0*energy_bins.integral_between(energies, fluxes, energies[0], 1.0))
    assert above == pytest.approx(2.0*energy_bins.integral_between(energies, fluxes, 1e5, energies[-1]))


def test_loglog_is_exact_for_a_power_law():
    xs, ys = [1.0, 10.0, 100.0], [3.0, 300.0, 30000.0]  # y = 3 x²
    assert peso_iones.loglog(xs, ys, 5.0) == pytest.approx(75.0)
    assert peso_iones.loglog(xs, ys, 0.1) == 3.0 and peso_iones.loglog(xs, ys, 1e4) == 30000.0


def test_weights_lists_missing_z_and_fractions_add_up(tmp_path):
    for z in (1, 2):
        shutil.copy(peso_iones.spectrum_file(z, "min"), tmp_path)
    # Un Fe sintético: el espectro de los protones escalado (no es BON2020, solo prueba el plegado).
    text = peso_iones.spectrum_file(1, "min").read_text().splitlines()
    rows = [f"{e},{float(f)*1e-4}" for e, f in (l.split(",") for l in text if l and not l.startswith("#"))]
    (tmp_path/"gcr_Z26_solarmin.csv").write_text("\n".join(rows)+"\n")
    r = peso_iones.weights("min", tmp_path)
    assert r["faltan"] == [z for z in range(3, 29) if z != 26]
    assert sum(e["HE_QL"]["fraccion"] for e in r["por_Z"].values()) == pytest.approx(1.0)
    fe = r["por_Z"][26]["HE_QL"]["uSv_dia"]
    assert r["fraccion_Z3_28_HE_QL"] == pytest.approx(fe/r["total_HE_QL_uSv_dia"])


def raw_export(blocks):
    """Un .dat con la disposición documentada: 125 energías, plantilla de 59 especies, 59 bloques de 125."""
    energies, fluxes = energy_bins.load_spectrum(peso_iones.spectrum_file(2, "min"))
    names = oltaris_a_csv.TEMPLATE
    data = []
    for i in range(59):
        block = [f"{f:.7E}" for f in fluxes] if i in blocks else ["0.000000E+00"]*125
        data += [" ".join(block[k:k+5]) for k in range(0, 125, 5)]
    return "\n".join(["C\tBoundary Flux (particles/((EU*-day-cm2)) vs. Energy (EU*) vs. Isotope",
                      "C\tCreated on Tue Sep  8 19:05:41 2026", "C\t axis name= Energy unit= EU*",
                      "C\t Energy array dimensions and data", "       1     125",
                      *[" ".join(f"{e:.6E}" for e in energies[k:k+5]) for k in range(0, 125, 5)], "",
                      "C\t axis name= Particle", "C\t Particle array dimensions and data", "       1      59",
                      *[" ".join(names[k:k+5]) for k in range(0, 59, 5)], "",
                      "C\t Boundary Flux array dimensions and data", "     125      59", *data])+"\n"


def test_converter_takes_the_only_block_and_checks_its_z():
    # Como en el export real de Li (2026-11-30): el dato está en el bloque 7, «Li7».
    csv = oltaris_a_csv.convert(raw_export({7}), 3, "min")
    assert "isótopo Li7" in csv
    rows = [l.split(",") for l in csv.splitlines() if not l.startswith("#")]
    energies, fluxes = energy_bins.load_spectrum(peso_iones.spectrum_file(2, "min"))
    assert [float(e) for e, _ in rows] == pytest.approx(energies)
    assert [float(f) for _, f in rows] == pytest.approx(fluxes, rel=1e-6)
    with pytest.raises(ValueError, match="de un isótopo de Z = 26"):
        oltaris_a_csv.convert(raw_export({7}), 26, "min")
    with pytest.raises(ValueError, match=r"bloques con datos: 6 \(Li6\), 7 \(Li7\)"):
        oltaris_a_csv.convert(raw_export({6, 7}), 3, "min")
    assert [oltaris_a_csv.z_of(n) for n in ("alpha", "deuteron", "Fe56", "Ni58")] == [2, 1, 26, 28]
    # Export de todos los iones: se toma el bloque del Z pedido.
    both = oltaris_a_csv.convert(raw_export({7, 49}), 23, "min", all_ions=True)
    assert "isótopo V49" in both and "export de todos los iones" in both
    with pytest.raises(ValueError, match="de un isótopo de Z = 26"):
        oltaris_a_csv.convert(raw_export({7, 49}), 26, "min", all_ions=True)


def test_ion_tables_agree():
    """Los iones de especies.IONS, los del generador (kIons) y los de la tabla de DDCC son los mismos."""
    import csv
    import re
    import especies
    source = (SCRIPTS.parent/"src"/"ICRP110PhantomPrimaryGeneratorAction.cc").read_text()
    generator = {f"{s}{a}": (int(z), int(a)) for s, z, a in re.findall(r'\{"(\w+)", (\d+), (\d+)\}', source)}
    python = {name: (i["Z"], i["A"]) for name, i in especies.IONS.items()}
    with open(peso_iones.DDCC) as f:
        ddcc = {r["particula"]: (int(r["Z"]), int(r["A"])) for r in csv.DictReader(l for l in f if l[0] != "#")
                if int(r["Z"]) >= 3}
    assert generator == python == ddcc
    assert sorted(z for z, _ in python.values()) == list(range(3, 29))
