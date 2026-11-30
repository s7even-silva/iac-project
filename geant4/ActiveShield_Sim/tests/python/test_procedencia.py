"""Procedencia de una corrida (scripts/procedencia.py, R9)."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"scripts"))
import procedencia  # noqa: E402


def test_outdated_binary_is_flagged_only_with_both_commits():
    assert procedencia.outdated("aaa", "bbb")
    assert not procedencia.outdated("aaa-sucio", "aaa")
    assert not procedencia.outdated("desconocido", "bbb")
    assert not procedencia.outdated(None, "bbb") and not procedencia.outdated("aaa", None)


def test_write_hashes_inputs_and_reads_the_log(tmp_path):
    (tmp_path/"run.log").write_text("Git commit: 0123abc\nPhysics list: QGSP_INCLXX_HP\n")
    binary, macro = tmp_path/"bin", tmp_path/"run.mac"
    binary.write_bytes(b"binario")
    macro.write_text("/run/beamOn 1\n")
    report = procedencia.write(tmp_path, binary, {"macro": macro, "mapa": None})
    saved = json.loads((tmp_path/"procedencia.json").read_text())
    assert saved == report
    assert report["commit_binario"] == "0123abc" and report["lista_fisica"] == "QGSP_INCLXX_HP"
    assert report["binario"]["sha256"] == procedencia.sha256(binary)
    assert set(report["entradas"]) == {"macro"}


# T9: corridas sintéticas con las líneas de procedencia que escribe el binario.
GDML = procedencia.REPO/"field"/"production"/"crewhat_niac_array.gdml"
HEADER = """# events_total {events}
# procedencia commit {commit} geant4 1142 lista_fisica {physics} hilos 4
# procedencia fuente especie GCR_H fase min angular cosine energia fija:{energy} (MeV/n){bias}
# procedencia geometria fantoma male/full offset_xy_m {x_bin},0 z_cm 0 nave_m 4.5,5 casco_cm 1.5 esfera_m 16 \
traza_max_m 96 mundo_m 17 bobinas {gdml} mapa {field_map} escala_campo {scale}
checkpoint\tM
"""
MACRO = """/phantom/setPhantomSex male
/spacecraft/sourceSphereRadius 16.0 m
/spacecraft/coilGeometry {gdml}
/spacecraft/phantomOffsetX {x} m
/spacecraft/fieldMap {field_map}
/spacecraft/fieldScale {scale}
/run/numberOfThreads 4
/random/setSeeds {seed} {seed2}
/gun/species GCR_H
/gun/phase min
/gun/angularDistribution cosine
/gun/fixedEnergyMeV {energy}
{bias_cmd}/run/beamOn {events}
"""


def make_run(root, name, field_map, *, x=0.0, seed=11, commit="abc123", physics="QGSP_INCLXX_HP", log="",
             x_bin=None, bias=None, bias_bin=None, events=1000):
    work = root/name
    work.mkdir(parents=True)
    v = dict(x=x, x_bin=x if x_bin is None else x_bin, seed=seed, seed2=seed+1, commit=commit, physics=physics,
             energy=1000.0, events=events, gdml=GDML, field_map=field_map, scale=1,
             bias_cmd=f"/gun/biasSphere {bias[0]} {bias[1]}\n" if bias else "",
             bias=f" sesgo esfera_m:{bias_bin[0]} alfa:{bias_bin[1]}" if bias_bin else "")
    (work/"EventStats.tsv").write_text(HEADER.format(**v))
    (work/"run.mac").write_text(MACRO.format(**v))
    (work/"run.log").write_text(f"Git commit: {commit}\nPhysics list: {physics}\n{log}")
    binary = field_map.parent/"bin"
    binary.write_bytes(b"binario")
    procedencia.write(work, binary, {"macro": work/"run.mac", "bobinas": GDML, "mapa": field_map,
                                     "categorias": field_map.parent/"categorias.txt"})
    return work


@pytest.fixture
def field(tmp_path, monkeypatch):
    """Un mapa falso con manifiesto (el de verdad pesa 168 MB)."""
    path = tmp_path/"mapa.bmap"
    path.write_bytes(b"mapa")
    (tmp_path/"categorias.txt").write_text("categorias\n")
    monkeypatch.setattr(procedencia, "known_inputs",
                        lambda: ({procedencia.sha256(path)}, {procedencia.sha256(GDML)}))
    return path


def test_consistent_runs_pass(tmp_path, field):
    make_run(tmp_path/"p3", "x0", field)
    make_run(tmp_path/"p3", "x4", field, x=4.0, seed=13)
    assert procedencia.check_runs([tmp_path/"p3"]) == []


def test_the_binary_has_to_do_what_the_macro_asked(tmp_path, field):
    make_run(tmp_path, "otra_x", field, x=4.0, x_bin=0.0)
    make_run(tmp_path, "sin_sesgo", field, seed=13, bias=(1, 0.5))
    make_run(tmp_path, "con_sesgo", field, seed=15, bias=(1, 0.5), bias_bin=(1, 0.5))
    problems = "\n".join(procedencia.check_runs([tmp_path]))
    assert "otra_x: x del fantoma (m): el macro pide 4.0 y el binario usó 0" in problems
    assert "sin_sesgo: sesgo" in problems
    assert "con_sesgo" not in problems


def test_dirty_binary_other_list_and_rejected_commands(tmp_path, field):
    make_run(tmp_path, "sucio", field, commit="abc123-sucio")
    make_run(tmp_path, "shielding", field, seed=13, physics="Shielding")
    make_run(tmp_path, "comando", field, seed=15, log="***** COMMAND NOT FOUND </gun/biasSphere 1 0.5> *****\n")
    problems = "\n".join(procedencia.check_runs([tmp_path]))
    assert "sucio: binario de commit abc123-sucio" in problems
    assert "shielding: lista de física Shielding" in problems
    assert "comando: run.log: «COMMAND NOT FOUND»" in problems
    assert procedencia.check_runs([tmp_path/"sucio"], allow_dirty=True) == []


def test_edited_macro_and_copied_run(tmp_path, field):
    work = make_run(tmp_path/"a", "x0", field)
    shutil.copytree(work, tmp_path/"b"/"x0_copia")
    assert any("corrida repetida" in p for p in procedencia.check_runs([tmp_path/"a", tmp_path/"b"]))
    (work/"run.mac").write_text((work/"run.mac").read_text().replace("/random/setSeeds 11", "/random/setSeeds 99"))
    assert any("run.mac cambió después de correr" in p for p in procedencia.check_runs([tmp_path/"a"]))


def test_one_map_with_manifest_and_one_geant4(tmp_path, field):
    other = tmp_path/"otro.bmap"
    other.write_bytes(b"otro mapa")
    make_run(tmp_path/"r", "x0", field)
    make_run(tmp_path/"r", "x4", other, x=4.0, seed=13)
    problems = procedencia.check_runs([tmp_path/"r"])
    assert "las corridas usan 2 archivos de mapa distintos" in problems
    assert any("sin manifiesto en field/production/" in p for p in problems)


def test_commits_are_compared_on_the_simulation_code():
    commits = ("1418d84", "b513c71", "1c34b10")
    if any(subprocess.run(["git", "-C", str(procedencia.REPO), "cat-file", "-e", c+"^{commit}"]).returncode
           for c in commits):
        pytest.skip("clon sin esa historia")
    assert procedencia.compatible("1418d84", "b513c71")  # b513c71 solo cambió documentación
    assert not procedencia.compatible("b513c71", "1c34b10")  # 1c34b10 cambió el generador
    assert procedencia.compatible("b513c71", "0"*40) is None
