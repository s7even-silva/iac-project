"""El análisis de P5 (p5_sesgo.py) con corridas sintéticas: la sonda decide
qué se corre y con cuántos primarios, una fuente sesgada sin sesgo en la
media aprueba la equivalencia y una con +10% no, el z de Bonferroni marca
una comparación aislada, y la decisión por punto exige ganancia en las tres
configuraciones de P3."""
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p5_sesgo  # noqa: E402
import posproceso  # noqa: E402

HEADER = ("checkpoint\tM\tkind\tid\tS1_J\tS2_J2\tn_nonzero\tmax_J\tmax_event_id\tmean_J\tse_mean_J\tS3_J3\tS4_J4"
          "\tvov\tS_DQ_J2\n")
COLUMNS = HEADER.strip().split("\t")


def row(m, hits, value):
    """Fila de E de una corrida con `hits` eventos de valor `value` y el resto en cero (momentos exactos)."""
    raw = {"M": m, "S1_J": hits*value, "S2_J2": hits*value**2, "S3_J3": hits*value**3, "S4_J4": hits*value**4,
           "n_nonzero": hits, "max_J": value}
    return {**posproceso.merge_rows([raw]), "checkpoint": "-1", "kind": "category_Q", "id": "E", "max_event_id": "0",
            "S_DQ_J2": "0"}


def write_run(work, m, hits, value, core_seconds):
    work.mkdir(parents=True)
    r = row(m, hits, value)
    (work/"EventStats.tsv").write_text("# sintético\n"+HEADER+"\t".join(str(r[c]) for c in COLUMNS)+"\n")
    (work/"tiempo.json").write_text(json.dumps({"events": m, "seconds": core_seconds*m/4, "threads": 4}))


class Args:
    def __init__(self, p3_dir, out_dir):
        self.p3_dir, self.out_dir, self.particle, self.points = p3_dir, out_dir, None, None


