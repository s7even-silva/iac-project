#!/usr/bin/env python3
"""Tests T2, T3 y T10 de docs/bitacora/plan_barrido.md (sección 8), con
corridas cortas de Geant4 sin bobinas ni campo, en una nave chica de casco
despreciable (radio 1.35 m, ±0.95 m: esfera fuente de 1.85 m), ~2 min con 4
hilos. Criterios fijados antes de correr (2026-11-27).

T2 (normalización πR²): con geantinos, que no interactúan, los cruces de un
    cubo de 50 cm centrado en el fantoma, y de otro en x = 1 m, son
    N·1.5a²/(πR²) (Cauchy), dentro de 3σ de Poisson, con σ ≤ 1%.
T3 (posición): sin campo, la fluencia es la misma en toda la esfera, así que
    la dosis de cuerpo entero con el fantoma en x = 1 m es la de x = 0:
    |r - 1| < 3·SE(r) con SE(r) ≤ 3%, lo que detecta un efecto de la posición
    de ~9% o más (el tamaño del error de la malla de la v1). Protones de
    90-110 MeV con las mismas semillas en las dos posiciones: el SE de r usa
    la covarianza por evento (CRN).
T10 (reproducibilidad):
    (a) esas dos corridas tienen los mismos primarios por event_id: la
        energía muestreada de cada evento con depósito en las dos es la misma;
    (b) repetir la corrida de x = 0 con N/4 primarios y 2 hilos en vez de 4
        da, evento por evento, exactamente los mismos valores, y las sumas
        coinciden con las del checkpoint N/4 a 1e-12 (orden de suma entre
        hilos).
Además, las cuatro corridas pasan la revisión de procedencia de T9
(scripts/procedencia.py, check_runs) con su salida real: el binario hizo lo
que pedía cada macro y ninguna es copia de otra.

Uso: python3 test_t2_t3_t10.py [--build-dir build] (lo registra ctest como source_normalization).
"""
import argparse
import math
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent.parent
sys.path.insert(0, str(PROJECT/"scripts"))
import corrida_v2 as corrida  # noqa: E402
import posproceso  # noqa: E402
import procedencia  # noqa: E402

N = 100_000
GEANTINOS = 800_000
BOX_MM = 500.0
STATS = ("M", "S1_J", "S2_J2", "S3_J3", "S4_J4", "n_nonzero", "max_J")

MACRO = """\
/phantom/setPhantomSex male
/phantom/setScoreWriterSex male
/phantom/setPhantomSection full
/phantom/setScoreWriterSection full
/spacecraft/shipRadius 1.35 m
/spacecraft/shipHalfLength 0.95 m
/spacecraft/hullThickness 0.001 cm
/spacecraft/phantomOffsetX {x} m
/run/numberOfThreads {threads}
/run/initialize
/random/setSeeds 6601 6602
/gun/species {species}
/gun/phase min
/gun/angularDistribution cosine
/gun/energyRangeMeV 90 110
{mesh}/eventStats/enable true
/eventStats/phantomSex male
/eventStats/phantomSection full
/eventStats/categoryFile event_categories.txt
/eventStats/checkpoints {checkpoint}
/eventStats/output EventStats.tsv
/eventStats/perEventFile EventCategories.tsv
/run/beamOn {events}
{dump}"""

BOX = "".join(f"""\
/score/create/boxMesh {name}
/score/mesh/boxSize {BOX_MM/2} {BOX_MM/2} {BOX_MM/2} mm
/score/mesh/nBin 1 1 1
/score/mesh/translate/xyz {x_mm} 0. 0. mm
/score/quantity/passageCellCurrent cruces
/score/filter/particle soloGeantinos geantino
/score/close
""" for name, x_mm in (("CajaCentro", 0.0), ("CajaX1", 1000.0)))
DUMP = "".join(f"/score/dumpQuantityToFile {name} cruces {name}.txt\n" for name in ("CajaCentro", "CajaX1"))


def fail(message):
    print("FAIL:", message)
    sys.exit(1)


def run(build, work, *, x=0.0, threads=4, events=N, species="GCR_H", box=False):
    work.mkdir()
    for name in ("ICRPdata", "data"):
        (work/name).symlink_to(build/name)
    subprocess.run([sys.executable, str(PROJECT/"scripts"/"write_event_categories.py"),
                    str(work/"event_categories.txt"), "--icrp-data-dir", str(build/"ICRPdata")],
                   check=True, capture_output=True)
    (work/"t.mac").write_text(MACRO.format(
        x=x, threads=threads, species=species, mesh=BOX if box else "", checkpoint=N//4, events=events,
        dump=DUMP if box else ""))
    proc = subprocess.run([str(build/"ICRP110phantoms"), "t.mac"], cwd=work, capture_output=True, text=True)
    if proc.returncode != 0 or "G4Exception" in proc.stdout:
        fail(f"la corrida de {work.name} falló:\n"+proc.stdout[-3000:]+proc.stderr[-3000:])
    (work/"run.log").write_text(proc.stdout+proc.stderr)
    procedencia.write(work, build/"ICRP110phantoms", {"macro": work/"t.mac", "categorias": work/"event_categories.txt"})
    return float(re.search(r"Source sphere radius \[m\]: ([0-9.eE+-]+)", proc.stdout)[1])


