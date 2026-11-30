# Hoja de ruta: trabajo que se puede adelantar

Lista viva del trabajo que no espera a los pilotos: lo que se puede hacer en
la laptop mientras el equipo decide y el laboratorio corre, para que cada
piloto se pueda correr apenas se desbloquee. El diseño y los criterios de
cada piloto siguen en [`plan_piloto.md`](plan_piloto.md), y la
especificación del barrido en [`plan_barrido.md`](plan_barrido.md); este
documento solo ordena el trabajo.

**Cómo se mantiene:** cuando una tarea avanza, se actualiza su fila (estado,
fecha y commit) en el mismo cambio que la hace. Las tareas terminadas se
quedan en la tabla, marcadas como hechas.

## Por qué este orden

Las corridas de un piloto solo sirven para el barrido si se hicieron con la
configuración ya congelada (regla 4 de `plan_piloto.md`). Si el software que
falta está listo antes de P3, las corridas de P3, P4 y P6 cuentan para el
barrido y no hay que repetirlas. Por eso va primero lo que esas corridas
necesitan.

## Tareas (2026-11-26; 11 y 12 del 2026-11-29)

| # | Tarea | Desbloquea | Dónde | Estado |
|---|---|---|---|---|
| 1 | Scorer v2, parte R2: dosis equivalente con Q(L) y espectro de LET por órgano | El resultado principal (D2); validar Q(L) en P0b y el SE de la dosis equivalente en P2a | Laptop | Hecho (2026-11-26): `EventStatsRunAction.cc`, test T13; P2 evalúa D y H por separado |
| 2 | Referencia DDCC (PHITS) versionada y validación de Q(L) en P0b, con tolerancia fijada antes de correr | Confiar en Q(L); P0 para iones pesados | Laptop | Hecho (2026-11-26): `referencias/ddcc_phits_iso_am.csv`, criterio Q̄ = H/D dentro de ±10% (`plan_piloto.md`, P0b); el resultado sale de las corridas de P0b. El P0 de iones pesados quedó preparado el 2026-11-29 (tarea 11) |
| 3 | Peso de los iones pesados en la dosis equivalente en espacio libre (espectros BON2020 de Z = 3–28 plegados con DDCC) | La decisión de agregar iones | Exportación de OLTARIS (usuario), cálculo en la laptop | Hecho para el mínimo solar (2026-11-30): **Z = 3–28 dan el 58.6% de la dosis equivalente efectiva con Q(L)** en espacio libre (1513 µSv/día en total; Fe solo, 14.6%; O, 7.5%; Si, 6.3%; Mg, 5.3%), y el 40.7% de la dosis efectiva con w_R. En el máximo solar (2026-11-30): 60.3% de 1022 µSv/día (Fe, 16.2%). Detalle y control con OLTARIS en «Peso de los iones (tarea 3)», abajo |
| 4 | Resto del scorer v2: R8 (energía dentro de un rango), R9 (procedencia), R10 (fantoma AF); R3/R4 opcionales | P4 (R8), barrido (R9, R10) | Laptop | Hecho (2026-11-26), con R3/R4. La energía sale de los pasos (no de la malla). La procedencia se exige al analizar desde el 2026-11-29 (T9, tarea 8); falta en un coordinator, si se usa |
| 5 | Post-proceso v2: curva de respuesta y sus pesos (T7), H_T y E con w_T (T11) para AM y AF, η con números aleatorios comunes y método delta; registro de partículas por (Z, A) | P4, P6 y los resultados del barrido | Laptop | Hecho (2026-11-26): `scripts/posproceso.py`, `tejidos.py` (E como categoría del scorer), `especies.py`; tests en `tests/python/test_posproceso.py` |
| 6 | Scripts de P3, P4 y P6 con diseño fijado antes de correr y test sintético (el diseño de P3 en el plan es de la v1) | Correr esos pilotos apenas aprueben P1 y P2 | Laptop | Hecho (2026-11-26): `tests/p3_costo/`, `tests/p4_grilla/`, `tests/p6_eta/`, con `scripts/corrida_v2.py` común; diseños en `plan_piloto.md` |
| 7 | Sesgo de la fuente (R5 y fuente sesgada con mezcla defensiva), con test de que no sesga | P5; el mayor ahorro posible del barrido | Laptop | Hecho (2026-11-27): `/gun/biasSphere` (`include/SourceBias.hh`), pesos en `EventStats.tsv`, ctest `source_bias` y corrida sesgada en `event_stats`; P5 en `tests/p5_sesgo/`, con diseño en `plan_piloto.md`. Prueba en la laptop: con el campo de NIAC, apuntar al fantoma solo sirve desde ~3 GeV, así que el ahorro esperado está en la cola de alta energía de GCR y no en SEP |
| 8 | Coordinator: decidir después de P3 si hace falta o si alcanza con repartir trabajos en el laboratorio; mientras tanto, claves de trabajo y procedencia que sirvan para los dos | El barrido | Laptop | Pendiente la decisión. Adelantado (2026-11-29): T9 para el reparto a mano (`procedencia.check_runs`; el análisis de cada piloto lo exige) y el registro de claves de trabajo y semillas del barrido (`scripts/claves_trabajo.py`, T8). Los dos sirven igual para un coordinator |
| 9 | Unir `v2/campo-niac-biot-savart` a `main` (24 commits adelante el 2026-11-26) | Orden del repo | Laptop | Hecho (2026-11-27): `main` avanzó por fast-forward con los 31 commits (`main` no tenía commits propios); el trabajo sigue en `main` |
| 10 | Tests automáticos que faltaban de `plan_barrido.md` (sección 8): T1–T3, T8 y T10 (T9 va con la tarea 8; T12 solo si se decide D8) | Regresión de la fuente, la normalización, las semillas y la reproducibilidad antes de las corridas reutilizables | Laptop | Hecho (2026-11-27): T1 en el ctest `source_bias`; T2, T3 y T10 en el ctest `source_normalization` (~2 min; geantinos con `/gun/species geantino`); T8 en `tests/python/test_semillas.py`, con límites de semillas y partes en P0 y P1 |
| 11 | Fuente de iones del GCR (Z = 3–28) y P0 para iones pesados | Simular iones si el equipo los agrega; validar Geant4 con iones | Laptop | Preparado (2026-11-29): `/gun/species GCR_Li` … `GCR_Ni` (un isótopo por Z, el de DDCC; ctest `ion_source`) y P0 con C12, Si28 y Fe56 contra DDCC (`plan_piloto.md`, «P0 para iones pesados»). Tolerancia candidata; se corre solo si se agregan iones |
| 12 | Pendientes de las decisiones que se resuelven sin corridas: la mama de ICRP 116 y la redacción de D1 | P0b y la definición de E; registrar D1 | Laptop | Hecho (2026-11-29): ICRP 116 tabula la mama como tejido adiposo y glandular (Tabla 4.2, de ICRP 110), así que P0b no cambia y E pasó a usar el mismo blanco. Propuesta de D1 en `plan_piloto.md` |

