#!/usr/bin/env python3
"""Tests T4 y T5 de docs/bitacora/plan_barrido.md (sección 8), con una
corrida corta de Geant4 (~1–2 min).

T4: el scorer por evento (/eventStats/*) da, por órgano, el mismo S1 que
    ICRP110.out; M es igual al número de primarios; S1/S2 de cada categoría
    coinciden con los recalculados desde el archivo por evento (R12); los
    checkpoints son acumulados.
T5: una magnitud que no es energía (trackLength) se vuelca en su unidad
    (mm), no dividida por joule.
T13 (R2, Q(L)): la energía que ven los pasos en el fantoma es la de la malla
    (1e-6 en la corrida; 1e-3 en cada órgano con más del 1% de la energía,
    porque la malla ubica en el voxel vecino algunos pasos que empiezan en
    una frontera); Q ≥ 1 en cada categoría; las filas *_Q coinciden con las
    columnas _Q del archivo por evento, también la suma de D·H (S_DQ); el LET
    de protones coincide con PSTAR (3%) y el de un alfa de 40 MeV es 4 veces
    el de un protón de 10 MeV (3%); Q(L) da los valores de ICRP 60.

Uso: python3 test_t4_t5.py [--build-dir build] (lo registra ctest como event_stats).
"""
import argparse
import csv
import math
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent.parent
N = 3000

MACRO = f"""\
/phantom/setPhantomSex male
/phantom/setScoreWriterSex male
/phantom/setPhantomSection full
/phantom/setScoreWriterSection full
/spacecraft/shipRadius 0.6 m
/spacecraft/shipHalfLength 1.0 m
/spacecraft/hullThickness 0.001 cm
/run/numberOfThreads 2
/run/initialize
/random/setSeeds 4401 4402
/gun/species GCR_H
/gun/phase min
/gun/angularDistribution cosine
/gun/fixedEnergyMeV 1778.28
/score/create/boxMesh PhantomMesh
/score/mesh/boxSize 271.399 135.6995 888. mm
/score/mesh/nBin 254 127 222
/score/quantity/energyDeposit energyDeposit
/score/close
/score/create/boxMesh FluxBox
/score/mesh/boxSize 250. 250. 250. mm
/score/mesh/nBin 1 1 1
/score/quantity/trackLength primLen
/score/close
/eventStats/enable true
/eventStats/phantomSex male
/eventStats/phantomSection full
/eventStats/categoryFile event_categories.txt
/eventStats/checkpoints 1000,2000
/eventStats/output EventStats.tsv
/eventStats/perEventFile EventCategories.tsv
/run/beamOn {N}
/score/dumpQuantityToFile FluxBox primLen FluxLen.txt
/score/dumpQuantityToFile PhantomMesh energyDeposit PhantomMesh_Edep.txt
"""


def fail(message):
    print("FAIL:", message)
    sys.exit(1)


