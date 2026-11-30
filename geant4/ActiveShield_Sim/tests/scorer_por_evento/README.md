# Scorer por evento (R1, con R2, R3, R4, R8, R9 y R10)

Los comandos `/eventStats/*` (`src/EventStatsRunAction.cc`) suman el
depósito de **cada evento** por órgano y por categoría antes de acumular
S1/S2. M cuenta todos los primarios, incluidos los que no depositan.
Detalle en `docs/bitacora/plan_barrido.md`, sección 5.

**De dónde sale la energía (desde el 2026-11-26).** De los pasos dentro de
los voxels del fantoma, con el órgano del voxel donde ocurre cada paso. No
depende de una malla de scoring alineada con el fantoma, y vale igual para
el fantoma AF (R10). Antes salía de la malla `PhantomMesh/energyDeposit`;
si la malla está definida, su energía total se compara con la de los pasos
(`step_vs_mesh_rel_diff`, ~1e-8). Por órgano difieren en ~1e-4, porque la
malla ubica en el voxel vecino algunos pasos que empiezan en una frontera.
Para AF: `/phantom/setPhantomSex female`, `/eventStats/phantomSex female` y
las categorías de `scripts/write_event_categories.py --sex female` (masas y
médula de AF; cuerpo entero de 60 kg).

**Dosis equivalente con Q(L) (R2, 2026-11-26).** La energía ponderada con el
Q(L) de ICRP 60 sale de los pasos dentro de los voxels del fantoma, con el
LET no restringido en agua de la partícula que deposita (`G4EmCalculator`,
poder de frenado electrónico sin corte; ver `plan_barrido.md`, sección 4).
Se acumula igual que la depositada, en filas `organ_Q` y `category_Q`, y en
columnas `<categoría>_Q` del archivo por evento: dividida por la masa da la
dosis equivalente en Sv. Además, `letOutput` guarda la energía de cada
órgano en 30 bins logarítmicos de LET entre 0.1 y 1000 keV/µm, más los de
abajo, arriba y sin LET (partículas neutras, con Q = 1), para aplicar otra
función de calidad sin volver a simular. Calcular Q(L) no cambia el
transporte: con y sin `/eventStats`, `ICRP110.out` sale idéntico byte a
byte (1 hilo, mismas semillas), y no se nota en el tiempo de la corrida.

**Por origen y por partícula (R3/R4, 2026-11-26).** `originOutput` guarda la
energía de cada órgano, con y sin Q, por tipo de partícula que deposita
(protón, deuterón o tritón, helio, ion con Z > 2, electrón o positrón, otra
cargada, neutra) y por origen: dónde nació lo que llevó la energía al
fantoma (primario, vacío, casco, capa pasiva, cabina o bobinas). Una traza
que nace en el fantoma hereda el origen de su madre; «bobinas» es todo
volumen que no es nave ni fantoma. Sirve para saber cuánta dosis agregan las
bobinas y qué partículas la dejan (por ejemplo, con protones de 1.8 GeV en
el fantoma desnudo, los fragmentos de helio y más pesados dejan el 4.5% de
la dosis absorbida y el 41% de la equivalente).

**Categorías (2026-11-26).** `scripts/write_event_categories.py` escribe,
además de las 7 de siempre, los tejidos de la dosis efectiva de ICRP 103
(`T:<tejido>`), los restantes (`T:Remainder`, media aritmética de 13) y la
dosis efectiva `E` de un sexo (`scripts/tejidos.py`). `E` y `T:Remainder`
traen pesos en 1/kg (su masa en `.masses.tsv` es 1): en las filas `_Q`,
`E` es la dosis equivalente efectiva con Q(L), con su SE por evento.

**Energía de cada primario (R8).** El archivo por evento lleva la columna
`E_primario_MeV`, la energía cinética total del primario de cada evento con
depósito; con `/gun/energyRangeMeV` (estratos de la referencia de P4) es la
energía muestreada.

**Pesos (R5, 2026-11-27).** Cada depósito se multiplica por el peso de su
traza (1 sin sesgo de la fuente; con `/gun/biasSphere`, el del primario,
que heredan sus secundarias). `EventStats.tsv` lleva la línea
`# pesos_primarios` con la suma, la suma de cuadrados, el mínimo y el
máximo de los pesos de los primarios, y las trazas que nacieron con un
peso distinto del de su primario (tienen que ser 0). Con sesgo, la media de
los pesos (suma/events_total) es 1 dentro de su SE. El archivo por evento
lleva la columna `peso_primario`. `scripts/corrida_v2.py` (`weights_ok`)
comprueba todo esto en cada corrida de los pilotos.