## Próxima sesión de laboratorio

- **Antes:** `git checkout main`, `git pull` y `cmake --build build` en cada PC
  (desde el 2026-11-27 todo está en `main`; lista de física
  `QGSP_INCLXX_HP` desde el 2026-11-03), con el repo sin cambios locales
  (`git status` limpio): un binario compilado con cambios queda «sucio» y
  el análisis no acepta sus corridas (T9).
- **Al juntar resultados (desde el 2026-11-29):** copiar las carpetas de
  corrida completas (`run.mac`, `run.log`, `procedencia.json` y las salidas).
  El análisis de cada piloto revisa antes la procedencia (T9) y no analiza
  juntas corridas de binarios con otro código de simulación, sucios, con otro
  mapa o repetidas. Con
  `python3 geant4/ActiveShield_Sim/scripts/procedencia.py CARPETA` se revisa
  sin analizar.
- **P0b y P1 paso 3:** no dependen de R2; se pueden correr en cualquier
  momento (`plan_piloto.md`, P0b y «Diseño del paso 3»).
- **P2a:** con el binario del 2026-11-26 o posterior valida en las mismas
  corridas el SE de la dosis equivalente, cuyas colas son más pesadas (Q
  llega a 30). D4 se fijó mirando solo la dosis absorbida.
