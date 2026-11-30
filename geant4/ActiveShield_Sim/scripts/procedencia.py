"""Procedencia de una corrida (R9 de docs/bitacora/auditoria_2026-09-30.md).

El binario anota en run.log su commit de git («Git commit: ...», del build) y
la lista de física, y EventStats.tsv lleva la geometría, la fuente y el campo
que usó (líneas «# procedencia»). Esto agrega lo que el binario no sabe: el
sha256 del binario y de los archivos de entrada, el commit del repositorio al
correr, la máquina y la fecha. Escribe <carpeta>/procedencia.json.

Si el commit del binario no es el del repositorio, el binario no se
recompiló después del último git pull: se marca y se avisa, sin detener la
corrida (un commit solo de documentación no cambia el binario).

T9 (plan_barrido.md, sección 7) para el reparto a mano en el laboratorio:
`check_runs` revisa un conjunto de corridas antes de analizarlas juntas, y
los análisis de P3–P6 lo exigen. Por corrida: el binario hizo lo que pedía
su macro (sexo, posición, radio, fieldScale, mapa, especie, fase, ley
angular, energía, sesgo y M, contra las líneas «# procedencia» que escribe
el binario), el macro es el mismo que se registró (sha256), el log no tiene
comandos rechazados, la lista de física es la de design_parameters y el
commit del binario no está sucio. Entre corridas: un solo Geant4, un solo
mapa y un solo GDML, ambos con manifiesto en field/production/, las mismas
categorías por sexo, ninguna corrida repetida (mismas semillas y mismo
macro) y binarios de commits que no difieren en el código de la
simulación (SIM_PATHS; un commit solo de documentación o de análisis no
cuenta). Uso: python3 scripts/procedencia.py DIR [DIR ...]
"""
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

import design_parameters as dp

REPO = Path(__file__).resolve().parents[3]
# Lo que compila el binario o lee al correr (los espectros de data/).
SIM_PATHS = [f"geant4/ActiveShield_Sim/{p}" for p in ("src", "include", "ICRP110phantoms.cc", "CMakeLists.txt",
                                                       "cmake", "data")]
REJECTED = ("COMMAND NOT FOUND", "Illegal parameter", "command refused", "Batch is interrupted")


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


def known_inputs():
    """({sha256 de mapas}, {sha256 de GDML}) con manifiesto en field/production/."""
    maps, gdml = set(), set()
    for path in (REPO/"field"/"production").glob("*manifest.json"):
        manifest = json.loads(path.read_text())
        maps |= {manifest[k] for k in ("map_sha256", "source_map_sha256") if k in manifest}
        gdml |= {manifest["gdml_sha256"]} if "gdml_sha256" in manifest else set()
    return maps, gdml


def compatible(a, b):
    """¿Los commits a y b compilan la misma simulación? None si git no conoce alguno."""
    if a == b:
        return True
    try:
        code = subprocess.run(["git", "-C", str(REPO), "diff", "--quiet", a, b, "--", *SIM_PATHS],
                              capture_output=True).returncode
    except OSError:
        return None
    return {0: True, 1: False}.get(code)


def header(stats):
    """De EventStats.tsv: (events_total, {commit, geant4, lista_fisica, hilos}, fuente, {geometría})."""
    events, commit, source, geometry = None, {}, "", {}
    for line in open(stats):
        if not line.startswith("#"):
            break
        if line.startswith("# events_total "):
            events = int(line.split()[2])
        elif line.startswith("# procedencia commit "):
            words = line.split()[2:]
            commit = dict(zip(words[::2], words[1::2]))
        elif line.startswith("# procedencia fuente "):
            source = line[len("# procedencia fuente "):].strip()
        elif line.startswith("# procedencia geometria "):
            words = line.split()[3:]
            geometry = dict(zip(words[::2], words[1::2]))
    return events, commit, source, geometry


def macro_commands(text):
    """{comando: [argumentos]} del macro (el último gana)."""
    commands = {}
    for line in text.splitlines():
        words = line.split("#")[0].split()
        if words:
            commands[words[0]] = words[1:]
    return commands


