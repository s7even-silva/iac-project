#!/usr/bin/env python3
"""P5 de plan_piloto.md: si conviene sesgar la fuente y con qué parámetros.
Diseño y criterio fijados el 2026-11-27, antes de correr.

Sesgo (/gun/biasSphere, include/SourceBias.hh): una fracción 1 - alfa de
los primarios apunta, uniforme en ángulo sólido, a una esfera de radio r
centrada en el fantoma; el resto sigue la ley coseno, y cada primario lleva
el peso p_coseno/p_mezcla <= 1/alfa. Es insesgado con o sin campo (ctest
source_bias); P5 lo comprueba de punta a punta y mide si ahorra cómputo.

Candidatos: r = 1 m (contiene a AM y a AF) con alfa = 0.5 y alfa = 0.9.
Magnitud: E con Q(L) del fantoma AM (categoría E, filas _Q), como P3.
Referencia: todas las corridas de P3 (ley coseno) del mismo punto y
configuración, combinadas; P5 no corre ley coseno. Un punto sin referencia
que pase D4 no entra.

Por punto de P3 (especies.GRID), configuración de P3 (escudo_x0, escudo_x4,
control_x0) y candidato:
  1. sonda: 2000 primarios sesgados. Ganancia estimada
     G = σ_ref²·c_ref/(σ_b²·c_b) (σ por primario, c en segundos de núcleo por
     primario); si G < 2 o la sonda no ve depósitos, «no conviene» y no se
     corre más.
  2. plan: M_b = max(1.25·(2σ_b/SE_ref)², 400/f_b), la mitad del SE de la
     referencia; da el costo antes de correr.
  3. corrida: rondas de M_b·2^(r-1) primarios con otra semilla, que se
     combinan, hasta que E pase D4 (máximo 3 rondas).
Análisis, por candidato:
  - ε = D_b/D_ref - 1 en cada punto y configuración (método delta) y ε̄ con
    pesos 1/SE². Aprueba si el IC95 de ε̄ queda dentro de ±B y ninguna
    comparación pasa el z de Bonferroni (0.05 repartido entre todas). Una
    corrida que no pasa D4 no entra (esa comparación no concluye).
  - G con IC95 en escala log, Var(ln G) ≈ VOV_ref + VOV_b.
Decisión por punto: entre los candidatos aprobados, el de mayor G mínimo en
las tres configuraciones, si el extremo inferior del IC95 de G supera 1 en
las tres; si no, ley coseno. Igual en las tres configuraciones, para que
escudo y control sigan con los mismos primarios (CRN de P6).

Semillas, solo de P5: 2026600000 + 20000·(ronda-1) + 10000·candidato +
300·punto + 100·configuración + 2·etapa (etapa 0 sonda, 1 corrida; punto, el
índice de P3).

Uso, desde geant4/ActiveShield_Sim con geant4_env activado (cada comando
corre lo que falta; --particle y --points reparten entre PCs):
    python3 tests/p5_sesgo/p5_sesgo.py sonda --p3-dir DIR3 --out-dir DIR --field-map MAPA [--particle proton] [--points 3000]
    python3 tests/p5_sesgo/p5_sesgo.py plan --p3-dir DIR3 --out-dir DIR
    python3 tests/p5_sesgo/p5_sesgo.py correr --p3-dir DIR3 --out-dir DIR --field-map MAPA [...]
    python3 tests/p5_sesgo/p5_sesgo.py analyze --p3-dir DIR3 --out-dir DIR
"""
import argparse
import json
import math
import os
import sys
from pathlib import Path
from statistics import NormalDist

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent.parent
sys.path.insert(0, str(PROJECT/"scripts"))
sys.path.insert(0, str(PROJECT/"tests"/"p3_costo"))
sys.path.insert(0, str(PROJECT/"tests"/"p4_grilla"))
import corrida_v2 as corrida  # noqa: E402
import procedencia  # noqa: E402
import design_parameters as dp  # noqa: E402
import especies  # noqa: E402
import posproceso  # noqa: E402
from p3_costo import CONFIGS, points  # noqa: E402
from p4_grilla import p3_runs  # noqa: E402

