"""Claves de trabajo del barrido v2 y sus semillas (plan_barrido.md, sección 7).

Un trabajo es (partícula, energía por nucleón o estrato, x del fantoma,
sexo, fuente, repetición, fieldScale). Las semillas salen del índice k de su
clave en un registro versionado que solo crece (claves_trabajo.tsv, junto a
este archivo): seed1 = BASE_V2 + 2k y seed2 = seed1 + 1. Las claves nuevas
van al final, así que agregar trabajos (otra posición, otro punto de la
grilla) no cambia las semillas de los ya corridos, como pasaría al
reenumerar un producto cartesiano.

La clave no lleva fieldScale: escudo y control del mismo punto comparten k,
que es la CRN de η. Un reintento del mismo trabajo repite sus semillas (y
da lo mismo, T10); una réplica nueva es otra repetición, con otra clave.

Sirve igual para repartir a mano en el laboratorio que para un coordinator:
el registro es la fuente de verdad, y quien siembra los trabajos llama a
register() y commitea el registro antes de correr.
"""
import csv
from pathlib import Path

BASE_V2 = 2027000000  # sobre todos los pilotos (P0–P6 usan 2026100000–2026700000) y la v1 (20260907)
MAX_K = (2**31-1-BASE_V2)//2  # MixMax toma 32 bits; las semillas quedan bajo 2³¹ (T8)
REGISTRY = Path(__file__).with_name("claves_trabajo.tsv")
FIELDS = ("particula", "energia", "x_m", "sexo", "fuente", "repeticion")


def key(particle, energy, x, sex, source="coseno", repetition=0):
    """Clave de texto. energy: MeV/n, o (low, high) de un estrato; source: «coseno» o el sesgo de P5."""
    energy = f"{energy[0]:g}-{energy[1]:g}" if isinstance(energy, (tuple, list)) else f"{energy:g}"
    return "\t".join((particle, energy, f"{x:g}", sex, source, str(int(repetition))))


def load(path=REGISTRY):
    """{clave: k}; vacío si todavía no hay registro. Falla si alguien reordenó o borró claves."""
    if not Path(path).is_file():
        return {}
    with open(path) as f:
        rows = list(csv.reader(f, delimiter="\t"))
    if not rows or tuple(rows[0]) != ("k", *FIELDS):
        raise ValueError(f"{path}: cabecera distinta de k + {FIELDS}")
    keys = {}
    for i, row in enumerate(rows[1:]):
        if int(row[0]) != i:
            raise ValueError(f"{path}: el índice {row[0]} está en la fila {i}: el registro solo crece al final")
        keys["\t".join(row[1:])] = i
    if len(keys) != len(rows)-1:
        raise ValueError(f"{path}: claves repetidas")
    return keys


def register(keys, path=REGISTRY):
    """Agrega al final las claves que faltan y devuelve {clave: k} de todas las pedidas."""
    known = load(path)
    new = [k for k in dict.fromkeys(keys) if k not in known]
    if len(known)+len(new) > MAX_K:
        raise ValueError("el registro no cabe en el rango de semillas")
    if new:
        first = not Path(path).is_file()
        with open(path, "a") as f:
            if first:
                f.write("\t".join(("k", *FIELDS))+"\n")
            for i, k in enumerate(new, start=len(known)):
                f.write(f"{i}\t{k}\n")
                known[k] = i
    return {k: known[k] for k in keys}


def seeds(k):
    if not 0 <= k < MAX_K:
        raise ValueError(f"k = {k} fuera de [0, {MAX_K})")
    seed1 = BASE_V2+2*k
    return seed1, seed1+1