def run_problems(work, allow_dirty=False):
    """(problemas, datos para comparar entre corridas) de una corrida."""
    work = Path(work)
    missing = [n for n in ("EventStats.tsv", "run.log", "procedencia.json") if not (work/n).is_file()]
    if missing:
        return [f"faltan {', '.join(missing)}"], None
    report = json.loads((work/"procedencia.json").read_text())
    macro_entry = report.get("entradas", {}).get("macro")
    macro = work/Path(macro_entry["ruta"]).name if macro_entry else None
    if macro is None or not macro.is_file():
        return ["falta el macro registrado en procedencia.json"], None
    problems = []
    if sha256(macro) != macro_entry["sha256"]:
        problems.append(f"{macro.name} cambió después de correr (sha256)")
    log = (work/"run.log").read_text(errors="replace")
    problems += [f"run.log: «{r}»" for r in REJECTED if r in log]
    events, commit, source, geometry = header(work/"EventStats.tsv")
    if not commit:
        return problems+["EventStats.tsv sin «# procedencia» (binario anterior al 2026-11-26)"], None
    built = commit.get("commit", "desconocido")
    if built == "desconocido" or (built.endswith("-sucio") and not allow_dirty):
        problems.append(f"binario de commit {built}: no se sabe qué código corrió")
    if report.get("commit_binario") != built:
        problems.append(f"procedencia.json dice commit {report.get('commit_binario')} y EventStats.tsv {built}")
    if commit.get("lista_fisica") != dp.PHYSICS_LIST:
        problems.append(f"lista de física {commit.get('lista_fisica')}, no {dp.PHYSICS_LIST}")
    cmd = macro_commands(macro.read_text())
    sex = geometry.get("fantoma", "/").split("/")[0]

    def differs(name, wanted, got, number=True):
        if wanted is None:
            return
        same = got is not None and (math_close(wanted, got) if number else wanted == got)
        if not same:
            problems.append(f"{name}: el macro pide {wanted} y el binario usó {got}")

    differs("eventos", cmd.get("/run/beamOn", [None])[0], events)
    differs("sexo", cmd.get("/phantom/setPhantomSex", [None])[0], sex, number=False)
    differs("x del fantoma (m)", meters(cmd.get("/spacecraft/phantomOffsetX")),
            geometry.get("offset_xy_m", "").split(",")[0] or None)
    differs("radio de la esfera (m)", meters(cmd.get("/spacecraft/sourceSphereRadius")), geometry.get("esfera_m"))
    differs("fieldScale", cmd.get("/spacecraft/fieldScale", [None])[0], geometry.get("escala_campo"))
    differs("mapa", cmd.get("/spacecraft/fieldMap", ["-"])[0], geometry.get("mapa"), number=False)
    got = dict(re.findall(r"(especie|fase|angular) (\S+)", source))
    for name, command in (("especie", "/gun/species"), ("fase", "/gun/phase"), ("angular", "/gun/angularDistribution")):
        differs(name, cmd.get(command, [None])[0], got.get(name), number=False)
    energy = re.search(r"energia (fija|rango):(\S+?)(?:-(\S+))? ", source+" ")
    if "/gun/fixedEnergyMeV" in cmd:
        differs("energía fija", cmd["/gun/fixedEnergyMeV"][0], energy[2] if energy and energy[1] == "fija" else None)
    if "/gun/energyRangeMeV" in cmd:
        lo, hi = cmd["/gun/energyRangeMeV"][:2]
        ok = energy and energy[1] == "rango" and math_close(lo, energy[2]) and math_close(hi, energy[3])
        if not ok:
            problems.append(f"rango de energía: el macro pide {lo}-{hi} y el binario usó «{source}»")
    bias = re.search(r"sesgo esfera_m:(\S+) alfa:(\S+)", source)
    wanted = cmd.get("/gun/biasSphere")
    if bool(wanted) != bool(bias) or (bias and not (math_close(wanted[0], bias[1]) and math_close(wanted[1], bias[2]))):
        problems.append(f"sesgo: el macro pide {wanted} y el binario usó «{source}»")
    seeds = tuple(cmd.get("/random/setSeeds", []))
    # Dos corridas iguales: mismas semillas y mismo macro, sin contar hilos, progreso ni rutas.
    same_run = "\n".join(" ".join([c, *(Path(w).name if "/" in w else w for w in args)])
                         for c, args in sorted(cmd.items()) if c not in ("/run/numberOfThreads", "/run/printProgress"))
    inputs = report.get("entradas", {})
    sha = {name: inputs.get(name, {}).get("sha256") for name in ("mapa", "bobinas", "categorias")}
    return problems, {"commit": built, "geant4": commit.get("geant4"), "sexo": sex, **sha,
                      "duplicado": (seeds, same_run)}