def rows_of(path):
    return list(csv.DictReader((l for l in open(path) if not l.startswith("#")), delimiter="\t"))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--build-dir", type=Path, default=PROJECT/"build")
    a = p.parse_args()
    build = a.build_dir.resolve()
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for name in ("ICRPdata", "data"):
            (work/name).symlink_to(build/name)
        subprocess.run([sys.executable, str(PROJECT/"scripts"/"write_event_categories.py"),
                        str(work/"event_categories.txt"), "--icrp-data-dir", str(build/"ICRPdata")],
                       check=True, capture_output=True)
        (work/"t.mac").write_text(MACRO)
        proc = subprocess.run([str(build/"ICRP110phantoms"), "t.mac"], cwd=work,
                              capture_output=True, text=True)
        if proc.returncode != 0 or "G4Exception" in proc.stdout:
            fail("la corrida falló:\n"+proc.stdout[-3000:]+proc.stderr[-3000:])

        stats = rows_of(work/"EventStats.tsv")
        header = [l for l in open(work/"EventStats.tsv") if l.startswith("# events_total")]
        if not header or int(header[0].split()[2]) != N:
            fail(f"events_total distinto de {N}")
        final = [r for r in stats if r["checkpoint"] == "-1"]
        if any(float(r["M"]) != N for r in final):
            fail("M final distinto del número de primarios")

        # S1 por órgano frente a ICRP110.out (6 cifras significativas impresas).
        out, section = {}, False
        for line in open(work/"ICRP110.out"):
            if line.startswith("OrganID"):
                section = True
            elif section and "|" in line:
                oid, rest = line.split("|", 1)
                out[int(oid)] = float(rest.split()[0])
        organs = {int(r["id"]): float(r["S1_J"]) for r in final if r["kind"] == "organ"}
        if not organs:
            fail("ningún órgano con depósito; la prueba no ejercita el scorer")
        for oid in set(organs) | {k for k, v in out.items() if v}:
            ref = out.get(oid, 0.0)
            if not math.isclose(organs.get(oid, 0.0), ref, rel_tol=1e-5, abs_tol=1e-30):
                fail(f"órgano {oid}: S1={organs.get(oid)} frente a ICRP110.out {ref}")

        cats = {r["id"]: r for r in final if r["kind"] == "category"}
        body = sum(v for k, v in organs.items() if k not in (0, 140))
        if not math.isclose(float(cats["total_body"]["S1_J"]), body, rel_tol=1e-9):
            fail("total_body no es la suma de los órganos")

        # S1/S2 por categoría desde el archivo por evento (R12).
        per = rows_of(work/"EventCategories.tsv")
        for name, r in cats.items():
            values = [float(e[name]) for e in per]
            s1, s2 = sum(values), sum(v*v for v in values)
            if not (math.isclose(s1, float(r["S1_J"]), rel_tol=1e-12, abs_tol=1e-300)
                    and math.isclose(s2, float(r["S2_J2"]), rel_tol=1e-12, abs_tol=1e-300)):
                fail(f"categoría {name}: S1/S2 no coinciden con el archivo por evento")
            s3, s4 = sum(v**3 for v in values), sum(v**4 for v in values)
            if not (math.isclose(s3, float(r["S3_J3"]), rel_tol=1e-12, abs_tol=1e-300)
                    and math.isclose(s4, float(r["S4_J4"]), rel_tol=1e-12, abs_tol=1e-300)):
                fail(f"categoría {name}: S3/S4 no coinciden con el archivo por evento")
            m = N
            den = (s2-s1*s1/m)**2
            if sum(1 for v in values if v != 0) >= 2 and den > 0:
                vov = (s4-4*s1*s3/m+6*s1*s1*s2/m**2-3*s1**4/m**3)/den-1/m
                if not math.isclose(vov, float(r["vov"]), rel_tol=1e-6):
                    fail(f"categoría {name}: VOV {r['vov']} frente a {vov}")
            elif r["vov"] != "inf":
                fail(f"categoría {name}: VOV sin varianza debería ser inf")
            nz = sum(1 for v in values if v != 0)
            if nz != int(float(r["n_nonzero"])):
                fail(f"categoría {name}: n_nonzero {r['n_nonzero']} frente a {nz}")
            # Checkpoints acumulados: eventos con id < M.
            for c in (1000, 2000):
                rc = next(x for x in stats if x["checkpoint"] == str(c) and x["kind"] == "category"
                          and x["id"] == name)
                sub = sum(float(e[name]) for e in per if int(e["event_id"]) < c)
                if not math.isclose(sub, float(rc["S1_J"]), rel_tol=1e-12, abs_tol=1e-300) or float(rc["M"]) != c:
                    fail(f"checkpoint {c} de {name} no es acumulado")

        flux = (work/"FluxLen.txt").read_text().splitlines()
        if not any("unit: mm" in l for l in flux):
            fail("T5: FluxLen.txt sin la unidad mm")
        length = float([l for l in flux if not l.startswith("#")][0].split()[3])
        if not 1.0 < length < 1e9:
            fail(f"T5: longitud de traza {length} mm fuera de rango (¿dividida por joule?)")

        ratio = check_quality_factor(work, stats, final, organs, cats, per)
    print(f"OK T4/T5 y Q(L): {len(organs)} órganos, {cats['total_body']['n_nonzero']} eventos con depósito, "
          f"H/D de cuerpo entero {ratio:.3f}")


