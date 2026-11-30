#!/usr/bin/env python3
"""P4 de plan_piloto.md: ¿la curva de respuesta con la grilla candidata da la
dosis de cada caso? Diseño y criterio fijados el 2026-11-26, antes de correr;
B y D4 salen de scripts/design_parameters.py y la grilla de especies.GRID.

Para cada uno de los 6 casos (partícula, espectro), en tres configuraciones
(escudo en x = 0, escudo en x = 4 m y control en x = 0, las de P3), con la
dosis equivalente efectiva E con Q(L) del fantoma AM:
  - curva: D_curva = Σ_j w_j·R_j, con los pesos de las funciones base en
    ln E (posproceso.hat_weights) sobre la grilla de la partícula recortada
    al espectro del caso, y R_j de todas las corridas de P3 en ese punto y
    configuración, más las corridas extra de P4;
  - referencia: muestreo estratificado del espectro del caso (R8,
    /gun/energyRangeMeV), sin error de cuadratura: D_ref = Σ_k W_k·R̄_k, con
    W_k = ∫_k Φ y los estratos de STRATA dentro de la grilla.
Métrica: ε = (D_curva − D_ref)/D0, con D0 la dosis de referencia del control
en x = 0 del mismo caso (la escala de B, como en P1). Las dos estimaciones
son independientes: SE(ε)² = (Var D_curva + Var D_ref)/D0².

Criterio: el IC95 de ε dentro de ±B en los 6 casos y las 3 configuraciones;
si una corrida no pasa D4 en E, esa comparación no concluye. B_SECONDARY se
reporta y no decide. Además se reportan, sin decidir:
  - las colas fuera de la grilla, acotadas por W_abajo·R_1 + W_arriba·2·R_J
    (supuestos: R crece con la energía bajo el primer punto y no más que se
    duplica sobre el último); si pasan de B/4 de D0, hay que ampliar la grilla;
  - dónde refinar: cuánto cambia D_curva al quitar cada punto interior (la
    comparación de la grilla con una más gruesa, ponderada por Φ).
Si un caso falla, se agregan puntos (al final de especies.GRID) donde más
cambia D_curva, y la grilla nueva se confirma con una referencia nueva, con
otras semillas: no se valida con los datos que sirvieron para elegirla.

Primarios (plan): SE(D_curva) y SE(D_ref) ≤ B/(4·√2) de D0 cada uno, así que
SE(ε) ≤ B/4 (como en P1: 96% de aprobar si la grilla es exacta), por 1.25.
En cada lado, la asignación de plan_barrido.md, sección 6 (M ∝ w·σ/√c), con
σ y c de P3 (en un estrato, los peores de sus puntos) y nunca bajo el M_min
de P3. Los puntos que comparten casos (protones de GCR y SEP) toman el mayor.

Semillas, solo de P4 (hasta 20 partes por corrida): referencia 2026300000 +
10000·caso + 2000·config + 100·(parte-1) + 10·estrato; puntos extra
2026360000 + 10000·partícula + 2000·config + 100·(parte-1) + 4·punto, con
punto el índice en especies.GRID.

Uso, desde geant4/ActiveShield_Sim con geant4_env activado:
    python3 tests/p4_grilla/p4_grilla.py plan --out-dir DIR --p3-dir P3
    python3 tests/p4_grilla/p4_grilla.py referencia --out-dir DIR --field-map MAPA --case GCR_H_min \\
        --config escudo_x0 [--parts 4 --part 1]
    python3 tests/p4_grilla/p4_grilla.py puntos --out-dir DIR --field-map MAPA --particle proton \\
        --config escudo_x0 [--parts 4 --part 1]
    python3 tests/p4_grilla/p4_grilla.py analyze --out-dir DIR --p3-dir P3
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

CASES = {f"{s}_{p}": (s, p) for s, p in sorted(especies.CASES)}
CONFIGS = {"escudo_x0": (0.0, 1.0), "escudo_x4": (4.0, 1.0), "control_x0": (0.0, 0.0)}
STRATA = {"proton": [30, 65, 100, 200, 500, 2000, 10000, 100000], "alpha": [30, 65, 100, 300, 1000, 10000, 100000]}
TAU = dp.B/(4*math.sqrt(2))
ENDPOINT = (-1, "category_Q", "E")
SEED_BASE = 2026300000


def seeds(kind, index, config, part, sub):
    """kind 'referencia': index = caso, sub = estrato; kind 'puntos': index = partícula, sub = punto."""
    if part > 20:
        raise ValueError("hasta 20 partes por corrida")
    base = SEED_BASE if kind == "referencia" else SEED_BASE+60000
    s = base+10000*index+2000*list(CONFIGS).index(config)+100*(part-1)+(10 if kind == "referencia" else 4)*sub
    return s, s+1


def case_setup(case):
    """(partícula, grilla del caso, pesos de la curva, bordes de los estratos, pesos de los estratos, espectro)."""
    particle, energies, fluxes, _ = especies.spectrum(*CASES[case])
    grid = sorted(e for e in especies.GRID[particle] if energies[0] <= e <= energies[-1])
    edges = [grid[0]]+[s for s in STRATA[particle] if grid[0] < s < grid[-1]]+[grid[-1]]
    return (particle, grid, posproceso.hat_weights(grid, energies, fluxes, 1.0), edges,
            posproceso.bin_weights(edges, energies, fluxes, 1.0), (energies, fluxes))


def p3_runs(p3_dir, particle, energy, config):
    """Las corridas de P3 de un punto y configuración (exploración solo en escudo_x0)."""
    point = Path(p3_dir)/f"{particle}_{energy:g}"
    runs = sorted(point.glob(f"confirmar_{config}_r*"))
    if config == "escudo_x0":
        runs += sorted(point.glob("explorar_r*"))
    return [r for r in runs if (r/"EventStats.tsv").is_file()]


def pooled_point(p3_dir, out_dir, particle, energy, config):
    """La fila de E de todas las corridas del punto (P3 y extra de P4), sumadas; None si no hay."""
    extra = sorted((Path(out_dir)/"puntos"/f"{particle}_{energy:g}"/config).glob("parte_*_de_*"))
    runs = p3_runs(p3_dir, particle, energy, config)+[r for r in extra if (r/"EventStats.tsv").is_file()]
    return posproceso.merge_rows([corrida.rows(r)[ENDPOINT] for r in runs]) if runs else None


def stratum_row(out_dir, case, config, k):
    """La fila de E de las partes de un estrato, sumadas; None si no hay."""
    works = sorted((Path(out_dir)/"referencia"/case/config/f"estrato_{k}").glob("parte_*_de_*"))
    works = [w for w in works if (w/"EventStats.tsv").is_file()]
    return posproceso.merge_rows([corrida.rows(w)[ENDPOINT] for w in works]) if works else None


def plan(a):
    p3 = json.loads((Path(a.p3_dir)/"p3_resumen.json").read_text())
    points, reference, hours = {}, {}, 0.0
    for case in CASES:
        particle, grid, weights, edges, strata_w, _ = case_setup(case)
        info = [p3[particle][f"{e:g}"] for e in grid]
        get = lambda i, c, k, default=0.0: i.get("by_config", {}).get(c, {}).get(k, default)  # noqa: E731
        d0 = sum(w*get(i, "control_x0", "mean_E_Q") for w, i in zip(weights, info))
        target = (TAU*d0)**2
        for config in CONFIGS:
            sigma = [get(i, config, "sigma_E_Q") for i in info]
            cost = [get(i, config, "core_seconds_per_event", 1.0) for i in info]
            need = posproceso.allocate(weights, sigma, cost, target, [i.get("M_min", 0) for i in info])
            for e, m in zip(grid, need):
                have = sum(float(corrida.rows(r)[ENDPOINT]["M"]) for r in p3_runs(a.p3_dir, particle, e, config))
                slot = points.setdefault(particle, {}).setdefault(f"{e:g}", {})
                slot[config] = max(slot.get(config, 0), max(0, m-int(have)))
            # Estratos: los peores σ, c y M_min de sus puntos.
            inside = [[j for j, e in enumerate(grid) if lo <= e <= hi] for lo, hi in zip(edges, edges[1:])]
            n = posproceso.allocate(strata_w, [max(sigma[j] for j in s) for s in inside],
                                    [max(cost[j] for j in s) for s in inside], target,
                                    [max(info[j].get("M_min", 0) for j in s) for s in inside])
            reference.setdefault(case, {})[config] = [[lo, hi, m] for lo, hi, m in zip(edges, edges[1:], n)]
            hours += sum(m*max(cost[j] for j in s) for m, s in zip(n, inside))/3600
    for particle, by_point in points.items():
        for e, by_config in by_point.items():
            info = p3[particle][e]
            hours += sum(m*info.get("by_config", {}).get(c, {}).get("core_seconds_per_event", 0.0)
                         for c, m in by_config.items())/3600
    report = {"puntos": points, "referencia": reference}
    (Path(a.out_dir)/"p4_plan.json").write_text(json.dumps(report, indent=2)+"\n")
    print(f"Plan -> {Path(a.out_dir)/'p4_plan.json'}: ~{hours:.0f} horas-núcleo "
          f"(~{hours/24:.0f} horas de una PC de 24 hilos)")


def referencia(a):
    strata = json.loads((Path(a.out_dir)/"p4_plan.json").read_text())["referencia"][a.case][a.config]
    species, phase = CASES[a.case]
    x, scale = CONFIGS[a.config]
    for k, (lo, hi, events) in enumerate(strata):
        if a.strata and k not in a.strata or not events:
            continue
        work = Path(a.out_dir)/"referencia"/a.case/a.config/f"estrato_{k}"/f"parte_{a.part}_de_{a.parts}"
        corrida.run(work, a.build_dir, species=species, phase=phase, energy=(lo, hi), x=x, field_map=a.field_map,
                    field_scale=scale, sex="male", radius=a.radius,
                    seeds=seeds("referencia", list(CASES).index(a.case), a.config, a.part, k),
                    events=math.ceil(events/a.parts), threads=a.threads,
                    categories=corrida.categories_file(a.out_dir, a.build_dir, "male"))
        print(f"{a.case} {a.config} estrato {k} [{lo}, {hi}]: listo", flush=True)


def puntos(a):
    extra = json.loads((Path(a.out_dir)/"p4_plan.json").read_text())["puntos"].get(a.particle, {})
    x, scale = CONFIGS[a.config]
    for index, energy in enumerate(especies.GRID[a.particle]):
        events = extra.get(f"{energy:g}", {}).get(a.config, 0)
        if not events or (a.points and energy not in a.points):
            continue
        work = Path(a.out_dir)/"puntos"/f"{a.particle}_{energy:g}"/a.config/f"parte_{a.part}_de_{a.parts}"
        corrida.run(work, a.build_dir, species=especies.PARTICLES[a.particle]["species"], phase="min", energy=energy,
                    x=x, field_map=a.field_map, field_scale=scale, sex="male", radius=a.radius,
                    seeds=seeds("puntos", list(especies.GRID).index(a.particle), a.config, a.part, index),
                    events=math.ceil(events/a.parts), threads=a.threads,
                    categories=corrida.categories_file(a.out_dir, a.build_dir, "male"))
        print(f"{a.particle} {energy:g} {a.config}: listo", flush=True)


def compare(weights, curve, strata_w, reference, d0):
    """ε = (D_curva − D_ref)/D0 con su IC95; curve y reference: [(R, Var)] por punto y por estrato."""
    d_curve, v_curve = posproceso.fold(weights, curve)
    d_ref, v_ref = posproceso.fold(strata_w, reference)
    eps, se = (d_curve-d_ref)/d0, math.sqrt(v_curve+v_ref)/d0
    reach = abs(eps)+1.96*se
    return {"D_curve": d_curve, "D_ref": d_ref, "epsilon": eps, "se": se, "ci95": [eps-1.96*se, eps+1.96*se],
            "equivalent_B": reach < dp.B, "equivalent_B_secondary": reach < dp.B_SECONDARY}


def tail_bound(grid, spectrum, curve, d0):
    """Cota de la dosis fuera de la grilla, sobre D0 (ver el docstring del módulo)."""
    below, above = posproceso.outside_grid(grid, *spectrum)
    return (below*curve[0][0]+above*2*curve[-1][0])/d0


def refinement(grid, spectrum, curve, d0):
    """Cuánto cambia D_curva (sobre D0) al quitar cada punto interior: dónde le falta grilla."""
    base = posproceso.fold(posproceso.hat_weights(grid, *spectrum, 1.0), curve)[0]
    out = {}
    for j in range(1, len(grid)-1):
        coarse = grid[:j]+grid[j+1:]
        folded = posproceso.fold(posproceso.hat_weights(coarse, *spectrum, 1.0), curve[:j]+curve[j+1:])[0]
        out[f"{grid[j]:g}"] = abs(base-folded)/d0
    return out


def analyze(a):
    procedencia.require(a.p3_dir, a.out_dir)  # T9: una sola versión de la simulación
    p3 = json.loads((Path(a.p3_dir)/"p3_resumen.json").read_text())
    planned = json.loads((Path(a.out_dir)/"p4_plan.json").read_text())["referencia"]
    summary, approved = {}, True
    for case in CASES:
        particle, grid, weights, edges, strata_w, spectrum = case_setup(case)
        empty = [p3[particle][f"{e:g}"]["status"] == "sin depósito" for e in grid]
        rows = {c: [None if no else pooled_point(a.p3_dir, a.out_dir, particle, e, c) for e, no in zip(grid, empty)]
                for c in CONFIGS}
        # Un estrato sin primarios en el plan (solo puntos sin depósito) vale 0, como esos puntos.
        refs = {c: [stratum_row(a.out_dir, case, c, k) if planned[case][c][k][2] else {} for k in range(len(edges)-1)]
                for c in CONFIGS}
        if any(r is None and not no for c in CONFIGS for r, no in zip(rows[c], empty)) or \
                any(None in refs[c] for c in CONFIGS):
            print(f"{case}: incompleto")
            approved = False
            continue
        to_response = lambda row: posproceso.response(row, 1.0) if row else (0.0, 0.0)  # noqa: E731
        d0 = posproceso.fold(strata_w, [to_response(r) for r in refs["control_x0"]])[0]
        summary[case] = {}
        for config in CONFIGS:
            curve = [to_response(r) for r in rows[config]]
            result = compare(weights, curve, strata_w, [to_response(r) for r in refs[config]], d0)
            d4 = all(posproceso.passes_d4(r) for r in rows[config]+refs[config] if r)
            result.update(d4=d4, tail_bound=tail_bound(grid, spectrum, curve, d0),
                          refinement=refinement(grid, spectrum, curve, d0))
            result["verdict"] = ("no concluye (D4)" if not d4 else "equivalente" if result["equivalent_B"]
                                 else "no equivalente")
            approved = approved and result["verdict"] == "equivalente" and result["tail_bound"] <= dp.B/4
            summary[case][config] = result
            worst = sorted(result["refinement"].items(), key=lambda kv: -kv[1])[:3]
            print(f"{case:12} {config:11} ε = {result['epsilon']:+.2%} ± {1.96*result['se']:.2%} -> "
                  f"{result['verdict']}; colas ≤ {result['tail_bound']:.2%} de D0; refinar cerca de "
                  f"{', '.join(f'{e} MeV/n ({v:.1%})' for e, v in worst)}")
    (Path(a.out_dir)/"p4_resumen.json").write_text(json.dumps(summary, indent=2)+"\n")
    print(f"P4 {'aprueba' if approved else 'no aprueba'} (B = {dp.B:.1%} de D0)")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for cmd in ("plan", "analyze"):
        s = sub.add_parser(cmd)
        s.add_argument("--out-dir", type=Path, required=True)
        s.add_argument("--p3-dir", type=Path, required=True, help="carpeta de P3, con p3_resumen.json")
    for cmd in ("referencia", "puntos"):
        s = sub.add_parser(cmd)
        s.add_argument("--out-dir", type=Path, required=True)
        s.add_argument("--field-map", type=Path, required=True)
        s.add_argument("--config", choices=list(CONFIGS), required=True)
        s.add_argument("--build-dir", type=Path, default=PROJECT/"build")
        s.add_argument("--radius", type=float, default=16.0)
        s.add_argument("--threads", type=int, default=os.cpu_count())
        s.add_argument("--parts", type=int, default=1)
        s.add_argument("--part", type=int, default=1)
        if cmd == "referencia":
            s.add_argument("--case", choices=list(CASES), required=True)
            s.add_argument("--strata", type=int, nargs="+")
        else:
            s.add_argument("--particle", choices=list(especies.GRID), required=True)
            s.add_argument("--points", type=float, nargs="+")
    a = p.parse_args()
    if a.cmd == "plan":
        a.out_dir.mkdir(parents=True, exist_ok=True)
    {"plan": plan, "referencia": referencia, "puntos": puntos, "analyze": analyze}[a.cmd](a)


if __name__ == "__main__":
    main()