class P5AnalysisTests(unittest.TestCase):
    # Las corridas sintéticas no tienen procedencia; T9 tiene su test (tests/python/test_procedencia.py).
    @mock.patch.object(p5_sesgo.procedencia, "require", lambda *roots: None)
    def test_probe_plan_and_decision(self):
        mean = 1e-15
        with tempfile.TemporaryDirectory() as tmp:
            p3, out = Path(tmp)/"p3", Path(tmp)/"p5"
            out.mkdir()
            for energy in (150, 2000):
                point = p3/f"proton_{energy}"
                # Referencia de P3 (ley coseno): 10⁵ eventos con depósito en 10⁸, 5 ms por primario.
                write_run(point/"explorar_r1", 10**8, 10**5, mean*1000, 0.005)
                for config in p5_sesgo.CONFIGS:
                    write_run(point/f"confirmar_{config}_r1", 10**8, 10**5, mean*1000, 0.005)
                    base = out/f"proton_{energy}"/config
                    # Con sesgo: en 2000 MeV el 15% deposita con peso chico (ganancia ~15 con alfa = 0.5);
                    # alfa = 0.9 y el punto de 150 MeV, poca ganancia.
                    good = energy == 2000
                    write_run(base/"r1_a0.5"/"sonda", 2000, 300 if good else 2, mean*2000/(300 if good else 2),
                              0.05)
                    write_run(base/"r1_a0.9"/"sonda", 2000, 30, mean*2000/30, 0.05)
            p5_sesgo.plan(Args(p3, out))
            plan = json.loads((out/"p5_plan.json").read_text())["entries"]
            entry = plan["proton_2000/escudo_x0/r1_a0.5"]
            self.assertEqual(entry["status"], "correr")
            self.assertGreater(entry["probe_gain"], 10)
            sigma_b = math.sqrt(300*(mean*2000/300)**2/2000-mean**2)
            se_ref = float(p5_sesgo.reference(p3, "proton", 2000.0, "escudo_x0")[0]["se_mean_J"])
            self.assertAlmostEqual(entry["events"]/(1.25*(2*sigma_b/se_ref)**2), 1, delta=1e-3)
            for key in ("proton_2000/escudo_x0/r1_a0.9", "proton_150/escudo_x0/r1_a0.5"):
                self.assertTrue(plan[key]["status"].startswith("no conviene"), key)

            # Corridas principales sin sesgo en la media, salvo en control_x0 (+10%).
            for config in p5_sesgo.CONFIGS:
                m = plan[f"proton_2000/{config}/r1_a0.5"]["events"]
                hits = round(0.15*m)
                shift = 1.1 if config == "control_x0" else 1.0
                write_run(out/"proton_2000"/config/"r1_a0.5"/"corrida_r1", m, hits, shift*mean*m/hits, 0.05)
            p5_sesgo.analyze(Args(p3, out))
            result = json.loads((out/"p5_resumen.json").read_text())
            verdict = result["verdicts"]["r1_a0.5"]
            self.assertEqual(len(verdict["comparisons"]), 3)
            self.assertFalse(verdict["approved"])  # el +10% en control saca a ε̄ de ±B
            self.assertEqual(result["decision"], {"proton_2000": None})

            # Sin el +10%, aprueba y el punto usa el candidato.
            work = out/"proton_2000"/"control_x0"/"r1_a0.5"/"corrida_r1"
            m = plan["proton_2000/control_x0/r1_a0.5"]["events"]
            for f in work.iterdir():
                f.unlink()
            work.rmdir()
            write_run(work, m, round(0.15*m), mean*m/round(0.15*m), 0.05)
            p5_sesgo.analyze(Args(p3, out))
            result = json.loads((out/"p5_resumen.json").read_text())
            self.assertTrue(result["verdicts"]["r1_a0.5"]["approved"])
            self.assertEqual(result["decision"], {"proton_2000": "r1_a0.5"})

    def test_equivalence_and_bonferroni(self):
        flat = [(0.001, 0.004)]*20
        self.assertTrue(p5_sesgo.equivalence(flat)["approved"])
        self.assertFalse(p5_sesgo.equivalence([(0.03, 0.004)]*20)["approved"])
        lone = p5_sesgo.equivalence(flat[:19]+[(0.05, 0.01)])
        self.assertEqual(lone["outliers"], [19])
        self.assertFalse(lone["approved"])
        self.assertFalse(p5_sesgo.equivalence([(0.0, 0.03)]*4)["precise_enough"])

    def test_decide_needs_gain_in_every_configuration(self):
        a = {"escudo_x0": (10, 3, 30), "escudo_x4": (8, 2, 20), "control_x0": (20, 5, 50)}
        b = {"escudo_x0": (12, 4, 40), "escudo_x4": (5, 1.5, 15), "control_x0": (30, 9, 90)}
        self.assertEqual(p5_sesgo.decide({"A": a, "B": b}), "A")
        self.assertEqual(p5_sesgo.decide({"A": {**a, "escudo_x4": (3, 0.9, 9)}, "B": b}), "B")
        self.assertIsNone(p5_sesgo.decide({"A": {k: v for k, v in a.items() if k != "control_x0"}}))

    def test_gain_and_seeds(self):
        ref, biased = row(10**6, 1000, 1e-12), row(10**4, 2000, 5e-15)
        g, lo, hi = p5_sesgo.gain(ref, 0.005, biased, 0.05)
        expected = p5_sesgo.spread(ref)**2*0.005/(p5_sesgo.spread(biased)**2*0.05)
        self.assertAlmostEqual(g/expected, 1, places=12)
        self.assertAlmostEqual(math.log(hi/g), 1.96*math.sqrt(float(ref["vov"])+float(biased["vov"])), places=12)
        self.assertAlmostEqual(math.log(g/lo), math.log(hi/g), places=12)
        seeds = {p5_sesgo.seeds(k, i, c, stage, r) for k in p5_sesgo.CANDIDATES for _, _, i in p5_sesgo.points()
                 for c in p5_sesgo.CONFIGS for stage in (0, 1) for r in (1, 2, 3)}
        self.assertEqual(len({s for pair in seeds for s in pair}), 2*len(seeds))
        self.assertGreaterEqual(min(s for s, _ in seeds), 2026600000)  # sobre el bloque de P6
        self.assertLess(max(s for s, _ in seeds), 2026700000)


if __name__ == "__main__":
    unittest.main()