CANDIDATES = {"r1_a0.5": (1.0, 0.5), "r1_a0.9": (1.0, 0.9)}  # radio en m, alfa
PROBE_EVENTS = 2000
MIN_PROBE_GAIN = 2.0
MARGIN = 1.25
MAX_ROUNDS = 3
ENDPOINT = (-1, "category_Q", "E")
SEED_BASE = 2026600000


def seeds(candidate, index, config, stage, rnd=1):
    s = (SEED_BASE+20000*(rnd-1)+10000*list(CANDIDATES).index(candidate)+300*index
         + 100*list(CONFIGS).index(config)+2*stage)
    return s, s+1


def spread(row):
    """σ de E por primario."""
    return float(row["se_mean_J"])*math.sqrt(float(row["M"]))


def runs_cost(works):
    """Segundos de núcleo por primario de varias corridas, ponderados por primarios."""
    events = [float(corrida.rows(w)[ENDPOINT]["M"]) for w in works]
    return sum(corrida.core_seconds_per_event(w)*m for w, m in zip(works, events))/sum(events)


def reference(p3_dir, particle, energy, config):
    """(fila de E combinada, costo por primario) de las corridas de P3, o None si no pasa D4."""
    works = p3_runs(p3_dir, particle, energy, config)
    if not works:
        return None
    row = posproceso.merge_rows([corrida.rows(w)[ENDPOINT] for w in works])
    return (row, runs_cost(works)) if posproceso.passes_d4(row) else None


def gain(ref, ref_cost, row, cost, z=1.96):
    """(G, IC95): G = σ_ref²·c_ref/(σ_b²·c_b), con Var(ln G) ≈ VOV_ref + VOV_b."""
    g = spread(ref)**2*ref_cost/(spread(row)**2*cost)
    s = math.sqrt(float(ref["vov"])+float(row["vov"]))
    return g, g*math.exp(-z*s), g*math.exp(z*s)


def main_events(probe, ref):
    """M_b: la mitad del SE de la referencia, por 1.25, y al menos 400 eventos con depósito esperados."""
    f = float(probe["n_nonzero"])/float(probe["M"])
    return max(math.ceil(MARGIN*(2*spread(probe)/float(ref["se_mean_J"]))**2),
               math.ceil(2*dp.MIN_NONZERO_EVENTS/f))


def ratio(row, ref):
    """ε = D_b/D_ref - 1 y su SE (corridas independientes)."""
    rb, rr = float(row["mean_J"]), float(ref["mean_J"])
    return rb/rr-1, rb/rr*math.hypot(float(row["se_mean_J"])/rb, float(ref["se_mean_J"])/rr)


def equivalence(comparisons, b=dp.B, z=1.96):
    """Veredicto de un candidato con sus comparaciones [(ε, SE)]: dict con ε̄, su SE, el z de
    Bonferroni, las comparaciones que lo pasan y si aprueba (IC95 de ε̄ dentro de ±b y ninguna)."""
    w = [1/se**2 for _, se in comparisons]
    mean = sum(wi*e for wi, (e, _) in zip(w, comparisons))/sum(w)
    se = 1/math.sqrt(sum(w))
    z_bonferroni = NormalDist().inv_cdf(1-0.025/len(comparisons))
    outliers = [i for i, (e, s) in enumerate(comparisons) if abs(e)/s > z_bonferroni]
    return {"eps_mean": mean, "eps_se": se, "z_bonferroni": z_bonferroni, "outliers": outliers,
            "approved": not outliers and abs(mean)+z*se < b, "precise_enough": se <= b/4}


def decide(gains):
    """gains: {candidato aprobado: {configuración: (G, lo, hi)}}. El candidato con el mayor G mínimo
    entre los que tienen lo > 1 en todas las configuraciones de P3, o None (ley coseno)."""
    ok = {k: min(g[0] for g in by.values()) for k, by in gains.items()
          if len(by) == len(CONFIGS) and all(g[1] > 1 for g in by.values())}
    return max(ok, key=ok.get) if ok else None


def work_dir(out_dir, particle, energy, config, candidate):
    return Path(out_dir)/f"{particle}_{energy:g}"/config/candidate


def selected(a):
    return [(p, e, i) for p, e, i in points() if (not a.particle or p == a.particle) and (not a.points or e in a.points)]


