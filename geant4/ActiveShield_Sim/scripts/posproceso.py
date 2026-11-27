"""Post-proceso v2 (docs/bitacora/plan_barrido.md, secciones 3 y 5): pesos de
la curva de respuesta, dosis por caso con su varianza, ambos sexos y la
efectividad del escudo η con números aleatorios comunes (CRN).

Unidades: R_j es la dosis por primario en el punto j (Gy o Sv por primario,
de una fila de EventStats.tsv dividida por la masa de la categoría), y los
pesos llevan πR²·Φ (primarios por día en GCR, por evento en SEP), así que
D_s sale en Gy (o Sv) por día o por evento.
"""
import math
from bisect import bisect_right

import design_parameters as dp
from energy_bins import integral_between

# Gauss-Legendre de 8 puntos en [-1, 1]: (nodo, peso).
_GAUSS = [(s*x, w) for x, w in ((0.1834346424956498, 0.3626837833783620), (0.5255324099163290, 0.3137066458778873),
                                (0.7966664774136267, 0.2223810344533745), (0.9602898564975363, 0.1012285362903763))
          for s in (-1., 1.)]


def _flux(energies, fluxes, e):
    i = min(max(bisect_right(energies, e), 1), len(energies)-1)
    t = (e-energies[i-1])/(energies[i]-energies[i-1])
    return (1.-t)*fluxes[i-1]+t*fluxes[i]


def hat_weights(grid, energies, fluxes, area_cm2):
    """w_j = πR² ∫ h_j(E) Φ(E) dE entre el primer y el último punto de la grilla,
    con h_j los «sombreros» lineales en ln E y Φ lineal entre los puntos del
    espectro. Fuera de la grilla no se extrapola: ver outside_grid."""
    if len(grid) < 2 or any(b <= a for a, b in zip(grid, grid[1:])):
        raise ValueError("la grilla tiene que tener al menos 2 energías crecientes")
    if grid[0] < energies[0] or grid[-1] > energies[-1]:
        raise ValueError(f"grilla [{grid[0]}, {grid[-1]}] fuera del espectro [{energies[0]}, {energies[-1]}]")
    knots = sorted(set(grid) | {e for e in energies if grid[0] < e < grid[-1]})
    weights = [0.0]*len(grid)
    # Cuadratura en ln E entre nodos consecutivos: ahí h_j es lineal y Φ·E es suave.
    for a, b in zip(knots, knots[1:]):
        i = min(bisect_right(grid, a), len(grid)-1)-1
        low, log_width = math.log(grid[i]), math.log(grid[i+1]/grid[i])
        middle, half = 0.5*(math.log(a)+math.log(b)), 0.5*math.log(b/a)
        for x, g in _GAUSS:
            u = middle+half*x
            e = math.exp(u)
            f = _flux(energies, fluxes, e)*e*g*half
            t = (u-low)/log_width
            weights[i] += f*(1.-t)
            weights[i+1] += f*t
    return [area_cm2*w for w in weights]


def bin_weights(edges, energies, fluxes, area_cm2):
    """Grilla propia por bins (R8): w_j = πR² ∫_bin Φ dE, con R_j muestreada en el bin según Φ."""
    return [area_cm2*integral_between(energies, fluxes, lo, hi) for lo, hi in zip(edges, edges[1:])]


def outside_grid(grid, energies, fluxes):
    """(∫Φ bajo la grilla, ∫Φ sobre la grilla): las colas que el plegado no cuenta y
    que hay que acotar aparte (plan_barrido.md, sección 3)."""
    below = integral_between(energies, fluxes, energies[0], grid[0]) if grid[0] > energies[0] else 0.0
    above = integral_between(energies, fluxes, grid[-1], energies[-1]) if grid[-1] < energies[-1] else 0.0
    return below, above


def response(row, mass_kg):
    """(R_j, Var R_j) por primario desde una fila de EventStats.tsv (checkpoint -1)."""
    r, se = float(row["mean_J"])/mass_kg, float(row["se_mean_J"])/mass_kg
    return r, se*se


def passes_d4(row):
    """D4 (plan_piloto.md): al menos 200 eventos con depósito, VOV < 0.1 y ningún evento con más del 10%."""
    s1 = float(row["S1_J"])
    return (float(row["n_nonzero"]) >= dp.MIN_NONZERO_EVENTS and row["vov"] != "inf"
            and float(row["vov"]) < dp.MAX_VOV and s1 > 0 and float(row["max_J"])/s1 <= dp.MAX_EVENT_FRACTION)


