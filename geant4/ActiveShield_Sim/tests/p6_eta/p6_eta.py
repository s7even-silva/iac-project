#!/usr/bin/env python3
"""P6 de plan_piloto.md: precisión de η = 1 − D1/D0 (escudo frente a control)
con números aleatorios comunes (CRN) y sin ellos. Diseño y criterio fijados el
2026-11-26, antes de correr; δ_η y D4 salen de scripts/design_parameters.py.

Casos exigentes, en x = 0 y con los dos sexos (E = (E_AM + E_AF)/2):
  - GCR_He mínimo: η chico y colas pesadas con Q(L);
  - SEP_p máximo: η grande, con la dosis cerca del corte del casco.
Endpoint: la dosis equivalente efectiva E con Q(L) (categoría E, columna E_Q
del archivo por evento), plegada con los pesos de la curva de respuesta
(scripts/posproceso.py) sobre la grilla del caso (la de P4; mientras tanto,
la candidata de especies.GRID, recortada al espectro del caso).

Primarios por punto (plan): los de la asignación de plan_barrido.md,
sección 6, con un solo caso: M_j ∝ w_j·s_j/√c_j, con s_j² = σ1_j² + r²·σ0_j²
(σ y c de P3; r = D1/D0), escalados para que el IC95 de η tenga semiancho
δ_η/2 con los dos sexos sin contar la covarianza de CRN (conservador), por
1.25, y nunca bajo el M_min confirmado de P3. Los puntos que P3 marcó «sin
depósito» entran con R = 0 (sus colas las acota P4).

Corridas por caso, sexo y punto: escudo y control con la misma semilla (CRN)
y otro control con otra semilla (independiente). Cada una se puede partir
entre PCs (--parts N --part K, misma semilla por parte en escudo y control
CRN); los eventos se alinean por (parte, event_id).

Criterio: con CRN, el IC de Fieller de η (posproceso.eta) acotado y con
semiancho H_η,95 ≤ δ_η/2 en los dos casos, y todas las corridas pasan D4 en
E. Se reportan además el η sin CRN, la correlación entre escudo y control y
cuánto reduce la varianza la CRN.

Semillas, solo de P6: 2026400000 + 50000·(2·caso + sexo) + 2000·(parte-1) +
20·punto + 2·modo, con punto el índice en especies.GRID y modo 0 (escudo y
control CRN) o 1 (control independiente).

Uso, desde geant4/ActiveShield_Sim con geant4_env activado:
    python3 tests/p6_eta/p6_eta.py plan --out-dir DIR --p3 P3/p3_resumen.json
    python3 tests/p6_eta/p6_eta.py run --out-dir DIR --field-map MAPA --case GCR_He_min --sex male \\
        [--points 1000 3000] [--parts 4 --part 1]
    python3 tests/p6_eta/p6_eta.py analyze --out-dir DIR
"""
import argparse
import json
import math
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent.parent
sys.path.insert(0, str(PROJECT/"scripts"))
import corrida_v2 as corrida  # noqa: E402
import procedencia  # noqa: E402
import design_parameters as dp  # noqa: E402
import especies  # noqa: E402
import posproceso  # noqa: E402

CASES = {"GCR_He_min": ("GCR_He", "min"), "SEP_p_max": ("SEP_p", "max")}
SEXES = ("male", "female")
RUNS = {"escudo": (1.0, 0), "control_crn": (0.0, 0), "control_ind": (0.0, 1)}  # fieldScale, modo de semilla
ENDPOINT = "E"
SEED_BASE = 2026400000


def case_grid(case, grid=None):
    """(partícula, energías de la grilla dentro del espectro, sus índices en especies.GRID, pesos con
    πR² = 1). Una grilla de P4 solo puede tener puntos de especies.GRID (que fijan las semillas)."""
    particle, energies, fluxes, _ = especies.spectrum(*CASES[case])
    points = sorted(e for e in (grid or especies.GRID)[particle] if energies[0] <= e <= energies[-1])
    return (particle, points, [especies.GRID[particle].index(e) for e in points],
            posproceso.hat_weights(points, energies, fluxes, 1.0))


def seeds(case, sex, part, point_index, mode):
    if part > 25:
        raise ValueError("hasta 25 partes por corrida")
    s = (SEED_BASE+50000*(2*list(CASES).index(case)+SEXES.index(sex))+2000*(part-1)+20*point_index+2*mode)
    return s, s+1


