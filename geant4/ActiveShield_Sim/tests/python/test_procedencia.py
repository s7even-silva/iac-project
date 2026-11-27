"""Procedencia de una corrida (scripts/procedencia.py, R9)."""
import json
import sys
from pathlib import Path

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
