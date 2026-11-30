#!/usr/bin/env python3
"""Fuente de iones del GCR (/gun/species GCR_Li ... GCR_Ni, 2026-11-29), con
corridas cortas de Geant4 en la nave chica de test_t2_t3_t10.py (sin campo).
Criterios fijados antes de correr:

(a) GCR_Fe con /gun/fixedEnergyMeV 1000: todos los primarios tienen
    56 GeV (1 GeV/n × A = 56), la procedencia dice «especie GCR_Fe» y
    «fija:1000 (MeV/n)», y hay energía depositada por iones de Z > 2 que
    nacen como primarios.
(b) GCR_Fe con /gun/energyRangeMeV 900 1100 y un espectro de prueba
    (data/gcr_Z26_solarmin.csv, el de los protones con otro nombre): toda
    energía por nucleón cae en [900, 1100] y no son todas iguales.
(c) GCR_Fe sin energía fija ni espectro (fase max, que todavía no tiene
    espectros de iones): la corrida aborta con NoSpectrum (no corre iones
    con energía cero, que es lo que haría SpectrumSampler sin archivo).

Uso: python3 test_iones.py [--build-dir build] (lo registra ctest como ion_source).
"""
import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent.parent
EVENTS = 300

MACRO = """\
/phantom/setPhantomSex male
/phantom/setScoreWriterSex male
/phantom/setPhantomSection full
/phantom/setScoreWriterSection full
/spacecraft/shipRadius 1.35 m
/spacecraft/shipHalfLength 0.95 m
/spacecraft/hullThickness 0.001 cm
/run/numberOfThreads 4
/run/initialize
/random/setSeeds 6611 6612
/gun/species GCR_Fe
/gun/phase {phase}
/gun/angularDistribution cosine
{energy}
/eventStats/enable true
/eventStats/phantomSex male
/eventStats/phantomSection full
/eventStats/categoryFile event_categories.txt
/eventStats/output EventStats.tsv
/eventStats/perEventFile EventCategories.tsv
/run/beamOn {events}
"""


def fail(message):
    print("FAIL:", message)
    sys.exit(1)


def run(build, work, energy, spectrum=None, phase="min"):
    """(código de salida, salida) de una corrida; spectrum: CSV que se pone como data/gcr_Z26_solarmin.csv."""
    work.mkdir()
    (work/"ICRPdata").symlink_to(build/"ICRPdata")
    if spectrum:
        shutil.copytree(build/"data", work/"data")
        shutil.copy(spectrum, work/"data"/"gcr_Z26_solarmin.csv")
    else:
        (work/"data").symlink_to(build/"data")
    subprocess.run([sys.executable, str(PROJECT/"scripts"/"write_event_categories.py"),
                    str(work/"event_categories.txt"), "--icrp-data-dir", str(build/"ICRPdata")],
                   check=True, capture_output=True)
    (work/"t.mac").write_text(MACRO.format(energy=energy, events=EVENTS, phase=phase))
    proc = subprocess.run([str(build/"ICRP110phantoms"), "t.mac"], cwd=work, capture_output=True, text=True)
    return proc.returncode, proc.stdout+proc.stderr


def primary_energies(work):
    with open(work/"EventCategories.tsv") as f:
        f.readline()
        header = f.readline().rstrip("\n").split("\t")
        k = header.index("E_primario_MeV")
        return [float(line.split("\t")[k]) for line in f]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--build-dir", type=Path, default=PROJECT/"build")
    build = p.parse_args().build_dir.resolve()
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        code, out = run(build, tmp/"fija", "/gun/fixedEnergyMeV 1000")
        if code != 0 or "G4Exception-START" in out and "FatalException" in out:
            fail("la corrida con energía fija falló:\n"+out[-3000:])
        source = [l for l in open(tmp/"fija"/"EventStats.tsv") if l.startswith("# procedencia fuente")]
        if not source or "especie GCR_Fe" not in source[0] or "fija:1000 (MeV/n)" not in source[0]:
            fail(f"(a) procedencia de la fuente: {source}")
        energies = primary_energies(tmp/"fija")
        if not energies or any(abs(e-56000.0) > 1e-6 for e in energies):
            fail(f"(a) energía de los primarios con depósito: {sorted(set(energies))[:5]} en vez de 56000 MeV")
        heavy = 0.0
        for line in open(tmp/"fija"/"EventStatsOrigen.tsv"):
            f = line.rstrip("\n").split("\t")
            if len(f) >= 4 and f[1] == "primario" and f[2] == "ion_Z>2":
                heavy += float(f[3])
        if heavy <= 0:
            fail("(a) ningún depósito de iones de Z > 2 nacidos como primarios")

        code, out = run(build, tmp/"rango", "/gun/energyRangeMeV 900 1100",
                        spectrum=PROJECT/"data"/"sources"/"oltaris"/"gcr_proton_solarmin.csv")
        if code != 0:
            fail("la corrida con rango de energía falló:\n"+out[-3000:])
        per_nucleon = [e/56 for e in primary_energies(tmp/"rango")]
        if not per_nucleon or not all(900 <= e <= 1100 for e in per_nucleon) or len(set(per_nucleon)) < 2:
            fail(f"(b) energías por nucleón fuera de [900, 1100] o todas iguales: {per_nucleon[:5]}")

        if (build/"data"/"gcr_Z26_solarmax.csv").exists():
            fail("(c) ya hay espectro de Fe para la fase max: elegir otra especie o fase para este caso")
        code, out = run(build, tmp/"sin_espectro", "", phase="max")
        if "NoSpectrum" not in out:
            fail("(c) sin espectro ni energía fija, la corrida no abortó con NoSpectrum")
    print(f"OK ion_source: {len(energies)} eventos de Fe56 a 56 GeV con depósito; {len(per_nucleon)} en "
          f"[900, 1100] MeV/n con espectro; sin espectro aborta con NoSpectrum")


if __name__ == "__main__":
    main()
