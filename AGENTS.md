# AGENTS.md

Este archivo documenta el proyecto para quien colabore en él (compañeros de
equipo) y para futuras sesiones de asistentes de programación. Complementa a
`README.md` (entorno, compilación, estructura) explicando el **por qué** de
las decisiones y el estado actual de la metodología.

## Qué es este proyecto

Simulación Geant4 (curso IAC 2026) de la dosis por órgano de un astronauta
(fantoma ICRP110) dentro de una nave con blindaje magnético activo CREW HaT,
frente a rayos cósmicos galácticos (GCR) y partículas solares (SEP). El
resultado buscado es la efectividad del escudo, η = 1 − D_escudo/D_control,
por órgano, especie, energía y posición, con incertidumbre justificada.

## v1 y v2

El 2026-10-01 el proyecto se reordenó:

- **v2 (`main`):** el barrido corregido. Parte de la
  [auditoría del 2026-09-30](docs/bitacora/auditoria_2026-09-30.md), que
  encontró que las dosis de la v1 no son válidas (malla de scoring fija en el
  origen, apuntado radial de los primarios, esfera fuente que corta las
  bobinas, vista por órgano inflada ×N). Nada se produce antes de aprobar
  los pilotos P0–P6.
- **v1:** tag `v1.0-piloto` (commit `82fadd8`, 2026-09-28) y rama `v1`.
  Incluye el piloto esférico `GCR_SEP_Sim`, el barrido de 600 corridas, los
  pilotos Fases 7–10 y la bitácora completa de esa etapa.
- **`v1-archivo`** (tag en `707d762`): `main` justo antes de la limpieza.
  Tiene la versión más reciente (ya corregida por la auditoría) de todo lo
  que salió de `main`: `plan_estadistico.md`, `validez_estadistica_runs.md`,
  `scripts/pilots/`, resultados v1, scripts de siembra del coordinator,
  `useful-examples/`, etc. Los enlaces de los documentos v2 a material v1
  apuntan aquí.
- Los resultados de las ramas `results/*` quedaron en los tags
  `v1/fase7-intrarun`, `v1/fase8-n200-preseedfix` y `v1/fase8-prod`.
- **La rama `infra/distributed-sweep` sigue viva:** la VM del coordinator la
  clona al arrancar (`infra/deploy/cloud-init-coordinator.yaml`). No
  borrarla ni convertirla en tag.
- **Rama `gh-pages`** (sin historia común con `main`): páginas interactivas
  que el iPoster del IAC 2026 embebe como iframes, servidas por GitHub
  Pages. Guion gráfico de la charla (en inglés) en
  `https://s7even-silva.github.io/iac-project/storyboard/` y una página
  por caja del iPoster en `/room1/` a `/room4/` (las URL de los iframes:
  una diapositiva 16:9 por sala). Detalle en su `README.md`. No mezclarla
  con `main`.

El 2026-10-02 la historia se reescribió para quitar las líneas
`Co-Authored-By`/`Claude-Session` que 7 commits tenían contra la regla de
abajo. El contenido de cada rama y tag quedó idéntico, pero cambiaron los
hashes de casi todos los commits: los citados en los documentos vigentes se
actualizaron (por ejemplo `57fa5d1` → `3535d62` en el método de
autodiagnóstico). Un hash viejo que aparezca en la bitácora de la v1 ya no
existe en el repo. Quien tenga un clon anterior debe hacer
`git fetch --force --tags` y `git reset --hard origin/<rama>` (o clonar de
nuevo).

## Estado del plan piloto (2026-11-03)

Plan vigente: [`docs/bitacora/plan_piloto.md`](docs/bitacora/plan_piloto.md)
(P0–P7, decisiones D1–D9). Especificación del barrido:
[`docs/bitacora/plan_barrido.md`](docs/bitacora/plan_barrido.md).

- **Camino crítico:** mapa final (Biot-Savart volumétrico) validado con
  Elmer → P1 paso 3 → P3/P4/P5 → P6 → barrido. Elmer se corre en el
  laboratorio de la facultad (más de 30 PCs con Windows, 16–32 GB cada una,
  sin red entre ellas, algunas horas de día). La estrategia y su estado
  están en `README.md`, «Cómputo en el laboratorio de la facultad».
