"""Post-proceso v2 (scripts/posproceso.py, tejidos.py, especies.py).

T7 (funciones base): la suma de los pesos de la curva de respuesta es la
    integral del espectro en la grilla (1e-9), y cada peso coincide con su
    forma cerrada para un flujo constante.
T11: los w_T de ICRP 103 suman 1, hay 13 restantes por sexo, cada tejido
    tiene masa en su sexo, y la categoría E da la dosis de un campo uniforme.
η con CRN: el SE del método delta coincide con la dispersión real entre
    réplicas y el IC de Fieller cubre ~95%.
"""
import math
import random
import statistics
import sys
from pathlib import Path

import pytest

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT/"scripts"))
import aggregate_organ_doses as agg  # noqa: E402
import especies  # noqa: E402
import posproceso  # noqa: E402
import tejidos  # noqa: E402

ICRP = PROJECT/"build"/"ICRPdata"
AREA = math.pi*1600.0**2  # esfera de 16 m, en cm²


def log_grid(lo, hi, n):
    return [lo*(hi/lo)**(i/(n-1)) for i in range(n)]


@pytest.mark.parametrize("case", sorted(especies.CASES))
def test_t7_hat_weights_add_up_to_the_spectrum_integral(case):
    _, energies, fluxes, _ = especies.spectrum(*case)
    grid = log_grid(energies[0]*1.5, energies[-1]/1.5, 14)
    weights = posproceso.hat_weights(grid, energies, fluxes, AREA)
    assert all(w >= 0 for w in weights)
    exact = AREA*posproceso.integral_between(energies, fluxes, grid[0], grid[-1])
    assert math.isclose(sum(weights), exact, rel_tol=1e-9)
    below, above = posproceso.outside_grid(grid, energies, fluxes)
    total = posproceso.integral_between(energies, fluxes, energies[0], energies[-1])
    assert math.isclose(below+sum(weights)/AREA+above, total, rel_tol=1e-9)


def test_hat_weights_match_the_closed_form_for_a_constant_flux():
    grid = [10.0, 30.0, 200.0, 1000.0]
    weights = posproceso.hat_weights(grid, [1.0, 1e4], [2.0, 2.0], 1.0)
    expected = [0.0]*len(grid)
    for i in range(len(grid)-1):
        e, width = grid[i], math.log(grid[i+1]/grid[i])
        expected[i] += 2.0*e*(math.exp(width)-1-width)/width          # ∫ (1−t) dE
        expected[i+1] += 2.0*e*(math.exp(width)*(width-1)+1)/width    # ∫ t dE
    for w, x in zip(weights, expected):
        assert math.isclose(w, x, rel_tol=1e-10)


def test_fold_is_exact_for_a_response_linear_in_log_energy():
    _, energies, fluxes, _ = especies.spectrum("GCR_H", "min")
    grid = log_grid(20.0, 5e4, 9)
    response = lambda e: 3.0+0.5*math.log(e)  # noqa: E731
    weights = posproceso.hat_weights(grid, energies, fluxes, 1.0)
    folded, variance = posproceso.fold(weights, [(response(e), 0.0) for e in grid])
    # Integral directa con trapecios muy finos en ln E.
    n = 200_000
    xs = [math.log(grid[0])+(math.log(grid[-1])-math.log(grid[0]))*k/n for k in range(n+1)]
    f = [response(math.exp(x))*posproceso._flux(energies, fluxes, math.exp(x))*math.exp(x) for x in xs]
    direct = sum(0.5*(a+b)*(xs[1]-xs[0]) for a, b in zip(f, f[1:]))
    assert math.isclose(folded, direct, rel_tol=1e-6) and variance == 0.0
    with pytest.raises(ValueError):
        posproceso.fold(weights, [(1.0, math.nan)]+[(1.0, 0.0)]*(len(grid)-1))


@pytest.mark.parametrize("sex", ["male", "female"])
def test_t11_tissue_weights_and_effective_dose_category(sex):
    assert math.isclose(sum(tejidos.W_T.values()), 1.0, rel_tol=1e-12)
    assert len(tejidos.REMAINDER) == 13
    if not ICRP.is_dir():
        pytest.skip("sin build/ICRPdata")
    metadata = agg.load_organ_metadata(ICRP, sex)
    masses = agg.load_organ_masses_kg(ICRP, sex)
    rbm = agg.build_rbm_organ_fractions(metadata, agg.load_rbm_fraction_by_tissue(ICRP, sex))
    tissues = tejidos.tissue_weights(metadata, rbm, sex)
    assert set(tejidos.W_T)-{"Remainder"} | set(tejidos.REMAINDER) == set(tissues)
    for name, organs in tissues.items():
        assert all(masses[o] > 0 for o, _ in organs), (sex, name)
    # Campo uniforme: la misma dosis d en cada órgano da E = d y la misma media en los restantes.
    d = 2.5e-3
    energy = {o: d*m for o, m in masses.items()}
    effective = sum(k*energy[o] for o, k in tejidos.effective_weights(tissues, masses).items())
    remainder = sum(k*energy[o] for o, k in tejidos.remainder_weights(tissues, masses).items())
    assert math.isclose(effective, d, rel_tol=1e-12) and math.isclose(remainder, d, rel_tol=1e-12)


def test_eta_with_common_random_numbers():
    """Escudo y control con los mismos primarios: el escudo deja ~40% de la dosis, con
    eventos en que la quita entera. Réplicas independientes de un caso de 3 puntos."""
    rng = random.Random(7)
    weights = [2.0, 1.0, 0.5]
    n = 4000
    results = []
    for _ in range(300):
        points = []
        for scale in (1.0, 3.0, 9.0):
            control, shield = {}, {}
            for eid in range(n):
                if rng.random() < 0.05:
                    x = scale*rng.expovariate(1.0)
                    control[eid] = x
                    if rng.random() < 0.6:
                        shield[eid] = x*rng.uniform(0.3, 0.9)
            points.append(posproceso.crn_point(shield, control, n))
        results.append(posproceso.eta(*posproceso.fold_pair(weights, points)))
    true_eta = 1-0.6*0.6  # P(sobrevive) × media de la fracción que queda
    spread = statistics.stdev(e for e, _, _ in results)
    se = statistics.fmean(s for _, s, _ in results)
    assert 0.9 < se/spread < 1.1, (se, spread)
    covered = sum(lo <= true_eta <= hi for _, _, (lo, hi) in results)/len(results)
    assert 0.92 <= covered <= 0.98, covered


def test_both_sexes_and_unbounded_fieller():
    male, female = (2.0, 4.0, 0.1, 0.2, 0.05), (1.0, 2.0, 0.3, 0.4, 0.1)
    assert posproceso.both_sexes(male, female) == pytest.approx((1.5, 3.0, 0.1, 0.15, 0.0375))
    _, _, interval = posproceso.eta(1.0, 0.1, 0.01, 0.01, 0.0)  # D0 a 1 sigma de cero
    assert interval is None
