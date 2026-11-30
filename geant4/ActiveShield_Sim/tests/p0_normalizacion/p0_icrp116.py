#!/usr/bin/env python3
"""P0 de plan_piloto.md: dosis absorbida por unidad de fluencia en el
fantoma AM desnudo frente a ICRP 116 (irradiación isótropa, ISO).

Configuración: casco de 0.001 cm, sin bobinas ni campo, nave reducida (radio
0.6 m, semilongitud 1.0 m; esfera fuente ≈1.37 m). La ley coseno sobre la
esfera da fluencia isótropa y uniforme N/(πR²) dentro de ella (verificado,
plan_piloto.md), que es la geometría ISO de ICRP 116.

Coeficiente simulado por órgano o:
    d_o = (S1_o / M) / m_o · πR²   [Gy·cm²]  -> ×1e12 pGy·cm²
con S1_o del scorer por evento (/eventStats) y m_o la masa del órgano con la
definición de ICRP 116 (organos_p0.py). El SE sale de se_mean_J.

Nota: solo se comparan órganos que ICRP 116 tabula, con su definición
(organos_p0.py: el colon incluye la pared del recto, la médula roja se pondera
por la masa de médula activa de cada esponjosa). Las categorías propias del
proyecto (`remainder_tissues`, `total_body`) no se usan en P0.

Criterio D7 (plan_piloto.md): a >= 100 MeV/n, el IC95 del cociente
simulado/ICRP tiene que caer dentro de 1 ± tolerancia: 10% para pulmones,
colon, pared del estómago, hígado y médula roja; 30% para mama y tiroides
(decidido el 2026-10-31).
El resto de órganos y energías son descriptivos.

Referencia por defecto: referencias/icrp116_organos_iso_am.csv (material
suplementario v2 de ICRP 116, fantoma masculino, ISO).

Iones pesados (preparado el 2026-11-29; se corre solo si el equipo decide
agregar iones, plan_piloto.md, «P0 para iones pesados»): C12, Si28 y Fe56 de
300, 1000 y 10 000 MeV/n, al final de POINTS (así no cambian las semillas de
los demás). ICRP 116 no tiene iones: la referencia de su dosis absorbida es
DDCC (referencias/ddcc_phits_iso_am.csv), con la tolerancia candidata
organos_p0.ION_TOLERANCE. `run` sin --points no los corre: se piden por
nombre (--points C12_300 Fe56_1000 ...), con su propio --events.

Validación de Q(L) (P0b, fijada el 2026-11-26): si las corridas tienen filas
category_Q (binario del 2026-11-26 o posterior), `analyze` compara además el Q
medio de cada órgano, Q = H/D, con el de DDCC (PHITS,
referencias/ddcc_phits_iso_am.csv), con el criterio de
organos_p0.Q_TOLERANCE. Salida: p0_q_resumen.csv.

Uso:
    python3 p0_icrp116.py run --out-dir DIR --events 3000000 [--seeds 1] [--points proton_1000 ...]
    python3 p0_icrp116.py analyze --out-dir DIR
"""
import argparse
import csv
import math
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent.parent
sys.path.insert(0, str(HERE))
import organos_p0  # noqa: E402  (agrega scripts/ a sys.path)
import especies  # noqa: E402
import procedencia  # noqa: E402
BASE_SEED = 20261001_50  # solo P0
MAX_SEEDS = 50  # semillas por punto: así P0 queda bajo 2026150166, lejos del bloque de P3 (T8)
SHIP_RADIUS_M, SHIP_HALF_LENGTH_M, HULL_CM = 0.6, 1.0, 0.001
SOURCE_R_CM = math.hypot(SHIP_RADIUS_M*100, SHIP_HALF_LENGTH_M*100)+HULL_CM+20.0
# Candidatos (plan_piloto.md, P0: 4–6 energías entre 100 MeV/n y 10 GeV/n);
# se fijan con D7 antes de correr.
POINTS = [("proton", e) for e in (100.0, 300.0, 1000.0, 3000.0, 10000.0)] + \
         [("alpha", e) for e in (100.0, 1000.0, 10000.0)]
# Iones (ver el docstring): al final, para no cambiar el índice de los puntos de arriba.
ION_POINTS = [(ion, e) for ion in ("C12", "Si28", "Fe56") for e in (300.0, 1000.0, 10000.0)]
POINTS += ION_POINTS
SPECIES = {"proton": "GCR_H", "alpha": "GCR_He", **{ion: especies.IONS[ion]["species"] for ion, _ in ION_POINTS}}


