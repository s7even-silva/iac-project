# P5: sesgo de la fuente (preparado, sin correr)

`p5_sesgo.py` decide si conviene sesgar la fuente hacia el fantoma
(`/gun/biasSphere`, `include/SourceBias.hh`) y con qué parámetros, punto por
punto. Compara corridas sesgadas con las corridas de P3 (ley coseno) en los
mismos puntos y configuraciones, y mide dos cosas:

- que el sesgo no cambie la dosis (equivalencia dentro de ±B);
- cuánto cómputo ahorra: G = σ_ref²·c_ref/(σ_b²·c_b).

Diseño y criterio en `docs/bitacora/plan_piloto.md` (P5), fijados el
2026-11-27 antes de correr. Candidatos: esfera de 1 m con alfa = 0.5 y
alfa = 0.9.

Necesita P3 completo (sus corridas son la referencia), el binario del
2026-11-27 o posterior (fuente sesgada y pesos en `EventStats.tsv`) y el
mapa final.

```bash
cd geant4/ActiveShield_Sim
MAPA=/ruta/niac_bs_30m_0.25.bmap
# 1. Sondas de 2000 primarios sesgados por punto, configuración y candidato.
python3 tests/p5_sesgo/p5_sesgo.py sonda --p3-dir DIR_P3 --out-dir DIR --field-map $MAPA [--particle proton] [--points 3000]
# 2. Primarios de cada corrida y costo total, antes de correr (p5_plan.json).
python3 tests/p5_sesgo/p5_sesgo.py plan --p3-dir DIR_P3 --out-dir DIR
# 3. Corridas (rondas del doble hasta pasar D4, máximo 3).
python3 tests/p5_sesgo/p5_sesgo.py correr --p3-dir DIR_P3 --out-dir DIR --field-map $MAPA [...]
# 4. Juntar las carpetas de todas las PCs y analizar (p5_resumen.json).
python3 tests/p5_sesgo/p5_sesgo.py analyze --p3-dir DIR_P3 --out-dir DIR
```

Cada comando corre solo lo que falta; `--particle` y `--points` reparten
los puntos entre PCs. `correr` lee `p5_plan.json`, así que el plan se
copia a cada PC junto con las sondas. Las corridas usan
`scripts/corrida_v2.py`, que comprueba los pesos de cada una (ninguna traza
con otro peso que el de su primario, media 1 dentro de 5 SE, ninguno sobre
1/alfa) y deja `procedencia.json`. Desde el 2026-11-29, `analyze` revisa antes la procedencia de las corridas (T9, `scripts/procedencia.py`: un solo código de simulación, sin binarios sucios ni corridas repetidas), las de P3 y las de P5 juntas.

Qué esperar (prueba en la laptop, `plan_piloto.md`): con el campo de NIAC,
apuntar en línea recta al fantoma solo funciona desde unos 3 GeV; debajo,
el campo desvía a los apuntados y la sonda debería dar «no conviene».

`test_p5_analisis.py` comprueba el análisis con corridas sintéticas.