**Procedencia (R9).** El binario imprime en `run.log` su commit de git
(«Git commit: ...», tomado al compilar, con «-sucio» si había cambios sin
commitear), y `EventStats.tsv` lleva líneas `# procedencia` con el commit, la
versión de Geant4, la lista de física, los hilos, la fuente (especie, fase,
ley angular, modo de energía) y la geometría (fantoma, nave, esfera, límite
de traza, bobinas, mapa y escala del campo). Los scripts de los pilotos
agregan `procedencia.json` (`scripts/procedencia.py`): sha256 del binario y
de las entradas, commit del repositorio, máquina y fecha, y avisan si el
binario es de otro commit que el repositorio (falta recompilar).

```
/eventStats/enable true
/eventStats/phantomSex male            # igual que /phantom/setScoreWriterSex
/eventStats/phantomSection full
/eventStats/categoryFile event_categories.txt   # scripts/write_event_categories.py
/eventStats/checkpoints 2500,5000,10000         # separados por comas
/eventStats/output EventStats.tsv
/eventStats/perEventFile EventCategories.tsv    # opcional (R12, CRN)
/eventStats/letOutput EventStatsLET.tsv         # R2 (ese es el default)
/eventStats/originOutput EventStatsOrigen.tsv   # R3/R4 (ese es el default)
```

**P2** (`plan_piloto.md`): `p2_estimador.py` corre y analiza el piloto con el
diseño y los criterios fijados el 2026-10-31 (`sonda`, `run` y `analyze`; una
PC por caso). `test_p2_analisis.py` comprueba el análisis con datos
sintéticos. `sonda` y `run` exigen que `run.log` muestre la lista de física
de `design_parameters.PHYSICS_LIST` (`QGSP_INCLXX_HP` desde el 2026-11-03),
y `run` rechaza una sonda hecha con otra lista. Desde el 2026-11-26,
`analyze` evalúa por separado la dosis absorbida y la equivalente (columnas
`_Q`), y el caso aprueba si pasan las dos. Desde el 2026-11-29, `analyze` revisa antes la procedencia de las corridas (T9, `scripts/procedencia.py`: un solo código de simulación, sin binarios sucios ni corridas repetidas);
`--sin-procedencia` la salta, solo para corridas anteriores al 2026-11-26.

`EventStats.tsv` tiene una fila por (checkpoint, órgano o categoría), con
estas columnas:
- `S1_J`, `S2_J2`, `n_nonzero`;
- `max_J` y `max_event_id`, la mayor contribución de un solo evento;
- `mean_J` (= S1/M) y `se_mean_J`, el error estándar de la media por
  primario;
- `S3_J3`, `S4_J4` y `vov`, la varianza relativa de la varianza de MCNP. El
  SE de la categoría se considera confiable con VOV < 0.1; detalle en
  `docs/bitacora/metodo_autodiagnostico_incertidumbre.md`;
- `S_DQ_J2`, la suma por evento de la energía depositada por la ponderada
  con Q, igual en la fila sin Q y en la `_Q`: es la covarianza que pide el
  SE del Q medio H/D (P0b).

El checkpoint `-1` es la corrida completa. Los checkpoints cuentan los
eventos con `event_id < M`, así que no dependen del reparto entre hilos. El
encabezado trae el contador de trazas cortadas por el límite de longitud de
`MagnetEnvelope` (R6).

| Archivo | Qué hace |
|---|---|
| `test_t4_t5.py` | T4/T5, T13 y el resto del scorer v2 (ctest `event_stats`, ~40 s). Compara S1 con `ICRP110.out` y S1/S2 con el archivo por evento, comprueba que los checkpoints sean acumulados y que `trackLength` salga en mm. T13 (Q(L)): Q ≥ 1, filas `_Q` y `S_DQ` frente al archivo por evento, LET de protones frente a PSTAR (3%) y valores de Q(L). Además: el desglose por origen suma la energía de cada órgano (R3/R4), la procedencia está en la cabecera (R9), y una corrida corta con el fantoma AF, un estrato de energía y la fuente sesgada concuerda con su malla (que también pondera con el peso), deja las energías dentro del estrato y tiene pesos de media 1 que todas las trazas heredan (R10, R8, R5). |
| `prueba_lotes.py` | Lo mismo partiendo una corrida grande en K lotes por `event_id`, en casos difíciles (SEP cerca del corte, alfas, 10 GeV). Mide ρ, la cobertura del IC95 de una sola corrida y la fracción de corridas que subestiman su SE a menos de la mitad. Con `diagnose` valida la VOV como autodiagnóstico. Resultados en `resultados/lotes_casco_2026-10-01.csv` y `resultados/diagnostico_vov_casco_2026-10-01.csv`. ~30 min. |
| `prueba_atajo_intrarun.py` | Prueba exploratoria del atajo intra-run: SE de una corrida frente a la dispersión entre K semillas, y lo mismo con el Camino B histórico. Resultado del 2026-10-01 en `resultados/` y en `plan_piloto.md` (P2). ~15 min con K=10, M=20000 y 2 hilos. |

```bash
cd geant4/ActiveShield_Sim/build && ctest -R event_stats
python3 ../tests/scorer_por_evento/prueba_atajo_intrarun.py --out-dir /tmp/atajo --seeds 10 --events 20000
```
