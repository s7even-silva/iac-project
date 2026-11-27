#!/usr/bin/env python3
"""Combina resultados_organo_sweep.csv (salida de run_organ_sweep.py) con los
espectros reales de OLTARIS para dar dosis absorbida y equivalente por
organo y posicion RADIAL del fantoma (offset_x_m), en el escenario fijo de
campo real del arreglo de 8 bobinas de CREW HaT a su corriente de diseno
maxima + evento mas peligroso por especie (ver run_organ_sweep.py y AGENTS.md).

Usa energy_bins.py (bins de energia + su peso fisico real, ver ese modulo)
en vez de un solo peso por especie -- misma formula de normalizacion fisica
que GCR_SEP_Sim/src/RunAction.cc, generalizada a sumar sobre (especie,bin)
en vez de solo especie:

    R[o,s,bin] = edep_J[o,s,bin] / (masa_kg[o] * N[s,bin])
    W[s,bin]   = pi * R_esfera_fuente_cm^2 * flujo_integrado_del_bin[s,bin]
    D_absorbida[o]   = suma_(s,bin) R[o,s,bin] * W[s,bin]              (Gy)
    D_equivalente[o] = suma_(s,bin) w_R[s] * R[o,s,bin] * W[s,bin]      (Sv)

w_R (ICRP 103 Tabla A.3): proton = 2, particula alfa = 20 -- por especie, no
por bin (ver AGENTS.md para la limitacion explicita: pondera por primario
de la corrida, no por particula-en-cada-paso).

GCR y SEP NO se suman entre si: GCR_H/GCR_He dan un resultado en Gy/dia (el
flujo de OLTARIS ya viene por dia), SEP_p en Gy/evento completo (Oct 1989) --
semantica temporal distinta, igual que en GCR_SEP_Sim (ver AGENTS.md).

Ademas del CSV agregado completo (por organo_id, sin agrupar), genera una
vista de los 6 tejidos de mayor riesgo estocastico de cancer -- ICRP 103
Tabla A.1, los w_T=0.12: colon, pulmon, estomago, mama, medula osea roja y
"tejidos restantes" (remainder, un compuesto de otros 14 tejidos que ICRP103
trata como una sola categoria). A diferencia de la version anterior de este
script (que reportaba una fila por organ_id que matcheaba una palabra
clave), esta version AGRUPA los organ_id de cada categoria en un solo valor
ponderado por masa -- Colon/Estomago/Intestino delgado/Vesicula biliar en
ICRP110 se segmentan en sub-regiones "wall"/"contents" (pared y contenido
del organo); "contents" (heces, contenido gastrico, sangre en camaras del
corazon) es material transitorio, no tejido vivo en riesgo de cancer, y se
EXCLUYE explicitamente de todas las categorias (ver EXCLUDE_KEYWORDS) --
limitacion/decision de modelado marcada aqui, no verificada contra una
convencion ICRP explicita mas alla del razonamiento biologico dado.

**Medula osea roja**, verificado contra los archivos reales de ICRPdata/
(2026-09-11, revierte la exclusion de la version anterior): ICRP110 no la
modela como un organ_id propio -- esta repartida como una FRACCION de la
masa de "spongiosa" (hueso esponjoso) en 19 sitios esqueleticos (humeros,
craneo, pelvis, columna, etc.), dada por AM_spongiosa.dat (columnas
RBM/YBM/Bone por ID de TEJIDO, columna "Tissue number" de AM_organs.dat,
no por organ_id). Aqui se lee ese ID de tejido de cada organo espongiosa,
se cruza con su fraccion RBM, y se pondera edep Y masa por esa fraccion
antes de combinar los 19 sitios en un solo valor de medula osea roja --
supone deposicion de dosis uniforme por unidad de masa dentro de cada
region de hueso esponjoso mixto (RBM/YBM/hueso), una aproximacion estandar
en dosimetria de fantomas de referencia pero no validada especificamente
para este espectro de radiacion aqui.

Si `ICRPdata/` no existe todavia (no se ha compilado en este entorno) o si
alguna categoria no matchea ningun organo real, se imprime una advertencia
explicita -- no falla en silencio, ver AGENTS.md ("nunca asumir sin
verificar contra el archivo real").
"""
import argparse
import csv
import math
import statistics
import sys
from collections import defaultdict
from pathlib import Path

import energy_bins

# Mismo criterio que GCR_SEP_Sim/scripts/aggregate_results.py (valores
# criticos t de Student, dos colas, 95%), copiado en vez de importado --
# proyectos separados, sin un modulo compartido de estadistica todavia.
T_TABLE_95 = {
    1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365,
    8: 2.306, 9: 2.262, 10: 2.228, 11: 2.201, 12: 2.179, 13: 2.160, 14: 2.145,
    15: 2.131, 16: 2.120, 17: 2.110, 18: 2.101, 19: 2.093, 20: 2.086,
    21: 2.080, 22: 2.074, 23: 2.069, 24: 2.064, 25: 2.060, 26: 2.056,
    27: 2.052, 28: 2.048, 29: 2.045, 30: 2.042,
}


def t_critical_95(df):
    if df <= 0:
        return float("nan")
    return T_TABLE_95.get(df, 1.96)

# Categorias ICRP 103 Tabla A.1, w_T=0.12 -- 5 de las 6 son un OR de palabras
# clave sobre el nombre real de organo (ver AM_organs.dat), excluyendo
# cualquier entrada con "contents" (ver docstring). La sexta, medula osea
# roja, se calcula aparte (RBM_KEYWORDS no se usa, ver load_rbm_organ_fractions).
CATEGORY_KEYWORDS = {
    "colon": ["colon"],
    "lung": ["lung"],
    "stomach": ["stomach"],
    "breast": ["breast"],
    # Los otros 14 tejidos que ICRP103 agrupa como "remainder tissues" (una
    # sola categoria de w_T=0.12, no 14 separadas): suprarrenales, vias
    # respiratorias extratoracicas, mucosa oral, traquea, vesicula biliar,
    # intestino delgado, corazon, rinon, ganglios linfaticos, musculo,
    # pancreas, prostata (fantoma masculino) o utero (femenino), bazo, timo.
    # Cada fantoma tiene masa cero en el organo del otro sexo.
    "remainder_tissues": [
        "adrenal", "nasal passage", "oral mucosa", "trachea", "gall bladder",
        "small intestine", "heart", "kidney", "lymphatic", "muscle",
        "pancreas", "prostate", "uterus", "spleen", "thymus",
    ],
}
EXCLUDE_KEYWORDS = ["contents"]  # material transitorio, no tejido vivo -- ver docstring

