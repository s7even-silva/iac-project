# Scorer por evento (R1, con Q(L) de R2)

Los comandos `/eventStats/*` (`src/EventStatsRunAction.cc`) suman el
depósito de **cada evento** por órgano y por categoría antes de acumular
S1/S2. M cuenta todos los primarios, incluidos los que no depositan.
Detalle en `docs/bitacora/plan_barrido.md`, sección 5. La energía
depositada sale de la malla `PhantomMesh/energyDeposit`, así que la malla
tiene que estar definida igual que en el barrido.

**Dosis equivalente con Q(L) (R2, 2026-11-26).** La energía ponderada con el
Q(L) de ICRP 60 sale de los pasos dentro de los voxels del fantoma, con el
LET no restringido en agua de la partícula que deposita (`G4EmCalculator`,
poder de frenado electrónico sin corte; ver `plan_barrido.md`, sección 4).
Se acumula igual que la depositada, en filas `organ_Q` y `category_Q`, y en
columnas `<categoría>_Q` del archivo por evento: dividida por la masa da la
dosis equivalente en Sv. Además, `letOutput` guarda la energía de cada
órgano en 30 bins logarítmicos de LET entre 0.1 y 1000 keV/µm, más los de
abajo, arriba y sin LET (partículas neutras, con Q = 1), para aplicar otra
función de calidad sin volver a simular. El encabezado de `EventStats.tsv`
trae `step_vs_mesh_rel_diff`: la energía de los pasos frente a la de la
malla en toda la corrida (~1e-8). Por órgano difieren en ~1e-4, porque la
malla ubica en el voxel vecino algunos pasos que empiezan en una frontera;
los pasos usan el voxel donde ocurrió el paso. Calcular Q(L) no cambia el
transporte: con y sin `/eventStats`, `ICRP110.out` sale idéntico byte a
byte (1 hilo, mismas semillas), y no se nota en el tiempo de la corrida.

```
/eventStats/enable true
/eventStats/phantomSex male            # igual que /phantom/setScoreWriterSex
/eventStats/phantomSection full
/eventStats/categoryFile event_categories.txt   # scripts/write_event_categories.py
/eventStats/checkpoints 2500,5000,10000         # separados por comas
/eventStats/output EventStats.tsv
/eventStats/perEventFile EventCategories.tsv    # opcional (R12, CRN)
/eventStats/letOutput EventStatsLET.tsv         # R2 (ese es el default)
```

**P2** (`plan_piloto.md`): `p2_estimador.py` corre y analiza el piloto con el
diseño y los criterios fijados el 2026-10-31 (`sonda`, `run` y `analyze`; una
PC por caso). `test_p2_analisis.py` comprueba el análisis con datos
sintéticos. `sonda` y `run` exigen que `run.log` muestre la lista de física
de `design_parameters.PHYSICS_LIST` (`QGSP_INCLXX_HP` desde el 2026-11-03),
y `run` rechaza una sonda hecha con otra lista. Desde el 2026-11-26,
`analyze` evalúa por separado la dosis absorbida y la equivalente (columnas
`_Q`), y el caso aprueba si pasan las dos.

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
| `test_t4_t5.py` | T4/T5 y T13 (ctest `event_stats`, ~20 s). Compara S1 con `ICRP110.out` y S1/S2 con el archivo por evento, comprueba que los checkpoints sean acumulados y que `trackLength` salga en mm. T13 (Q(L)): pasos frente a malla, Q ≥ 1, filas `_Q` frente al archivo por evento, LET de protones frente a PSTAR (3%) y valores de Q(L). |
| `prueba_lotes.py` | Lo mismo partiendo una corrida grande en K lotes por `event_id`, en casos difíciles (SEP cerca del corte, alfas, 10 GeV). Mide ρ, la cobertura del IC95 de una sola corrida y la fracción de corridas que subestiman su SE a menos de la mitad. Con `diagnose` valida la VOV como autodiagnóstico. Resultados en `resultados/lotes_casco_2026-10-01.csv` y `resultados/diagnostico_vov_casco_2026-10-01.csv`. ~30 min. |
| `prueba_atajo_intrarun.py` | Prueba exploratoria del atajo intra-run: SE de una corrida frente a la dispersión entre K semillas, y lo mismo con el Camino B histórico. Resultado del 2026-10-01 en `resultados/` y en `plan_piloto.md` (P2). ~15 min con K=10, M=20000 y 2 hilos. |

```bash
cd geant4/ActiveShield_Sim/build && ctest -R event_stats
python3 ../tests/scorer_por_evento/prueba_atajo_intrarun.py --out-dir /tmp/atajo --seeds 10 --events 20000
```