def merge_rows(rows):
    """Una fila de EventStats.tsv de varias corridas independientes de un mismo punto
    (partes o rondas): suma S1-S4, M y eventos con depósito; max_J es el mayor; la VOV
    se recalcula (Pederson, Forster y Booth, como en EventStatsRunAction.cc)."""
    s = {k: sum(float(r[k]) for r in rows) for k in ("M", "S1_J", "S2_J2", "S3_J3", "S4_J4", "n_nonzero")}
    m, s1, s2, s3, s4 = s["M"], s["S1_J"], s["S2_J2"], s["S3_J3"], s["S4_J4"]
    den = (s2-s1*s1/m)**2
    vov = ((s4-4*s1*s3/m+6*s1*s1*s2/m**2-3*s1**4/m**3)/den-1/m) if s["n_nonzero"] >= 2 and den > 0 else math.inf
    var = max((s2-s1*s1/m)/(m-1), 0.0) if m > 1 else 0.0
    return {**{k: repr(v) for k, v in s.items()}, "vov": repr(vov), "max_J": repr(max(float(r["max_J"]) for r in rows)),
            "mean_J": repr(s1/m), "se_mean_J": repr(math.sqrt(var/m))}


def allocate(weights, spread, cost, target_var, floor, margin=1.25):
    """Primarios por punto (plan_barrido.md, sección 6, un caso): M_j ∝ w_j·s_j/√c_j, escalados
    para que Σ w_j² s_j²/M_j = target_var, por margin y nunca bajo floor_j. Los puntos con
    w_j·s_j = 0 no necesitan primarios."""
    k = sum(w*s*math.sqrt(c) for w, s, c in zip(weights, spread, cost))/target_var
    return [max(f, math.ceil(margin*k*w*s/math.sqrt(c))) if w*s > 0 else 0
            for w, s, c, f in zip(weights, spread, cost, floor)]


def fold(weights, responses):
    """D_s = Σ w_j R_j y Var(D_s) = Σ w_j² Var R_j (puntos con semillas independientes)."""
    if len(weights) != len(responses):
        raise ValueError("un peso por punto de la grilla")
    if any(not (math.isfinite(r) and math.isfinite(v)) for r, v in responses):
        raise ValueError("falta un punto o una varianza: no se publica el total")
    return sum(w*r for w, (r, _) in zip(weights, responses)), sum(w*w*v for w, (_, v) in zip(weights, responses))


def covariance(weights_s, weights_t, variances):
    """Cov(D_s, D_t) = Σ w_sj w_tj Var R_j, para dos casos que comparten la curva."""
    return sum(a*b*v for a, b, v in zip(weights_s, weights_t, variances))


def crn_point(shield, control, n_events):
    """Un punto de escudo y control con CRN: (R1, R0, Var R1, Var R0, Cov). shield y control:
    {event_id: dosis del evento} de los eventos con depósito (los demás valen 0), de dos
    corridas con los mismos n_events primarios por event_id (se alinean por id, no por orden)."""
    n = n_events
    s1, s0 = sum(shield.values()), sum(control.values())
    var1 = (sum(x*x for x in shield.values())-s1*s1/n)/(n-1)
    var0 = (sum(x*x for x in control.values())-s0*s0/n)/(n-1)
    cov = (sum(x*control.get(eid, 0.0) for eid, x in shield.items())-s1*s0/n)/(n-1)
    return s1/n, s0/n, var1/n, var0/n, cov/n


def fold_pair(weights, points):
    """(D1, D0, V1, V0, C01) de un caso: puntos de crn_point plegados con los mismos pesos."""
    d1 = sum(w*p[0] for w, p in zip(weights, points))
    d0 = sum(w*p[1] for w, p in zip(weights, points))
    return (d1, d0, *(sum(w*w*p[k] for w, p in zip(weights, points)) for k in (2, 3, 4)))


def both_sexes(male, female):
    """(D1, D0, V1, V0, C01) de (AM + AF)/2: las corridas de cada sexo son independientes."""
    return (*(0.5*(a+b) for a, b in zip(male[:2], female[:2])), *(0.25*(a+b) for a, b in zip(male[2:], female[2:])))


def eta(d1, d0, v1, v0, c01, z=1.96):
    """η = 1 − D1/D0, su SE por el método delta (plan_barrido.md, sección 5) y el IC de
    Fieller para D1/D0. El IC es None (inconcluso) si D0 no está separado de cero."""
    value = 1.-d1/d0
    se = math.sqrt(max(v1/d0**2+d1*d1*v0/d0**4-2*d1*c01/d0**3, 0.0))
    a, b, c = d0*d0-z*z*v0, d0*d1-z*z*c01, d1*d1-z*z*v1
    disc = b*b-a*c
    if a <= 0 or disc < 0:
        return value, se, None
    return value, se, (1.-(b+math.sqrt(disc))/a, 1.-(b-math.sqrt(disc))/a)