- **Campo de la v2: Biot-Savart volumétrico (2026-10-31)**
  (`field/compute_field_volumetric.py`). Con μr = 1 es la solución de la
  magnetostática para la corriente dada, sin dominio finito; cada bobinado
  se reparte en 6 × 3 filamentos. Error de cuadratura medido: ≤0.3% a
  5 cm–2 m del bobinado y ≤0.1% en el hábitat. Elmer queda como validación
  independiente de una sola bobina (el problema es lineal), con corriente
  de bobina de vueltas (`Normalize Coil Current = True`) y
  `field/validate_volumetric_field.py --coil 0`. Paso del mapa propuesto:
  0.25 m. Detalle en `field/README.md`, «Biot-Savart volumétrico».
- **Mapa candidato (2026-10-31):** ±30 m con paso de 0.25 m, verificado.
  Pesa 609 MB, no está en git: está en el Drive del equipo, con su
  manifiesto y SHA256 en `field/production/`. Versión binaria `.bmap`
  (float32, 168 MB, 114 MB con gzip; `field/map_to_binary.py`): Geant4 la
  lee directo y arranca en la mitad del tiempo. Es la que se usa desde ahora
  y la que bajarán los workers. Está en el release
  `campo-niac-bs-30m-v1` de GitHub (`field/production/README.md`).
- **Cómo actúa el campo (2026-10-31, `plan_piloto.md`, P1):** fuera del
  casco no reduce el flujo (Liouville: en vacío, todas las direcciones desde
  el hábitat escapan, también con un toroide ideal). La reducción viene del
  campo dentro del hábitat sobre protones frenados por el casco: en
  corridas cortas, D_campo/D_control = 0.22 a 70 MeV, 0.49 a 100 MeV y
  0.83 a 150 MeV en x = 0. Es de esperar η grande para SEP y chico para
  GCR; discutirlo en equipo antes del barrido.
- **P1 paso 3 listo para correr** (`tests/p1_radio/`): protones de 70 y
  100 MeV, x = 0 y 4 m, R = 14/16/18 m con límite de traza fijo
  (`/spacecraft/envelopeMaxTrackLength`), decisión con cuerpo entero y ±B.
  Unas 2–3 h de todo el laboratorio; la sonda da el costo real.
- **Validación con Elmer (5 niveles en el laboratorio; ver el 2026-11-03
  abajo):** comparado con Biot-Savart dentro de la misma caja, Elmer
  coincide en 0.7% en el hábitat. El paso 3 puede avanzar con este mapa.
- **P1, paso 0 hecho (2026-10-31):** geometría de NIAC con 15.6 t por
  bobina en `field/production/crewhat_niac_array.gdml`, desde
  `field/examples/crewhat_niac_array.json`. Sentido de corriente y sección
  del bobinado son supuestos propios declarados (los autores de NIAC no
  respondieron). `.sif` de Elmer: `field/examples/crewhat_niac_array.sif`.
- **P1, paso 1 rehecho con NIAC (2026-10-31)**
  (`field/preselect_source_radius.py`, resultados en
  `field/studies/p1_preseleccion_radio_niac_2026-10-31.json`). Candidatos:
  **14, 16 y 18 m** (con K=1 eran 12, 14 y 16 m). La cola ∫B⊥·dl de NIAC
  es 2–3 veces la de K=1, pero no predice las reentradas.
- **Scorer por evento** (`/eventStats/*`, `EventStatsRunAction.cc`),
  integrado en `run_organ_sweep.py --event-stats`. Validado: el SE de una
  sola corrida es insesgado cuando VOV < 0.1 y hay ≥200 eventos con
  depósito (este umbral se fijó a posteriori y debe confirmarse en P2). El
  "Camino B" histórico subestimaba el SE entre 2 y 9 veces. Método y
  validación en
  [`metodo_autodiagnostico_incertidumbre.md`](docs/bitacora/metodo_autodiagnostico_incertidumbre.md).
  **Todavía no en el coordinator/workers.**