# w_R, ICRP 103 Tabla A.3 -- por especie (particula primaria), no por bin de
# energia: estos valores simplificados no dependen de la energia en el marco
# de ICRP103 (a diferencia del Q(L) mas detallado de reportes anteriores).
W_R = {"GCR_H": 2.0, "GCR_He": 20.0, "SEP_p": 2.0}

MODEL_OF = {"GCR_H": "GCR", "GCR_He": "GCR", "SEP_p": "SEP"}


def parse_organ_line(line):
    """Parsea una linea de datos de AM_organs.dat: <id> <nombre...> <tissue_number> <density>.
    Devuelve (organ_id, nombre, tissue_number) o None si la linea no es de
    datos (encabezados, lineas vacias). El nombre puede tener comas/parentesis
    pero no tabs/espacios multiples con significado -- se reconstruye uniendo
    los tokens intermedios con un solo espacio, ya que solo se usa para
    matching por palabra clave, no para mostrarse con el espaciado original."""
    tokens = line.split()
    if len(tokens) < 4:
        return None
    try:
        organ_id = int(tokens[0])
        tissue_number = int(tokens[-2])
        float(tokens[-1])  # density, validado pero no usado aqui
    except ValueError:
        return None
    name = " ".join(tokens[1:-2])
    return organ_id, name, tissue_number


def phantom_dir(sex):
    """Carpeta de los datos de ICRP 110 de cada sexo: AM (male) o AF (female)."""
    return {"male": "AM", "female": "AF"}[sex]


def load_organ_metadata(icrp_data_dir, sex="male"):
    """Lee AM_organs.dat (o AF_organs.dat) -> {organ_id: (nombre, tissue_number)}.
    Devuelve {} y no falla si el archivo no existe (ver docstring del modulo)."""
    d = phantom_dir(sex)
    organs_path = icrp_data_dir / "ICRP110_g4dat" / "P110_data_V1.2" / d / f"{d}_organs.dat"
    if not organs_path.is_file():
        print(f"ADVERTENCIA: no se encontro {organs_path} -- compila ActiveShield_Sim primero "
              "(ICRPdata/ se descarga automaticamente via CMake, ver AGENTS.md). "
              "Se omite la vista de riesgo estocastico.")
        return {}
    metadata = {0: ("Air", None)}
    with open(organs_path) as f:
        for line in f:
            parsed = parse_organ_line(line)
            if parsed is None:
                continue
            organ_id, name, tissue_number = parsed
            metadata[organ_id] = (name, tissue_number)
    return metadata


def load_organ_masses_kg(icrp_data_dir, sex="male"):
    """Lee ICRPdata/OrganMasses.dat (columna Male o Female, en g) -> {organ_id: masa_kg}."""
    column = {"male": 1, "female": 2}[sex]
    masses_path = icrp_data_dir / "OrganMasses.dat"
    if not masses_path.is_file():
        print(f"ADVERTENCIA: no se encontro {masses_path} -- se omite la vista de riesgo estocastico.")
        return {}
    masses = {}
    with open(masses_path) as f:
        next(f)  # encabezado
        for line in f:
            parts = line.split()
            if len(parts) < 2:
                continue
            organ_id = int(parts[0])
            masses[organ_id] = float(parts[column]) / 1000.0  # g -> kg
    return masses


def load_rbm_fraction_by_tissue(icrp_data_dir, sex="male"):
    """Lee AM_spongiosa.dat (o AF_spongiosa.dat) -> {tissue_number: fraccion_RBM}.
    Columnas: Med(=tissue number) RBM YBM Bone -- ver docstring del modulo."""
    d = phantom_dir(sex)
    spongiosa_path = icrp_data_dir / "ICRP110_g4dat" / "P110_data_V1.2" / d / f"{d}_spongiosa.dat"
    if not spongiosa_path.is_file():
        print(f"ADVERTENCIA: no se encontro {spongiosa_path} -- se omite medula osea roja "
              "de la vista de riesgo estocastico.")
        return {}
    fractions = {}
    with open(spongiosa_path) as f:
        next(f)  # encabezado "Med RBM YBM Bone"
        for line in f:
            parts = line.split()
            if len(parts) < 2:
                continue
            fractions[int(parts[0])] = float(parts[1])
    return fractions


def build_category_organ_ids(organ_metadata):
    """{categoria: [organ_id,...]} emparejando por palabra clave sobre el
    nombre real (case-insensitive), excluyendo EXCLUDE_KEYWORDS. Advierte
    (no falla) si una palabra clave no matchea nada."""
    category_organ_ids = defaultdict(list)
    for category, keywords in CATEGORY_KEYWORDS.items():
        matched_by_keyword = {kw: [] for kw in keywords}
        for organ_id, (name, _tissue_number) in organ_metadata.items():
            lname = name.lower()
            if any(exc in lname for exc in EXCLUDE_KEYWORDS):
                continue
            for kw in keywords:
                if kw in lname:
                    matched_by_keyword[kw].append(organ_id)
        for kw, hits in matched_by_keyword.items():
            if not hits:
                print(f"ADVERTENCIA: la palabra clave '{kw}' (categoria '{category}') no matcheo "
                      "ningun organo -- revisar el nombre real en AM_organs.dat y ajustar "
                      "CATEGORY_KEYWORDS en este script.")
            category_organ_ids[category].extend(hits)
    return dict(category_organ_ids)


def build_rbm_organ_fractions(organ_metadata, rbm_fraction_by_tissue):
    """{organ_id: fraccion_RBM} para los organos espongiosa (identificados por
    tener un tissue_number presente en AM_spongiosa.dat) -- ver docstring."""
    rbm_organ_fractions = {}
    for organ_id, (_name, tissue_number) in organ_metadata.items():
        if tissue_number in rbm_fraction_by_tissue:
            rbm_organ_fractions[organ_id] = rbm_fraction_by_tissue[tissue_number]
    if not rbm_organ_fractions:
        print("ADVERTENCIA: ningun organo con tissue_number en AM_spongiosa.dat -- "
              "se omite medula osea roja de la vista de riesgo estocastico.")
    return rbm_organ_fractions