def check_t2(work, radius_m):
    """{caja: (cruces/esperado, σ)}."""
    expected = GEANTINOS*1.5*(BOX_MM/1000)**2/(math.pi*radius_m**2)
    out = {}
    for name in ("CajaCentro", "CajaX1"):
        crossings = float([l for l in open(work/f"{name}.txt") if not l.startswith("#")][0].split()[3])
        sigma = math.sqrt(crossings)/expected
        if not (sigma <= 0.01 and abs(crossings/expected-1) < 3*sigma):
            fail(f"T2: {name}: cruces/esperado = {crossings/expected:.4f} ± {sigma:.4f}")
        out[name] = (crossings/expected, sigma)
    return out


def check_t3(x0, x1):
    lines = " ".join(l for l in open(x1/"EventStats.tsv") if l.startswith("# procedencia geometria"))
    if "offset_xy_m 1,0" not in lines:
        fail("T3: la corrida de x = 1 m no tiene el fantoma desplazado")
    n0, d0 = corrida.per_event(x0, "total_body")
    n1, d1 = corrida.per_event(x1, "total_body")
    if n0 != N or n1 != N:
        fail(f"T3: primarios {n0} y {n1} en vez de {N}")
    m1, m0, v1, v0, cov = posproceso.crn_point(d1, d0, N)
    r = m1/m0
    se = r*math.sqrt(v1/m1**2+v0/m0**2-2*cov/(m1*m0))
    if not (se <= 0.03 and abs(r-1) < 3*se):
        fail(f"T3: dosis x = 1 m / x = 0 = {r:.4f} ± {se:.4f}")
    return r, se


def per_event_rows(work):
    with open(work/"EventCategories.tsv") as f:
        f.readline()
        header = f.readline().rstrip("\n").split("\t")
        return header, {int(l.split("\t", 1)[0]): l for l in f}


def check_t10(x0, x1, repeat):
    header, rows0 = per_event_rows(x0)
    _, rows1 = per_event_rows(x1)
    k = header.index("E_primario_MeV")
    common = set(rows0) & set(rows1)
    if len(common) < 50:
        fail(f"T10: solo {len(common)} eventos con depósito en las dos posiciones")
    if any(rows0[e].split("\t")[k] != rows1[e].split("\t")[k] for e in common):
        fail("T10: con las mismas semillas, un event_id tiene otra energía del primario en x = 1 m")
    _, rows_r = per_event_rows(repeat)
    expected = {e: l for e, l in rows0.items() if e < N//4}
    if rows_r != expected:
        fail("T10: la repetición con 2 hilos no da los mismos valores por evento")
    full, again = corrida.rows(x0), corrida.rows(repeat)
    for (cp, kind, cid), row in again.items():
        if cp != -1:
            continue
        ref = full.get((N//4, kind, cid))
        if ref is None:
            fail(f"T10: falta {kind} {cid} en el checkpoint {N//4} de la corrida completa")
        for key in STATS:
            if not math.isclose(float(row[key]), float(ref[key]), rel_tol=1e-12, abs_tol=1e-300):
                fail(f"T10: {kind} {cid} {key}: {row[key]} frente al checkpoint {N//4}: {ref[key]}")
    return len(common), len(expected)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--build-dir", type=Path, default=PROJECT/"build")
    build = p.parse_args().build_dir.resolve()
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        radius = run(build, tmp/"geantinos", species="geantino", events=GEANTINOS, box=True)
        t2 = check_t2(tmp/"geantinos", radius)
        run(build, tmp/"x0")
        run(build, tmp/"x1", x=1.0)
        run(build, tmp/"repeticion", threads=2, events=N//4)
        t3 = check_t3(tmp/"x0", tmp/"x1")
        t10 = check_t10(tmp/"x0", tmp/"x1", tmp/"repeticion")
        t9 = procedencia.check_runs([tmp], allow_dirty=True)  # el build de desarrollo puede estar sucio
        if t9:
            fail("T9 con corridas reales:\n"+"\n".join(t9))
    boxes = ", ".join(f"{v[0]:.4f} ± {v[1]:.4f}" for v in t2.values())
    print(f"OK T2/T3/T10: cruces/esperado {boxes} (centro y x = 1 m); dosis x = 1 m / x = 0 {t3[0]:.4f} ± "
          f"{t3[1]:.4f}; {t10[0]} eventos con los mismos primarios en las dos posiciones; {t10[1]} eventos "
          "idénticos con 2 hilos; procedencia común (T9) en las 4 corridas")


if __name__ == "__main__":
    main()
