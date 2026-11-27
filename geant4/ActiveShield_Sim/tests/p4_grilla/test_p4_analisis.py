"""El análisis de P4 (p4_grilla.py) con respuestas sintéticas sin ruido: con
una respuesta lineal en ln E la curva coincide con la referencia
estratificada; con un pico angosto entre dos puntos no coincide, y el
indicador de refinamiento señala los puntos vecinos al pico."""
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p4_grilla  # noqa: E402
import posproceso  # noqa: E402


def stratum_means(response, edges, spectrum, n=4000):
    """Media exacta de R en cada estrato con la densidad Φ (integración fina en ln E)."""
    energies, fluxes = spectrum
    out = []
    for lo, hi in zip(edges, edges[1:]):
        xs = [math.log(lo)+(math.log(hi)-math.log(lo))*k/n for k in range(n+1)]
        w = [posproceso._flux(energies, fluxes, math.exp(x))*math.exp(x) for x in xs]
        num = sum(0.5*(response(math.exp(a))*wa+response(math.exp(b))*wb)*(b-a)
                  for a, b, wa, wb in zip(xs, xs[1:], w, w[1:]))
        den = sum(0.5*(wa+wb)*(b-a) for a, b, wa, wb in zip(xs, xs[1:], w, w[1:]))
        out.append((num/den, 0.0))
    return out


class P4AnalysisTests(unittest.TestCase):
    def setUp(self):
        _, self.grid, self.weights, self.edges, self.strata_w, self.spectrum = p4_grilla.case_setup("GCR_H_min")

    def evaluate(self, response):
        curve = [(response(e), 0.0) for e in self.grid]
        reference = stratum_means(response, self.edges, self.spectrum)
        d0 = posproceso.fold(self.strata_w, reference)[0]
        return curve, p4_grilla.compare(self.weights, curve, self.strata_w, reference, d0), d0

    def test_response_linear_in_log_energy_is_exact(self):
        _, result, _ = self.evaluate(lambda e: 2.0+0.3*math.log(e))
        self.assertLess(abs(result["epsilon"]), 1e-6)
        self.assertTrue(result["equivalent_B"])

    def test_narrow_peak_between_points_fails_and_points_to_it(self):
        peak = lambda e: 1.0+20.0*math.exp(-((math.log(e)-math.log(121.0))/0.03)**2)  # noqa: E731
        curve, result, d0 = self.evaluate(peak)
        self.assertFalse(result["equivalent_B"])
        indicator = p4_grilla.refinement(self.grid, self.spectrum, curve, d0)
        worst = max(indicator, key=indicator.get)
        self.assertIn(worst, ("113", "130"))

    def test_tail_bound(self):
        curve = [(1.0, 0.0)]*len(self.grid)
        below, above = posproceso.outside_grid(self.grid, *self.spectrum)
        self.assertAlmostEqual(p4_grilla.tail_bound(self.grid, self.spectrum, curve, 2.0), (below+2*above)/2.0)

    def test_seeds_are_unique_and_inside_the_p4_block(self):
        seeds = {p4_grilla.seeds("referencia", c, cfg, part, k) for c in range(6) for cfg in p4_grilla.CONFIGS
                 for part in range(1, 21) for k in range(8)}
        seeds |= {p4_grilla.seeds("puntos", p, cfg, part, j) for p in range(2) for cfg in p4_grilla.CONFIGS
                  for part in range(1, 21) for j in range(21)}
        self.assertEqual(len(seeds), 6*3*20*8+2*3*20*21)
        self.assertTrue(all(2026300000 <= s < 2026400000 for s, _ in seeds))


if __name__ == "__main__":
    unittest.main()
