# P3: costo y convergencia por punto de energía (preparado, sin correr)

`p3_costo.py` mide, en cada punto de la grilla candidata
(`scripts/especies.py`, `GRID`), el costo por primario, la SD por primario
de la dosis equivalente efectiva E con Q(L) (fantoma AM) y el menor número
de primarios con el que E pasa D4. Diseño y criterio en
`docs/bitacora/plan_piloto.md` (P3), fijados el 2026-11-26 antes de correr.

Necesita el binario del 2026-11-26 o posterior (Q(L), categoría `E`,
scorer por pasos) y el mapa final. El radio sale del paso 3 de P1
(`--radius`, 16 m mientras tanto).

```bash
cd geant4/ActiveShield_Sim
MAPA=/ruta/niac_bs_30m_0.25.bmap
# 1. Sonda de cada punto (minutos): fracción con depósito y checkpoints.
python3 tests/p3_costo/p3_costo.py sonda --out-dir DIR --field-map $MAPA [--particle proton] [--points 150 300]
# 2. Exploración (hasta ~1 h por punto en una PC de 24 hilos): M_min y σ.
python3 tests/p3_costo/p3_costo.py explorar --out-dir DIR --field-map $MAPA [...]
# 3. Confirmación en escudo x = 0, escudo x = 4 m y control x = 0.
python3 tests/p3_costo/p3_costo.py confirmar --out-dir DIR --field-map $MAPA [...]
# 4. Juntar las carpetas de todas las PCs y analizar.
python3 tests/p3_costo/p3_costo.py analyze --out-dir DIR
```

Cada comando corre solo lo que falta, así que se retoma con el mismo
comando; `--particle` y `--points` reparten los puntos entre PCs. `analyze`
escribe `p3_resumen.json`, que leen P4 y P6. Las corridas usan
`scripts/corrida_v2.py` (sin malla de scoring; control con el mapa y
`fieldScale 0`) y dejan `procedencia.json`. Desde el 2026-11-29, `analyze` revisa antes la procedencia de las corridas (T9, `scripts/procedencia.py`: un solo código de simulación, sin binarios sucios ni corridas repetidas).

`test_p3_analisis.py` comprueba el análisis con corridas sintéticas.