def simulate(a, particle, energy, index, config, candidate, stage, work, events, rnd=1):
    x, scale = CONFIGS[config]
    return corrida.run(work, a.build_dir, species=especies.PARTICLES[particle]["species"], phase="min",
                       energy=energy, x=x, field_map=a.field_map, field_scale=scale, sex="male", radius=a.radius,
                       seeds=seeds(candidate, index, config, stage, rnd), events=events, threads=a.threads,
                       categories=corrida.categories_file(a.out_dir, a.build_dir, "male"),
                       bias=CANDIDATES[candidate])


def sonda(a):
    for particle, energy, index in selected(a):
        for config in CONFIGS:
            if reference(a.p3_dir, particle, energy, config) is None:
                continue
            for candidate in CANDIDATES:
                work = work_dir(a.out_dir, particle, energy, config, candidate)/"sonda"
                simulate(a, particle, energy, index, config, candidate, 0, work, PROBE_EVENTS)
                print(f"{particle} {energy:g} {config} {candidate}: sonda lista", flush=True)


def plan_entry(p3_dir, out_dir, particle, energy, config, candidate):
    """Lo que la sonda dice de un punto, configuración y candidato (None si no hay sonda)."""
    ref = reference(p3_dir, particle, energy, config)
    work = work_dir(out_dir, particle, energy, config, candidate)/"sonda"
    if ref is None or not (work/"EventStats.tsv").is_file():
        return None
    probe = corrida.rows(work)[ENDPOINT]
    cost = corrida.core_seconds_per_event(work)
    entry = {"probe_fraction": float(probe["n_nonzero"])/float(probe["M"]), "probe_cost": cost}
    if not float(probe["n_nonzero"]) or spread(probe) == 0:
        return {**entry, "status": "no conviene (sonda sin depósito)"}
    entry["probe_gain"] = gain(ref[0], ref[1], probe, cost)[0]
    if entry["probe_gain"] < MIN_PROBE_GAIN:
        return {**entry, "status": "no conviene"}
    events = main_events(probe, ref[0])
    rel_ref = float(ref[0]["se_mean_J"])/float(ref[0]["mean_J"])
    rel_b = spread(probe)/math.sqrt(events)/float(probe["mean_J"])
    return {**entry, "status": "correr", "events": events, "core_hours": events*cost/3600,
            "expected_rel_se": math.hypot(rel_ref, rel_b)}


def plan(a):
    out, hours = {}, 0.0
    expected = {k: [] for k in CANDIDATES}
    for particle, energy, _ in points():
        for config in CONFIGS:
            for candidate in CANDIDATES:
                entry = plan_entry(a.p3_dir, a.out_dir, particle, energy, config, candidate)
                if entry is None:
                    continue
                out[f"{particle}_{energy:g}/{config}/{candidate}"] = entry
                if entry["status"] == "correr":
                    hours += entry["core_hours"]
                    expected[candidate].append(entry["expected_rel_se"])
                print(f"{particle:6} {energy:>8g} {config:10} {candidate}: {entry['status']}"
                      + (f", G≈{entry['probe_gain']:.3g}" if "probe_gain" in entry else "")
                      + (f", M_b={entry['events']} ({entry['core_hours']:.2f} h-núcleo)" if "events" in entry else ""))
    pooled = {k: 1/math.sqrt(sum(1/s**2 for s in v)) if v else None for k, v in expected.items()}
    (Path(a.out_dir)/"p5_plan.json").write_text(json.dumps({"entries": out, "core_hours": hours,
                                                            "expected_eps_se": pooled}, indent=2)+"\n")
    print(f"P5: {hours:.1f} horas-núcleo; SE(ε̄) esperado por candidato (B/4 = {dp.B/4:.4f}): {pooled}")


def main_runs(work):
    return [d for d in sorted(work.glob("corrida_r*")) if (d/"EventStats.tsv").is_file()]


def merged_main(work):
    runs = main_runs(work)
    return (posproceso.merge_rows([corrida.rows(r)[ENDPOINT] for r in runs]), runs_cost(runs)) if runs else None