def expand_result_paths(patterns):
    """patrones (rutas o globs) -> lista de Path existentes, en el orden dado.
    Mismo principio que expand_inputs() de GCR_SEP_Sim/scripts/aggregate_results.py
    -- reparto en equipo: cada persona corre run_organ_sweep.py con su propio
    --only-positions en su propia maquina/build, y esto junta sus CSV en una
    sola pasada sin tener que concatenarlos a mano (que exige no duplicar el
    encabezado)."""
    import glob
    paths = []
    for pattern in patterns:
        matches = sorted(glob.glob(str(pattern)))
        if matches:
            paths.extend(Path(p) for p in matches)
        else:
            paths.append(Path(pattern))
    return paths


def iter_result_rows(paths):
    """DictReader encadenado sobre varios CSV con el mismo encabezado --
    lee cada archivo una vez por cada vez que se llama esta funcion (los dos
    pases del script la llaman dos veces cada uno; para el tamano tipico de
    este barrido -- unas pocas decenas de miles de filas -- releer no es un
    costo real)."""
    for path in paths:
        with open(path, newline="") as f:
            yield from csv.DictReader(f)


def validate_result_rows(rows, bins_by_key):
    """Reject incompatible scenarios and corrupt run denominators before writing output."""
    phases_by_model = defaultdict(set)
    counts = {}
    for row in rows:
        species, phase = row["especie"], row["fase"]
        bin_index = int(row["bin_index"])
        if (species, phase) not in bins_by_key or not 0 <= bin_index < len(bins_by_key[(species, phase)]):
            raise ValueError(f"Especie/fase/bin desconocido: {species}/{phase}/{bin_index}")
        phases_by_model[MODEL_OF[species]].add(phase)
        n = int(row["n_eventos"])
        if n <= 0:
            raise ValueError("n_eventos debe ser positivo")
        for name in ("edep_J", "dose_gy_run", "offset_x_m"):
            value = float(row[name])
            if not math.isfinite(value) or (name != "offset_x_m" and value < 0):
                raise ValueError(f"{name} debe ser finito" + (" y no negativo" if name != "offset_x_m" else ""))
        if row.get("energy_mev"):
            expected = bins_by_key[(species, phase)][bin_index][1]
            if not math.isclose(float(row["energy_mev"]), expected, rel_tol=1e-5):
                raise ValueError("energy_mev no coincide con la grilla declarada")
        key = (species, phase, bin_index, float(row["offset_x_m"]), int(row.get("repeticion") or 0))
        if key in counts and counts[key] != n:
            raise ValueError(f"n_eventos inconsistente dentro de la corrida {key}")
        counts[key] = n
    if any(len(phases) > 1 for phases in phases_by_model.values()):
        raise ValueError("Fases incompatibles del mismo modelo: agregar min y max en archivos/directorios separados")


