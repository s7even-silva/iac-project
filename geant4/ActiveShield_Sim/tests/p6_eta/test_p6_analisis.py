"""El análisis de P6 (p6_eta.py) con corridas sintéticas: con CRN el escudo y
el control están correlacionados por evento y el IC de η es más angosto que
con semillas independientes; el criterio usa el IC de Fieller con CRN."""
import json
import random
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p6_eta  # noqa: E402

HEADER = ("checkpoint\tM\tkind\tid\tS1_J\tS2_J2\tn_nonzero\tmax_J\tmax_event_id\tmean_J\tse_mean_J\tS3_J3\tS4_J4"
          "\tvov\tS_DQ_J2\n")
N = 20000


def write_run(work, values):
    """Una corrida sintética: EventStats.tsv que pasa D4 y el archivo por evento con la columna E_Q."""
    work.mkdir(parents=True)
    s1 = sum(values.values())
    (work/"EventStats.tsv").write_text("# sintético\n"+HEADER+f"-1\t{N}\tcategory_Q\tE\t{s1}\t0\t{len(values)}\t"
                                       f"{max(values.values())}\t0\t{s1/N}\t0\t0\t0\t0.01\t0\n")
    rows = "".join(f"{eid}\t{v}\n" for eid, v in sorted(values.items()))
    (work/"EventCategories.tsv").write_text(f"# events_total {N}\nevent_id\tE_Q\n"+rows)


class P6AnalysisTests(unittest.TestCase):
    def test_common_random_numbers_narrow_the_interval(self):
        rng = random.Random(11)
        plan = {"grid": {"alpha": [1000.0, 3000.0]}, "events": {"1000": N, "3000": N}}
        with tempfile.TemporaryDirectory() as tmp:
            for sex in p6_eta.SEXES:
                for energy in ("1000", "3000"):
                    control = {e: rng.expovariate(1.0) for e in range(N) if rng.random() < 0.05}
                    shield = {e: x*rng.uniform(0.7, 0.95) for e, x in control.items() if rng.random() < 0.9}
                    other = {e: rng.expovariate(1.0) for e in range(N) if rng.random() < 0.05}
                    base = Path(tmp)/"GCR_He_min"/sex/energy
                    for name, values in (("escudo", shield), ("control_crn", control), ("control_ind", other)):
                        write_run(base/name/"parte_1_de_1", values)
            result = p6_eta.analyze_case(tmp, "GCR_He_min", plan)
        crn, ind = result["crn"], result["ind"]
        self.assertTrue(result["d4"])
        self.assertGreater(crn["correlation"], 0.8)
        self.assertLess(crn["half_width"], ind["half_width"])
        self.assertGreater(result["variance_ratio_ind_over_crn"], 2)
        self.assertAlmostEqual(crn["eta"], 1-0.9*0.825, delta=0.03)
        self.assertEqual(result["approved"], crn["half_width"] <= p6_eta.dp.DELTA_ETA/2)

    def test_seeds_are_unique_and_inside_the_p6_block(self):
        seeds = {p6_eta.seeds(c, s, part, j, m) for c in p6_eta.CASES for s in p6_eta.SEXES
                 for part in range(1, 26) for j in range(21) for m in (0, 1)}
        self.assertEqual(len(seeds), 2*2*25*21*2)
        self.assertTrue(all(2026400000 <= s < 2026600000 for s, _ in seeds))
        self.assertEqual(json.loads(json.dumps(p6_eta.CASES))["SEP_p_max"], ["SEP_p", "max"])


if __name__ == "__main__":
    unittest.main()