def plan(a):
    p3 = json.loads(Path(a.p3).read_text())
    grid = json.loads(Path(a.grid).read_text()) if a.grid else None
    report, hours = {}, 0.0
    for case in CASES:
        particle, points, _, weights = case_grid(case, grid)
        info = [p3[particle].get(f"{e:g}", {}) for e in points]
        if any(i.get("status") not in ("confirmado", "sin depósito") for i in info):
            sys.exit(f"{case}: P3 no tiene todos los puntos confirmados")
        mean = lambda i, c: i.get("by_config", {}).get(c, {}).get("mean_E_Q", 0.0)  # noqa: E731
        sigma = lambda i, c: i.get("by_config", {}).get(c, {}).get("sigma_E_Q", 0.0)  # noqa: E731
        cost = lambda i, c: i.get("by_config", {}).get(c, {}).get("core_seconds_per_event", 1.0)  # noqa: E731
        d1 = sum(w*mean(i, "escudo_x0") for w, i in zip(weights, info))
        d0 = sum(w*mean(i, "control_x0") for w, i in zip(weights, info))
        r = d1/d0
        spread = [math.hypot(sigma(i, "escudo_x0"), r*sigma(i, "control_x0")) for i in info]
        c = [cost(i, "escudo_x0")+2*cost(i, "control_x0") for i in info]  # escudo y dos controles
        # Con los dos sexos la varianza de E se divide por 2: cada sexo apunta al doble.
        target = 2*(d0*(dp.DELTA_ETA/2)/1.96)**2
        events = posproceso.allocate(weights, spread, c, target, [i.get("M_min", 0) for i in info])
        report[case] = {"particle": particle, "grid": {particle: points}, "eta_expected": 1-r,
                        "events": {f"{e:g}": m for e, m in zip(points, events)}}
        hours += 2*sum(m*cc for m, cc in zip(events, c))/3600
    (Path(a.out_dir)/"p6_plan.json").write_text(json.dumps(report, indent=2)+"\n")
    print(json.dumps(report, indent=2))
    print(f"Total: ~{hours:.0f} horas-núcleo (~{hours/24:.0f} horas de una PC de 24 hilos)")


def run(a):
    plan_ = json.loads((Path(a.out_dir)/"p6_plan.json").read_text())[a.case]
    particle, points, indices, _ = case_grid(a.case, plan_.get("grid"))
    categories = corrida.categories_file(a.out_dir, a.build_dir, a.sex)
    for energy, index in zip(points, indices):
        events = plan_["events"][f"{energy:g}"]
        if not events or (a.points and energy not in a.points):
            continue
        for name, (scale, mode) in RUNS.items():
            work = Path(a.out_dir)/a.case/a.sex/f"{energy:g}"/name/f"parte_{a.part}_de_{a.parts}"
            corrida.run(work, a.build_dir, species=especies.PARTICLES[particle]["species"], phase="min",
                        energy=energy, x=0.0, field_map=a.field_map, field_scale=scale, sex=a.sex,
                        radius=a.radius, seeds=seeds(a.case, a.sex, a.part, index, mode),
                        events=math.ceil(events/a.parts), threads=a.threads, categories=categories, per_event=True)
        print(f"{a.case} {a.sex} {energy:g}: listo", flush=True)


def events_by_part(works):
    """(N total, {(parte, event_id): E_Q}) de las partes de una corrida."""
    n, values = 0, {}
    for w in works:
        m, v = corrida.per_event(w, ENDPOINT+"_Q")
        n += m
        part = w.name
        values.update({(part, eid): x for eid, x in v.items()})
    return n, values


def point_pair(point_dir):
    """(CRN, independiente, todas pasan D4) de un punto, o None si falta alguna corrida."""
    works = {name: sorted((point_dir/name).glob("parte_*_de_*")) for name in RUNS}
    if any(not w or not all((x/"EventStats.tsv").is_file() for x in w) for w in works.values()):
        return None
    d4 = all(posproceso.passes_d4(posproceso.merge_rows([corrida.rows(x)[(-1, "category_Q", ENDPOINT)] for x in w]))
             for w in works.values())
    n, shield = events_by_part(works["escudo"])
    crn = posproceso.crn_point(shield, events_by_part(works["control_crn"])[1], n)
    ind = posproceso.crn_point(shield, events_by_part(works["control_ind"])[1], n)
    return crn, (*ind[:4], 0.0), d4  # con semillas distintas la covarianza es 0 por diseño


