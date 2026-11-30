# P0: dosis absoluta frente a ICRP 116 (corrido el 2026-11-02)

`p0_icrp116.py` corre el fantoma AM desnudo con fuente isótropa (ley
coseno) en las energías candidatas de P0 y calcula el coeficiente de dosis
absorbida por unidad de fluencia de cada categoría, en pGy·cm², con su SE.
Usa el scorer por evento (`/eventStats/*`).

**Resultado (2026-11-02):** `resultados_2026-11-02.csv` y lectura en
`plan_piloto.md` (P0): no aprueba a 10 GeV(/n) ni en helio de 1 GeV/n.
Fue con `Shielding`.

**P0b (fijado el 2026-11-03, sin correr):** las mismas corridas con la
lista nueva, `QGSP_INCLXX_HP` (el default del binario desde ese día), en
otra carpeta; criterio en `plan_piloto.md`, P0. `analyze` anota la lista de
cada corrida en la columna `lista_fisica` (de `run.log`) y se niega a
mezclar listas en un `--out-dir`.

**Validación de Q(L) (fijada el 2026-11-26).** Con el binario del
2026-11-26 o posterior, `analyze` compara además el Q medio de cada órgano
(H/D, con su IC95 por el método delta) con el de DDCC, y escribe
`p0_q_resumen.csv`. Criterio en `organos_p0.Q_TOLERANCE` y en
`plan_piloto.md` (P0b). `test_p0_q.py` comprueba el SE del Q medio con
datos sintéticos.

**Parámetros (2026-10-31).** D7 está decidido: ±10% en órganos
grandes y ±30% en mama y tiroides. También están fijadas las 8 energías de
`POINTS`, 3·10⁶ eventos por energía y una semilla
(`plan_piloto.md`, P0).

```bash
python3 p0_icrp116.py run --out-dir DIR --events 3000000 --seeds 1 --threads 20
python3 p0_icrp116.py analyze --out-dir DIR
```

`--seeds` admite hasta 50 semillas por punto (con más, las semillas
invadirían el bloque de P3; `tests/python/test_semillas.py`).

**Procedencia (T9, 2026-11-29).** `analyze` revisa antes que las corridas
de `--out-dir` tengan una procedencia común (`scripts/procedencia.py`): el
mismo código de simulación, sin binarios sucios ni corridas repetidas, y
que cada binario haya hecho lo que pedía su macro. Las corridas del
2026-11-02 son de un binario sin esas líneas: se releen con
`--sin-procedencia`.

**Iones pesados (preparado el 2026-11-29; se corre solo si el equipo
agrega iones).** C12, Si28 y Fe56 de 300, 1000 y 10 000 MeV/n
(`ION_POINTS`, al final de `POINTS`), contra la dosis absorbida y el Q
medio de DDCC, con la tolerancia candidata `organos_p0.ION_TOLERANCE`.
Diseño en `plan_piloto.md`, «P0 para iones pesados». `run` sin `--points`
no los corre:

```bash
python3 p0_icrp116.py run --out-dir DIR_IONES --events 20000 --points C12_300 Si28_1000 Fe56_10000   # sonda
```

`run` salta los puntos que ya tienen `EventStats.tsv`, así que una corrida
cortada se retoma con el mismo comando. `--points proton_1000 alpha_100`
corre solo esos puntos, para repartirlos entre PCs del laboratorio; la
semilla depende del índice del punto en `POINTS`, no del filtro, así que
repartirlos no cambia ningún resultado. Para analizar, juntar las carpetas
de cada punto en un mismo `--out-dir`.

**Nota: qué se compara.** Órganos individuales que ICRP 116 tabula
(pulmones, colon, pared del estómago, médula roja, hígado; mama como
descriptivo). No se comparan las categorías propias `remainder_tissues` ni
`total_body`. Ver P0 en `docs/bitacora/plan_piloto.md`.

**Referencias en `referencias/`:**
- `icrp116_efectiva_protones.csv` (Tabla A.6) e `icrp116_efectiva_helio.csv`
  (Tabla A.11): dosis efectiva, transcritas de la versión impresa. Sirven
  como control secundario, porque necesitan el fantoma AF.
- `ddcc_phits_iso_am.csv`: base DDCC v1.1 de JAEA (PHITS; Sato et al.
  2009 y 2010), protones, alfas y (desde el 2026-11-29) C12, Si28 y Fe56,
  ISO, fantoma masculino de ICRP 110, en los órganos de P0: dosis absorbida
  y dosis equivalente con Q(L), con sus desviaciones estándar. Es la
  referencia de la validación de Q(L) y de la dosis absorbida de los iones.
  Su licencia permite redistribuirla sin fines comerciales, citando la
  fuente, así que se versiona. Se regenera con `extraer_ddcc.py` desde los
  `.xls` de <https://phits.jaea.go.jp/ddcc/> (requiere `xlrd`).
- `ddcc_phits_iso_efectiva.csv` (2026-11-29): de la misma base, la dosis
  efectiva con w_R y la dosis equivalente efectiva con Q(L), ISO, del
  protón, el alfa y un isótopo por Z de 3 a 28. La usa la tarea 3 de la
  hoja de ruta (`scripts/peso_iones.py`). Se regenera con
  `extraer_ddcc.py --efectiva`.
- `icrp116_organos_iso_am.csv`: 28 órganos, protones y helio, ISO,
  fantoma masculino, en pGy·cm². Es la referencia por defecto de
  `analyze`. Se extrajo del material suplementario v2 de ICRP 116 (el zip
  no se versiona por derechos de autor).