- **P0b:** con el binario del 2026-11-26 o posterior, las mismas corridas
  validan Q(L) contra DDCC (criterio fijado el 2026-11-26).
- **P5:** después de P3, porque usa sus corridas como referencia; las
  sondas son baratas salvo a 100 GeV.
- **Opcional:** el nivel de confirmación de Elmer (margen 4 m, aire
  0.10 m; `plan_piloto.md`, P1 paso 2).

## Decisiones pendientes del equipo

- Aceptar el cierre del paso 2 de P1 con la caja de Elmer calculada.
- Cómo cerrar P0 (helio de 10 GeV/n, +20% con cualquier lista).
- Iones pesados: grilla en Z (simular algunos Z e interpolar, validado
  como la grilla de energías) o restringir el resultado a H + He. La tarea 3
  dio el dato (2026-11-30): en espacio libre, Z = 3–28 son el 58.6% de la
  dosis equivalente efectiva con Q(L) («Peso de los iones», abajo). Si se agregan: aprobar la tolerancia candidata del
  P0 para iones (la de D7) antes de correrlo.
- D6 (posiciones): sin D6 no se pueden reutilizar corridas fuera del eje.
- D1 (ley coseno): de hecho ya se usa en todo; propuesta para aprobar en
  `plan_piloto.md` (fila D1).
- P7 (simulación en dos etapas) sí o no.
- D8 (perfil temporal de SEP), solo si se quiere la tasa de dosis.
- Confirmar la corrección de la mama en E (2026-11-29, antes de P3): ICRP 116
  tabula «Breast» = Breast-a + Breast-g (tejido adiposo y glandular, su Tabla
  4.2, tomada de ICRP 110), así que E pasó a usar ese blanco, como P0 y como
  la E de ICRP 116. Volver al glandular solo es una línea de `tejidos.py`.

## Peso de los iones (tarea 3, 2026-11-30)

Espectros: BON2020 en OLTARIS, un export con todos los iones por fase
(`raw_exports/oltaris_BON2020_todos_solar<fase>_*`): mínimo solar
(31/12/2019 – 01/01/2020) y máximo (14–15/01/2023). En cada uno, H y He
coinciden cifra por cifra con los CSV de H y He del proyecto, lo que
confirma la fecha.
Los exports de un solo ion (Z = 1–22 y 24–27) coincidieron cifra por cifra
con sus bloques; V (Z = 23) no está en la lista de iones de OLTARIS y sale
del export de todos. Coeficientes: DDCC, ISO, promedio de los fantomas de
ICRP 110. Cálculo: `python3 geant4/ActiveShield_Sim/scripts/peso_iones.py`.

| Z | Mínimo: µSv/día con Q(L) | Fracción | Máximo: µSv/día | Fracción |
|---|---|---|---|---|
| 1 (H) | 463.7 | 30.6% | 295.5 | 28.9% |
| 2 (He) | 163.4 | 10.8% | 110.0 | 10.8% |
| 26 (Fe) | 221.2 | 14.6% | 165.2 | 16.2% |
| 8 (O) | 114.2 | 7.5% | 69.6 | 6.8% |
| 14 (Si) | 95.4 | 6.3% | 64.8 | 6.3% |
| 12 (Mg) | 80.8 | 5.3% | 53.3 | 5.2% |
| 6 (C) | 43.9 | 2.9% | 26.7 | 2.6% |
| Resto de Z = 3–28 | 330.5 | 21.9% | 236.8 | 23.2% |
| **Total** | **1513.1** | | **1021.9** | |