def analyze_case(out_dir, case, plan_):
    """η con y sin CRN de un caso, con los dos sexos, o None si falta algún punto."""
    particle, points, _, weights = case_grid(case, plan_.get("grid"))
    folded, d4 = {"crn": [], "ind": []}, True
    for sex in SEXES:
        pairs = {"crn": [], "ind": []}
        for energy in points:
            if not plan_["events"][f"{energy:g}"]:
                pairs["crn"].append((0.0,)*5)
                pairs["ind"].append((0.0,)*5)
                continue
            got = point_pair(Path(out_dir)/case/sex/f"{energy:g}")
            if got is None:
                return None
            pairs["crn"].append(got[0])
            pairs["ind"].append(got[1])
            d4 = d4 and got[2]
        for mode in pairs:
            folded[mode].append(posproceso.fold_pair(weights, pairs[mode]))
    result = {"d4": d4}
    for mode, (male, female) in folded.items():
        both = posproceso.both_sexes(male, female)
        value, se, interval = posproceso.eta(*both)
        result[mode] = {"eta": value, "se": se, "ci95": interval,
                        "half_width": (interval[1]-interval[0])/2 if interval else None,
                        "correlation": both[4]/math.sqrt(both[2]*both[3]) if both[2] > 0 and both[3] > 0 else None}
    crn = result["crn"]
    result["variance_ratio_ind_over_crn"] = (result["ind"]["se"]/crn["se"])**2 if crn["se"] > 0 else None
    result["approved"] = bool(d4 and crn["ci95"] and crn["half_width"] <= dp.DELTA_ETA/2)
    return result


def analyze(a):
    procedencia.require(a.out_dir)  # T9: una sola versión de la simulación
    plan_ = json.loads((Path(a.out_dir)/"p6_plan.json").read_text())
    summary = {case: analyze_case(a.out_dir, case, plan_[case]) for case in CASES}
    for case, r in summary.items():
        if r is None:
            print(f"{case}: incompleto")
            continue
        c, i = r["crn"], r["ind"]
        print(f"{case}: η = {c['eta']:.4f}, H95 con CRN = {c['half_width']}, sin CRN = {i['half_width']} "
              f"(varianza ×{r['variance_ratio_ind_over_crn']}); correlación {c['correlation']}; D4 {r['d4']} "
              f"-> {'aprueba' if r['approved'] else 'no aprueba'}")
    (Path(a.out_dir)/"p6_resumen.json").write_text(json.dumps(summary, indent=2)+"\n")
    approved = all(r and r["approved"] for r in summary.values())
    print(f"P6 {'aprueba' if approved else 'no aprueba'} (δ_η/2 = {dp.DELTA_ETA/2})")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("plan")
    s.add_argument("--out-dir", type=Path, required=True)
    s.add_argument("--p3", type=Path, required=True, help="p3_resumen.json")
    s.add_argument("--grid", type=Path, help="grilla final de P4 ({partícula: [energías]})")
    s = sub.add_parser("run")
    s.add_argument("--out-dir", type=Path, required=True)
    s.add_argument("--field-map", type=Path, required=True)
    s.add_argument("--case", choices=list(CASES), required=True)
    s.add_argument("--sex", choices=SEXES, required=True)
    s.add_argument("--build-dir", type=Path, default=PROJECT/"build")
    s.add_argument("--radius", type=float, default=16.0)
    s.add_argument("--threads", type=int, default=os.cpu_count())
    s.add_argument("--points", type=float, nargs="+")
    s.add_argument("--parts", type=int, default=1)
    s.add_argument("--part", type=int, default=1)
    s = sub.add_parser("analyze")
    s.add_argument("--out-dir", type=Path, required=True)
    a = p.parse_args()
    if a.cmd == "plan":
        a.out_dir.mkdir(parents=True, exist_ok=True)
    {"plan": plan, "run": run, "analyze": analyze}[a.cmd](a)


if __name__ == "__main__":
    main()