- **Laboratorio del 2026-11-02** (detalle en `plan_piloto.md`):
  - **P0 corrido, no aprueba tal como se fijó:** la normalización está
    bien (protones de 100 MeV a 3 GeV dentro de ±6%), pero a 10 GeV(/n)
    Geant4 da +20–25% con las listas que usan FTF ahí, y el helio de
    1 GeV/n da −19% con `Shielding`. Con INCL++ (`QGSP_INCLXX`) el protón
    de 10 GeV queda en 0.95 y el helio de 1 GeV/n en 0.98; el helio de
    10 GeV/n sigue en +20%. Decisiones pendientes: lista de física de
    producción (candidata `QGSP_INCLXX_HP`, a verificar con P0 completo)
    y cómo cerrar P0. `PHYSLIST` cambia la lista solo para estas pruebas.
  - **Paso 2 de P1:** el nivel de 10 m sigue convergiendo hacia
    Biot-Savart, pero el criterio literal no cierra (resuelto el
    2026-11-03, abajo).
  - **Sondas de P1 paso 3 y de P2a hechas:** P1 paso 3 son ~26 horas-PC
    (35 partes de ~1 h); P2a, 0.2–3 h por caso. Fueron con `Shielding`:
    se repiten con la lista nueva.
- **2026-11-03** (detalle en `plan_piloto.md`):
  - **Lista de física: `QGSP_INCLXX_HP`**, default del binario, a confirmar
    con P0b (P0 completo con ella, criterio fijado antes de correr).
    - Los scripts de P1 y P2 comprueban en `run.log` que se usó
      `design_parameters.PHYSICS_LIST`, y rechazan sondas de otra lista.
    - Qué se rehace y qué no: `plan_piloto.md`, P0, «Qué cambia con la
      lista nueva». Antes del próximo laboratorio, actualizar el repo y
      recompilar en cada PC.
  - **Elmer, paso 2:** la diferencia con Biot-Savart era la caja de Elmer
    (B·n = 0 en sus caras). `field/studies/elmer_caja_2026-11-03.py` la
    calcula sin parámetros ajustables. Con la caja descontada:
    - quedan 0.7% en el hábitat y 0.9% en las líneas radiales, en todos
      los niveles;
    - junto a la bobina, 2–4%, que baja con la malla;
    - Elmer da 0.65% menos, una diferencia de escala sin investigar.

    Es un análisis hecho después de ver los datos, declarado como tal.
    Recomendación: dar el paso 2 por cerrado (decisión del equipo).
    Confirmación opcional: un nivel de margen 4 m y aire 0.10 m.
- **2026-11-26:**
  - **Q(L) implementado (R2)** en el scorer por evento: filas `organ_Q` y
    `category_Q`, columnas `_Q` del archivo por evento y la energía de cada
    órgano por bin de LET (`EventStatsLET.tsv`); test T13 en el ctest
    `event_stats`. P2 evalúa por separado la dosis absorbida y la
    equivalente (agregado antes de correr P2a).
  - **Resto del scorer v2 (R3, R4, R8, R9, R10):** la energía sale de los
    pasos dentro de los voxels (ya no de la malla, que queda solo como
    comparación) y vale para AM y AF; `/gun/energyRangeMeV` para los
    estratos de P4; procedencia en `run.log`, en la cabecera de
    `EventStats.tsv` y en `procedencia.json` (scripts de los pilotos);
    energía por origen y por partícula (`EventStatsOrigen.tsv`). Detalle en
    `tests/scorer_por_evento/README.md`.
  - **Post-proceso v2:** `scripts/posproceso.py` (pesos de la curva de
    respuesta, D_s con su varianza, (AM + AF)/2 y η con CRN, método delta
    e IC de Fieller), `scripts/tejidos.py` (E de ICRP 103 como categoría del
    scorer: su SE sale del total por evento) y `scripts/especies.py`
    (partículas y casos). Tests en `tests/python/test_posproceso.py`.
  - **P3, P4 y P6 preparados** (`tests/p3_costo/`, `tests/p4_grilla/`,
    `tests/p6_eta/`), con diseño y criterio fijados antes de correr en
    `plan_piloto.md` y una corrida común (`scripts/corrida_v2.py`: sin malla
    de scoring, control con `fieldScale 0`). Grilla candidata en
    `scripts/especies.py` (`GRID`). P3 alimenta los planes de P4 y P6.
  - **Validación de Q(L) fijada para P0b:** Q medio (H/D) por órgano frente
    al de DDCC (PHITS), IC95 dentro de ±10% en los órganos grandes a
    ≥100 MeV/n (`plan_piloto.md`, P0b). Referencia versionada en
    `tests/p0_normalizacion/referencias/ddcc_phits_iso_am.csv`.
  - **Hoja de ruta del trabajo que se puede adelantar:**
    [`hoja_de_ruta.md`](docs/bitacora/hoja_de_ruta.md). Incluye la base
    DDCC de PHITS (JAEA): coeficientes ISO con dosis absorbida y dosis
    equivalente con Q(L) para iones de Li a Ni en los fantomas de ICRP 110,
    referencia para validar Q(L) y para un P0 de iones pesados.
