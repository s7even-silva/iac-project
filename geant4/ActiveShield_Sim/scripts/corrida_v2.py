"""Una corrida con la configuración del barrido v2 (plan_barrido.md, sección 1)
para los pilotos P3, P4 y P6: arma el macro, corre el binario, comprueba la
lista de física y el radio, y escribe config.json y procedencia.json.

Sin malla de scoring: el scorer por evento toma la energía de los pasos
(R10), así que la corrida vale igual para AM y AF y no gasta tiempo en el
mundo paralelo. El control es la misma geometría con el mapa y
/spacecraft/fieldScale 0. El límite de traza queda en su valor por defecto
(3 diámetros de la esfera).

Con bias=(r, alfa), la fuente va sesgada hacia una esfera de radio r
centrada en el fantoma (/gun/biasSphere, R5; P5 decide si se usa). Toda
corrida comprueba los pesos (weights_ok).
"""
import csv
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import design_parameters as dp
import procedencia

PROJECT = Path(__file__).resolve().parents[1]
REPO = PROJECT.parents[1]
GDML = REPO/"field"/"production"/"crewhat_niac_array.gdml"

MACRO = """\
/phantom/setPhantomSex {sex}
/phantom/setScoreWriterSex {sex}
/phantom/setPhantomSection full
/phantom/setScoreWriterSection full
/spacecraft/shipRadius 4.5 m
/spacecraft/shipHalfLength 5.0 m
/spacecraft/sourceSphereRadius {radius} m
/spacecraft/worldHalfSize {world} m
/spacecraft/coilGeometry {gdml}
/spacecraft/phantomOffsetX {x} m
/spacecraft/fieldMap {field_map}
/spacecraft/fieldScale {field_scale}
/run/numberOfThreads {threads}
/run/initialize
/random/setSeeds {seed1} {seed2}
/run/printProgress {progress}
/run/verbose 1
/gun/species {species}
/gun/phase {phase}
/gun/angularDistribution cosine
{bias}{energy}
/eventStats/enable true
/eventStats/phantomSex {sex}
/eventStats/phantomSection full
/eventStats/categoryFile {categories}
{checkpoints}/eventStats/output EventStats.tsv
{per_event}/run/beamOn {events}
"""


def categories_file(out_dir, build, sex):
    """Las categorías del scorer para ese sexo (scripts/write_event_categories.py), una vez por carpeta."""
    path = Path(out_dir)/f"categorias_{sex}.txt"
    if not path.is_file():
        Path(out_dir).mkdir(parents=True, exist_ok=True)
        subprocess.run([sys.executable, str(PROJECT/"scripts"/"write_event_categories.py"), str(path),
                        "--icrp-data-dir", str(Path(build)/"ICRPdata"), "--sex", sex], check=True)
    return path