def check_quality_factor(work, stats, final, organs, cats, per):
    """T13 (R2). Devuelve H/D de cuerpo entero."""
    header = {l.split()[1]: l.split()[2] for l in open(work/"EventStats.tsv") if l.startswith("# step_vs_mesh")}
    diff = float(header["step_vs_mesh_rel_diff"])
    if not diff < 1e-6:
        fail(f"T13: los pasos y la malla difieren en {diff} en la corrida")
    cats_q = {r["id"]: r for r in final if r["kind"] == "category_Q"}
    if set(cats_q) != set(cats):
        fail("T13: faltan filas category_Q")
    for name, r in cats.items():
        if float(cats_q[name]["S1_J"]) < float(r["S1_J"])*(1-1e-12):
            fail(f"T13: {name} con Q < 1")
        values = [float(e[name+"_Q"]) for e in per]
        if not (math.isclose(sum(values), float(cats_q[name]["S1_J"]), rel_tol=1e-12, abs_tol=1e-300)
                and math.isclose(sum(v*v for v in values), float(cats_q[name]["S2_J2"]), rel_tol=1e-12,
                                 abs_tol=1e-300)):
            fail(f"T13: {name}_Q no coincide con el archivo por evento")
        cross = sum(float(e[name])*float(e[name+"_Q"]) for e in per)
        if not (math.isclose(cross, float(cats_q[name]["S_DQ_J2"]), rel_tol=1e-12, abs_tol=1e-300)
                and r["S_DQ_J2"] == cats_q[name]["S_DQ_J2"]):
            fail(f"T13: S_DQ de {name} no es la suma de D·H por evento")
        rc = next(x for x in stats if x["checkpoint"] == "1000" and x["kind"] == "category_Q" and x["id"] == name)
        sub = sum(float(e[name+"_Q"]) for e in per if int(e["event_id"]) < 1000)
        if not math.isclose(sub, float(rc["S1_J"]), rel_tol=1e-12, abs_tol=1e-300):
            fail(f"T13: checkpoint 1000 de {name}_Q no es acumulado")

    lines = open(work/"EventStatsLET.tsv").read().splitlines()
    checks = {}
    for l in lines:
        if l.startswith("# let_check") or l.startswith("# q_check"):
            f = l.split()[2:]
            checks.update({f[i]: float(f[i+1]) for i in range(0, len(f), 2)})
    for key, pstar in (("proton_1MeV", 26.08), ("proton_10MeV", 4.567), ("proton_100MeV", 0.7289)):
        if not math.isclose(checks[key], pstar, rel_tol=0.03):
            fail(f"T13: LET {key} = {checks[key]} keV/um, PSTAR {pstar}")
    if not math.isclose(checks["alpha_40MeV"]/checks["proton_10MeV"], 4.0, rel_tol=0.03):
        fail(f"T13: LET del alfa de 40 MeV = {checks['alpha_40MeV']} no es 4 veces el del protón de 10 MeV")
    for key, q in (("L=5", 1.0), ("L=50", 13.8), ("L=400", 15.0)):
        if not math.isclose(checks[key], q, rel_tol=1e-12):
            fail(f"T13: Q({key}) = {checks[key]}, ICRP 60 da {q}")
    let_rows = list(csv.DictReader((l for l in lines if not l.startswith("#")), delimiter="\t"))
    per_organ, without_let = {}, 0.0
    for r in let_rows:
        per_organ[int(r["organ"])] = per_organ.get(int(r["organ"]), 0.0) + float(r["edep_J"])
        if math.isnan(float(r["let_lo_keV_um"])):
            without_let += float(r["edep_J"])
    total = sum(per_organ.values())
    for oid in set(per_organ) | set(organs):
        if organs.get(oid, 0.0) > 0.01*total and not math.isclose(per_organ.get(oid, 0.0), organs[oid], rel_tol=1e-3):
            fail(f"T13: el órgano {oid} recibe {per_organ.get(oid, 0.0)} J por pasos y {organs[oid]} J en la malla")
    if not without_let < 0.05*total:
        fail(f"T13: {without_let/total:.1%} de la energía sin LET")
    return float(cats_q["total_body"]["S1_J"])/float(cats["total_body"]["S1_J"])


if __name__ == "__main__":
    main()