- **2026-11-27: la rama `v2/campo-niac-biot-savart` se unió a `main`**
  (fast-forward, sin commit de merge: `main` no tenía commits propios).
  Trae el campo de NIAC, los pilotos P0–P6 y el scorer v2. El trabajo sigue
  en `main`; en las PCs del laboratorio, `git checkout main` y `git pull`.
- **2026-11-27: fuente sesgada (R5) y P5 preparado.**
  - `/gun/biasSphere r alfa` (`include/SourceBias.hh`): una fracción
    1 − alfa de los primarios apunta a una esfera de radio r centrada en el
    fantoma, con el peso p_coseno/p_mezcla ≤ 1/alfa (mezcla defensiva);
    insesgado con o sin campo. El scorer registra los pesos
    (`# pesos_primarios`, columna `peso_primario`) y cuenta las trazas que
    no heredan el peso de su primario. Tests: ctest `source_bias` y la
    corrida de AF del ctest `event_stats`.
  - P5 (`tests/p5_sesgo/`): candidatos r = 1 m con alfa = 0.5 y 0.9, contra
    las corridas de P3 como referencia; diseño en `plan_piloto.md`.
  - **Prueba en la laptop:** con el campo de NIAC, apuntar en línea recta
    al fantoma solo funciona desde unos 3 GeV (a 150 MeV casi ningún
    apuntado llega). El ahorro esperado está en la cola de alta energía de
    GCR, la más cara por primario, no en SEP.
- **2026-11-27: tests T1–T3, T8 y T10** (`plan_barrido.md`, sección 8):
  ley coseno por KS (ctest `source_bias`); normalización con geantinos
  (`/gun/species geantino`), dosis igual en x = 0 y x = 1 m sin campo y
  reproducibilidad (ctest `source_normalization`, ~2 min); semillas únicas
  entre todos los pilotos (`tests/python/test_semillas.py`). P0 admite hasta
  50 semillas por punto y P1 hasta 50 partes, para no invadir el bloque de
  P3.
- **2026-11-29: lo que se podía adelantar en la laptop** (hoja de ruta,
  tareas 3, 8, 11 y 12):
  - **T9 para el reparto a mano:** `procedencia.check_runs`
    (`scripts/procedencia.py`) revisa un conjunto de corridas antes de
    analizarlas juntas, y el `analyze` de cada piloto lo exige. Rechaza
    binarios que no hicieron lo que pedía el macro, macros cambiados,
    comandos rechazados, otra lista, commits sucios, mezclas de Geant4,
    mapa o GDML (o sin manifiesto), corridas repetidas y binarios con otro
    código de simulación (un commit solo de documentación no cuenta). P0,
    P1 y P2 tienen `--sin-procedencia` solo para corridas anteriores al
    2026-11-26. Al juntar resultados, copiar las carpetas completas.
  - **Claves de trabajo del barrido:** `scripts/claves_trabajo.py`
    (semillas BASE_V2 + 2k, registro que solo crece, escudo y control con la
    misma clave); en T8.
  - **Tarea 3, lista salvo los espectros:** coeficientes ISO de DDCC para
    Z = 1–28 (`ddcc_phits_iso_efectiva.csv`), `scripts/peso_iones.py`
    (plegado) y `scripts/oltaris_a_csv.py` (conversor). Con H y He solos:
    627 µSv/día con Q(L) en el mínimo solar. Falta exportar de OLTARIS los
    Z = 3–28 (`docs/checklist_espectros_reales.md`).
  - **Iones en el generador:** `/gun/species GCR_Li` … `GCR_Ni`, un isótopo
    por Z (el de DDCC), con energía fija o del espectro
    `gcr_Z<Z>_solar<fase>.csv` (ctest `ion_source`). Todavía fuera del
    barrido. **P0 para iones pesados** preparado (C12, Si28 y Fe56 contra
    DDCC, tolerancia candidata; `plan_piloto.md`).
  - **Mama:** ICRP 116 tabula «Breast» = tejido adiposo y glandular (su
    Tabla 4.2, de ICRP 110). P0b no cambia; la E del proyecto pasó de solo
    glandular al mismo blanco (`tejidos.py`), a confirmar por el equipo
    antes de P3.
  - **D1** (ley coseno): propuesta redactada para aprobar.