- **Z = 3–28: 58.6% en el mínimo y 60.3% en el máximo** de la dosis
  equivalente efectiva con Q(L) (el resultado principal de D2); 40.7% y
  42.6% de la dosis efectiva con w_R. En el máximo la dosis total baja un
  tercio, pero los iones pesan algo más: la modulación solar frena más a
  los protones de baja energía. Las
  colas fuera de DDCC (debajo de 1 MeV/n y arriba de 100 GeV/n) pesan
  menos de 0.2% en cada Z.
- **Control con OLTARIS (HZETRN, dosis equivalente con Q de ICRP 60 en un
  punto de tejido, otro código y otra magnitud):** los iones de Z ≥ 3 dan
  el 90% en la superficie, el 75% detrás de 5 g/cm² de aluminio y el 66%
  detrás de 10 en el mínimo (91%, 76% y 68% en el máximo). Lo nuestro (58.6%) es un promedio sobre los órganos, que
  están a varios g/cm² de profundidad dentro del cuerpo: el orden es el
  esperado. En los dos cálculos, el Fe es el ion más importante.
- **Lo que no dice:** es espacio libre. Dentro de la nave, el casco
  (~4 g/cm²) fragmenta los iones y baja su peso, pero según el control de
  OLTARIS siguen siendo más de la mitad detrás de 5–10 g/cm². Con solo
  H + He, el resultado principal dejaría afuera la mayor parte de la dosis
  equivalente.
- **Para decidir (equipo):** agregar iones (la fuente y su P0 ya están,
  tarea 11) o restringir el resultado a H + He y declararlo. Si se
  agregan, una grilla en Z: con Fe, O, Si, Mg y C se cubre el 37% de los
  58.6%, y el resto se puede interpolar en Z y validar como la grilla de
  energías.

## Referencia DDCC (encontrada el 2026-11-26)

La base de datos DDCC de JAEA (código PHITS; Sato, Endo y Niita 2010,
*Phys. Med. Biol.* 55:2235) da coeficientes de conversión de fluencia a
dosis en los fantomas de ICRP 110, los mismos que usamos:

- iones de Li a Ni, de 1 MeV/n a 100 GeV/n, irradiación isótropa (ISO),
  dosis absorbida y dosis equivalente con Q(L) (y con Q(y)) en 28 órganos,
  hombre y mujer;
- archivos aparte de protones y helio (dosis equivalente en AP, ISO, PA y
  otras geometrías);
- gratis para uso no comercial citando la fuente, así que se puede
  versionar (el zip de ICRP 116 no).

Frente a ICRP 116, en médula roja (hombre, ISO), difiere en 3.5–5% para
protones y helio de 1 y 10 GeV/n (PHITS fue el código principal de
ICRP 116). La página de descarga avisa que sus valores no son los de
ICRP 116 ni ICRP 123: son los de PHITS, no el promedio de varios códigos.
Descarga: <https://phits.jaea.go.jp/ddcc/download-eng.htm>.

Factor de calidad medio Q̄ = H/D en médula roja (hombre), según DDCC:

| Partícula | 1 GeV/n | 10 GeV/n |
|---|---|---|
| Protón | 1.7 | 1.8 |
| Helio | 1.6 | 1.7 |
| C | 1.4 | 1.5 |
| O | 2.3 | 2.1 |
| Si | 10.0 | 7.5 |
| Fe | 20.4 | 17.4 |

Por partícula, un Fe de 1 GeV/n deja unas 3000 veces la dosis equivalente
efectiva de un protón de 1 GeV (3.07·10⁶ frente a 999 pSv·cm²).