def uncertainty_available(model, bins_r1, bins_missing):
    return not any(MODEL_OF[s] == model for s, _p, _b in bins_r1 + bins_missing)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--results", type=str, nargs="+", default=None,
                         help="uno o mas resultados_organo_sweep.csv (acepta patrones glob entre comillas) -- "
                              "para juntar el trabajo repartido en equipo (ej. --results "
                              "'resultados_personaA.csv' 'resultados_personaB.csv'). Default: "
                              "<repo>/build/resultados_organo_sweep.csv")
    parser.add_argument("--spectra-dir", type=Path, default=None,
                         help="Carpeta con los CSV de OLTARIS (default: <ActiveShield_Sim>/data)")
    parser.add_argument("--icrp-data-dir", type=Path, default=None,
                         help="Carpeta ICRPdata (default: <repo>/build/ICRPdata)")
    parser.add_argument("--ship-radius-m", type=float, default=4.5,
                         help="Debe coincidir con /spacecraft/shipRadius usado en la corrida (default 4.5, "
                              "escala real de CREW HaT usada por run_organ_sweep.py)")
    parser.add_argument("--ship-half-length-m", type=float, default=5.0,
                         help="Debe coincidir con /spacecraft/shipHalfLength usado (default 5.0)")
    parser.add_argument("--hull-thickness-cm", type=float, default=1.5,
                         help="Debe coincidir con /spacecraft/hullThickness usado (default 1.5)")
    parser.add_argument("--source-sphere-radius-m", type=float, default=None,
                         help="Radio de la esfera fuente si se corrio con /spacecraft/sourceSphereRadius "
                              "(default: la formula historica a partir de la nave). Tiene que coincidir con "
                              "la corrida: entra al cuadrado en el peso pi*R^2*flujo.")
    parser.add_argument("--out", type=Path, default=None,
                         help="CSV agregado de salida (default: junto a --results)")
    args = parser.parse_args()
    if args.source_sphere_radius_m is not None and (
            not math.isfinite(args.source_sphere_radius_m) or args.source_sphere_radius_m <= 0):
        parser.error("--source-sphere-radius-m debe ser finito y positivo")

    project_root = Path(__file__).resolve().parent.parent
    build_dir = project_root / "build"
    results_paths = expand_result_paths(args.results) if args.results else [build_dir / "resultados_organo_sweep.csv"]
    spectra_dir = args.spectra_dir or (project_root / "data" / "sources" / "oltaris")
    icrp_data_dir = args.icrp_data_dir or (build_dir / "ICRPdata")
    out_path = args.out or (results_paths[0].parent / "resultados_organo_agregados.csv")
    risk_out_path = out_path.parent / "resultados_riesgo_estocastico.csv"

    missing = [p for p in results_paths if not p.is_file()]
    if missing:
        sys.exit(f"ERROR: no se encontro(aron) {missing}. Corre run_organ_sweep.py primero (o revisa el patron).")
    if len(results_paths) > 1:
        print(f"Juntando {len(results_paths)} archivo(s) de resultados: {[str(p) for p in results_paths]}")

    # Radio de la esfera fuente, mismo criterio que
    # ICRP110PhantomConstruction::GetSourceSphereRadius (media diagonal del
    # cilindro + casco + margen de 20 cm) -- debe coincidir con los valores
    # de shipRadius/shipHalfLength/hullThickness realmente usados al correr
    # el barrido.
    ship_radius_cm = args.ship_radius_m * 100.0
    ship_half_length_cm = args.ship_half_length_m * 100.0
    source_radius_cm = (args.source_sphere_radius_m * 100.0 if args.source_sphere_radius_m
                        else math.sqrt(ship_radius_cm**2 + ship_half_length_cm**2) + args.hull_thickness_cm + 20.0)
    print(f"Radio de la esfera fuente usado en el peso: {source_radius_cm/100:.3f} m")
    area_cm2 = math.pi * source_radius_cm**2

    # weight_by_key[(especie, fase, bin_index)] = W[s,bin] -- mismos bins/rango
    # que run_organ_sweep.py calculo al generar las macros (energy_bins.build_bins
    # es determinista dado el mismo spectra_dir, asi que se recalcula aqui en
    # vez de leerlo de resultados_organo_sweep.csv).
    #
    # Indexado por (especie, fase, bin_index), no solo (especie, bin_index)
    # -- 2026-09-16, agregado junto con el soporte de `phase` en el
    # coordinator/run_organ_sweep.py/energy_bins.py. Antes, con cada
    # especie en una sola fase fija, (especie,bin_index) nunca colisionaba
    # -- pero el bin 3 de GCR_H/min y el bin 3 de GCR_H/max tienen energia
    # representativa y peso fisico DISTINTOS (rangos de bin distintos, ver
    # energy_bins.SPECIES_RANGE), asi que sin la fase en la clave, correr
    # ambas fases de una misma especie mezclaria sus pesos bajo la misma
    # entrada de weight_by_key -- bug silencioso de datos, no un error
    # visible. species_phase_bins/run_key en el resto de este script
    # agregan `phase` como un elemento EXPLICITO mas de la tupla (no
    # empaquetado dentro de "species") -- mas verboso al desempaquetar
    # pero mas legible que un valor compuesto oculto en la primera
    # posicion.
    # La grilla de bins sale de los datos, no del default de energy_bins:
    # bin_index=3 de una grilla de 8 y de una de 16 son energias distintas.
    # CSV anteriores a la columna n_bins son siempre de la grilla de 8.
    n_bins_seen = {int(row.get("n_bins") or energy_bins.N_BINS_PER_SPECIES)
                   for row in iter_result_rows(results_paths)}
    if len(n_bins_seen) != 1:
        sys.exit(f"ERROR: los resultados mezclan grillas de bins distintas {sorted(n_bins_seen)}; "
                 "agregar cada grilla por separado.")
    n_bins = n_bins_seen.pop()
    print(f"Grilla de bins detectada en los resultados: n_bins={n_bins}")
    bins_by_key = energy_bins.build_bins(spectra_dir, n_bins=n_bins)
    try:
        validate_result_rows(iter_result_rows(results_paths), bins_by_key)
    except ValueError as exc:
        sys.exit(f"ERROR: {exc}")
    weight_by_key = {}
    print("Pesos fisicos W[s,bin] (primarios reales de esa franja de energia que cruzan la esfera fuente):")
    for (species, phase), bins in bins_by_key.items():
        unit = "primarios/dia" if MODEL_OF[species] == "GCR" else "primarios en el evento completo"
        for bin_index, energy_rep, flux_bin in bins:
            weight_by_key[(species, phase, bin_index)] = area_cm2 * flux_bin
            print(f"  W[{species}/{phase},bin{bin_index} E={energy_rep:.3e}] = "
                  f"{weight_by_key[(species, phase, bin_index)]:.6e} ({unit})")

    def combine_bins(r_by_key_local):
        """{(especie,fase,bin_index): R} (Gy/primario) -> (D_abs_GCR, D_eq_GCR, D_abs_SEP, D_eq_SEP)."""
        d_abs_gcr = d_eq_gcr = d_abs_sep = d_eq_sep = 0.0
        for (species, phase, bin_index), r in r_by_key_local.items():
            w = weight_by_key[(species, phase, bin_index)]
            contrib_abs = r * w
            contrib_eq = W_R[species] * contrib_abs
            if MODEL_OF[species] == "GCR":
                d_abs_gcr += contrib_abs
                d_eq_gcr += contrib_eq
            else:
                d_abs_sep += contrib_abs
                d_eq_sep += contrib_eq
        return d_abs_gcr, d_eq_gcr, d_abs_sep, d_eq_sep

    # edep_by_run[(especie, bin_index, offset_x_m)][organo_id] = edep_J, SUMADO
    # sobre repeticiones (run_organ_sweep.py --repeats > 1 escribe una fila
    # por organo por repeticion, misma clave -- pool de eventos de Monte
    # Carlo independientes, no solo la ultima repeticion vista).
    # n_events_by_run[(especie, bin_index, offset_x_m)] = N, sumado UNA VEZ
    # por repeticion (no por fila de organo -- cada repeticion escribe ~142
    # filas de organo que comparten el mismo n_eventos).
    # *_rep versions (sufijo _rep) mantienen cada repeticion por separado --
    # necesario para poder calcular media/std/IC95% ENTRE repeticiones mas
    # abajo, no solo el punto pooled (que ya promedia/suma sobre repeticiones
    # y por lo tanto no puede dar una barra de error).
    edep_by_run = defaultdict(lambda: defaultdict(float))
    n_events_by_run_rep = {}  # (run_key, repeticion) -> n
    edep_by_run_rep = defaultdict(lambda: defaultdict(float))  # (run_key,repeticion) -> {organo_id: edep_J}
    # Una misma (corrida, repeticion, organo) en dos archivos de entrada (p.ej.
    # dos intentos del mismo job del coordinator) sumaria su edep dos veces
    # mientras n_eventos se cuenta una sola: dosis duplicada sin aviso.
    seen_rows = set()
    for row in iter_result_rows(results_paths):
        n = int(row["n_eventos"])
        if n == 0:
            continue
        # run_key incluye fase (2026-09-16, ver weight_by_key arriba) --
        # row["fase"] ya existe en resultados_organo_sweep.csv desde
        # siempre (escrito por run_organ_sweep.py), solo no se usaba aqui.
        run_key = (row["especie"], row["fase"], int(row["bin_index"]), float(row["offset_x_m"]))
        rep = int(row.get("repeticion", 0) or 0)
        row_key = (run_key, rep, int(row["organo_id"]))
        if row_key in seen_rows:
            sys.exit(f"ERROR: fila duplicada en los resultados de entrada {row_key} -- probablemente el "
                     "mismo job/repeticion aparece en dos archivos (p.ej. dos intentos del coordinator). "
                     "Quitar el duplicado antes de agregar.")
        seen_rows.add(row_key)
        edep_by_run[run_key][int(row["organo_id"])] += float(row["edep_J"])
        n_events_by_run_rep[(run_key, rep)] = n
        edep_by_run_rep[(run_key, rep)][int(row["organo_id"])] += float(row["edep_J"])
    n_events_by_run = defaultdict(int)
    for (run_key, _rep), n in n_events_by_run_rep.items():
        n_events_by_run[run_key] += n
    reps_seen = sorted({rep for (_run_key, rep) in n_events_by_run_rep})

    # --- CSV completo por organo_id (sin agrupar), R[o,s,bin] en Gy por
    # primario, pooled sobre repeticiones. dose_gy_run_i = edep_i/masa es la
    # dosis de TODA la corrida i (n_i primarios), asi que
    # R_pooled = sum(dose_gy_run_i) / sum(n_i) = sum(edep_i)/(masa*sum(n_i)).
    # (Hasta 2026-09-30 se usaba sum(dose_i*n_i)/sum(n_i), que es la dosis
    # de una corrida, no por primario: este CSV salia inflado por ~N.) ---
    _dose_n_sum = defaultdict(lambda: [0.0, 0])  # (organo_id,offset,especie,fase,bin) -> [sum(dose_run), sum(n)]
    for row in iter_result_rows(results_paths):
        n = int(row["n_eventos"])
        if n == 0:
            continue
        key5 = (int(row["organo_id"]), float(row["offset_x_m"]), row["especie"], row["fase"], int(row["bin_index"]))
        acc = _dose_n_sum[key5]
        acc[0] += float(row["dose_gy_run"])
        acc[1] += n
    r_by_key = defaultdict(dict)  # (organo_id, offset_x_m) -> {(species,phase,bin_index): R}
    for (organo_id, offset_x_m, especie, fase, bin_index), (dose_n_sum, n_sum) in _dose_n_sum.items():
        r_by_key[(organo_id, offset_x_m)][(especie, fase, bin_index)] = dose_n_sum / n_sum

    out_fieldnames = ["organo_id", "offset_x_m",
                      "D_absorbida_GCR_Gy_dia", "D_equivalente_GCR_Sv_dia",
                      "D_absorbida_SEP_Gy_evento", "D_equivalente_SEP_Sv_evento"]
    with open(out_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=out_fieldnames)
        writer.writeheader()
        for (organo_id, offset_x_m), r_by_bin in sorted(r_by_key.items()):
            d_abs_gcr, d_eq_gcr, d_abs_sep, d_eq_sep = combine_bins(r_by_bin)
            writer.writerow({
                "organo_id": organo_id, "offset_x_m": offset_x_m,
                "D_absorbida_GCR_Gy_dia": d_abs_gcr, "D_equivalente_GCR_Sv_dia": d_eq_gcr,
                "D_absorbida_SEP_Gy_evento": d_abs_sep, "D_equivalente_SEP_Sv_evento": d_eq_sep,
            })
    print(f"\nAgregado completo (por organo_id, sin agrupar): {out_path}")

    # --- Vista de riesgo estocastico: 6 categorias ICRP103 w_T=0.12, cada una
    # agrupando varios organo_id en un solo valor ponderado por masa. ---
    organ_metadata = load_organ_metadata(icrp_data_dir)
    organ_masses_kg = load_organ_masses_kg(icrp_data_dir) if organ_metadata else {}
    if organ_metadata and organ_masses_kg:
        category_organ_ids = build_category_organ_ids(organ_metadata)
        rbm_fraction_by_tissue = load_rbm_fraction_by_tissue(icrp_data_dir)
        rbm_organ_fractions = build_rbm_organ_fractions(organ_metadata, rbm_fraction_by_tissue)

        # Masa fija por categoria (no depende de la corrida).
        pooled_mass_kg = {
            category: sum(organ_masses_kg.get(oid, 0.0) for oid in organ_ids)
            for category, organ_ids in category_organ_ids.items()
        }
        if rbm_organ_fractions:
            pooled_mass_kg["red_bone_marrow"] = sum(
                organ_masses_kg.get(oid, 0.0) * frac for oid, frac in rbm_organ_fractions.items()
            )

        offsets = sorted({offset for (_species, _phase, _bin, offset) in edep_by_run})
        # Bins ESPERADOS (toda la grilla de cada especie/fase presente), no solo
        # los que aparecen en los datos: un bin que falta en todas las corridas
        # debe verse como ausente, no desaparecer en silencio de la suma.
        species_phases_seen = {(species, phase) for (species, phase, _bin, _offset) in edep_by_run}
        species_phase_bins = sorted(key for key in weight_by_key if key[:2] in species_phases_seen)
        for offset_x_m in offsets:
            missing = [f"{s}/{p}/{b}" for s, p, b in species_phase_bins if (s, p, b, offset_x_m) not in edep_by_run]
            if missing:
                print(f"ADVERTENCIA: offset {offset_x_m} m sin datos para {len(missing)} bin(s) "
                      f"({', '.join(missing)}) -- la vista pooled los omite y su dosis queda incompleta.")
        risk_fieldnames = ["categoria", "offset_x_m", "masa_kg"] + out_fieldnames[2:]
        with open(risk_out_path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=risk_fieldnames)
            writer.writeheader()
            for category, organ_ids in {**category_organ_ids,
                                         **({"red_bone_marrow": None} if rbm_organ_fractions else {})}.items():
                mass_kg = pooled_mass_kg.get(category, 0.0)
                if mass_kg <= 0:
                    print(f"ADVERTENCIA: masa total 0 para la categoria '{category}' -- se omite.")
                    continue
                for offset_x_m in offsets:
                    r_by_bin = {}
                    for species, phase, bin_idx in species_phase_bins:
                        run_key = (species, phase, bin_idx, offset_x_m)
                        if run_key not in edep_by_run:
                            continue
                        n = n_events_by_run[run_key]
                        if category == "red_bone_marrow":
                            pooled_edep = sum(
                                edep_by_run[run_key].get(oid, 0.0) * frac
                                for oid, frac in rbm_organ_fractions.items()
                            )
                        else:
                            pooled_edep = sum(edep_by_run[run_key].get(oid, 0.0) for oid in organ_ids)
                        r_by_bin[(species, phase, bin_idx)] = (pooled_edep / mass_kg) / n
                    d_abs_gcr, d_eq_gcr, d_abs_sep, d_eq_sep = combine_bins(r_by_bin)
                    writer.writerow({
                        "categoria": category, "offset_x_m": offset_x_m, "masa_kg": mass_kg,
                        "D_absorbida_GCR_Gy_dia": d_abs_gcr, "D_equivalente_GCR_Sv_dia": d_eq_gcr,
                        "D_absorbida_SEP_Gy_evento": d_abs_sep, "D_equivalente_SEP_Sv_evento": d_eq_sep,
                    })
        print(f"Vista de riesgo estocastico (6 categorias ICRP103 w_T=0.12, por offset radial): {risk_out_path}")

        # --- Placeholder de media/std/SEM/IC95%/CV ENTRE repeticiones
        # (--repeats de run_organ_sweep.py, ver AGENTS.md) -- distinto de la
        # vista pooled de arriba, que suma eventos entre repeticiones y por
        # lo tanto da un mejor punto estimado pero NINGUNA barra de error.
        # Aqui, cada repeticion se combina por separado (R por repeticion,
        # no pooled) para obtener una lista de D_equivalente independientes,
        # y ESA lista es la que se resume con estadistica -- mismo criterio
        # (t de Student) que GCR_SEP_Sim/scripts/aggregate_results.py.
        # Con --repeats 1 (default hasta ahora) esto da n=1 por celda: se
        # imprime igual, con std/CV en blanco, para que la forma del CSV no
        # cambie el dia que sí haya mas de una repeticion.
        stats_out_path = out_path.parent / "resultados_riesgo_estocastico_repeticiones.csv"
        stats_fieldnames = ["categoria", "offset_x_m", "n_repeticiones",
                             "D_equivalente_GCR_Sv_dia_media", "D_equivalente_GCR_Sv_dia_std",
                             "D_equivalente_GCR_Sv_dia_sem", "D_equivalente_GCR_Sv_dia_ic95_low",
                             "D_equivalente_GCR_Sv_dia_ic95_high", "D_equivalente_GCR_Sv_dia_cv_pct",
                             "D_equivalente_GCR_Sv_dia_ic95_half_width_pct",
                             "D_equivalente_SEP_Sv_evento_media", "D_equivalente_SEP_Sv_evento_std",
                             "D_equivalente_SEP_Sv_evento_sem", "D_equivalente_SEP_Sv_evento_ic95_low",
                             "D_equivalente_SEP_Sv_evento_ic95_high", "D_equivalente_SEP_Sv_evento_cv_pct",
                             "D_equivalente_SEP_Sv_evento_ic95_half_width_pct"]

        def summarize(values):
            """[valores por repeticion] -> (media, std, sem, ic95_low, ic95_high, cv_pct,
            ic95_half_width_pct), con "" para las que no se pueden calcular con n<2
            (std/sem/ic95/cv/half_width_pct).

            ic95_half_width_pct = 100*semiancho_IC95/|media| -- la magnitud que el
            criterio de aceptacion de precision (AGENTS.md, "Fase 1": H_% <= X)
            necesita para decidir si una combinacion (categoria,offset) ya tiene
            suficiente R, distinta de cv_pct (dispersion RELATIVA entre repeticiones,
            std/media) y de ic95_low/high (limites ABSOLUTOS del intervalo, en Sv).
            Con media~0 (dosis practicamente nula en esa combinacion) el cociente
            explota igual que ya le pasa a cv_pct -- mismo criterio de "" solo por
            n<2, sin proteccion adicional para media~0: es una limitacion conocida,
            no un bug nuevo (ver AGENTS.md sobre H_%/CV inestables cerca de dosis
            cero, que recomienda tolerancia absoluta para esos casos en vez de
            relativa)."""
            n = len(values)
            mean = statistics.fmean(values) if n else float("nan")
            if n < 2:
                return mean, "", "", "", "", "", ""
            std = statistics.stdev(values)
            sem = std / math.sqrt(n)
            half_width = t_critical_95(n - 1) * sem
            cv_pct = (std / mean * 100.0) if mean else float("nan")
            half_width_pct = (half_width / abs(mean) * 100.0) if mean else float("nan")
            return mean, std, sem, mean - half_width, mean + half_width, cv_pct, half_width_pct

        with open(stats_out_path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=stats_fieldnames)
            writer.writeheader()
            for category, organ_ids in {**category_organ_ids,
                                         **({"red_bone_marrow": None} if rbm_organ_fractions else {})}.items():
                mass_kg = pooled_mass_kg.get(category, 0.0)
                if mass_kg <= 0:
                    continue
                for offset_x_m in offsets:
                    d_eq_gcr_by_rep, d_eq_sep_by_rep = [], []
                    n_complete_reps = 0
                    for rep in reps_seen:
                        # Una repeticion solo cuenta para el std/barra de
                        # error si tiene TODAS las (especie,fase,bin) de este
                        # offset -- una repeticion parcial (ej. corriendo
                        # todavia, solo unos bins subidos) no debe mezclarse
                        # a medias con las completas: eso fue exactamente
                        # el bug real encontrado (2026-09-15) que dejaba
                        # "n_repeticiones=4" con datos Frankenstein, cada
                        # repeticion usando solo los bins que le tocaron
                        # llegar, en vez de exigir la repeticion entera.
                        run_keys = [(species, phase, bin_idx, offset_x_m) for species, phase, bin_idx in species_phase_bins]
                        if not all((rk, rep) in n_events_by_run_rep for rk in run_keys):
                            continue
                        n_complete_reps += 1
                        r_by_bin = {}
                        for species, phase, bin_idx in species_phase_bins:
                            run_key = (species, phase, bin_idx, offset_x_m)
                            key_rep = (run_key, rep)
                            n = n_events_by_run_rep[key_rep]
                            edep_this_rep = edep_by_run_rep[key_rep]
                            if category == "red_bone_marrow":
                                edep = sum(edep_this_rep.get(oid, 0.0) * frac
                                           for oid, frac in rbm_organ_fractions.items())
                            else:
                                edep = sum(edep_this_rep.get(oid, 0.0) for oid in organ_ids)
                            r_by_bin[(species, phase, bin_idx)] = (edep / mass_kg) / n
                        _d_abs_gcr, d_eq_gcr, _d_abs_sep, d_eq_sep = combine_bins(r_by_bin)
                        d_eq_gcr_by_rep.append(d_eq_gcr)
                        d_eq_sep_by_rep.append(d_eq_sep)
                    if n_complete_reps == 0:
                        continue
                    gcr_stats = summarize(d_eq_gcr_by_rep) if d_eq_gcr_by_rep else (float("nan"),)*7
                    sep_stats = summarize(d_eq_sep_by_rep) if d_eq_sep_by_rep else (float("nan"),)*7
                    writer.writerow({
                        "categoria": category, "offset_x_m": offset_x_m,
                        "n_repeticiones": n_complete_reps,
                        "D_equivalente_GCR_Sv_dia_media": gcr_stats[0],
                        "D_equivalente_GCR_Sv_dia_std": gcr_stats[1],
                        "D_equivalente_GCR_Sv_dia_sem": gcr_stats[2],
                        "D_equivalente_GCR_Sv_dia_ic95_low": gcr_stats[3],
                        "D_equivalente_GCR_Sv_dia_ic95_high": gcr_stats[4],
                        "D_equivalente_GCR_Sv_dia_cv_pct": gcr_stats[5],
                        "D_equivalente_GCR_Sv_dia_ic95_half_width_pct": gcr_stats[6],
                        "D_equivalente_SEP_Sv_evento_media": sep_stats[0],
                        "D_equivalente_SEP_Sv_evento_std": sep_stats[1],
                        "D_equivalente_SEP_Sv_evento_sem": sep_stats[2],
                        "D_equivalente_SEP_Sv_evento_ic95_low": sep_stats[3],
                        "D_equivalente_SEP_Sv_evento_ic95_high": sep_stats[4],
                        "D_equivalente_SEP_Sv_evento_cv_pct": sep_stats[5],
                        "D_equivalente_SEP_Sv_evento_ic95_half_width_pct": sep_stats[6],
                    })
        print(f"Repeticiones vistas en los CSV de entrada: {len(reps_seen)} ({sorted(reps_seen)}) -- "
              f"cada fila de {stats_out_path} solo cuenta las que estaban COMPLETAS para ese "
              f"offset/categoria (ver n_repeticiones por fila), nunca una repeticion parcial.")
        print(f"Media/std/IC95% entre repeticiones (placeholder, ver AGENTS.md): {stats_out_path}")

        # --- Vista adicional: IC95% por-bin con Welch-Satterthwaite, sin
        # descartar una repeticion entera solo porque le falta UN bin. La
        # vista de arriba (stats_out_path) exige las (especie,bin) completas
        # de TODAS las combinaciones de la categoria en esa repeticion --
        # correcto para evitar el bug de 2026-09-15 (repeticiones Frankenstein
        # mezclando bins de repeticiones distintas DENTRO de una sola D_eq),
        # pero deja en cero cualquier repeticion que solo le falte un bin
        # caro (ej. GCR_He bin7) aunque los otros 7 bins de esa repeticion ya
        # esten completos y sean datos validos.
        #
        # Aqui, en cambio, cada bin (especie,bin_index) se trata como su
        # propio problema de Monte Carlo independiente (ver AGENTS.md,
        # "Fase 2/3" del plan de precision): R_b = cuantas repeticiones
        # tienen ESE bin especifico (para este offset/categoria), sin
        # exigir nada de los demas bins. La dosis total sigue siendo
        # D = sum_b W_b*Rbar_b (idéntica formula fisica que combine_bins),
        # pero su varianza se propaga bin a bin:
        #
        #   V_b = W_b^2 * s_b^2 / R_b          (bins independientes: misma
        #                                        especie/bin_index pero
        #                                        semillas distintas por
        #                                        repeticion -> sin covarianza)
        #   Var(D) = sum_b V_b
        #   SE_D = sqrt(Var(D))
        #
        # Grados de libertad efectivos (Welch-Satterthwaite, para el IC
        # cuando los R_b difieren entre bins):
        #
        #   df_eff = (sum_b V_b)^2 / sum_b (V_b^2 / (R_b-1))
        #
        # con la convencion estandar de que un bin con R_b<2 no aporta a la
        # suma del denominador (no tiene s_b) -- ver limitacion mas abajo.
        # IC95% = D +- t(0.975, df_eff) * SE_D.
        #
        # R_b=1 no permite estimar varianza entre repeticiones. Se conserva
        # su contribucion puntual, pero SE/df/IC del modelo afectado quedan
        # vacios. Lo mismo ocurre con bins ausentes: la suma es parcial,
        # nunca una dosis total con incertidumbre completa.
        by_bin_out_path = out_path.parent / "resultados_riesgo_estocastico_por_bin.csv"
        by_bin_fieldnames = ["categoria", "offset_x_m",
                              "D_equivalente_GCR_Sv_dia", "SE_D_equivalente_GCR_Sv_dia",
                              "df_eff_GCR", "ic95_low_GCR", "ic95_high_GCR",
                              "ic95_half_width_pct_GCR",
                              "D_equivalente_SEP_Sv_evento", "SE_D_equivalente_SEP_Sv_evento",
                              "df_eff_SEP", "ic95_low_SEP", "ic95_high_SEP",
                              "ic95_half_width_pct_SEP",
                              "bins_R1_sin_varianza", "bins_ausentes"]

        def combine_bins_by_bin(r_values_by_bin):
            """{(especie,fase,bin_index): [R_r1, R_r2, ...]} (lista de R por
            repeticion donde ESE bin especifico esta presente, no exige
            nada de otros bins) -> (D_gcr, se_gcr, df_gcr, D_sep, se_sep,
            df_sep, bins_r1_sin_varianza, bins_ausentes).

            D_gcr/D_sep: misma formula fisica que combine_bins() (suma de
            W_b*Rbar_b), usando el promedio de R de cada bin sobre las
            repeticiones donde esta presente -- no cambia el punto
            estimado respecto a lo que ya calculaba la vista "completa"
            (stats_out_path) para los bins que SI tenian todas las
            combinaciones; la diferencia es que aqui un bin con R_b=3
            aporta su media aunque otro bin de la misma categoria/offset
            solo tenga R_b=1."""
            d_gcr = d_sep = 0.0
            var_gcr = var_sep = 0.0
            welch_terms_gcr, welch_terms_sep = [], []
            bins_r1, bins_ausentes = [], []
            for (species, phase, bin_index), values in r_values_by_bin.items():
                w = weight_by_key[(species, phase, bin_index)]
                r_b = len(values)
                if r_b == 0:
                    bins_ausentes.append((species, phase, bin_index))
                    continue
                rbar = statistics.fmean(values)
                contrib_abs = rbar * w
                contrib_eq = W_R[species] * contrib_abs
                is_gcr = MODEL_OF[species] == "GCR"
                if is_gcr:
                    d_gcr += contrib_eq
                else:
                    d_sep += contrib_eq
                if r_b < 2:
                    bins_r1.append((species, phase, bin_index))
                    continue  # sin s_b -- no aporta a Var(D)/df_eff, ver docstring
                s_b = statistics.stdev(values)
                v_b = (W_R[species] * w) ** 2 * (s_b ** 2) / r_b
                if is_gcr:
                    var_gcr += v_b
                    welch_terms_gcr.append((v_b, r_b))
                else:
                    var_sep += v_b
                    welch_terms_sep.append((v_b, r_b))

            def welch_satterthwaite(var_total, terms):
                if var_total <= 0 or not terms:
                    return float("nan")
                denom = sum((v_b ** 2) / (r_b - 1) for v_b, r_b in terms)
                if denom <= 0:
                    return float("nan")
                return (var_total ** 2) / denom

            se_gcr = math.sqrt(var_gcr) if var_gcr > 0 else 0.0
            se_sep = math.sqrt(var_sep) if var_sep > 0 else 0.0
            df_gcr = welch_satterthwaite(var_gcr, welch_terms_gcr)
            df_sep = welch_satterthwaite(var_sep, welch_terms_sep)
            return d_gcr, se_gcr, df_gcr, d_sep, se_sep, df_sep, bins_r1, bins_ausentes

        with open(by_bin_out_path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=by_bin_fieldnames)
            writer.writeheader()
            for category, organ_ids in {**category_organ_ids,
                                         **({"red_bone_marrow": None} if rbm_organ_fractions else {})}.items():
                mass_kg = pooled_mass_kg.get(category, 0.0)
                if mass_kg <= 0:
                    continue
                for offset_x_m in offsets:
                    r_values_by_bin = defaultdict(list)
                    for species, phase, bin_idx in species_phase_bins:
                        r_values_by_bin[(species, phase, bin_idx)]  # registra el bin aunque no tenga datos -> bins_ausentes
                        run_key = (species, phase, bin_idx, offset_x_m)
                        for rep in reps_seen:
                            key_rep = (run_key, rep)
                            if key_rep not in n_events_by_run_rep:
                                continue  # este bin no esta en esta repeticion -- no excluye la repeticion entera de OTROS bins
                            n = n_events_by_run_rep[key_rep]
                            edep_this_rep = edep_by_run_rep[key_rep]
                            if category == "red_bone_marrow":
                                edep = sum(edep_this_rep.get(oid, 0.0) * frac
                                           for oid, frac in rbm_organ_fractions.items())
                            else:
                                edep = sum(edep_this_rep.get(oid, 0.0) for oid in organ_ids)
                            r_values_by_bin[(species, phase, bin_idx)].append((edep / mass_kg) / n)
                    if not r_values_by_bin:
                        continue
                    (d_gcr, se_gcr, df_gcr, d_sep, se_sep, df_sep,
                     bins_r1, bins_ausentes) = combine_bins_by_bin(r_values_by_bin)
                    if not uncertainty_available("GCR", bins_r1, bins_ausentes):
                        se_gcr = df_gcr = float("nan")
                    if not uncertainty_available("SEP", bins_r1, bins_ausentes):
                        se_sep = df_sep = float("nan")
                    t_gcr = t_critical_95(math.floor(df_gcr)) if math.isfinite(df_gcr) else float("nan")
                    t_sep = t_critical_95(math.floor(df_sep)) if math.isfinite(df_sep) else float("nan")
                    hw_gcr = t_gcr * se_gcr if t_gcr == t_gcr else float("nan")
                    hw_sep = t_sep * se_sep if t_sep == t_sep else float("nan")
                    writer.writerow({
                        "categoria": category, "offset_x_m": offset_x_m,
                        "D_equivalente_GCR_Sv_dia": d_gcr,
                        "SE_D_equivalente_GCR_Sv_dia": se_gcr if math.isfinite(se_gcr) else "",
                        "df_eff_GCR": df_gcr if math.isfinite(df_gcr) else "",
                        "ic95_low_GCR": (d_gcr - hw_gcr) if hw_gcr == hw_gcr else "",
                        "ic95_high_GCR": (d_gcr + hw_gcr) if hw_gcr == hw_gcr else "",
                        "ic95_half_width_pct_GCR": (hw_gcr / abs(d_gcr) * 100.0) if hw_gcr == hw_gcr and d_gcr else "",
                        "D_equivalente_SEP_Sv_evento": d_sep,
                        "SE_D_equivalente_SEP_Sv_evento": se_sep if math.isfinite(se_sep) else "",
                        "df_eff_SEP": df_sep if math.isfinite(df_sep) else "",
                        "ic95_low_SEP": (d_sep - hw_sep) if hw_sep == hw_sep else "",
                        "ic95_high_SEP": (d_sep + hw_sep) if hw_sep == hw_sep else "",
                        "ic95_half_width_pct_SEP": (hw_sep / abs(d_sep) * 100.0) if hw_sep == hw_sep and d_sep else "",
                        "bins_R1_sin_varianza": ";".join(f"{s}/{p}/{b}" for s, p, b in sorted(bins_r1)),
                        "bins_ausentes": ";".join(f"{s}/{p}/{b}" for s, p, b in sorted(bins_ausentes)),
                    })
        print(f"IC95% por-bin (Welch-Satterthwaite, aprovecha reps parciales bin a bin): {by_bin_out_path}")


if __name__ == "__main__":
    main()
