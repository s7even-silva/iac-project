"""El Q medio de P0b (p0_icrp116.mean_quality_factor) con eventos sintéticos:
sin dispersión de Q el SE es cero, y con dispersión el SE del método delta
coincide con la dispersión real entre corridas."""
import random
import statistics
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import organos_p0  # noqa: E402
import p0_icrp116  # noqa: E402
from p0_icrp116 import mean_quality_factor  # noqa: E402


def rows(events, m):
    """Filas category y category_Q de EventStats.tsv para eventos (d, h), más los vacíos hasta m."""
    s = lambda f: repr(sum(f(d, h) for d, h in events))  # noqa: E731
    d = {"M": str(m), "S1_J": s(lambda d, h: d), "S2_J2": s(lambda d, h: d*d)}
    h = {"M": str(m), "S1_J": s(lambda d, h: h), "S2_J2": s(lambda d, h: h*h), "S_DQ_J2": s(lambda d, h: d*h)}
    return d, h


def synthetic_run(rng, m, p=0.05):
    """Depósitos exponenciales; Q de 1 en la mayoría de los eventos y de 5 a 20 en algunos."""
    events = []
    for _ in range(m):
        if rng.random() < p:
            d = rng.expovariate(1.0)
            events.append((d, d*(rng.uniform(5, 20) if rng.random() < 0.1 else 1.0)))
    return events


class MeanQualityFactorTests(unittest.TestCase):
    def test_constant_q_has_no_error(self):
        rng = random.Random(1)
        events = [(d, 2.5*d) for d in (rng.expovariate(1.0) for _ in range(500))]
        q, se = mean_quality_factor(*rows(events, 10_000))
        self.assertAlmostEqual(q, 2.5, places=12)
        self.assertLess(se, 1e-6*q)  # solo el redondeo de la resta de momentos

    def test_delta_method_matches_spread_between_runs(self):
        rng = random.Random(2)
        m = 20_000
        results = [mean_quality_factor(*rows(synthetic_run(rng, m), m)) for _ in range(300)]
        spread = statistics.stdev(q for q, _ in results)
        se = statistics.fmean(se for _, se in results)
        self.assertTrue(0.85 < se/spread < 1.15, (se, spread))


class IonReferenceTests(unittest.TestCase):
    def test_every_ion_point_has_ddcc_for_the_criterion_organs(self):
        import csv
        with open(Path(p0_icrp116.HERE)/"referencias"/"ddcc_phits_iso_am.csv") as f:
            ddcc = {(r["particula"], float(r["energia_mev_por_nucleon"]), r["organo_icrp"]): float(r["D_pGy_cm2"])
                    for r in csv.DictReader(l for l in f if not l.startswith("#"))}
        for ion, energy in p0_icrp116.ION_POINTS:
            for organ in organos_p0.ION_TOLERANCE:
                self.assertGreater(ddcc.get((ion, energy, organ), 0.0), 0.0, (ion, energy, organ))


if __name__ == "__main__":
    unittest.main()