- **P0** (`tests/p0_normalizacion/`): tabla de
  referencia ICRP 116 por órgano extraída, órganos definidos como ICRP
  (colon con recto; médula roja equivalente). Tolerancia D7 (decidida el
  2026-10-31): ±10% en órganos grandes y ±30% en mama y tiroides, a
  ≥100 MeV/n. El zip de datos de
  ICRP no se versiona (derechos de autor).
- **Decisiones del 2026-10-31:**
  - **D2:** δ_η = 10 pp; resultado principal, la dosis equivalente efectiva
    con Q(L) (ICRP 123); secundario, la médula roja.
  - **D3:** B = 2.5%.
  - **D4:** al menos 200 eventos con depósito, VOV < 0.1 y ningún evento
    con más del 10% del total.
  - **D5:** sí al fantoma AF.
  - **D7:** ±10% en órganos grandes y ±30% en mama y tiroides.
  - **P2:** diseño y criterios fijados.

  Los valores numéricos están en
  `geant4/ActiveShield_Sim/scripts/design_parameters.py`, y
  `plan_piloto.md` («Cambiar δ_η más adelante») dice cómo cambiar δ_η sin
  romper la metodología.
- **Propuesta P7 (pendiente de decisión):** simulación en dos etapas, que
  registra las partículas entre el casco y las bobinas y reusa la primera
  etapa para los dos fantomas y las 5 posiciones (`plan_piloto.md`, P7).
- **Hueco frente a la literatura:** el GCR solo tiene H y He, y los iones
  pesados dominan la dosis equivalente detrás de blindajes delgados.
  Decidir antes de congelar la configuración si se agregan iones
  representativos o se restringe el resultado a H + He
  (`docs/bitacora/comparacion_literatura_2026-10-31.md`). **Dato de la
  tarea 3 (2026-11-30):** en espacio libre, Z = 3–28 dan el 58.6% de la
  dosis equivalente efectiva con Q(L) en el mínimo solar (Fe solo, 14.6%) y
  el 60.3% en el máximo; OLTARIS
  da 66–75% detrás de 5–10 g/cm² de aluminio. La fuente de iones y su P0 ya
  están (2026-11-29). Detalle en `hoja_de_ruta.md`, «Peso de los iones».
- **Coordinator: refactor completo pendiente.** No se le agregan funciones
  nuevas (`--event-stats`, ley coseno, imagen Docker nueva) antes de tener
  el mapa final; cuando toque, se rehace en lugar de parchearlo. En el
  laboratorio los trabajos se reparten a mano.

## Índice de documentación

- [`docs/bitacora/plan_piloto.md`](docs/bitacora/plan_piloto.md) — pilotos
  P0–P6, decisiones bloqueantes, verificaciones hechas (normalización de la
  fuente: 1.010 ± 0.020), criterio de cada piloto fijado de antemano.
- [`docs/bitacora/hoja_de_ruta.md`](docs/bitacora/hoja_de_ruta.md) — lista
  viva del trabajo que se puede adelantar mientras corren los pilotos, en
  orden, con lo que desbloquea cada tarea y las decisiones pendientes.