def run(work, build, *, species, phase, energy, x, field_map, field_scale, sex, radius, seeds, events, threads,
        categories, checkpoints=None, per_event=False, bias=None):
    """Corre si work no tiene EventStats.tsv. energy: MeV/n fija, o (low, high) para un estrato (R8).
    bias: (radio en m, alfa) del sesgo de la fuente, o None.
    Devuelve los segundos de los eventos (sin la inicialización)."""
    work, build = Path(work), Path(build).resolve()
    if (work/"EventStats.tsv").is_file():
        return json.loads((work/"tiempo.json").read_text())["seconds"]
    work.mkdir(parents=True, exist_ok=True)
    for link in ("ICRPdata", "data"):
        if not (work/link).exists():
            (work/link).symlink_to(build/link)
    energy_line = (f"/gun/energyRangeMeV {energy[0]} {energy[1]}" if isinstance(energy, (tuple, list))
                   else f"/gun/fixedEnergyMeV {energy}")
    config = {"species": species, "phase": phase, "energy": energy, "x_m": x, "field_scale": field_scale,
              "sex": sex, "radius_m": radius, "seeds": list(seeds), "events": events, "threads": threads,
              "checkpoints": checkpoints, "physics_list": dp.PHYSICS_LIST, "bias": list(bias) if bias else None}
    (work/"config.json").write_text(json.dumps(config, indent=2)+"\n")
    (work/"run.mac").write_text(MACRO.format(
        sex=sex, radius=radius, world=radius+1, gdml=GDML, x=x, field_map=Path(field_map).resolve(),
        field_scale=field_scale, threads=threads, seed1=seeds[0], seed2=seeds[1], progress=max(events//10, 1),
        species=species, phase=phase, energy=energy_line, categories=Path(categories).resolve(),
        bias=f"/gun/biasSphere {bias[0]:g} {bias[1]:g}\n" if bias else "",
        checkpoints=f"/eventStats/checkpoints {','.join(map(str, checkpoints))}\n" if checkpoints else "",
        per_event="/eventStats/perEventFile EventCategories.tsv\n" if per_event else "", events=events))
    with open(work/"run.log", "w") as log:
        subprocess.run([str(build/"ICRP110phantoms"), "run.mac"], cwd=work, stdout=log, stderr=subprocess.STDOUT,
                       check=True)
    text = (work/"run.log").read_text(errors="replace")
    used = re.search(r"Physics list: (\S+)", text)
    if not used or used[1] != dp.PHYSICS_LIST:
        sys.exit(f"{work}: la lista de física no es {dp.PHYSICS_LIST} (recompilar, o quitar PHYSLIST)")
    sphere = re.search(r"Source sphere radius \[m\]: ([0-9.eE+-]+)", text)
    if not sphere or abs(float(sphere[1])-radius) > 1e-6:
        sys.exit(f"{work}: el radio de la esfera no es {radius} m (ver run.log)")
    problem = weights_ok(work, events, bias)
    if problem:
        sys.exit(f"{work}: {problem}")
    procedencia.write(work, build/"ICRP110phantoms", {"macro": work/"run.mac", "categorias": categories,
                                                      "bobinas": GDML, "mapa": field_map})
    real = re.findall(r"Real=([0-9.]+)s", text)
    seconds = float(real[-1]) if real else math.nan
    (work/"tiempo.json").write_text(json.dumps({"events": events, "seconds": seconds, "threads": threads})+"\n")
    return seconds


def weights(work):
    """R5: la línea de pesos de EventStats.tsv (suma, suma2, min, max, trazas_con_otro_peso)."""
    for line in open(Path(work)/"EventStats.tsv"):
        if line.startswith("# pesos_primarios"):
            f = line.split("(")[0].split()[2:]
            return {f[i]: float(f[i+1]) for i in range(0, len(f), 2)}
    return None


def weights_ok(work, events, bias):
    """None si los pesos están bien; si no, el problema. Todas las trazas heredan el peso de su
    primario; sin sesgo todos pesan 1; con sesgo la media es 1 a menos de 5 SE y ninguno pasa 1/alfa,
    y la procedencia anota el sesgo."""
    w = weights(work)
    if w is None:
        return "EventStats.tsv sin la línea de pesos (binario anterior al 2026-11-27: recompilar)"
    if w["trazas_con_otro_peso"]:
        return f"{w['trazas_con_otro_peso']:g} trazas con un peso distinto del de su primario"
    if not bias:
        return None if w["suma"] == events and w["min"] == w["max"] == 1.0 else f"pesos sin sesgo distintos de 1: {w}"
    mean = w["suma"]/events
    se = math.sqrt(max(w["suma2"]/events-mean*mean, 0.0)/events)
    if abs(mean-1) > 5*se or not 0 < w["min"] <= w["max"] <= (1+1e-12)/bias[1]:
        return f"pesos con sesgo fuera de lo esperado: media {mean:.5f} (SE {se:.2g}), {w}"
    source = " ".join(l for l in open(Path(work)/"EventStats.tsv") if l.startswith("# procedencia fuente"))
    if f"sesgo esfera_m:{bias[0]:g} alfa:{bias[1]:g}" not in source:
        return "la procedencia no anota el sesgo pedido"
    return None


def rows(work):
    """Filas de EventStats.tsv: {(checkpoint, kind, id): fila}."""
    with open(Path(work)/"EventStats.tsv") as f:
        reader = csv.DictReader((line for line in f if not line.startswith("#")), delimiter="\t")
        return {(int(r["checkpoint"]), r["kind"], r["id"]): r for r in reader}


def per_event(work, category):
    """(N, {event_id: valor}) de una columna del archivo por evento; los eventos que no están valen 0."""
    with open(Path(work)/"EventCategories.tsv") as f:
        n = int(f.readline().split()[2])
        columns = f.readline().rstrip("\n").split("\t")
        k = columns.index(category)
        values = {}
        for line in f:
            fields = line.rstrip("\n").split("\t")
            if float(fields[k]) != 0.0:
                values[int(fields[0])] = float(fields[k])
    return n, values


def core_seconds_per_event(work):
    t = json.loads((Path(work)/"tiempo.json").read_text())
    return t["seconds"]*t["threads"]/t["events"]
