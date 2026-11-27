"""Procedencia de una corrida (R9 de docs/bitacora/auditoria_2026-09-30.md).

El binario anota en run.log su commit de git («Git commit: ...», del build) y
la lista de física, y EventStats.tsv lleva la geometría, la fuente y el campo
que usó (líneas «# procedencia»). Esto agrega lo que el binario no sabe: el
sha256 del binario y de los archivos de entrada, el commit del repositorio al
correr, la máquina y la fecha. Escribe <carpeta>/procedencia.json.

Si el commit del binario no es el del repositorio, el binario no se
recompiló después del último git pull: se marca y se avisa, sin detener la
corrida (un commit solo de documentación no cambia el binario).
"""
import hashlib
import json
import re
import socket
import subprocess
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def repo_commit():
    """Commit del repositorio, con «-sucio» si hay cambios sin commitear; None sin git."""
    try:
        commit = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True,
                                check=True).stdout.strip()
        dirty = subprocess.run(["git", "-C", str(REPO), "status", "--porcelain", "--untracked-files=no"],
                               capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None
    return commit+"-sucio" if dirty else commit


def outdated(binary_commit, repository_commit):
    """¿El binario se compiló de otro commit que el del repositorio? Sin datos, no se sabe (False)."""
    if not binary_commit or not repository_commit or binary_commit == "desconocido":
        return False
    return binary_commit.removesuffix("-sucio") != repository_commit.removesuffix("-sucio")


def write(work, binary, inputs):
    """work/procedencia.json. inputs: {nombre: ruta o None} de los archivos de entrada."""
    work = Path(work)
    log = (work/"run.log").read_text(errors="replace") if (work/"run.log").is_file() else ""
    built = re.search(r"Git commit: (\S+)", log)
    physics_list = re.search(r"Physics list: (\S+)", log)
    repository = repo_commit()
    report = {
        "fecha": datetime.now().isoformat(timespec="seconds"), "maquina": socket.gethostname(),
        "commit_repositorio": repository, "commit_binario": built[1] if built else None,
        "lista_fisica": physics_list[1] if physics_list else None,
        "binario": {"ruta": str(Path(binary).resolve()), "sha256": sha256(binary)},
        "entradas": {name: {"ruta": str(Path(path).resolve()), "sha256": sha256(path)}
                     for name, path in inputs.items() if path},
    }
    report["binario_desactualizado"] = outdated(report["commit_binario"], repository)
    (work/"procedencia.json").write_text(json.dumps(report, indent=2)+"\n")
    if report["binario_desactualizado"]:
        print(f"AVISO: el binario es del commit {report['commit_binario']} y el repositorio está en {repository}: "
              "recompilar (cmake --build build)", flush=True)
    return report