- [`docs/bitacora/comparacion_literatura_2026-10-31.md`](docs/bitacora/comparacion_literatura_2026-10-31.md)
  — la metodología frente a SR2S, ARSSEM, NIAC, Ferrone 2020 y NASA:
  ventajas, desventajas y huecos (iones pesados, estructura del imán,
  comparación pasiva, validación externa).
- [`docs/bitacora/plan_barrido.md`](docs/bitacora/plan_barrido.md) —
  configuración congelada, normalización, integración espectral, Q(L),
  estimadores y covarianzas (CRN para η), semillas v2, procedencia, tests
  T1–T12, post-proceso temporal de SEP.
- [`docs/bitacora/metodo_autodiagnostico_incertidumbre.md`](docs/bitacora/metodo_autodiagnostico_incertidumbre.md)
  — incertidumbre de una sola corrida y su autodiagnóstico, con borrador
  para el paper.
- [`docs/bitacora/referencias_paper.md`](docs/bitacora/referencias_paper.md)
  — referencias del paper (ICRP 116, Yeom et al. 2020, VOV de MCNP) y para
  qué se cita cada una.
- [`docs/bitacora/auditoria_2026-09-30.md`](docs/bitacora/auditoria_2026-09-30.md)
  — bugs de la v1 y requisitos del scorer (R1–R12).
- [`docs/bitacora/revision_2026-10-01.md`](docs/bitacora/revision_2026-10-01.md)
  — revisión local de código y documentos.
- [`docs/bitacora/activeshield_sim_historia.md`](docs/bitacora/activeshield_sim_historia.md)
  — historia del diseño (por qué CREW HaT, Elmer, `Shielding`, bins). Útil
  para justificar decisiones en el paper.
- [`geant4/ActiveShield_Sim/docs/modelo_realista.md`](geant4/ActiveShield_Sim/docs/modelo_realista.md)
  — justificación física, fuentes, hallazgos de la auditoría y mejoras.
- [`geant4/ActiveShield_Sim/docs/checklist_espectros_reales.md`](geant4/ActiveShield_Sim/docs/checklist_espectros_reales.md)
  — procedencia de los espectros OLTARIS.
- [`field/README.md`](field/README.md), `field/CREWHAT_STATUS.md`,
  `field/ELMER_VALIDATION.md` — pipeline de campo y su validación.
- [`infra/README.md`](infra/README.md), [`infra/deploy/README.md`](infra/deploy/README.md),
  [`infra/GUIA_VOLUNTARIOS.md`](infra/GUIA_VOLUNTARIOS.md),
  [`infra/GUIA_WORKER_LOCAL.md`](infra/GUIA_WORKER_LOCAL.md) — operación del
  coordinator y los workers.
- [`infra/OPERATIONS_LOG.md`](infra/OPERATIONS_LOG.md) — incidentes de
  producción del coordinator/worker y sus fixes. **Primer lugar donde
  buscar** si un síntoma parece nuevo.

## Estado vigente de `ActiveShield_Sim`

Detalle de interfaces en
[`geant4/ActiveShield_Sim/README.md`](geant4/ActiveShield_Sim/README.md).

- **Base:** ejemplo oficial ICRP110 (fantoma voxelizado con órganos reales).
- **Geometría:** cilindro `G4_Al` con 1.5 cm de casco, nave a escala CREW
  HaT (`shipRadius=4.5m`, `shipHalfLength=5m`). Blindaje pasivo
  (`addPassiveLayerCm`) conservado pero desactivado por defecto.
- **Bobinas: CREW HaT**, Halbach Torus de 8 bobinas elípticas (diseño NIAC
  Phase I), conductor CORC homogeneizado. **Hallazgo del 2026-10-04 (A4 y
  B9 en la auditoría):** la geometría de `field/production/` usa el patrón
  Halbach K=1, que pone 0.54 T dentro de la nave, mientras que CREW HaT
  suprime el campo en el hábitat; y cada bobina pesa 77.9 t frente a las
  15.6 t de NIAC. La v2 usa la disposición de NIAC
  (`field/production/crewhat_niac_array.gdml`, 2026-10-31; decisión D9 en
  `plan_piloto.md`) y compara con K=1. El arreglo K=1 **nunca usó la cinta
  de 12 mm**. Geom14/ARSSEM queda como propuesta no
  implementada.
