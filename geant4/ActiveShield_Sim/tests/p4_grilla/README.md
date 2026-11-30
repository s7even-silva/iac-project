# P4: validación de la grilla de energías (preparado, sin correr)

`p4_grilla.py` compara, en los 6 casos y en tres configuraciones (escudo en
x = 0 y x = 4 m, control en x = 0), la dosis equivalente efectiva E con
Q(L) plegada con la curva de respuesta (los puntos de P3 más corridas extra)
contra una referencia estratificada del espectro del caso (R8,
`/gun/energyRangeMeV`). Diseño y criterio en `docs/bitacora/plan_piloto.md`
(P4), fijados el 2026-11-26 antes de correr.

```bash
cd geant4/ActiveShield_Sim
# 1. Plan: primarios por estrato y por punto, desde los resultados de P3.
python3 tests/p4_grilla/p4_grilla.py plan --out-dir DIR --p3-dir P3
# 2. Referencia (por caso y configuración) y puntos extra (por partícula y configuración).
python3 tests/p4_grilla/p4_grilla.py referencia --out-dir DIR --field-map $MAPA --case GCR_H_min \
    --config escudo_x0 [--strata 0 1] [--parts 4 --part 1]
python3 tests/p4_grilla/p4_grilla.py puntos --out-dir DIR --field-map $MAPA --particle proton \
    --config escudo_x0 [--parts 4 --part 1]
# 3. Analizar (con la carpeta de P3, que aporta los puntos de la curva).
python3 tests/p4_grilla/p4_grilla.py analyze --out-dir DIR --p3-dir P3
```

Casos: `GCR_H_max`, `GCR_H_min`, `GCR_He_max`, `GCR_He_min`, `SEP_p_max` y
`SEP_p_min`. `analyze` da ε con su IC95, la cota de las colas fuera de la
grilla y dónde refinar, y escribe `p4_resumen.json`. Desde el 2026-11-29, `analyze` revisa antes la procedencia de las corridas (T9, `scripts/procedencia.py`: un solo código de simulación, sin binarios sucios ni corridas repetidas), las de P3 y
las de P4 juntas.

`test_p4_analisis.py` comprueba el análisis con respuestas sintéticas.