def seeds(i, s):
    """Semillas de la corrida s del punto i: 150-165 de cada millar desde 2026100000 (T8)."""
    if not 0 <= s < MAX_SEEDS:
        raise ValueError(f"hasta {MAX_SEEDS} semillas por punto")
    seed1 = BASE_SEED+1000*s+2*i
    return seed1, seed1+1

MACRO = """\
/phantom/setPhantomSex male
/phantom/setScoreWriterSex male
/phantom/setPhantomSection full
/phantom/setScoreWriterSection full
/spacecraft/shipRadius {ship_r} m
/spacecraft/shipHalfLength {ship_l} m
/spacecraft/hullThickness {hull} cm
/run/numberOfThreads {threads}
/run/initialize
/random/setSeeds {seed1} {seed2}
/run/printProgress {progress}
/gun/species {species}
/gun/phase min
/gun/angularDistribution cosine
/gun/fixedEnergyMeV {energy}
/score/create/boxMesh PhantomMesh
/score/mesh/boxSize 271.399 135.6995 888. mm
/score/mesh/nBin 254 127 222
/score/quantity/energyDeposit energyDeposit
/score/close
/eventStats/enable true
/eventStats/phantomSex male
/eventStats/phantomSection full
/eventStats/categoryFile {categories}
/eventStats/output EventStats.tsv
/run/beamOn {events}
"""