- **Campo.** En la v1 era Elmer FEM a escala real
  (`field/production/crewhat_elmer_fullscale.map`, arreglo K=1).
  - **En la v2, Biot-Savart volumétrico** (`field/compute_field_volumetric.py`),
    con Elmer como validación. Motivo: con μr = 1, Biot-Savart es la
    solución de la magnetostática, y el error de la v1 venía de poner
    toda la corriente de cada bobina en un solo filamento, no de
    Biot-Savart en sí.
  - Materiales: el Hastelloy C-276 del CORC es paramagnético (Curie,
    χ ≈ 0.091/T). A los 40 K de diseño, el bobinado tiene χ ≈ 4·10⁻⁴ y
    cambia el campo en menos de 0.05%. Las corrientes de apantallamiento
    del REBCO no las modela ningún método: es un supuesto declarado.
  - La cifra histórica "Biot-Savart da 36–48% más dosis" **no se
    reprodujo** (0.93 ± 0.08 a 562 MeV): no citarla.
  - Los `.map`/GDML de producción y sus manifiestos SHA256 se versionan en
    `field/production/` (excepción en `.gitignore`).
  - Desde el 2026-10-31, la inicialización aborta si el mapa no contiene
    la esfera fuente completa (fuera del mapa el campo es cero; ctest
    `field_map_covers_source`).
- **Physics list:** `QGSP_INCLXX_HP` desde el 2026-11-03 (antes `Shielding`),
  vía `G4PhysListFactory`; a confirmar con P0b. `PHYSLIST` la cambia solo
  para pruebas.
- **Fuente:** espectros OLTARIS (BON2020 para GCR, eventos históricos Oct
  1989 / Feb 1956 para SEP), energía fija por bin
  (`/gun/fixedEnergyMeV`), ley coseno (`/gun/angularDistribution cosine`)
  sobre una esfera de radio configurable (`/spacecraft/sourceSphereRadius`).
  El default sigue siendo `radial` solo para reproducir la v1. Sesgo
  opcional hacia el fantoma con pesos (`/gun/biasSphere`, 2026-11-27); se
  usa solo donde P5 lo apruebe. Iones de Z = 3–28 disponibles
  (`/gun/species GCR_Li` … `GCR_Ni`, 2026-11-29), fuera del barrido hasta
  que se decida agregarlos.
- **Barrido:** `run_organ_sweep.py` corre `especie × bin × posición ×
  repetición`; `aggregate_organ_doses.py` combina con `π R² Φ`, `w_R`
  (ICRP 103) y las 6 categorías con `w_T = 0.12`. Los defaults (8 bins,
  posiciones 0–4 m) son de la v1; los de la v2 los fijan los pilotos.

### Partículas atrapadas en el campo

Una partícula cargada de baja energía puede quedar girando indefinidamente
en el vacío de `MagnetEnvelope` (caso real: un SEP_p de ~19 keV corrió más
de 10 h). Se corta con `G4UserLimits::SetUserMaxTrackLength()` en
`MagnetEnvelope` (3 × diámetro de la esfera fuente, escala sola, o fijo con
`/spacecraft/envelopeMaxTrackLength`) más
`G4StepLimiterPhysics` registrado en `ICRP110phantoms.cc`, sin el cual el
límite no se respeta. Si una corrida es anormalmente lenta tras cambiar la
geometría o el campo, este es el primer sospechoso. El scorer por evento
cuenta las trazas cortadas así (`truncated_tracks`): en SEP de 300 MeV es
el 1.9% de los primarios, a revisar en P1.

## Cómo compilar

En el entorno conda `geant4_env` la variable `$CXX` está vacía (el entorno
no instala el compilador de conda-forge) y `cmake` se resuelve al del
sistema, que no encuentra las dependencias del entorno por su cuenta. Hay
que pasar el compilador del sistema y el prefijo explícitamente (con
`geant4_env` activado, para que `$CONDA_PREFIX` no esté vacío):

    cd geant4/ActiveShield_Sim
    cmake -S . -B build -DCMAKE_CXX_COMPILER=g++ -DCMAKE_PREFIX_PATH="$CONDA_PREFIX"
    cmake --build build -j$(nproc)
    ctest --test-dir build --output-on-failure

