"""T8 de docs/bitacora/plan_barrido.md (sección 8): las semillas de todos los
pilotos son distintas, también entre pilotos, y caben en el RNG.

Cada corrida usa (s, s + 1); se enumeran todas las que permite cada piloto
hasta sus límites (semillas por punto, partes, rondas), aunque el diseño use
menos. MixMax toma 32 bits de cada semilla; se exige 0 < s < 2³¹. La única
repetición intencional es la CRN de P6: escudo y control_crn comparten el
modo 0, por eso P6 se enumera por modo y no por corrida.

El barrido usa el bloque de scripts/claves_trabajo.py (BASE_V2 + 2k), sobre
todos los pilotos."""
import sys
from collections import defaultdict
from pathlib import Path

TESTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TESTS.parent/"scripts"))
for folder in ("p0_normalizacion", "p1_radio", "scorer_por_evento", "p3_costo", "p4_grilla", "p5_sesgo",
               "p6_eta"):
    sys.path.insert(0, str(TESTS/folder))
import claves_trabajo  # noqa: E402
import especies  # noqa: E402
import p0_icrp116  # noqa: E402
import p1_radio  # noqa: E402
import p2_estimador  # noqa: E402
import p3_costo  # noqa: E402
import p4_grilla  # noqa: E402
import p5_sesgo  # noqa: E402
import p6_eta  # noqa: E402


def pilot_seeds():
    """{piloto: [(s, s + 1), ...]} de todas las corridas posibles."""
    configs4 = list(p4_grilla.CONFIGS)
    strata = max(len(v) for v in p4_grilla.STRATA.values())+1  # cota de estratos por caso
    return {
        "P0": [p0_icrp116.seeds(i, s) for i in range(len(p0_icrp116.POINTS))
               for s in range(p0_icrp116.MAX_SEEDS)],
        "P1": [p1_radio.seeds(case, run, part) for case in p1_radio.CASES for run in p1_radio.RUN_INDEX
               for part in range(1, p1_radio.MAX_PARTS+1)],
        "P2": [p2_estimador.seeds(case, offset) for case in p2_estimador.CASES for offset in (0, 5)],
        "P3": [p3_costo.seeds(i, stage, rnd) for _, _, i in p3_costo.points() for stage in p3_costo.STAGE
               for rnd in range(1, p3_costo.MAX_ROUNDS+1)],
        "P4": [p4_grilla.seeds("referencia", c, config, part, k) for c in range(len(p4_grilla.CASES))
               for config in configs4 for part in range(1, 21) for k in range(strata)]
              + [p4_grilla.seeds("puntos", list(especies.GRID).index(particle), config, part, j)
                 for particle, grid in especies.GRID.items() for config in configs4 for part in range(1, 21)
                 for j in range(len(grid))],
        "P5": [p5_sesgo.seeds(k, i, config, stage, rnd) for k in p5_sesgo.CANDIDATES
               for _, _, i in p5_sesgo.points() for config in p5_sesgo.CONFIGS for stage in (0, 1)
               for rnd in range(1, p5_sesgo.MAX_ROUNDS+1)],
        "P6": [p6_eta.seeds(case, sex, part, j, mode) for case in p6_eta.CASES for sex in p6_eta.SEXES
               for part in range(1, 26) for j in range(max(len(g) for g in especies.GRID.values()))
               for mode in (0, 1)],
    }


def test_seeds_are_unique_across_pilots_and_fit_the_rng():
    owner = defaultdict(set)
    for pilot, pairs in pilot_seeds().items():
        assert len(set(pairs)) == len(pairs), f"{pilot}: dos corridas con las mismas semillas"
        for s1, s2 in pairs:
            assert s2 == s1+1
            for s in (s1, s2):
                assert 0 < s < 2**31, f"{pilot}: semilla {s} fuera del rango"
                owner[s].add(pilot)
    shared = {s: p for s, p in owner.items() if len(p) > 1}
    assert not shared, f"semillas en más de un piloto: {sorted(shared.items())[:5]}"
    counts = defaultdict(int)
    for pilot, pairs in pilot_seeds().items():
        for s1, s2 in pairs:
            counts[s1] += 1
            counts[s2] += 1
    assert max(counts.values()) == 1, "un entero aparece en dos corridas (s + 1 de una es s de otra)"


def test_limits_are_enforced():
    import pytest
    with pytest.raises(ValueError):
        p0_icrp116.seeds(0, p0_icrp116.MAX_SEEDS)
    with pytest.raises(ValueError):
        p1_radio.seeds("p70_x0", "control", p1_radio.MAX_PARTS+1)
    with pytest.raises(ValueError):
        p4_grilla.seeds("puntos", 0, "escudo_x0", 21, 0)
    with pytest.raises(ValueError):
        p6_eta.seeds("SEP_p_max", "male", 26, 0, 0)


def test_sweep_block_is_above_every_pilot_and_fits():
    top = max(s for pairs in pilot_seeds().values() for pair in pairs for s in pair)
    assert claves_trabajo.seeds(0)[0] > top
    assert claves_trabajo.seeds(claves_trabajo.MAX_K-1)[1] < 2**31
    import pytest
    with pytest.raises(ValueError):
        claves_trabajo.seeds(claves_trabajo.MAX_K)


def test_registry_only_grows_and_shares_seeds_between_shield_and_control(tmp_path):
    import pytest
    path = tmp_path/"claves.tsv"
    a = claves_trabajo.key("proton", 1000, 0, "male")
    b = claves_trabajo.key("proton", (90, 110), 4, "female", repetition=1)
    assert claves_trabajo.register([a, b], path) == {a: 0, b: 1}
    c = claves_trabajo.key("alpha", 300, 0, "male")
    # Una clave nueva va al final: las de antes no cambian; registrar de nuevo no duplica.
    assert claves_trabajo.register([c, a], path) == {c: 2, a: 0}
    assert claves_trabajo.load(path) == {a: 0, b: 1, c: 2}
    # La clave no lleva fieldScale: escudo y control del mismo punto usan el mismo k (CRN).
    assert claves_trabajo.key("proton", 1000, 0, "male") == a
    lines = path.read_text().splitlines()
    path.write_text("\n".join([lines[0], lines[2], lines[1], lines[3]])+"\n")
    with pytest.raises(ValueError):
        claves_trabajo.load(path)