def correr(a):
    entries = json.loads((Path(a.out_dir)/"p5_plan.json").read_text())["entries"]
    for particle, energy, index in selected(a):
        for config in CONFIGS:
            for candidate in CANDIDATES:
                entry = entries.get(f"{particle}_{energy:g}/{config}/{candidate}")
                if not entry or entry["status"] != "correr":
                    continue
                work = work_dir(a.out_dir, particle, energy, config, candidate)
                for rnd in range(1, MAX_ROUNDS+1):
                    done = merged_main(work)
                    if done and posproceso.passes_d4(done[0]):
                        break
                    simulate(a, particle, energy, index, config, candidate, 1, work/f"corrida_r{rnd}",
                             entry["events"]*2**(rnd-1), rnd)
                done = merged_main(work)
                print(f"{particle} {energy:g} {config} {candidate}: "
                      f"{'pasa D4' if posproceso.passes_d4(done[0]) else 'no pasa D4 en 3 rondas'}", flush=True)


def analyze(a):
    procedencia.require(a.p3_dir, a.out_dir)  # T9: una sola versión de la simulación
    comparisons = {k: [] for k in CANDIDATES}
    gains = {}
    for particle, energy, _ in points():
        for config in CONFIGS:
            ref = reference(a.p3_dir, particle, energy, config)
            for candidate in CANDIDATES:
                done = merged_main(work_dir(a.out_dir, particle, energy, config, candidate)) if ref else None
                if done is None:
                    continue
                key = f"{particle}_{energy:g}"
                d4 = posproceso.passes_d4(done[0])
                eps, se = ratio(done[0], ref[0])
                g = gain(ref[0], ref[1], done[0], done[1])
                comparisons[candidate].append({"point": key, "config": config, "eps": eps, "se": se, "d4": d4,
                                               "gain": g})
                if d4:
                    gains.setdefault(key, {}).setdefault(candidate, {})[config] = g
    verdicts = {}
    for candidate, comps in comparisons.items():
        valid = [c for c in comps if c["d4"]]  # una corrida que no pasa D4 no concluye
        if not valid:
            continue
        v = equivalence([(c["eps"], c["se"]) for c in valid])
        v["outliers"] = [valid[i]["point"]+"/"+valid[i]["config"] for i in v["outliers"]]
        verdicts[candidate] = {**v, "comparisons": comps}
        print(f"{candidate}: ε̄ = {v['eps_mean']:+.4f} ± {v['eps_se']:.4f} en {len(valid)} comparaciones -> "
              f"{'aprueba' if v['approved'] else 'no aprueba'}"
              + ("" if v["precise_enough"] else " (SE(ε̄) > B/4: faltan primarios)")
              + (f"; fuera de Bonferroni: {v['outliers']}" if v["outliers"] else "")
              + (f"; {len(comps)-len(valid)} sin D4" if len(valid) < len(comps) else ""))
    decision = {}
    for key, by_candidate in gains.items():
        approved = {k: g for k, g in by_candidate.items() if verdicts.get(k, {}).get("approved")}
        decision[key] = decide(approved)
        print(f"{key}: {decision[key] or 'ley coseno'}")
    (Path(a.out_dir)/"p5_resumen.json").write_text(json.dumps({"candidates": {k: list(v) for k, v in
                                                                              CANDIDATES.items()},
                                                               "verdicts": verdicts, "decision": decision},
                                                              indent=2)+"\n")
    print(f"-> {Path(a.out_dir)/'p5_resumen.json'}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for cmd in ("sonda", "plan", "correr", "analyze"):
        s = sub.add_parser(cmd)
        s.add_argument("--p3-dir", type=Path, required=True, help="carpeta de P3")
        s.add_argument("--out-dir", type=Path, required=True)
        if cmd in ("sonda", "correr"):
            s.add_argument("--field-map", type=Path, required=True)
            s.add_argument("--build-dir", type=Path, default=PROJECT/"build")
            s.add_argument("--radius", type=float, default=16.0, help="radio de la esfera fuente de P1 (m)")
            s.add_argument("--threads", type=int, default=os.cpu_count())
            s.add_argument("--particle", choices=sorted(especies.GRID))
            s.add_argument("--points", type=float, nargs="+", help="energías por nucleón de la grilla")
    a = p.parse_args()
    a.out_dir.mkdir(parents=True, exist_ok=True)
    {"sonda": sonda, "plan": plan, "correr": correr, "analyze": analyze}[a.cmd](a)


if __name__ == "__main__":
    main()