Tests: `ctest` (mapa de campo, muestreo por estratos, fuente sesgada y ley
coseno, capas pasivas, scorer por evento, normalización, reproducibilidad y
procedencia, fuente de iones; ~3.5 min), `python3 -m pytest geant4/ActiveShield_Sim/tests/python`,
los análisis de cada piloto (`python3 -m unittest` en `tests/p0_normalizacion`,
`tests/p1_radio`, `tests/scorer_por_evento`, `tests/p3_costo`,
`tests/p4_grilla`, `tests/p5_sesgo` y `tests/p6_eta`),
`field/.venv/bin/python -m unittest discover -s field/tests` y
`python3 -m pytest infra/worker infra/coordinator`.

**Nodo de cómputo:** `scripts/install_compute_node.sh` instala Geant4 sin
Qt6 (`environment.headless.yml`, build `noqt_*`) y compila con
`-DWITH_GEANT4_UIVIS=OFF`. Se verificó que da la dosis idéntica bit a bit al
build con Qt. No incluye `field/.venv` ni Elmer.

## Cómputo distribuido

Diseño original e historia en el tag `v1-archivo`
(`infra/DISTRIBUTED_SWEEP_HISTORY.md`); operación vigente en
[`infra/README.md`](infra/README.md).

- **Coordinator** FastAPI + SQLite (`infra/coordinator/`) en una VM de GCP
  Always Free, **sin IP pública** desde 2026-09-27: HTTPS por Cloudflare
  Tunnel, SSH por IAP, egreso por Cloud NAT. Dashboard de solo lectura en
  `GET /dashboard`.
- **Worker** (`infra/worker/worker.py`): hace poll, traduce el job a una
  invocación de `run_organ_sweep.py` y sube el resultado. Imagen Docker en
  GHCR (instalador Windows `infra/deploy/install-worker.ps1`) o local
  contra un build compilado (`infra/GUIA_WORKER_LOCAL.md`).
- **Dos esquemas de jobs:** `jobs` (v1, grilla fija de 8 bins) y
  `jobs_v2` (`db_v2.py`, grilla parametrizable con `n_bins` en el `UNIQUE`,
  sube S1/S2/N). El barrido v2 se sembrará en `jobs_v2` con
  `seed_full_sweep_v2.py --n-bins` cuando los pilotos fijen los parámetros.
  Antes hay que llevar `--event-stats` y la ley coseno a los workers,
  dentro del refactor completo del coordinator previsto (ver «Estado del
  plan piloto»).
- **Mecanismos operativos:** reencolado por progreso agotado o abandono,
  estimación de duración por especie/bin escalada por `cpu_score`,
  remote-kill y log bajo demanda vía heartbeat (el worker solo hace polling
  saliente).
- **`WORKER_TOKEN`:** autenticación por secreto compartido, implementada
  pero **no activada**. Activarla exige que todos los workers agreguen el
  token antes que el servidor; si no, fallan con `401` a mitad de corridas
  largas. Falta solo la coordinación con el equipo.
- **Riesgos aceptados:** sin autenticación de workers por defecto, sin
  backup automático de la base, posible cómputo duplicado ante un timeout
  de abandono vencido.

## Reglas de trabajo en este repositorio

- **Documentación siempre al día:** cualquier cambio de código, metodología o proceso de equipo debe venir acompañado de la actualización correspondiente en `README.md` y/o `AGENTS.md` en el mismo cambio (no como tarea pendiente para después). Si un commit modifica comportamiento (flags nuevos, cambios de esquema de datos, nuevos pasos de flujo de trabajo), la documentación se actualiza junto con el código, no en un commit aparte ni "cuando haya tiempo".
- **Sin coautoría en commits:** no incluir línea de `Co-Authored-By` (ni ninguna otra atribución de coautoría) en los mensajes de commit de este repositorio, sin importar quién o qué haya generado el cambio.
- **Números con protocolo:** puntos de energía, bins, eventos o radios se proponen como candidatos con su protocolo estadístico; no se fijan sin validación (ver `plan_piloto.md`).
- **Material v1:** no reintroducir en `main` archivos de la v1; enlazarlos con URL al tag `v1-archivo`.