def run(a):
    build = a.build_dir.resolve()
    a.out_dir.mkdir(parents=True, exist_ok=True)
    categories = a.out_dir/"organos_p0.txt"
    organos_p0.write(categories, build/"ICRPdata")
    names = [f"{particle}_{energy:g}" for particle, energy in POINTS]
    unknown = set(a.points or []) - set(names)
    if unknown:
        raise SystemExit(f"Puntos desconocidos: {sorted(unknown)}; válidos: {names}")
    if not 1 <= a.seeds <= MAX_SEEDS:
        raise SystemExit(f"--seeds entre 1 y {MAX_SEEDS}")
    for i, (particle, energy) in enumerate(POINTS):
        chosen = names[i] in a.points if a.points else (particle, energy) not in ION_POINTS  # iones, solo a pedido
        if not chosen:
            continue  # la semilla depende de i, no del filtro: repartir puntos no las cambia
        for s in range(a.seeds):
            work = a.out_dir/f"{particle}_{energy:g}"/f"seed_{s}"
            if (work/"EventStats.tsv").is_file():
                continue
            work.mkdir(parents=True, exist_ok=True)
            for name in ("ICRPdata", "data"):
                if not (work/name).exists():
                    (work/name).symlink_to(build/name)
            seed1, _ = seeds(i, s)
            (work/"run.mac").write_text(MACRO.format(
                ship_r=SHIP_RADIUS_M, ship_l=SHIP_HALF_LENGTH_M, hull=HULL_CM, threads=a.threads,
                seed1=seed1, seed2=seed1+1, progress=max(a.events//4, 1), species=SPECIES[particle],
                energy=energy, categories=categories, events=a.events))
            with open(work/"run.log", "w") as log:
                subprocess.run([str(build/"ICRP110phantoms"), "run.mac"], cwd=work, stdout=log,
                               stderr=subprocess.STDOUT, check=True)
            procedencia.write(work, build/"ICRP110phantoms", {"macro": work/"run.mac", "categorias": categories})
            print(f"{particle} {energy:g} MeV/n semilla {s}: listo", flush=True)


def mean_quality_factor(d, h):
    """Q medio de una categoría en una corrida, S1_H/S1_D, y su SE por el método
    delta con la covarianza por evento (S_DQ_J2). d y h: filas category y
    category_Q de EventStats.tsv."""
    m = float(d["M"])
    s1d, s2d, s1h, s2h, sdh = (float(x) for x in (d["S1_J"], d["S2_J2"], h["S1_J"], h["S2_J2"], h["S_DQ_J2"]))
    q = s1h/s1d
    var_d, var_h = (s2d-s1d*s1d/m)/(m-1), (s2h-s1h*s1h/m)/(m-1)
    cov = (sdh-s1d*s1h/m)/(m-1)
    return q, math.sqrt(max(var_h-2*q*cov+q*q*var_d, 0.0)/m)/(s1d/m)


def verdict_of(lo, hi, tol, reliable):
    if tol is None:
        return "descriptivo"
    if not reliable:
        return "SE_no_confiable"
    return "dentro" if (lo >= 1-tol and hi <= 1+tol) else ("fuera" if (hi < 1-tol or lo > 1+tol) else "inconcluso")


def analyze_q(a, pairs, masses, area):
    """Validación de Q(L): Q medio simulado frente al de DDCC (ver el docstring)."""
    ddcc = {(r["particula"], float(r["energia_mev_por_nucleon"]), r["organo_icrp"]):
            (float(r["D_pGy_cm2"]), float(r["H_QL_pSv_cm2"]))
            for r in csv.DictReader(l for l in open(a.ddcc) if not l.startswith("#"))}
    rows = []
    for (particle, energy, seed, organ), (d, h) in sorted(pairs.items()):
        ref_d, ref_h = ddcc.get((particle, energy, organ), (0.0, 0.0))
        if float(d["S1_J"]) <= 0 or ref_d <= 0:
            continue
        q, se = mean_quality_factor(d, h)
        q_ref = ref_h/ref_d
        lo, hi = (q-1.96*se)/q_ref, (q+1.96*se)/q_ref
        tol = organos_p0.Q_TOLERANCE.get(organ) if energy >= organos_p0.MIN_ENERGY_PRIMARY else None
        reliable = all(r["vov"] != "inf" and float(r["vov"]) < 0.1 for r in (d, h))
        h_sim = float(h["mean_J"])/masses[organ]*area*1e12
        se_h = float(h["se_mean_J"])/masses[organ]*area*1e12
        rows.append({"particula": particle, "energia_mev_por_nucleon": energy, "semilla": seed,
                     "organo_icrp": organ, "Q_sim": q, "se_Q_sim": se, "Q_ddcc": q_ref, "cociente_Q": q/q_ref,
                     "ic95_lo": lo, "ic95_hi": hi, "tolerancia": tol if tol else "",
                     "veredicto": verdict_of(lo, hi, tol, reliable), "vov_D": d["vov"], "vov_H": h["vov"],
                     "H_sim_pSv_cm2": h_sim, "se_H_pSv_cm2": se_h, "H_ddcc_pSv_cm2": ref_h,
                     "cociente_H_descriptivo": h_sim/ref_h if ref_h > 0 else ""})
    out = a.out_dir/"p0_q_resumen.csv"
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        if r["tolerancia"]:
            print(f"Q(L) {r['particula']:6s} {r['energia_mev_por_nucleon']:>8g} {r['organo_icrp']:9s} "
                  f"Q={r['Q_sim']:.3f} DDCC={r['Q_ddcc']:.3f} cociente={r['cociente_Q']:.3f} "
                  f"[{r['ic95_lo']:.3f},{r['ic95_hi']:.3f}] tol=±{r['tolerancia']:.0%} -> {r['veredicto']}")
    print(f"{len(rows)} filas de Q(L) -> {out}")


def analyze(a):
    if not a.sin_procedencia:
        procedencia.require(a.out_dir)  # T9: una sola versión de la simulación
    masses = {r["categoria"]: float(r["masa_kg"])
              for r in csv.DictReader(open(a.out_dir/"organos_p0.masses.tsv"), delimiter="\t")}
    reference = {}
    for r in csv.DictReader(l for l in open(a.reference) if not l.startswith("#")):
        reference[(r["particula"], float(r["energia_mev_por_nucleon"]), r["organo_icrp"])] = float(r["coef_pGy_cm2"])
    # Iones: ICRP 116 no los tiene; la referencia de la dosis absorbida es DDCC.
    for r in csv.DictReader(l for l in open(a.ddcc) if not l.startswith("#")):
        if r["particula"] in especies.IONS:
            reference[(r["particula"], float(r["energia_mev_por_nucleon"]), r["organo_icrp"])] = float(r["D_pGy_cm2"])
    area = math.pi*SOURCE_R_CM**2
    rows, pairs, dose_rows = [], {}, {}
    for particle, energy in POINTS:
        for stats in sorted((a.out_dir/f"{particle}_{energy:g}").glob("seed_*/EventStats.tsv")):
            # Los binarios anteriores a PHYSLIST no imprimen la lista: usaban Shielding.
            used = re.search(r"Physics list: (\S+)", (stats.parent/"run.log").read_text())
            physics_list = used[1] if used else "Shielding"
            lines = (l for l in open(stats) if not l.startswith("#"))
            for r in csv.DictReader(lines, delimiter="\t"):
                if r["checkpoint"] != "-1":
                    continue
                key = (particle, energy, stats.parent.name, r["id"])
                if r["kind"] == "category_Q" and "S_DQ_J2" in r and key in dose_rows:
                    pairs[key] = (dose_rows[key], r)  # las filas _Q vienen después de las de dosis
                if r["kind"] != "category":
                    continue
                dose_rows[key] = r
                organ = r["id"]
                d = float(r["mean_J"])/masses[organ]*area*1e12
                se = float(r["se_mean_J"])/masses[organ]*area*1e12
                ref = reference.get((particle, energy, organ))
                ion = particle in especies.IONS
                tolerances = organos_p0.ION_TOLERANCE if ion else organos_p0.TOLERANCE
                tol = tolerances.get(organ) if energy >= organos_p0.MIN_ENERGY_PRIMARY else None
                lo = (d-1.96*se)/ref if ref else None
                hi = (d+1.96*se)/ref if ref else None
                reliable = r["vov"] != "inf" and float(r["vov"]) < 0.1
                verdict = verdict_of(lo, hi, tol if ref else None, reliable)
                rows.append({"particula": particle, "energia_mev_por_nucleon": energy,
                             "semilla": stats.parent.name, "organo_icrp": organ,
                             "coef_sim_pGy_cm2": d, "se_pGy_cm2": se,
                             "eventos_con_deposito": r["n_nonzero"], "vov": r["vov"],
                             "coef_icrp116_pGy_cm2": ref if ref else "",
                             "referencia": ("DDCC" if ion else "ICRP 116") if ref else "",
                             "cociente": d/ref if ref else "", "ic95_lo": lo if ref else "",
                             "ic95_hi": hi if ref else "", "tolerancia": tol if tol else "",
                             "veredicto": verdict, "lista_fisica": physics_list})
    if not rows:
        raise SystemExit("Sin corridas en --out-dir")
    lists = {r["lista_fisica"] for r in rows}
    if len(lists) != 1:
        raise SystemExit(f"--out-dir mezcla listas de física: {sorted(lists)}")
    out = a.out_dir/"p0_resumen.csv"
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        if r["tolerancia"]:
            print(f"{r['particula']:6s} {r['energia_mev_por_nucleon']:>8g} {r['organo_icrp']:9s} "
                  f"cociente={r['cociente']:.3f} [{r['ic95_lo']:.3f},{r['ic95_hi']:.3f}] "
                  f"tol=±{r['tolerancia']:.0%} vov={float(r['vov']):.3f} -> {r['veredicto']}")
    print(f"{len(rows)} filas ({lists.pop()}) -> {out}")
    if pairs:
        analyze_q(a, pairs, masses, area)
    else:
        print("Sin filas category_Q (binario anterior al 2026-11-26): no se valida Q(L)")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--out-dir", type=Path, required=True)
    r.add_argument("--build-dir", type=Path, default=PROJECT/"build")
    r.add_argument("--events", type=int, required=True)
    r.add_argument("--seeds", type=int, default=1)
    r.add_argument("--threads", type=int, default=4)
    r.add_argument("--points", nargs="+", metavar="PARTICULA_ENERGIA",
                   help="solo estos puntos (p. ej. proton_1000 alpha_100), para repartirlos entre PCs; "
                        "los iones (C12_300 ... Fe56_10000) solo así")
    s = sub.add_parser("analyze")
    s.add_argument("--out-dir", type=Path, required=True)
    s.add_argument("--sin-procedencia", action="store_true",
                   help="no revisar la procedencia (T9): solo para corridas anteriores al 2026-11-26")
    s.add_argument("--reference", type=Path, default=HERE/"referencias"/"icrp116_organos_iso_am.csv")
    s.add_argument("--ddcc", type=Path, default=HERE/"referencias"/"ddcc_phits_iso_am.csv",
                   help="referencia de la validación de Q(L)")
    a = p.parse_args()
    run(a) if a.cmd == "run" else analyze(a)


if __name__ == "__main__":
    main()