def math_close(a, b):
    try:
        return abs(float(a)-float(b)) <= 1e-5*max(abs(float(a)), abs(float(b)), 1e-12)
    except (TypeError, ValueError):
        return False


def meters(args):
    """Valor en m de un comando «valor m» del macro (los scripts escriben m), o None."""
    if not args:
        return None
    return args[0] if len(args) < 2 or args[1] == "m" else f"{args[0]} {args[1]} (los scripts usan m)"


def run_dirs(roots):
    """Carpetas con EventStats.tsv bajo roots (sin seguir los enlaces a ICRPdata y data)."""
    found = set()
    for root in roots:
        for path, _, files in os.walk(root):
            if "EventStats.tsv" in files:
                found.add(Path(path))
    return sorted(found)


def check_runs(roots, allow_dirty=False):
    """Problemas de procedencia (T9) del conjunto de corridas bajo roots: [str], vacío si está bien."""
    runs = run_dirs(roots)
    if not runs:
        return [f"no hay corridas en {', '.join(map(str, roots))}"]
    problems, data = [], {}
    for work in runs:
        found, info = run_problems(work, allow_dirty)
        problems += [f"{work}: {p}" for p in found]
        if info:
            data[work] = info
    if not data:
        return problems
    maps, gdml = known_inputs()
    for name, known in (("mapa", maps), ("bobinas", gdml)):
        values = {d[name] for d in data.values() if d[name]}
        if len(values) > 1:
            problems.append(f"las corridas usan {len(values)} archivos de {name} distintos")
        problems += [f"{name} con sha256 {v[:12]}… sin manifiesto en field/production/" for v in values - known]
    for sex in {d["sexo"] for d in data.values()}:
        if len({d["categorias"] for d in data.values() if d["sexo"] == sex}) > 1:
            problems.append(f"las corridas de {sex} usan archivos de categorías distintos")
    versions = Counter(d["geant4"] for d in data.values())
    if len(versions) > 1:
        problems.append(f"versiones de Geant4 mezcladas: {dict(versions)}")
    reference = Counter(d["commit"] for d in data.values()).most_common(1)[0][0]
    for commit in {d["commit"] for d in data.values()} - {reference}:
        same = compatible(reference.removesuffix("-sucio"), commit.removesuffix("-sucio"))
        if same is None:
            problems.append(f"git no conoce el commit {commit} o {reference} (git fetch)")
        elif not same:
            works = [str(w) for w, d in data.items() if d["commit"] == commit]
            problems.append(f"binario de {commit[:12]} con otra simulación que {reference[:12]} "
                            f"({SIM_PATHS[0]} y demás): {', '.join(works[:3])}")
    copies = Counter(d["duplicado"] for d in data.values())
    problems += [f"corrida repetida: {', '.join(str(w) for w, d in data.items() if d['duplicado'] == key)}"
                 for key, n in copies.items() if n > 1]
    return problems


def require(*roots):
    """Sale con la lista de problemas si las corridas bajo roots no tienen una procedencia común (T9)."""
    problems = check_runs([Path(r) for r in roots])
    if problems:
        sys.exit("Procedencia (T9): no se analizan juntas estas corridas:\n  "+"\n  ".join(problems))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    found = check_runs([Path(p) for p in sys.argv[1:]])
    print("\n".join(found) if found else f"OK T9: {len(run_dirs(sys.argv[1:]))} corridas con procedencia común")
    sys.exit(1 if found else 0)
