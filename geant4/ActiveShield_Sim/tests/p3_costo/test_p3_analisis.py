"""El análisis de P3 (p3_costo.py) con corridas sintéticas: M_min es el primer
checkpoint en que E pasa D4, la confirmación dobla los primarios en la ronda
siguiente y el M_min del punto es el mayor de las tres configuraciones."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p3_costo  # noqa: E402

HEADER = ("checkpoint\tM\tkind\tid\tS1_J\tS2_J2\tn_nonzero\tmax_J\tmax_event_id\tmean_J\tse_mean_J\tS3_J3\tS4_J4"
          "\tvov\tS_DQ_J2\n")


def write_run(work, rows, events, seconds=100.0, threads=4):
    """rows: [(checkpoint, M, pasa D4)] de la fila category_Q E."""
    work.mkdir(parents=True)
    lines = []
    for checkpoint, m, ok in rows:
        nonzero, mean = (300, 2e-12) if ok else (100, 2e-12)
        s1 = mean*m
        lines.append(f"{checkpoint}\t{m}\tcategory_Q\tE\t{s1}\t1e-20\t{nonzero}\t{0.05*s1}\t3\t{mean}\t{mean/10}\t0\t0\t"
                     f"{0.05 if ok else 0.5}\t0\n")
    (work/"EventStats.tsv").write_text("# sintético\n"+HEADER+"".join(lines))
    (work/"tiempo.json").write_text(json.dumps({"events": events, "seconds": seconds, "threads": threads}))


class P3AnalysisTests(unittest.TestCase):
    def test_minimum_events_and_confirmation_rounds(self):
        with tempfile.TemporaryDirectory() as tmp:
            point = Path(tmp)/"proton_150"
            point.mkdir()
            (point/"sonda.json").write_text(json.dumps({"fraction": 1e-3, "with_deposit": 200,
                                                        "core_seconds_per_event": 0.01}))
            m0 = 200000
            write_run(point/"explorar_r1", [(m0, m0, False), (2*m0, 2*m0, False), (4*m0, 4*m0, True),
                                            (8*m0, 8*m0, True), (-1, 16*m0, True)], 16*m0)
            write_run(point/"confirmar_escudo_x0_r1", [(-1, 4*m0, True)], 4*m0)
            write_run(point/"confirmar_escudo_x4_r1", [(-1, 4*m0, False)], 4*m0)
            write_run(point/"confirmar_escudo_x4_r2", [(-1, 8*m0, True)], 8*m0)
            self.assertEqual(p3_costo.exploration(point)[0], 4*m0)
            self.assertEqual(p3_costo.confirmation(point, "control_x0", 4*m0), (None, 0, 1))  # falta correr
            write_run(point/"confirmar_control_x0_r1", [(-1, 4*m0, True)], 4*m0)
            s = p3_costo.summarize(point)
            self.assertEqual(s["status"], "confirmado")
            self.assertEqual(s["M_confirmed"], {"escudo_x0": 4*m0, "escudo_x4": 8*m0, "control_x0": 4*m0})
            self.assertEqual(s["M_min"], 8*m0)
            self.assertAlmostEqual(s["sigma_E_Q"], 2e-13*(16*m0)**0.5)
            self.assertEqual(set(s["by_config"]), {"escudo_x0", "escudo_x4", "control_x0"})

    def test_point_without_deposits_and_seeds(self):
        with tempfile.TemporaryDirectory() as tmp:
            point = Path(tmp)/"proton_30"
            point.mkdir()
            (point/"sonda.json").write_text(json.dumps({"fraction": 0.0, "with_deposit": 0,
                                                        "core_seconds_per_event": 0.001}))
            self.assertEqual(p3_costo.summarize(point)["status"], "sin depósito")
        seeds = {p3_costo.seeds(i, stage, r) for _, _, i in p3_costo.points() for stage in p3_costo.STAGE
                 for r in (1, 2, 3)}
        self.assertEqual(len(seeds), len(p3_costo.points())*len(p3_costo.STAGE)*3)
        self.assertLess(max(s for s, _ in seeds), 2026300000)


if __name__ == "__main__":
    unittest.main()
