#!/usr/bin/env python3
"""P3 de plan_piloto.md: costo y convergencia por punto de energía. Diseño y
criterio fijados el 2026-11-26, antes de correr; D4 sale de
scripts/design_parameters.py y la grilla candidata de scripts/especies.py.

Para cada punto de la grilla (partícula, energía por nucleón) mide, con la
dosis equivalente efectiva E con Q(L) del fantoma AM (categoría E, filas _Q;
el resultado principal de D2):
  - c, el costo por primario en segundos de núcleo;
  - σ, la SD de E por primario;
  - M_min, el menor número de primarios con el que E pasa D4 (al menos 200
    eventos con depósito, VOV < 0.1 y ningún evento con más del 10%).

Pasos, por punto:
  1. sonda: 2·10⁵ primarios, escudo en x = 0. Mide la fracción f de eventos
     con depósito en E y fija los checkpoints M0·2^k (k = 0..4), M0 = ⌈200/f⌉.
  2. explorar: 16·M0 primarios, escudo en x = 0, con esos checkpoints. M_min
     es el primer checkpoint donde E pasa D4; σ es SE·√M en la corrida
     entera. Si ninguno pasa, una segunda exploración de 64·M0 con otra
     semilla; si tampoco, el punto queda «sin converger» y lo decide el equipo.
  3. confirmar: corridas independientes de M_min primarios en tres
     configuraciones: escudo en x = 0, escudo en x = 4 m y control en x = 0
     (mapa con fieldScale 0). E tiene que pasar D4 en cada una. La que no
     pasa se repite con el doble de primarios y otra semilla, hasta 3 rondas.
P3 aprueba si todos los puntos quedan confirmados en las tres. El M_min de un
punto para la asignación del barrido es el mayor de las tres. Si la sonda no
ve depósitos (f = 0 en 2·10⁵), el punto se marca «sin depósito»: cero
depósitos no prueba dosis cero, y lo acota P4 con las colas.

Configuración congelada: radio de P1 (--radius; 16 m hasta que P1 decida),
mapa final, QGSP_INCLXX_HP, fantoma AM y ley coseno. Las corridas de
explorar y confirmar sirven para el barrido si la configuración no cambia.

Semillas, solo de P3: 2026200000 + 10000·(ronda-1) + 100·punto + 2·etapa, con
punto el índice en especies.GRID (protones y después helio) y etapa 0 sonda,
1 explorar, 2-4 confirmar.

Uso, desde geant4/ActiveShield_Sim con geant4_env activado (cada comando
corre los puntos que faltan; --particle y --points los reparten entre PCs):
    python3 tests/p3_costo/p3_costo.py sonda --out-dir DIR --field-map MAPA [--particle proton] [--points 150 300]
    python3 tests/p3_costo/p3_costo.py explorar --out-dir DIR --field-map MAPA [...]
    python3 tests/p3_costo/p3_costo.py confirmar --out-dir DIR --field-map MAPA [...]
    python3 tests/p3_costo/p3_costo.py analyze --out-dir DIR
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
from posproceso import passes_d4  # noqa: E402

PROBE_EVENTS = 200_000
CHECKPOINT_FACTORS = (1, 2, 4, 8, 16)
SECOND_EXPLORATION = 4  # la segunda exploración tiene 4 veces los primarios de la primera
MAX_ROUNDS = 3
ENDPOINT = ("category_Q", "E")
# nombre -> (x del fantoma en m, fieldScale)
CONFIGS = {"escudo_x0": (0.0, 1.0), "escudo_x4": (4.0, 1.0), "control_x0": (0.0, 0.0)}
STAGE = {"sonda": 0, "explorar": 1, "escudo_x0": 2, "escudo_x4": 3, "control_x0": 4}
SEED_BASE = 2026200000


def points():
    """[(partícula, energía, índice)] en el orden de especies.GRID (el índice fija las semillas)."""
    out = []
    for particle, grid in especies.GRID.items():
        out += [(particle, float(e), len(out)+i) for i, e in enumerate(grid)]
    return out


def seeds(index, stage, rnd=1):
    s = SEED_BASE+10000*(rnd-1)+100*index+2*STAGE[stage]
    return s, s+1


def point_dir(out_dir, particle, energy):
    return Path(out_dir)/f"{particle}_{energy:g}"


def checkpoints(fraction):
    m0 = math.ceil(dp.MIN_NONZERO_EVENTS/fraction)
    return [m0*k for k in CHECKPOINT_FACTORS]


def first_passing(rows):
    """El menor M (checkpoint o corrida entera) en que E pasa D4, o None."""
    passing = [int(float(r["M"])) for (cp, kind, cid), r in rows.items() if (kind, cid) == ENDPOINT and passes_d4(r)]
    return min(passing) if passing else None


def exploration(point):
    """(M_min, la exploración que lo dio) de un punto, o (None, None)."""
    for d in sorted(point.glob("explorar_r*")):
        if (d/"EventStats.tsv").is_file():
            m = first_passing(corrida.rows(d))
            if m is not None:
                return m, d
    return None, None


def confirmation(point, config, m_min):
    """(M confirmado o None, rondas corridas, próxima ronda a correr o None)."""
    for rnd in range(1, MAX_ROUNDS+1):
        d = point/f"confirmar_{config}_r{rnd}"
        if not (d/"EventStats.tsv").is_file():
            return None, rnd-1, rnd
        row = corrida.rows(d).get((-1,)+ENDPOINT)
        if row is not None and passes_d4(row):
            return m_min*2**(rnd-1), rnd, None
    return None, MAX_ROUNDS, None


def simulate(a, particle, energy, index, stage, work, events, rnd=1, config="escudo_x0", marks=None):
    x, scale = CONFIGS[config]
    return corrida.run(work, a.build_dir, species=especies.PARTICLES[particle]["species"], phase="min",
                       energy=energy, x=x, field_map=a.field_map, field_scale=scale, sex="male",
                       radius=a.radius, seeds=seeds(index, stage, rnd), events=events, threads=a.threads,
                       categories=corrida.categories_file(a.out_dir, a.build_dir, "male"), checkpoints=marks)


def selected(a):
    return [(p, e, i) for p, e, i in points()
            if (not a.particle or p == a.particle) and (not a.points or e in a.points)]


def sonda(a):
    for particle, energy, index in selected(a):
        point = point_dir(a.out_dir, particle, energy)
        if (point/"sonda.json").is_file():
            continue
        simulate(a, particle, energy, index, "sonda", point/"sonda", PROBE_EVENTS)
        row = corrida.rows(point/"sonda").get((-1,)+ENDPOINT)
        nonzero = float(row["n_nonzero"]) if row else 0.0
        report = {"particle": particle, "energy": energy, "probe_events": PROBE_EVENTS, "with_deposit": nonzero,
                  "fraction": nonzero/PROBE_EVENTS, "core_seconds_per_event":
                  corrida.core_seconds_per_event(point/"sonda"), "physics_list": dp.PHYSICS_LIST}
        if nonzero:
            report["checkpoints"] = checkpoints(report["fraction"])
            report["estimated_hours"] = report["checkpoints"][-1]*report["core_seconds_per_event"]/a.threads/3600
        (point/"sonda.json").write_text(json.dumps(report, indent=2)+"\n")
        print(f"{particle} {energy:g}: f = {report['fraction']:.2e}, exploración ~"
              f"{report.get('estimated_hours', 0):.2f} h", flush=True)


def explorar(a):
    for particle, energy, index in selected(a):
        point = point_dir(a.out_dir, particle, energy)
        probe = json.loads((point/"sonda.json").read_text()) if (point/"sonda.json").is_file() else None
        if not probe or "checkpoints" not in probe or exploration(point)[0] is not None:
            continue
        marks = probe["checkpoints"]
        for rnd, factor in ((1, 1), (2, SECOND_EXPLORATION)):
            work = point/f"explorar_r{rnd}"
            if not (work/"EventStats.tsv").is_file():
                simulate(a, particle, energy, index, "explorar", work, marks[-1]*factor, rnd,
                         marks=[m*factor for m in marks[:-1]])
            if first_passing(corrida.rows(work)) is not None:
                break
        print(f"{particle} {energy:g}: M_min = {exploration(point)[0]}", flush=True)


def confirmar(a):
    for particle, energy, index in selected(a):
        point = point_dir(a.out_dir, particle, energy)
        m_min, _ = exploration(point)
        if m_min is None:
            continue
        for config in a.configs:
            while True:
                _, _, rnd = confirmation(point, config, m_min)
                if rnd is None:
                    break
                simulate(a, particle, energy, index, config, point/f"confirmar_{config}_r{rnd}", m_min*2**(rnd-1),
                         rnd, config)
            print(f"{particle} {energy:g} {config}: {confirmation(point, config, m_min)[0]}", flush=True)


def summarize(point):
    """Resumen de un punto (ver el docstring del módulo)."""
    probe = json.loads((point/"sonda.json").read_text())
    out = {"fraction": probe["fraction"], "core_seconds_per_event": probe["core_seconds_per_event"]}
    if not probe["with_deposit"]:
        return {**out, "status": "sin depósito"}
    m_min, explored = exploration(point)
    if m_min is None:
        return {**out, "status": "sin converger"}
    final = corrida.rows(explored)[(-1,)+ENDPOINT]
    confirmed = {config: confirmation(point, config, m_min)[0] for config in CONFIGS}
    # Media y SD por primario de cada configuración, de su corrida confirmada (P4 y P6 las usan para dimensionar).
    by_config = {}
    for config, m in confirmed.items():
        if m:
            rnd = int(math.log2(m//m_min))+1
            row = corrida.rows(point/f"confirmar_{config}_r{rnd}")[(-1,)+ENDPOINT]
            by_config[config] = {"mean_E_Q": float(row["mean_J"]),
                                 "sigma_E_Q": float(row["se_mean_J"])*math.sqrt(float(row["M"])),
                                 "core_seconds_per_event": corrida.core_seconds_per_event(
                                     point/f"confirmar_{config}_r{rnd}")}
    out.update(core_seconds_per_event=corrida.core_seconds_per_event(explored), M_min_exploration=m_min,
               sigma_E_Q=float(final["se_mean_J"])*math.sqrt(float(final["M"])), mean_E_Q=float(final["mean_J"]),
               M_confirmed=confirmed, by_config=by_config)
    if all(confirmed.values()):
        out.update(status="confirmado", M_min=max(confirmed.values()))
    else:
        out["status"] = "falta confirmar"
    return out


def analyze(a):
    procedencia.require(a.out_dir)  # T9: una sola versión de la simulación
    summary, approved = {}, True
    for particle, energy, _ in points():
        point = point_dir(a.out_dir, particle, energy)
        if not (point/"sonda.json").is_file():
            approved = False
            continue
        s = summarize(point)
        summary.setdefault(particle, {})[f"{energy:g}"] = s
        approved = approved and s["status"] in ("confirmado", "sin depósito")
        print(f"{particle:6} {energy:>8g}: {s['status']:<16} f={s['fraction']:.2e} c={s['core_seconds_per_event']:.3g} s"
              + (f" σ={s['sigma_E_Q']:.3g} Sv M_min={s.get('M_min', s['M_min_exploration'])}" if "sigma_E_Q" in s
                 else ""))
    (Path(a.out_dir)/"p3_resumen.json").write_text(json.dumps(summary, indent=2)+"\n")
    print(f"P3 {'aprueba' if approved else 'no aprueba todavía'} -> {Path(a.out_dir)/'p3_resumen.json'}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for cmd in ("sonda", "explorar", "confirmar"):
        s = sub.add_parser(cmd)
        s.add_argument("--out-dir", type=Path, required=True)
        s.add_argument("--field-map", type=Path, required=True)
        s.add_argument("--build-dir", type=Path, default=PROJECT/"build")
        s.add_argument("--radius", type=float, default=16.0, help="radio de la esfera fuente de P1 (m)")
        s.add_argument("--threads", type=int, default=os.cpu_count())
        s.add_argument("--particle", choices=sorted(especies.GRID))
        s.add_argument("--points", type=float, nargs="+", help="energías por nucleón de la grilla")
        if cmd == "confirmar":
            s.add_argument("--configs", nargs="+", choices=list(CONFIGS), default=list(CONFIGS))
    s = sub.add_parser("analyze")
    s.add_argument("--out-dir", type=Path, required=True)
    a = p.parse_args()
    {"sonda": sonda, "explorar": explorar, "confirmar": confirmar, "analyze": analyze}[a.cmd](a)


if __name__ == "__main__":
    main()
