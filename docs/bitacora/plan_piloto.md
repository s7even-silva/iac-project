# Plan piloto previo al barrido corregido

La auditoría del 2026-09-30 (`auditoria_2026-09-30.md`) invalidó todas las
dosis de producción y de los pilotos anteriores. Este documento define los
pilotos que tienen que aprobarse **antes** de empezar el barrido nuevo.
Los detalles técnicos y de cálculo del barrido están en
[`plan_barrido.md`](plan_barrido.md).

**Reglas:**

1. Ninguna cifra de diseño (puntos de energía, eventos por punto, radio de
   la esfera, dominio del campo) es una decisión hasta que la apruebe su
   piloto.
2. Cada criterio de aceptación se fija **antes** de ver los datos del
   piloto, y no se cambia después de verlos.
3. Un resultado sin incertidumbre no aprueba nada. Si el intervalo es
   demasiado ancho, el resultado es inconcluso. Fijar de antemano tamaños
   y número de evaluaciones; si se amplía M según lo observado, usar una
   confirmación independiente de tamaño fijo o un método secuencial con
   cobertura controlada. Repetir IC95 hasta que uno apruebe no conserva 95%.
4. Las corridas de un piloto se pueden reutilizar en el barrido solo si se
   hicieron con la configuración ya congelada (regla de la Fase 10 de
   [`plan_estadistico.md`](https://github.com/s7even-silva/iac-project/blob/v1-archivo/docs/bitacora/plan_estadistico.md), v1).

## Verificaciones ya hechas (2026-09-30 y 2026-10-01)

| Verificación | Resultado |
|---|---|
| Monte Carlo independiente (Python) del algoritmo del generador, 4·10⁶ primarios, fluencia en esferas de 30 cm | Ley coseno: fluencia / [N/(πR²)] = 0.990, 1.014, 1.025 y 1.000 en x = 0, 1, 2 y 4 m (uniforme). Apuntado radial: 803, 24.6, 6.1 y 1.5 (inflado en todas las posiciones). |
| Normalización dentro de Geant4: cruces y longitud de traza de protones de 1778 MeV en una caja de 50 cm en x=1.5 m, sin casco ni bobinas ni campo, 10⁶ primarios, filtro 1000–1800 MeV | Cruces / esperado = **1.010 ± 0.020**; traza / esperada = 1.019. Con filtro estrecho (1770–1790 MeV) faltaba un 4%: primarios que interactúan y salen de la ventana. |
| Malla de scoring corregida: x=1 m frente a x=0, sin campo, ley coseno | 0.91 (~10% de incertidumbre), compatible con 1. Antes del arreglo era ~1/1000. |
| Dosis de cuerpo entero en el fantoma desnudo, protones de 1778 MeV | Con 10⁶ primarios: 8.25e-5 Gy/día, **1.72** veces la dosis de pura ionización (Bethe, 2.06 MeV·cm²/g). Con 4·10⁴ primarios: 1.83, compatible. La normalización está verificada, así que la diferencia probablemente viene de las interacciones nucleares. Se confirma en P0. |

Todos estos números son reproducibles con los macros y scripts de
`geant4/ActiveShield_Sim/tests/verificacion_fuente/` (ver su README).

## Decisiones bloqueantes (antes de cualquier piloto)

Cada decisión bloquea únicamente los pilotos indicados en su fila. D8 es
condicional al análisis temporal; no impide validar la dosis integrada.
Registrar también el control: para aislar el efecto magnético se conserva
la misma geometría/materiales con `fieldScale=0`; quitar bobinas compara
otro sistema y exige un contraste separado.

| # | Decisión | Qué bloquea |
|---|---|---|
| D1 | Ley coseno como modo de producción. **Propuesta para aprobar (2026-11-29):** es el único modo compatible con la normalización πR²Φ y está verificada: fluencia uniforme de 0.990 a 1.025 en x = 0–4 m (Monte Carlo independiente), cruces en Geant4 1.010 ± 0.020 y los tests T1 (KS de cosα), T2 (geantinos: 1.008 ± 0.006 en el centro y 1.001 ± 0.006 en x = 1 m) y T3. Ya la usan todos los scripts de la v2; el modo radial queda solo para reproducir la v1. Al aprobarla, el default del binario puede pasar a `cosine` (hoy es `radial`, por la v1) | Todo |
| D2 | Endpoint primario y δ_η. **Decidido (2026-10-31): δ_η = 10 pp; primario, la dosis equivalente efectiva con Q(L) (ICRP 123); secundario, la médula roja.** Ver «Endpoint (D2)» abajo | P5, P6 |
| D3 | Presupuesto B de error de dosis por caso especie/fase y por categoría, para las pruebas de equivalencia. **Decidido (2026-10-31): B = δ_η/4 = 2.5% de la dosis sin escudo** | P1, P4, P5 |
| D4 | Umbrales de los diagnósticos de convergencia. **Decidido (2026-10-31): al menos 200 eventos con depósito, VOV < 0.1 y ningún evento con más del 10% del total**, por categoría. Criterio de P2 en P2 | P2, P3 |
| D5 | Fantoma AF sí o no (dosis efectiva completa). **Sí (2026-10-31)**, lo pide el endpoint de D2. Cómo correrlo sin duplicar todo: propuesta de simulación en dos etapas (P7) | Diseño del barrido |
| D6 | Posiciones (las 5 actuales u otra elección) | P1, P6, barrido |
| D7 | Tolerancia con ICRP 116 para P0. **Decidido (2026-10-31): ±10% en órganos grandes y ±30% en mama y tiroides, a ≥100 MeV/n**: en los dos casos, unas 2 veces el error de la propia referencia (ver «Base de la tolerancia D7» en P0) | P0 |
| D8 | Perfil temporal de SEP: fuente de datos de cada evento (GOES para oct. 1989; feb. 1956 no tiene datos satelitales), forma del espectro variable o constante, y qué casos lo llevan (`plan_barrido.md`, sección 10) | Criterio temporal de P4 y tasa de dosis SEP; no bloquea la dosis del evento completo |
| D9 | Disposición y masa de las bobinas. **Decidido (2026-10-04): producción con la disposición de NIAC** (hallazgo A4 de la auditoría). **Cerrado (2026-10-31):** el sentido de corriente de cada bobina y la sección y densidad del bobinado (B9) quedan como supuestos propios declarados; los autores de NIAC no respondieron. Geometría generada y versionada. Ver «Disposición de las bobinas (D9)» abajo | Mapa de Elmer de P1, D6, barrido |

**Relación entre D2, D3 y D7.** δ_η (D2) es la diferencia mínima de
efectividad escudo/control que el estudio tiene que poder resolver.
δ_η = 10 pp equivale a una diferencia de dosis igual al 10% de la dosis
sin escudo.

- **D3 puede derivarse de D2,** como en [`plan_estadistico.md`](https://github.com/s7even-silva/iac-project/blob/v1-archivo/docs/bitacora/plan_estadistico.md) (v1):
  B = δ_η/4, es decir 2.5 pp con δ_η = 10 pp. Fijar D2 desbloquea
  entonces D3 y con eso P1, P4 y P5.
- **D7 es otra cosa.** Mide la exactitud de la dosis absoluta frente a una
  referencia externa. En η = 1 − D₁/D₀ un error de normalización común a
  escudo y control se cancela, así que D7 afecta sobre todo a los
  resultados absolutos (Gy/día, Sv, riesgo). Afecta a η solo si el error
  depende de la energía y el escudo cambia el espectro.

Los valores de D2, D3 y D4 están además en
`geant4/ActiveShield_Sim/scripts/design_parameters.py`: los scripts de
análisis los importan de ahí y no los repiten.

**Endpoint (D2, decidido 2026-10-31).**
- **Primario:** η de la dosis equivalente efectiva,
  E = Σ_T w_T·(H_T^AM + H_T^AF)/2, con H_T calculada con el Q(L) de ICRP 60
  y los w_T de ICRP 103 (`plan_barrido.md`, sección 4). Es el enfoque que
  ICRP 123 recomienda para astronautas, en lugar de los w_R de ICRP 103.
- **Secundario:** médula roja (equivale a los órganos hematopoyéticos,
  BFO), con su IC95 y sin garantía de precisión.
- **A declarar en el paper:**
  - E no es la dosis efectiva de ICRP 103 (que usa w_R);
  - tampoco es la «NASA effective dose» de NASA-STD-3001, que usa el Q de
    NASA y el modelo femenino de 35 años para ambos sexos. La comparación
    con los límites de NASA (600 mSv de carrera; 250 mSv para el SEP de
    diseño, la suma de los eventos de octubre de 1989) es aproximada;
  - la médula roja se aproxima como Σ f_o·e_o (`plan_barrido.md`).
- **Antecedentes** (detalle en `referencias_paper.md`): NASA-STD-3001
  limita la dosis efectiva; Ferrone (2020, Geant4, fantomas de ambos sexos)
  reporta dosis efectiva; Ambroglini, Battiston y Burger (2016) reportan
  dosis equivalente en BFO y piel. Ninguno declara un δ de diseño. Sus
  reducciones van de ~20% a ~50% según el escudo, con incertidumbres de
  ~3–5% en la dosis. Esas incertidumbres equivalen a un IC95 de η de
  ±6–8 pp, así que δ_η = 10 pp (IC95 de ±5 pp) está a la par o algo por
  encima de su precisión.

**Cambiar δ_η más adelante (procedimiento, 2026-10-31).** El equipo puede
querer bajar δ_η (por ejemplo, a 5 pp). Es válido si se hace así:
1. **Declararlo antes** de ver el resultado que decide, con fecha y
   motivo. Lo que no vale es agregar eventos hasta que algo salga
   significativo (regla 3).
2. **Editar `DELTA_ETA`** en `design_parameters.py`; B = δ_η/4 se recalcula
   solo (1.25% con 5 pp).
3. **Revisar las equivalencias del método con el nuevo B:** radio (P1),
   grilla de energías (P4), sesgo (P5) y resolución del mapa. **Desde hoy
   esos pilotos reportan además el resultado con B = 1.25%**
   (`B_SECONDARY`; chequeo secundario declarado de antemano, que no
   decide): si ya pasan, no hay que rehacerlos.
4. **Si todas pasan, extender el barrido:** corridas nuevas con claves de
   trabajo nuevas al final del registro de semillas (`plan_barrido.md`,
   «Semillas v2»), la misma clave para escudo y control (CRN). Se
   combinan sumando S1, S2 y N. Costo: (δ_viejo/δ_nuevo)² − 1 veces lo ya
   corrido, es decir 3 veces más para pasar de 10 a 5 pp.
5. **Si alguna falla, cambia la configuración congelada:** un radio o un
   mapa nuevos obligan a rehacer el barrido; una grilla más fina solo
   agrega puntos.

Para que el cambio salga barato, conviene elegir desde ahora la
configuración con margen: por ejemplo, el radio que ya pase con 1.25%.

### Disposición de las bobinas (D9, decidido 2026-10-04)

**Decisión.** La producción usa la disposición de CREW HaT tal como la
describe el reporte NIAC, no el patrón Halbach K=1 que se simuló hasta
ahora. El motivo está en el hallazgo A4 de
[`auditoria_2026-09-30.md`](auditoria_2026-09-30.md): K=1 pone un dipolo
uniforme de 0.54 T dentro de la nave, y CREW HaT está diseñado para lo
contrario, un campo suprimido en el hábitat (§2, p. 8 del reporte). K=1
queda como variante de comparación. La masa de las bobinas se corrige a la
vez (hallazgo B9), porque las dos cosas regeneran el GDML.

**Supuestos de la geometría (P1, paso 0).** Se consultó por correo a los
autores de NIAC por el sentido de corriente y la sección; sin respuesta al
2026-10-31, los dos quedan como supuestos propios declarados, a citar así en
el paper.

- **Orientaciones:** las de la fig. 3.1(b) (p. 10), cardinales en planos
  radiales y diagonales en planos tangenciales. Dato de la fuente.
- **Sentido de la corriente de cada bobina:** el reporte no lo da.
  Candidato: θ_k = 90° − φ_k (polaridad que rota en sentido opuesto a la
  posición), la única asignación continua compatible con esas
  orientaciones. En el chequeo exploratorio con Biot-Savart
  (`field/studies/disposicion_bobinas_2026-10-04.py`) da |B| = 0 en el
  centro y 0.013 T de media a 2 m, como pide NIAC. Supuesto propio
  declarado.
  `generate_ellipse_array.py` ya lo admite con `theta_deg_pattern`, sin
  cambiar código.
- **Radio:** 8 m (§3.1, p. 12), el que ya usamos.
- **Sección y masa (B9):** 0.67 m radial × 0.32 m axial (40 vueltas de
  cable de 8 mm por capa, 67 capas), con densidad efectiva de 3.755 g/cm³,
  ajustada a las 15.6 t por bobina de la tabla de §4.10.2 (p. 49) con el
  volumen CAD (4.1544 m³). Supuesto propio declarado. La sección cuadrada de
  la v1 pesa 77.9 t.

**P1, paso 0: hecho (2026-10-31).** Configuración
`field/examples/crewhat_niac_array.json`; GDML versionado en
`field/production/crewhat_niac_array.gdml` (procedimiento en
`field/README.md`, «Disposición de NIAC»). Verificado: 8 bobinas de
15 599 kg en Geant4 (malla de 4.1541 m³ frente a 4.1544 m³ del CAD), sin
solapamientos con el casco, la cabina ni entre bobinas; material hasta
10.37 m del centro (10.34 m en x/y, ±4.34 m en z). Con Biot-Savart, |B| = 0
en el eje (z = 0, 3 y 5 m), 0.007–0.019 T a 2 m del eje y 0.33–0.43 T junto
al casco (4.5 m).

**Qué cambia en los pilotos.**

- **P1, paso 0 (nuevo):** generar CAD, malla y GDML de la disposición de
  NIAC con la masa corregida; verificar solapamientos con el casco, masa
  importada en Geant4 y |B| en el eje.
- **P1, paso 1 (rehacer):** la preselección del radio de la esfera fuente
  se hizo con K=1. Repetirla con la disposición nueva (Biot-Savart, unos
  40 minutos). Los candidatos de 12, 14 y 16 m pueden cambiar.
- **P1, paso 2:** el mapa de Elmer en el dominio grande se resuelve para la
  disposición de NIAC. Si la máquina lo permite, también para K=1, para
  la comparación.
- **P1, fase de comparación (nueva, después del paso 2):** η a x = 0 para
  NIAC y para K=1, con ley coseno, escudo y control con números
  aleatorios comunes, en energías donde el campo actúa (candidatas: GCR_H a
  562 MeV y SEP_p entre 100 y 200 MeV). El margen que cuenta como
  diferencia se fija antes con D3. Sirve para el paper (cuánto importa la
  disposición) y como respaldo si NIAC resultara claramente peor; no
  cambia la decisión de producción sin una decisión de equipo nueva.
- **Anisotropía:** con la disposición final, comparar desplazamientos del
  fantoma en dos direcciones (por ejemplo +x y la diagonal, a 2 y 4 m)
  antes de fijar D6. Con K=1 el campo central es un dipolo en +x y la
  Fase 7 del ablation midió hasta 1.64× de variación angular de |B| a
  4.5 m; con la disposición de NIAC la simetría es otra y hay que medirla.

**Lo que no cambia.** El scorer, P0 y P2 no usan el campo. Las dosis de la
v1 ya eran inválidas por A1–A3. El ablation del 2026-09-10 sigue siendo
válido como medida de uniformidad, pero ya no respalda la elección de
producción.

## Requisitos técnicos bloqueantes

Antes de los pilotos que los necesitan (detalle en `plan_barrido.md`):

- **Mapa de campo final con el dominio que fije P1. Es el bloqueante del
  camino crítico.** Desde el 2026-10-31 es un mapa de Biot-Savart
  volumétrico validado con Elmer (P1, paso 2). Lo que sigue en este punto
  es la historia de por qué Elmer solo no alcanzaba. La esfera fuente actual (≈6.94 m) queda
  dentro del arreglo de bobinas (material hasta ≈10.5 m del centro), y el
  `.map` de producción se trunca en ±11.3/±13.3/±7.6 m con 0.16–0.40 T en
  sus caras. Para encerrar las bobinas, la esfera tiene que medir más de
  ≈10.5 m, y eso exige un mapa Elmer en un dominio mayor que el actual.
  Toda corrida con campo (P1 paso 3, P3, P4, P5, P6 y el barrido) depende
  de ese mapa y se invalida si el campo cambia después. Sin campo pueden
  avanzar P0 (fantoma desnudo), P2 (estimador) y los tests.
  **Requiere hardware que hoy no está asegurado:** el solve a escala real
  con padding 3.5 m tuvo un pico de 7.3 GB, y un dominio mayor necesitará
  más. La máquina de desarrollo actual tiene ~5 GB; los solves anteriores
  se hicieron en una de 15 GB + 11 GB de swap. **Desde el 2026-10-31 hay
  acceso al laboratorio de la facultad** (más de 30 PCs de 32 GB, sin red
  entre ellas, algunas horas de día): cada solve tiene que caber en una
  sola PC. Estrategia en el `README.md` raíz, «Cómputo en el laboratorio de
  la facultad».
- **Scorer por evento (R1):** S1/S2 por órgano y categoría con el total de
  cada evento, y N = todos los primarios (incluidos los que no depositan).
  Necesario para P2–P6.
- **Diagnósticos por punto:** eventos con depósito, mayor contribución de
  un solo evento y checkpoints de M. Necesario para P3.
- **Energía muestreada dentro de un estrato (R8):** necesario para la
  referencia de P4.
- **Totales por evento de las categorías (R12):** necesario para CRN en P6.
- **Q(L) y espectro de LET (R2), pesos (R5), contadores de trazas
  cortadas (R6), procedencia (R9):** necesarios antes de cualquier
  corrida reutilizable en el barrido.
- **Tests automáticos** de las verificaciones de arriba como regresión
  (`plan_barrido.md`, sección 8).

**Estado (2026-10-01).** Hechos:
- R1, los diagnósticos por punto, R12 y R6: comandos `/eventStats/*`; ver
  `plan_barrido.md`, sección 5.
- Tests T4/T5 (ctest `event_stats`) y T6/T7 (`tests/python`).

**Estado (2026-11-26).** Hechos además, en `EventStatsRunAction.cc` y con
tests en el ctest `event_stats` (`tests/scorer_por_evento/README.md`):
- R2: Q(L) y espectro de LET (test T13). Su validación contra DDCC va en
  las corridas de P0b.
- R8: `/gun/energyRangeMeV` muestrea la energía dentro de un estrato con el
  flujo lineal entre los puntos de OLTARIS (ctest `spectrum_sampler`), y el
  archivo por evento anota la energía de cada primario.
- R9: el commit del binario (`run.log` y cabecera de `EventStats.tsv`), la
  fuente y la geometría que usó, y `procedencia.json` con los sha256 del
  binario y de las entradas en los scripts de los pilotos. Desde el
  2026-11-29, el análisis de cada piloto exige la procedencia (T9,
  `procedencia.check_runs`, `plan_barrido.md` sección 7); falta solo en un
  coordinator, si se usa.
- R10: la energía sale de los pasos en los voxels del fantoma, sin depender
  de la malla, y las categorías aceptan `--sex female`.
- R3 y R4: energía por tipo de partícula y por origen
  (`EventStatsOrigen.tsv`).

**Estado (2026-11-27).** R5: el scorer ya multiplicaba cada depósito por el
peso de su traza; ahora registra los pesos de los primarios (suma, suma de
cuadrados, mínimo y máximo) y las trazas que nacen con un peso distinto del
de su primario (línea `# pesos_primarios` de `EventStats.tsv` y columna
`peso_primario` del archivo por evento). La fuente sesgada
(`/gun/biasSphere`) es la que evalúa P5. Tests: ctest `source_bias` y la
corrida de AF del ctest `event_stats`, que va con la fuente sesgada.

Pendientes:
- T9 en un coordinator (tarea 8 de la hoja de ruta; para el reparto a mano
  está desde el 2026-11-29) y T12 (solo con D8). T1–T3, T8 y T10 se
  hicieron el 2026-11-27 (`plan_barrido.md`, sección 8); T7 con funciones
  base y T11, el 2026-11-26;
- la integración en el coordinator. La de `run_organ_sweep.py` ya está
  hecha (`--event-stats`).

## Pilotos

### P0 — Normalización absoluta contra una referencia externa

- **Objetivo:** confirmar que la dosis absoluta por unidad de fluencia es
  correcta, no solo la fluencia.
- **Diseño:** fantoma AM desnudo (sin casco, bobinas ni campo), fuente
  isótropa con ley coseno, protones y alfas en 4–6 energías entre
  100 MeV/n y 10 GeV/n.
- **Referencia:** coeficientes de conversión fluencia→dosis absorbida por
  órgano de ICRP 116, irradiación isótropa (ISO).
- **Métrica:** cociente simulado/ICRP por energía y órgano, con IC95.
- **Criterio:** IC95 completo del cociente dentro de `1 ± D7`, con órganos,
  energías y comparaciones primarias fijados antes de correr. Registrar la
  tabla ISO/AM exacta y sus unidades (dosis absorbida, no efectiva).
  ICRP 116 se calculó con otros
  códigos y physics lists; diferencias de este orden no implican error.
- **Base de la tolerancia D7 (propuesta, 2026-10-01; falta que el equipo la
  apruebe):**
  - **Incertidumbre de la propia referencia (ICRP 116):** según §4.4.2 y
    §4.7.2, el error estadístico relativo de los coeficientes es menor
    que 5% en la mayoría de los órganos, y llega a 15% en órganos chicos
    como la tiroides. Esto vale para protones y helio, con PHITS como
    código primario. La validación con GEANT4 tuvo menos de 4% sobre
    20 MeV.
  - **Diferencias entre códigos:** según §4.4.3, en casi todos los casos
    fueron mucho menores que esa incertidumbre estadística, con muy buen
    acuerdo sobre 10 MeV. Para helio (§4.7.3), PHITS y FLUKA dan un
    acuerdo «satisfactorio». Los valores de referencia son el promedio
    de los códigos, después suavizado.
  - **Geant4 independiente:** con Geant4 10.04 (QGSP_BIC_HP) y fantomas
    mesh, el cociente frente a ICRP 116 en geometría ISO queda «mayormente
    entre 0.9 y 1.1» sobre 100 MeV/u, para protones y helio. Ese cociente
    incluye además la diferencia de anatomía entre fantomas (Yeom et al.
    2019, *Nucl. Eng. Technol.* 52(7):1545,
    [PMC11210835](https://pmc.ncbi.nlm.nih.gov/articles/PMC11210835/)).
  - **Propuesta:** a ≥100 MeV/n, el IC95 del cociente dentro de
    [0.90, 1.10] para los órganos grandes: pulmón, colon, pared del
    estómago, médula roja e hígado. Hay dos razones independientes que
    llevan al mismo número:
    - es aproximadamente 2σ del error de la propia referencia (≤5% en
      órganos grandes);
    - coincide con la banda 0.9–1.1 que obtuvo otro grupo con Geant4.
  - **Órganos chicos (mama y tiroides): ±30% (decidido el 2026-10-31).**
    Misma regla que en los órganos grandes: unas 2 veces el error de la
    propia referencia, que en órganos chicos llega a 15% a 1σ (§4.4.2). La
    propuesta anterior, ±15%, pedía más precisión que la de ICRP y
    duplicaba P0. ICRP 116 no fija tolerancias por órgano; esta banda no
    mide exactitud fina, sino que detecta errores gruesos (una definición
    de órgano o una masa mal asignada), que en órganos chicos son el error
    más probable. Un órgano chico fuera de ±30% también hace fallar P0
    hasta que se explique.
  - Los demás órganos de `organos_p0.py` son descriptivos.
  - Entre el corte del casco y 100 MeV/n, todo es descriptivo.

> **Nota: qué se compara en P0.** Se comparan órganos individuales que
> ICRP 116 tabula, cada uno con su definición: pulmones, colon, pared del
> estómago, mama, médula roja, hígado, etc. **No** se usa la categoría
> `remainder_tissues` de `write_event_categories.py`. Esa categoría es una
> agregación por masa propia de este proyecto, y ICRP calcula sus
> «tejidos restantes» de otra forma (media aritmética de los órganos).
> Tampoco se usa `total_body`. Diferencias que hay que respetar
> (`tests/p0_normalizacion/organos_p0.py`):
> - **Colon:** en ICRP 116 incluye la pared del recto (RC + LC + RSig). La
>   categoría `colon` del proyecto no la incluye.
> - **Médula roja:** verificado en ICRP 116 (§3.4 y párrafo 116). Se toma
>   como la dosis en la esponjosa de cada hueso, promediada con peso igual
>   a la masa de médula activa. Es lo mismo que pesar con la fracción de
>   médula roja, así que se puede comparar directamente.

  - **Tabla de referencia, lista (2026-10-01):**
    `tests/p0_normalizacion/referencias/icrp116_organos_iso_am.csv`.
    Contiene 28 órganos, protones y helio, ISO, fantoma masculino, en
    pGy·cm². Se extrajo del material suplementario v2 de ICRP 116
    (`p116jaicrp_40_2_5_conversion_coefficients_suppl_data_ver2.zip`, que
    no se versiona por derechos de autor). Se verificó contra la Tabla
    impresa: pulmones a 1 GeV, 579 pGy·cm².
  - **Dosis efectiva** (Tablas A.6 y A.11): transcrita como control
    secundario. Necesita el fantoma AF (D5).
  - **Parámetros fijados (2026-10-31), antes de correr:** las 8 energías de
    `POINTS` en `p0_icrp116.py` (protones de 100, 300, 1000, 3000 y
    10 000 MeV; helio de 100, 1000 y 10 000 MeV/n), 3·10⁶ eventos por
    energía y una semilla por energía. En el laboratorio va una energía por
    PC (`--points`).
  - **Costo estimado de P0** (8 energías, esta máquina de 8 núcleos):
    ~4–5 h. Lo fijan los órganos grandes: con ±30%, mama y tiroides no
    piden eventos extra (con ±15% eran ~9–10 h).

    Achicar la esfera fuente alrededor del fantoma desnudo reduce el costo
    cerca de la mitad.
  - **Tabla de referencia:** en
    [ICRP 116](https://www.icrp.org/publication.asp?id=icrp+publication+116),
    anexos de coeficientes ISO para AM. Hay que transcribirla a un CSV
    versionado con fuente y unidades (pGy·cm²).
- **Resultado esperado:** acuerdo dentro de la tolerancia. La atribución
  del factor ~1.8 a interacciones nucleares es una hipótesis: requiere
  diagnóstico de procesos o una comparación física controlada y no es
  un resultado exigido al piloto.
- **Bloquea:** todo resultado absoluto. Si falla, hay un error de
  normalización o de física que resolver antes de seguir.

#### Resultado de P0 (laboratorio, 2026-11-02): no aprueba tal como se fijó

Las 8 energías, 3·10⁶ eventos cada una, `Shielding`. Tabla completa en
`tests/p0_normalizacion/resultados_2026-11-02.csv`. Cociente
simulado/ICRP 116 en médula roja (IC95 de ±1–2%) y rango en los órganos
grandes:

| Partícula | Energía | Médula roja | Órganos grandes | Veredicto |
|---|---|---|---|---|
| protón | 100 MeV | 1.01 | 0.95–1.01 | dentro (estómago inconcluso) |
| protón | 300 MeV | 1.02 | 0.99–1.03 | dentro |
| protón | 1 GeV | 0.97 | 0.95–0.96 | dentro |
| protón | 3 GeV | 0.94 | 0.91–0.96 | dentro (estómago inconcluso) |
| protón | 10 GeV | 1.22 | 1.17–1.24 | **fuera** |
| helio | 100 MeV/n | 0.96 | 0.92–0.94 | dentro (2 inconclusos) |
| helio | 1 GeV/n | 0.81 | 0.80–0.82 | **fuera** |
| helio | 10 GeV/n | 1.25 | 1.24–1.32 | **fuera** |

- **La normalización está bien:** de 100 MeV a 3 GeV los protones caen
  dentro de ±6%, y un error de normalización movería todas las energías
  por igual.
- **Prueba de sensibilidad a la lista de física** (laptop, 3·10⁵ eventos,
  hecha después de ver el resultado; `PHYSLIST`, ver el README de
  `ActiveShield_Sim`), médula roja:

  | Punto | Shielding | FTFP_BERT | QGSP_BIC | QGSP_INCLXX |
  |---|---|---|---|---|
  | protón 1 GeV | 0.97 | — | — | 1.05 ± 0.05 |
  | protón 3 GeV | 0.94 | — | — | 1.01 ± 0.06 |
  | protón 10 GeV | 1.22 | 1.19 ± 0.04 | 1.22 ± 0.04 | 0.95 ± 0.05 |
  | helio 1 GeV/n | 0.81 | 0.92 ± 0.03 | 0.92 ± 0.03 | 0.98 ± 0.04 |
  | helio 10 GeV/n | 1.25 | 1.22 ± 0.03 | 1.25 ± 0.03 | 1.20 ± 0.05 |

  (FTFP_INCLXX da lo mismo que QGSP_INCLXX hasta 10 GeV: las dos usan
  INCL++ ahí.) Punto extra, exploratorio (no estaba en P0): helio de
  3 GeV/n, médula roja 0.69 con `Shielding` y 1.12 con `QGSP_INCLXX`.

  **Qué modelo cubre cada energía** (tabla de procesos del `run.log`):
  - `Shielding`: protones con Bertini hasta 6 GeV y FTF desde 3 GeV;
    helio con Binary Cascade hasta 110 MeV/n, QMD de 100 MeV/n a 6 GeV/n
    y FTF desde 6 GeV/n.
  - `QGSP_INCLXX`: protones con INCL++ hasta 20 GeV y QGS desde 15 GeV;
    helio con INCL++ hasta 3 GeV/n y FTF desde 2.9 GeV/n.

  **Cuánto pesa cada tramo** (espectros BON2020 de `data/sources/oltaris`
  plegados con los coeficientes de médula roja de ICRP 116, en espacio
  libre): por encima de 15 GeV va el 3–4% de la dosis de protones; por
  encima de 3 GeV/n, el 14–18% de la de helio; de 0.5 a 5 GeV/n, la mitad
  de la de helio. Con `Shielding`, el QMD (−19% a 1 GeV/n, −31% a 3 GeV/n)
  pesa sobre esa mitad. Con `QGSP_INCLXX`, lo que queda en FTF (+12% a
  +20%) cambia la dosis de helio en ~+2–3% y la de H + He en ~1%.
  Extender INCL++ más allá de su rango sería usar el modelo fuera de su
  física, y elegirlo porque coincide con ICRP 116 en un punto sería
  ajustarlo a la referencia; con ese peso, basta declararlo como
  incertidumbre de modelo.
- **Lectura:**
  - **El exceso de 10 GeV(/n) es del modelo FTF de Geant4 11.4**, que usan
    las tres primeras listas a esa energía. Con INCL++, que cubre
    esa energía, el protón de 10 GeV queda en 0.95.
    El helio de 10 GeV/n (40 GeV en total) cae fuera de INCL++ y sigue en
    +20%. Concuerda con la literatura: FLUKA reciente coincide «muy bien»
    con ICRP 116 a alta energía para partículas cargadas, y Yeom et al.
    (Geant4 10.04, QGSP_BIC_HP) ven cocientes de 0.9–1.1 sobre 100 MeV.
    La referencia no es el problema.
  - **Helio de 1 GeV/n: `Shielding` da ~12% menos que las otras listas**
    (física de iones propia). Con INCL++ queda en 0.98. 1 GeV/n está
    cerca del pico del espectro de He del GCR.
- **Decisiones:**
  1. **Lista de física de producción: `QGSP_INCLXX_HP` (2026-11-03), a
     confirmar con P0b** (abajo). INCL++ con neutrones HP: corrige el
     protón de 10 GeV y el helio de 1 GeV/n. Geant4 la marca como
     experimental.
     - Es el default del binario desde ese día. `PHYSLIST` la cambia solo
       para pruebas.
     - Los scripts de P1 y P2 se niegan a correr si `run.log` muestra otra
       lista o un binario anterior (`design_parameters.PHYSICS_LIST`).
     - Costo: en la laptop, las corridas de 3·10⁵ eventos de P0 tardaron lo
       mismo o menos que con `Shielding` (helio de 3 GeV/n: 120 s frente a
       180 s). P0b mide el costo real.
  2. **Cómo cerrar P0 (pendiente).** Con cualquier lista, el helio de
     10 GeV/n queda en +20% (FTF). Opciones:
     - declararlo como incertidumbre de modelo sobre la parte de la dosis
       de GCR que viene de ahí (propuesta: ±20% sobre el helio de más de
       3 GeV/n, ~±3% de la dosis de helio y ~±1% de la de H + He);
     - o restringir D7 (cambio hecho después de ver los datos, que se
       declara así).
- En η, un error común a escudo y control se cancela; afecta sobre todo
  a la dosis absoluta.

#### P0b: P0 completo con `QGSP_INCLXX_HP` (fijado el 2026-11-03, antes de correr)

- **Diseño:** el de P0 sin cambios: las 8 energías, 3·10⁶ eventos, las
  mismas semillas, una energía por PC, en una carpeta nueva:

  ```bash
  python3 p0_icrp116.py run --out-dir ~/p0b --events 3000000 --threads $(nproc) --points proton_100
  ```

  `analyze` anota la lista de cada corrida (columna `lista_fisica`, leída
  de `run.log`) y se niega a mezclar listas en una carpeta.
- **Qué puntos son prueba independiente.** La lista se eligió mirando la
  médula roja en la laptop (3·10⁵ eventos):
  - **Usados para elegirla:** protones de 1, 3 y 10 GeV, helio de 1 y
    10 GeV/n (y el de 3 GeV/n, exploratorio). P0b los repite con 10 veces
    más eventos y todos los órganos: es una confirmación, no una prueba
    independiente.
  - **No usados:** protones de 100 y 300 MeV, helio de 100 MeV/n, y todos
    los órganos salvo la médula roja. Son la prueba independiente: si
    INCL++ empeorara algo que `Shielding` hacía bien, se vería ahí.
- **Criterio:** se adopta la lista si ningún órgano con tolerancia queda
  «fuera» de D7 en los puntos no usados ni en los del dominio de INCL++
  (protones de 1, 3 y 10 GeV, helio de 1 GeV/n). Un «inconcluso» se
  reporta, como en P0. El helio de 10 GeV/n se espera fuera (+20%, FTF) y
  no decide la lista: es la decisión 2.
- **Si falla un punto no usado:** se investiga antes de seguir (`Shielding`
  no es la salida: falla más puntos). Las corridas hechas con la lista
  nueva quedan a la espera.
- **Mama (verificado el 2026-11-29):** ICRP 116 tabula la mama con el
  blanco «Breast» = Breast-a + Breast-g, tejido adiposo y glandular. Lo dice
  su Tabla 4.2, tomada del anexo D de ICRP 110; el párrafo 117 y el anexo J
  remiten a esa tabla para los blancos de los coeficientes. Fuente: la
  traducción japonesa oficial de ICRP 116, de libre acceso en
  <https://www.icrp.org/docs/P116_Japanese.pdf>. `organos_p0.py` ya usa
  62–65, así que P0b no cambia. La dosis efectiva del proyecto usaba solo el
  glandular (63 y 65) y pasó al mismo blanco (`plan_barrido.md`, sección
  4): es una corrección de la definición, no un cambio de criterio, y falta
  que el equipo la confirme antes de P3.

#### Validación de Q(L) en las corridas de P0b (fijada el 2026-11-26, antes de correr)

Con el binario del 2026-11-26 o posterior, las corridas de P0b registran
también la dosis equivalente con Q(L) (R2). Validarla no cuesta corridas
extra.

- **Referencia:** la base DDCC de JAEA (código PHITS; Sato et al. 2009 y
  2010), en los mismos fantomas de ICRP 110, irradiación isótropa:
  `tests/p0_normalizacion/referencias/ddcc_phits_iso_am.csv`, extraída con
  `extraer_ddcc.py` de la misma carpeta. Frente a ICRP 116, su dosis
  absorbida en médula roja difiere en 3.5–5% (protón y helio de 1 y
  10 GeV/n).
- **Métrica:** el Q medio de cada órgano, Q̄ = H/D, simulado frente al de
  DDCC. El cociente cancela la normalización y las diferencias de dosis
  absorbida entre códigos, y deja el tratamiento del LET y de los
  fragmentos de alto LET. El IC95 sale del método delta, con la covarianza
  por evento entre D y H (columna `S_DQ_J2` de `EventStats.tsv`).
- **Criterio:** el IC95 del cociente de Q̄ dentro de 1 ± 0.10 en los
  órganos grandes de D7 (pulmones, colon, pared del estómago, hígado y
  médula roja), a ≥ 100 MeV/n. Como en P0, el SE se usa solo si D y H
  tienen VOV < 0.1; si no, el resultado es «SE no confiable».
- **Descriptivo:** los demás órganos y la dosis equivalente sola frente a
  DDCC, que también arrastra las diferencias de dosis absorbida.
- **Si falla:** la dosis equivalente (el endpoint de D2) no se usa hasta
  explicarlo. Solo se corrige un error demostrado del cálculo (unidades,
  LET, asignación de órganos), declarado como tal. Ajustar el método de
  Q(L) hasta que coincida con DDCC sería calibrarlo contra la referencia.
- **Salida:** `p0_icrp116.py analyze` escribe `p0_q_resumen.csv` junto a
  `p0_resumen.csv`. Probado de punta a punta con 2·10⁴ eventos (protón y
  helio de 1 GeV/n): con tan pocos eventos ningún SE es confiable, y así lo
  marca.

#### P0 para iones pesados (preparado el 2026-11-29; se corre solo si se agregan iones)

- **Para qué:** si el equipo agrega iones de Z > 2 (tarea 3 de la hoja de
  ruta da el dato), validar con iones la dosis absorbida y Q(L) de Geant4
  antes de usarlos. ICRP 116 no tabula iones pesados.
- **Referencia:** DDCC (PHITS; Sato, Endo y Niita 2010), ISO, fantoma AM:
  dosis absorbida y dosis equivalente con Q(L) por órgano, en
  `referencias/ddcc_phits_iso_am.csv` (desde el 2026-11-29 también C12,
  Si28 y Fe56). Son los tres iones pesados a los que DDCC les calculó la
  desviación estándar (≤ 1.5% en los órganos grandes); la de los demás
  sería unas 2 veces mayor, según su manual.
- **Puntos:** C12, Si28 y Fe56 de 300, 1000 y 10 000 MeV/n (`ION_POINTS` en
  `p0_icrp116.py`, al final de `POINTS`, así que las semillas de los otros
  puntos no cambian). La fuente es `/gun/species GCR_C`, `GCR_Si` y
  `GCR_Fe` (ctest `ion_source`). Misma configuración que P0: fantoma
  desnudo, ley coseno, `QGSP_INCLXX_HP` (INCL++ hasta 3 GeV/n y FTFP arriba).
- **Eventos:** una sonda de 2·10⁴ primarios por punto y después
  M = 2·10⁴·(SE_sonda/0.03)², el que deja el SE en 3% o menos en los cinco
  órganos grandes: con ±10%, el IC95 queda en ±6%. `run` sin `--points` no
  corre los iones; se piden por nombre (`--points C12_300 Fe56_1000 …`).
- **Criterio (candidato, a aprobar antes de correr):** el de P0 y P0b, a
  ≥ 100 MeV/n y con VOV < 0.1. Para la dosis absorbida, el IC95 del
  cociente con DDCC dentro de 1 ± `ION_TOLERANCE` (`organos_p0.py`; hoy la
  de D7: ±10% en órganos grandes y ±30% en mama y tiroides). Para Q̄, ±10%
  en los órganos grandes, como en P0b. Ojo: DDCC es un solo código, así que
  la banda mide sobre todo la diferencia entre Geant4 y PHITS en el
  transporte y la fragmentación de iones, sin la base de varios códigos
  que tuvo D7.
- **Si falla:** los iones no entran al barrido hasta explicarlo, como un
  punto de P0.
- **Costo:** lo da la sonda. Un ion pesado que atraviesa el fantoma cuesta
  más que un protón (produce más secundarias). Los primarios que hacen falta
  no dependen de cuánto deposita cada uno, sino de la fracción que llega a
  cada órgano y de la dispersión de sus depósitos.

#### Qué cambia con la lista nueva (2026-11-03)

| Qué | Qué hay que hacer |
|---|---|
| P0 | P0b (arriba). |
| P1 paso 3 | Todavía no se corrió: corre con la lista nueva. Las sondas del 2026-11-02 eran con `Shielding`: repetirlas (5·10⁵ primarios, minutos) en una carpeta nueva. `run` rechaza un `sonda.json` sin la lista. N puede cambiar algo: a 70–100 MeV, INCL++ reemplaza a Bertini en el casco y el fantoma. |
| P2a | Igual: repetir las sondas (2·10⁵ eventos) y correr con la lista nueva. La sonda da el costo de he1000 y h10000, que dependen del modelo hadrónico. |
| P2b, P3–P6, barrido | Con la lista nueva desde el principio; nada hecho todavía. |
| Resultados exploratorios con `Shielding` | No se rehacen: «Cómo actúa el campo» (D_campo/D_control), las pruebas por lotes y la validación del VOV (el método no depende de la lista; P2 lo confirma con la nueva) y el costo de P2 del 2026-10-01. |
| Iones pesados (si se agregan) | Con esta lista, INCL++ cubre todos los iones hasta 3 GeV/n y FTFP desde 2.9 GeV/n (tabla de procesos de `run.log`). ICRP 116 no tabula iones pesados: la validación es el P0 para iones pesados contra DDCC (arriba, preparado el 2026-11-29). |
| Workers y coordinator | La lista va en el binario: la imagen nueva la trae (refactor del coordinator). Los paquetes conda de Geant4 incluyen los datos de INCL++ (`G4INCL`, verificado en `geant4_env`). `run_organ_sweep.py` no comprueba la lista: el refactor la registra en la procedencia (ya era requisito). |
| Paper | Declarar la lista, las tablas de P0 y P0b y la incertidumbre de modelo del tramo FTF. |

### P1 — Dominio del campo y radio de la esfera fuente

Decidido: se amplían. El piloto fija cuánto. Herramienta disponible
(2026-10-01): `/spacecraft/sourceSphereRadius <R> m` en Geant4, y
`aggregate_organ_doses.py --source-sphere-radius-m <R>` en el agregador
(los dos tienen que coincidir).

0. **Geometría de NIAC (nuevo, 2026-10-04):** disposición y masa de las
   bobinas según el reporte NIAC; ver «Disposición de las bobinas (D9)».
   Todo lo que sigue se hace sobre esta geometría.
1. **Preselección:** un mapa Biot-Savart en un dominio grande da la cola
   ∫B⊥·dl fuera de cada radio candidato. Se descartan los radios donde esa
   cola puede desviar de forma apreciable a las partículas de menor
   rigidez de interés. **Hecha el 2026-10-01 con el patrón K=1; hay que
   repetirla con la geometría del paso 0 (hallazgo A4).** Ver «Resultado
   de la preselección» más abajo.
2. **Mapa y validación (cambiado el 2026-10-31).**
   - **Mapa:** Biot-Savart volumétrico (`field/compute_field_volumetric.py`),
     sin dominio finito. Cuadratura de 6 × 3 filamentos con error medido
     ≤0.32% junto a las bobinas y ≤0.08% en el hábitat. El paso de la
     grilla se fija con `--check-points` y con la dosis del paso 3.
   - **Validación con Elmer, de una sola bobina.** Con μr = 1 el problema
     es lineal y el arreglo es la suma de bobinas iguales. Además, el
     ensayo grueso del arreglo mostró que, en el hábitat, el error de
     Elmer (~0.1 T) tapa el campo, que es un resto de cancelaciones.
     - 2–3 corridas por PC con malla y caja crecientes, con corriente
       uniforme (`Normalize Coil Current = True`);
     - se comparan con Biot-Savart junto a la bobina y en líneas radiales
       (`field/validate_volumetric_field.py`). Cada PC corre un nivel con
       `field/elmer_una_bobina.sh`.
     - En dos niveles gruesos de la laptop, la mediana del error de Elmer
       bajó de 22% a 15% junto a la bobina y de 82% a 29% en las líneas
       radiales: va hacia Biot-Savart y todavía no convergió.
     - **Laboratorio (2026-10-31), cuatro niveles** (detalle en
       `field/README.md`): A, B y D con márgenes de 4, 6 y 8 m y aire de
       0.20 m; C con margen de 6 m y aire de 0.15 m.
       - **Cada fuente de error de Elmer baja al refinar su parámetro:**
         - la malla domina a menos de ~10 cm del bobinado: el error baja de
           9–16% a 5–8%;
         - la caja domina desde ~1 m: baja de 9–20% a 2–4%;
         - entre 20 y 50 cm, Elmer y Biot-Savart coinciden en 2–3%.
       - **Criterio literal** («en la corrida más fina, la diferencia queda
         dentro del cambio entre las dos más finas»):
         - se cumple en las líneas radiales;
         - por poco no se cumple en la grilla del hábitat (20.1% frente a
           16.8%) ni junto a la bobina (4.1% frente a 3.8%).
       - **Lectura:** la convergencia es monótona y sin señales de un error
         de Biot-Savart, pero el paso 2 no cierra formalmente.
       - **Opciones del equipo:**
         - un nivel más en el próximo laboratorio (margen 10 m, aire
           0.20 m: ~20 min, ~23 GB), que sí podría cerrarlo;
         - o aceptar el mapa declarando ese límite.
       - **En cualquiera de los dos casos, el mapa no cambia:** Elmer solo
         valida. El paso 3 puede avanzar con él.
     - **Nivel extra (2026-11-02): margen de 10 m, aire de 0.20 m**, 7.1 M
       tetraedros, 68 min en una PC de 16 GB con swap. Serie de cajas con
       aire de 0.20 m (mediana / p95 del error frente a Biot-Savart, en las
       sondas comunes a los cuatro niveles):

       | Margen | Junto a la bobina | Hábitat | Líneas radiales |
       |---|---|---|---|
       | 4 m | 7.8 / 20.6% | 62.9 / 100% | 41.7 / 130% |
       | 6 m | 6.2 / 18.5% | 37.5 / 55.8% | 18.5 / 50.5% |
       | 8 m | 5.8 / 15.8% | 20.1 / 32.9% | 9.4 / 28.6% |
       | 10 m | 4.4 / 15.1% | 12.1 / 20.7% | 6.0 / 16.8% |

       - **Criterio literal:** se cumple junto a la bobina (4.4% frente a un
         cambio de 4.9% entre 8 y 10 m), pero no en el hábitat (12.1%
         frente a 8.3%) ni en las líneas radiales (6.0% frente a 5.3%).
       - **Lectura (análisis hecho después de ver los datos, declarado
         como tal):** la diferencia baja en cada nivel con un factor de
         ~0.6. Con ese ritmo, lo que falta después del último nivel es ~1.5
         veces el último cambio, así que el criterio literal no podía
         cumplirse sin cajas mucho mayores. Extrapolando cada sonda a caja
         infinita (Aitken con 6, 8 y 10 m), la diferencia que queda es
         6.8% (hábitat), 4.4% (radiales) y ~5% junto a la bobina, en
         mediana. Es del orden del error esperable de los elementos de
         Elmer de primer orden con aire de 0.20 m (B constante en cada
         tetraedro: ~h/L ≈ 0.2 m / 4 m = 5%). No aparece un resto que
         apunte a un error de Biot-Savart.
       - **Recomendación:** aceptar el mapa declarando esta validación en
         el paper. Lo decide el equipo. (Reemplazada por la del punto
         siguiente.)
     - **La caja de Elmer explica la diferencia (2026-11-03; análisis hecho
       después de ver los datos, declarado como tal).**
       - **Por qué:** el criterio comparaba a Elmer con Biot-Savart en
         espacio libre, pero Elmer resuelve otro problema. Impone `AV = 0`
         en la caja (`case.sif`), es decir B·n = 0, así que el flujo que
         afuera cerraría lejos vuelve por dentro.
       - **Cálculo:** la solución exacta de ese problema es Biot-Savart menos
         el gradiente de un potencial armónico que tiene en las caras el
         flujo de Biot-Savart. Se calcula sin parámetros ajustables
         (`field/studies/elmer_caja_2026-11-03.py`, 30 s en la laptop).
       - **Resultado:** Elmer frente a Biot-Savart en la misma caja, con
         todas las sondas dentro de cada caja (mediana / p95):

       | Margen, aire | Junto a la bobina | Hábitat | Líneas radiales |
       |---|---|---|---|
       | 4 m, 0.20 m | 2.9 / 13.2% | 0.9 / 1.8% | 1.1 / 3.3% |
       | 6 m, 0.20 m | 3.1 / 17.2% | 0.8 / 1.5% | 0.8 / 3.2% |
       | 6 m, 0.15 m | 2.0 / 9.7% | 0.7 / 1.2% | 0.8 / 2.0% |
       | 8 m, 0.20 m | 3.5 / 15.8% | 0.7 / 1.5% | 1.0 / 4.5% |
       | 10 m, 0.20 m | 4.2 / 15.1% | 0.7 / 1.4% | 0.9 / 2.8% |

       - **En el hábitat, la diferencia era casi entera la caja.** Era un
         campo uniforme a lo largo de la normal de la bobina, opuesto a su
         momento dipolar: −80, −45, −26 y −16 mT de 4 a 10 m. La caja
         predice −81, −46, −26 y −16 mT. No depende de la malla (−45 mT con
         aire de 0.20 y de 0.15 m).
       - **Lo que queda es el error de Elmer.**
         - Junto a la bobina baja con la malla: de 3.1% a 2.0% al pasar de
           0.20 a 0.15 m (elementos de primer orden). A igual malla sube
           algo con la caja (de 2.9% a 4.2% entre 4 y 10 m), quizás por cómo
           se gradúa la malla o por la tolerancia del solver en un dominio
           mayor; no se investigó.
         - En el hábitat y las líneas radiales, Elmer da entre 0.6% y 0.75%
           menos en todos los niveles y las dos mallas. Es una diferencia
           sistemática chica entre la bobina que malla Elmer (CAD) y la de
           Biot-Savart (filamentos), sin investigar. Es menor que el error
           de interpolación del mapa en el hábitat (1.2%, p95).
       - **No es circular:** las dos soluciones tienen B·n = 0 en las caras,
         así que su diferencia solo puede venir de que las corrientes
         difieran. Un error de Biot-Savart en la corriente, el signo o la
         geometría seguiría apareciendo.
       - **El criterio del paso 2, aplicado a esta comparación** (la malla
         más fina frente al cambio entre las dos mallas de 6 m):
         - se cumple junto a la bobina (2.0% frente a un cambio de 3.7%) y,
           en p95, en los tres grupos;
         - en mediana, el hábitat y las radiales quedan al nivel del cambio
           (0.7% frente a 0.6%, y 0.8% frente a 0.8%), por esa escala de
           −0.65%.
       - **Recomendación:** dar el paso 2 por cerrado con esta lectura,
         declarada como hecha después de ver los datos. Lo decide el
         equipo.
       - **Confirmación opcional:** un nivel con caja chica y malla fina
         (margen 4 m, aire 0.10 m, unos 7 M de tetraedros: una PC de 16 GB
         con swap, ~1 h). La predicción se escribe antes de correr:
         - hábitat y radiales ≤ 1% en mediana;
         - junto a la bobina, menos de 2%;
         - escala de −0.65 ± 0.2%.

         Como la caja ya se calcula, no hace falta agrandarla: toda la
         memoria va a la malla.
     - **Mapa candidato verificado en la laptop:** el SHA256 coincide con
       el manifiesto; 1000 nodos al azar coinciden con el recálculo directo
       en 5·10⁻⁸; Geant4 lo carga con una esfera de 18 m en 42 s y 1 GB.
       El manifiesto está en `field/production/`.
     - **Versión binaria (`.bmap`, 2026-10-31):** el mismo mapa en float32
       pesa 168 MB en vez de 609 MB (114 MB con gzip), difiere del texto en
       6·10⁻⁸ como máximo, y una corrida de Geant4 arranca en 27 s en vez
       de 57 s. Es el que usan el paso 3 y lo que sigue
       (`field/map_to_binary.py`; manifiesto en `field/production/`).
   - **Criterio, fijado antes:** la diferencia con Biot-Savart se achica al
     refinar Elmer y, en la corrida más fina, queda dentro del cambio entre
     las dos corridas más finas de Elmer.
   - **Paso del mapa:** con 0.5 m, la interpolación se equivoca en 4.7%
     (p95) en el hábitat; se propone 0.25 m.
   - **Mapa candidato generado (2026-10-31):** ±30 m, paso de 0.25 m, en
     208 s con 20 hilos en el laboratorio.
     - Error de interpolación en el hábitat: 1.2% (p95); fuera de 12 m,
       0.03%.
     - Campo máximo en las caras: 6.3 mT.
     - Falta la validación con Elmer y el paso 3.
   - **Antecedente** (frontera `AV=0`): Biot-Savart y Elmer diferían hasta
     un 40% hacia los extremos en z. Ensayo grueso con NIAC en la
   laptop (2026-10-31; `field/README.md`, «Elmer en el laboratorio»): los
   signos coinciden con Biot-Savart, pero |B| difiere entre 31% y 62% dentro
   del anillo, frente a 2–15% con K=1 a igual resolución. Con NIAC, el campo
   del hábitat es un resto de cancelaciones, así que la convergencia de
   malla y dominio va a pesar más que con K=1.
3. **Convergencia de la dosis:** x=0 y una posición fuera del eje, en las
   energías más sensibles al campo (cerca del corte del escudo), para
   R₁ < R₂ < R₃. **Script listo (2026-10-31), sin correr:**
   `geant4/ActiveShield_Sim/tests/p1_radio/p1_radio.py`. Ver «Diseño del
   paso 3» más abajo.
4. **Comparación de disposiciones (nuevo, 2026-10-04):** η a x = 0 con la
   disposición de NIAC y con K=1; detalle en «Disposición de las bobinas
   (D9)».

- **Criterio:** fijar por separado dominio/resolución del mapa, radio y
  límite de trazas; variar uno por vez y confirmar la configuración conjunta.
  Se acepta un radio si concuerda con los dos radios mayores probados,
  dentro del presupuesto D3. Todos deben encerrar los materiales y caber
  en el mundo. Hoy el límite de traza es proporcional al radio: variarlos
  juntos confundiría convergencia de la fuente con pérdida de trayectorias.
- **Resultado esperado:** un radio y un dominio documentados con sus datos
  de convergencia, más el mapa de campo final versionado con su hash.
- **Bloquea:** P3–P6 y el barrido. Cambiar el campo después invalida todo.

#### Resultado de la preselección (paso 1, 2026-10-01)

> **Nota (2026-10-04):** esta preselección usó el patrón K=1, que dejó de
> ser la geometría de producción (hallazgo A4). El método sigue valiendo;
> los números se rehacen con la disposición de NIAC (hecho el 2026-10-31,
> ver «Preselección con la disposición de NIAC» más abajo).

**Chequeo exploratorio de la cola con NIAC (2026-10-31; no es la
preselección).** Script: `field/studies/cola_campo_niac_k1_2026-10-31.py`
(salida en el `.txt` homónimo). Usa la misma métrica A (p90 de ∫u×B dl
hacia atrás, 2000 pares por radio) para las dos disposiciones:

| R (m) | 12 | 14 | 16 | 18 | 20 | 22 | 24 | 28 | 32 |
|---|---|---|---|---|---|---|---|---|---|
| K=1 (T·m) | 0.43 | 0.17 | 0.09 | 0.05 | 0.04 | 0.02 | 0.02 | 0.01 | 0.005 |
| NIAC (T·m) | 1.38 | 0.82 | 0.56 | 0.39 | 0.28 | 0.20 | 0.16 | 0.10 | 0.06 |

- NIAC llega a la cola que K=1 tiene a 12, 14 y 16 m recién hacia 18,
  23 y 28 m.
- **Pero la cola no predice las reentradas** (ver «Métrica», más abajo).
  La preselección real con NIAC, con la métrica B, mueve los radios
  bastante menos (resultado más abajo). Esta tabla queda solo como
  registro.

Script: `field/preselect_source_radius.py`. Resultados:
`field/studies/p1_preseleccion_radio_2026-10-01.json`.

**Configuración:**
- Campo Biot-Savart del arreglo CORC, evaluado de forma analítica en
  cualquier punto, sin dominio finito.
- Trayectorias de corriente regeneradas desde
  `field/production/crewhat_corc_array_config.json`. Reproducen
  `crewhat_niac_max.map` con un error relativo máximo de 4·10⁻¹³ en 300
  nodos.
- 1000 pares (P, d) por radio y rigidez, con P uniforme en la esfera y d
  según la ley coseno.
- Tarda unos 40 minutos con 6 procesos.

**Métrica.** La cola ∫B⊥·dl que proponía el plan no es el criterio
adecuado. Por el teorema de Liouville, una desviación fuera de R no altera
la intensidad isótropa en la esfera. Lo que introduce error es otra cosa:
que la trayectoria que llega a (P, d), trazada hacia atrás, no venga del
infinito. Hay dos casos:
- vuelve a cruzar la esfera, y entonces la fuente cuenta dos veces esa
  partícula;
- queda atrapada.

Se reporta la fracción de esos pares, con IC95 de Wilson. La cola
∫B⊥·dl queda en el JSON solo como referencia.

Bobinas (material) hasta **10.47 m** del centro.

| R (m) | ∫B⊥·dl mediana / p90 (T·m) | 12 MeV (0.15 GV) | 33 MeV (0.25 GV) | 67 MeV (0.36 GV) | 238 MeV (0.71 GV) | 831 MeV (1.5 GV) |
|---|---|---|---|---|---|---|
| 6.94 (actual) | 1.57 / 6.68 | 56% | 45% | 33% | 19% | 4.7% |
| 11 | 0.33 / 0.81 | 9.7% | 2.9% | 1.7% [1.1, 2.7] | 0.1% | 0 [0, 0.4] |
| 12 | 0.21 / 0.45 | 1.9% | 0.5% | 0.1% [0.0, 0.6] | 0 [0, 0.4] | 0 [0, 0.4] |
| 14 | 0.10 / 0.18 | 0.1% | 0 [0, 0.4] | 0 [0, 0.4] | 0 [0, 0.4] | 0 [0, 0.4] |
| 16 | 0.05 / 0.09 | 0 [0, 0.4] | 0 [0, 0.4] | 0 [0, 0.4] | 0 [0, 0.4] | 0 [0, 0.4] |
| 20 | 0.02 / 0.03 | 0 [0, 0.4] | 0 [0, 0.4] | 0 [0, 0.4] | 0 [0, 0.4] | 0 [0, 0.4] |

Los valores son la fracción de pares (P, d) mal representados por la
fuente isótropa en R, con protones. Las rigideces se aplican también a
alfas: 0.71 GV equivale a ≈65 MeV/n. Todos los pares malos fueron
reentradas; solo 5 de 1000 quedaron atrapados, a 6.94 m y 0.15 GV.

**Lectura.**
- **6.94 m queda descartado.** Además de cortar las bobinas, representa
  mal un tercio de las direcciones a 67 MeV y un 5% incluso a 831 MeV.
- **11 m** está en el límite: encierra las bobinas por solo 0.5 m.
- **Candidatos para los pasos 2–3: 12, 14 y 16 m** (R₁ < R₂ < R₃). Elegir
  entre ellos corresponde a D3 y al paso 3, no a este paso.
- Bajo ~65 MeV los protones no atraviesan el casco de 1.5 cm de Al, así
  que la columna de 12 MeV es una cota conservadora.

**Implicaciones para el paso 2 (Elmer):**
- El mapa tiene que cubrir sin truncarse una esfera de 12–16 m, más el
  margen del `MagnetEnvelope`. Eso implica un semilado de al menos ~14–17 m
  **en z**, donde hoy es de 7.6 m.
- La frontera `AV=0` tiene que quedar más lejos todavía. Esto multiplica
  el volumen de la malla de aire frente al solve actual (pico de 7.3 GB).
  Por eso hace falta la máquina grande.
- Hay que subir `/spacecraft/worldHalfSize` (hoy 14 m) por encima de
  R + 0.5 m.
- El límite de traza (6R) crece con R. Variarlo por separado, como pide
  el criterio.

**Costo.** La fracción de primarios que tocan el fantoma cae como 1/R².
Con la sección media del fantoma, la fracción a 14 m es unas 4 veces menor
que a 6.94 m. Esto encarece P3 y hace más relevante P5 (sesgo de fuente).
Es una observación, no una decisión.

#### Preselección con la disposición de NIAC (paso 1, 2026-10-31)

Misma configuración y método que la de K=1 (1000 pares por radio y
rigidez), sobre las trayectorias de corriente de
`field/examples/crewhat_niac_array.json`. Resultados:
`field/studies/p1_preseleccion_radio_niac_2026-10-31.json`. Tardó unos 45
minutos con 7 procesos. Bobinas (material) hasta **10.37 m** del centro.

```bash
# Desde field/
.venv/bin/python preselect_source_radius.py generated/crewhat_niac_array/array_current_paths.json \
    studies/p1_preseleccion_radio_niac_2026-10-31.json --radii 14 16 18 20 22 24 28 32 \
    --rigidities-gv 0.15 0.25 0.36 0.71 1.5 --n-tail 1000 --n-track 1000 --processes 7
```

| R (m) | ∫B⊥·dl mediana / p90 (T·m) | 12 MeV (0.15 GV) | 33 MeV (0.25 GV) | 67 MeV (0.36 GV) | 238 MeV (0.71 GV) | 831 MeV (1.5 GV) |
|---|---|---|---|---|---|---|
| 14 | 0.44 / 0.82 | 4.2% | 0.9% | 0 [0, 0.4] | 0 [0, 0.4] | 0 [0, 0.4] |
| 16 | 0.29 / 0.55 | 0.8% | 0.1% [0.0, 0.6] | 0 [0, 0.4] | 0 [0, 0.4] | 0 [0, 0.4] |
| 18 | 0.21 / 0.37 | 0.4% [0.2, 1.0] | 0 [0, 0.4] | 0 [0, 0.4] | 0 [0, 0.4] | 0 [0, 0.4] |
| 20–32 | ≤0.16 / ≤0.27 | 0 [0, 0.4] | 0 [0, 0.4] | 0 [0, 0.4] | 0 [0, 0.4] | 0 [0, 0.4] |

Todos los pares malos fueron reentradas; ninguno quedó atrapado.

**Lectura.**
- **Frente a K=1, NIAC corre los radios unos 2–4 m, no más.** Con K=1, a
  12 m había 1.9%, 0.5% y 0.1% en las tres primeras columnas, y a 14 m solo
  0.1% en la de 12 MeV. NIAC a 16 m queda algo mejor que K=1 a 12 m, y
  NIAC a 20 m, como K=1 a 14 m.
- **La cola ∫B⊥·dl engaña:** es 2–3 veces la de K=1 al mismo radio, pero
  las reentradas no crecen en esa proporción. Confirma que la métrica que
  vale es la de reentradas.
- **Candidatos para los pasos 2–3: 14, 16 y 18 m** (R₁ < R₂ < R₃), con el
  mismo criterio que con K=1: a 67 MeV, cerca del corte del casco, no hay
  reentradas desde 14 m. 20 m queda como reserva si se exige la columna de
  12 MeV. Elegir entre ellos corresponde a D3 y al paso 3.
- **Consecuencia para Elmer:** el mapa tiene que cubrir unos ±19 m (con R₃
  = 18 m), y la frontera `AV=0` quedar más lejos. Con aire uniforme de
  0.30 m no cabe en una PC de 32 GB: una caja de ±22 m son unos 13 M de
  tetraedros, unos 40 GB con los 3.1 KB por tetraedro medidos. Ver la
  estrategia en el `README.md` raíz.
- **Costo en Geant4:** la fracción de primarios que tocan el fantoma cae
  como 1/R². A 16 m es unas 5 veces menor que a 6.94 m.

#### Cómo actúa el campo sobre la dosis (2026-10-31)

Se estudió para elegir las energías del paso 3 y cambia lo que se puede
esperar de η.

- **Fuera del casco, el campo no reduce el flujo.** Por el teorema de
  Liouville, en vacío, un flujo isótropo llega a un punto con la intensidad
  del espacio libre en toda dirección cuya traza hacia atrás escapa al
  infinito. Se trazaron 300 direcciones por energía desde x = 0 y
  x = 4 m (`field/studies/transmision_habitat_niac_2026-10-31.txt`):
  escapan todas de 70 MeV a 2 GeV (IC95 inferior 0.987), y el 97–99.7% a
  20 MeV. Lo mismo con un toroide ideal (las ocho normales azimutales): no
  depende de los sentidos de corriente supuestos en D9, sino de que un
  anillo alrededor de un cilindro abierto no encierra el hábitat. El campo
  de las bobinas desvía las partículas, pero otras ocupan su lugar.
- **Sí cambia por dónde entran.** Sin campo, el 8% de las direcciones desde
  x = 0 cruza el bobinado (120–250 g/cm²); con campo, el 0.3% a 20 MeV, el
  3.7% a 70 MeV y el 6–9% desde 150 MeV. En x = 4 m, 13.7% sin campo y
  12–15% con campo desde 70 MeV.
- **El efecto grande está dentro del casco.** El casco frena los protones
  de 70–100 MeV a unos pocos MeV, y el campo del hábitat (0.45 T junto a la
  pared, casi nulo en el eje) los curva antes de que lleguen al fantoma.
  Corridas cortas en la laptop (R = 16 m, 1.5·10⁵ primarios, fantoma AM,
  cuerpo entero; exploratorias, no son un piloto):

  | Protones | x | D_campo/D_control |
  |---|---|---|
  | 70 MeV | 0 | 0.22 ± 0.08 |
  | 70 MeV | 4 m | 0.22 ± 0.13 |
  | 100 MeV | 0 | 0.49 ± 0.10 |
  | 150 MeV | 0 | 0.83 ± 0.14 |

- **Consecuencias.**
  - Con esta disposición, el blindaje actúa en una ventana angosta sobre el
    corte del casco (hasta ~150 MeV). Es de esperar un η chico para GCR y
    uno grande para SEP, cuyo espectro cae rápido; el barrido lo dirá.
  - El mecanismo depende del campo residual del hábitat. Es la parte que el
    mapa resuelve peor (error de interpolación de 1.2%, p95). La validación
    con Elmer parecía lejos de cerrar ahí, pero con la caja de Elmer
    calculada coinciden en 0.7% (paso 2, 2026-11-03).
  - Para el paper, η de SEP y de GCR se van a explicar por mecanismos
    distintos. Conviene discutirlo en equipo antes del barrido; no cambia
    el método.

#### Diseño del paso 3 (2026-10-31, fijado antes de correr)

`tests/p1_radio/p1_radio.py` (README en esa carpeta). Umbrales de
`design_parameters.py`.

- **Casos:** protones de 70 y 100 MeV, fantoma AM, en x = 0 y x = 4 m
  (frente a la bobina 0). Son las energías donde la dosis más depende del
  campo (tabla de arriba) y las de menor rigidez con dosis, las que más
  desvía la cola (paso 1). 150 MeV queda fuera: el efecto ya es chico y la
  corrida cuesta más.
- **Corridas por caso, independientes:**
  - escudo con R = 14, 16 y 18 m;
  - límite de traza fijo en 108 m para todos los radios (el que tendría
    18 m), con el comando nuevo `/spacecraft/envelopeMaxTrackLength`, así
    que solo varía el radio;
  - un control sin campo con R = 16 m, que da D0 para escalar B.
- **Métrica de decisión:** dosis absorbida de cuerpo entero. Las demás
  categorías y B_SECONDARY se reportan y no deciden. Con ±2.5% por
  categoría harían falta unos 25 millones de eventos con depósito por
  corrida (la mama masculina recibe el 0.24% de los de cuerpo entero).
- **Prueba:**
  - Δ = (D(Ri) − D(Rj))/D0, con D ∝ R²·S1/M;
  - equivalentes si el IC95 de Δ cae entero dentro de ±B;
  - si alguna corrida no pasa D4, la comparación no concluye.
- **Decisión:**
  - 14 m se acepta si es equivalente a 16 y a 18 m en los cuatro casos;
  - si no, se corre 20 m (reserva del paso 1) y se juzga 16 m contra 18 y
    20 m, y 14 m queda descartado.
- **Eventos:**
  - una sonda de 5·10⁵ primarios por caso, con R = 16 m, mide la SD por
    primario;
  - N se fija para que SE(Δ) ≤ B/4: en cada comparación, 96% de
    probabilidad de aprobar si la dosis no cambia;
  - margen de 1.25 por el error de la sonda;
  - los N quedan en `sonda.json` y no se extienden mirando Δ.
- **Costo estimado con las corridas de arriba:** unas 1400 horas-núcleo
  de la laptop, sobre todo 70 MeV en x = 4 m (~450 h). Son unas 2–3 horas
  de todo el laboratorio. La sonda da el número real antes de empezar. Si
  hay que recortar: SE(Δ) ≤ B/3 cuesta 0.56 veces lo anterior, pero la
  probabilidad de aprobar cada comparación baja a 70%.
- **Reparto:** cada corrida se parte entre PCs (`--parts N --part K`,
  semilla propia por parte) y `analyze` suma las partes.

**Sondas (laboratorio, 2026-11-02, 24 hilos, mapa `.bmap` con el sha256
del manifiesto).** Horas de una PC de 24 hilos por corrida:

| Caso | D_campo/D_control (sonda) | control | R14 | R16 | R18 | Total |
|---|---|---|---|---|---|---|
| p70_x0 | 0.38 | 0.7 | 1.3 | 1.7 | 2.1 | 5.8 |
| p100_x0 | 0.62 | 0.1 | 0.7 | 0.9 | 1.2 | 2.9 |
| p70_x4 | 0.29 | 1.9 | 2.6 | 3.3 | 4.2 | 12.0 |
| p100_x4 | 0.69 | 0.3 | 1.3 | 1.7 | 2.2 | 5.5 |

Unas 26 horas-PC en total, menos que lo estimado con la laptop: en
partes de ~1 h son 35 trabajos, ~1.3 h con 30 PCs. Los cocientes de la
sonda (60–260 eventos con depósito) confirman el mecanismo de «Cómo actúa
el campo». Estas sondas usaron `Shielding`: con la lista nueva se repiten
antes de las corridas («Qué cambia con la lista nueva», en P0).

### P2 — Validación del estimador de incertidumbre por evento

Repite la Fase 7 con el scorer nuevo.

**Diseño fijado el 2026-10-31, antes de correr.**

- **Objetivo:** confirmar que el SE de una sola corrida (S1/S2 por evento)
  es confiable cuando la corrida pasa D4, para usar R=1 en el barrido.
  Como el barrido es monoenergético por punto y D4 se revisa en cada
  corrida, el resultado vale para todos los espectros.
- **Dos partes** (resuelve la contradicción entre «sin campo» y «con
  campo»):
  - **P2a, sin esperar el mapa:** configuración de control (la misma
    geometría sin campo, que es la mitad del barrido). Geometría de NIAC
    (`field/production/crewhat_niac_array.gdml`), casco de 1.5 cm, esfera
    fuente de 16 m (candidato central de P1), fantoma AM en x = 0, ley
    coseno.
  - **P2b, con el mapa final:** SEP_p 150 MeV con campo, mismos criterios.
- **Casos de P2a**, uno por cada régimen de colas:

  | Caso | Por qué |
  |---|---|
  | SEP_p 70 MeV | Justo sobre el corte del casco (~65 MeV): llegan pocos primarios y depositan mucho. Es la cola más pesada medida (un evento con el 57% del pulmón). |
  | SEP_p 150 MeV | Régimen típico de SEP, colas moderadas. Es también el caso de P2b, que así se compara con su versión sin campo. |
  | GCR_He 1 GeV/n | Carga 2 (4 veces la ionización) y fragmentación nuclear. |
  | GCR_H 10 GeV | Cascadas hadrónicas: eventos raros con depósitos enormes. |

- **Tamaño:**
  - Una corrida larga por caso, partida por `event_id` en **K = 40 lotes
    disjuntos** de M eventos. Cada lote equivale a una corrida
    independiente (método de la prueba por lotes, más abajo). Con 40 lotes,
    la dispersión real entre lotes se conoce con ±22% (IC95); con 20 sería
    ±30%.
  - **M** se fija antes con una sonda que solo mide la fracción f de
    eventos con depósito en cuerpo entero (no mira el SE): M = 400/f, es
    decir unos 400 eventos con depósito por lote en cuerpo entero. Las
    categorías chicas tendrán menos; ahí decide D4.
  - **La sonda es de 2·10⁵ eventos (2026-10-31).** Con 10⁴, como decía
    antes este punto, la esfera de 16 m daba solo ~4 eventos con depósito
    en SEP de 150 MeV. Con 2·10⁵ hubo 113 (f = 5.7·10⁻⁴), así que M = 7·10⁵
    y N = 2.8·10⁷: 1.5 h en 6 hilos de la laptop. Es un cambio de
    dimensionamiento, no de criterio.
  - La misma corrida se reparte también en 160 lotes de M/4 (~100 eventos
    con depósito), sin costo extra, para ver que D4 rechaza esos lotes y
    que sin D4 la cobertura cae.
- **D4 (fijado):** el SE de una corrida o lote se acepta, por categoría,
  si se cumplen las tres condiciones:
  1. al menos 200 eventos con depósito (cobertura de 0.90–1.00 desde ~200
     en la prueba por lotes del 2026-10-01);
  2. VOV < 0.1 (criterio de MCNP; con VOV < 0.1 la cobertura fue 93.5%);
  3. ningún evento aporta más del 10% del total (`max_J/S1 ≤ 0.10`):
     detecta un evento que domina el total, cosa que el conteo de eventos
     no ve.

  En el barrido, una corrida que no pasa D4 en una categoría recibe más
  eventos hasta pasar, o esa categoría se reporta como no resuelta.
- **Criterio de aprobación (fijado)**, por caso, con los lotes que pasan
  D4:
  - **a) Cobertura ≥ 0.90:** fracción de pares (lote, categoría) cuyo IC95
    (media ± 1.96 SE) contiene la media de la corrida completa. Lo
    esperado es ~0.95; 0.90 equivale a subestimar el SE en ~16%.
  - **b) Calibración:** en cada categoría con al menos 10 lotes que pasan
    D4, ρ = sqrt(media(SE²))/s_between ≥ 0.75. Solo se exige el lado
    bajo, porque sobrestimar el SE es conservador. Con 40 lotes, un
    estimador correcto queda bajo 0.75 con probabilidad ~0.2% por
    categoría.
  - **c) Descriptivo:** cobertura de los lotes que no pasan D4. Se espera
    menor, y eso muestra que D4 sirve.
  - Si P2 falla, se investigan las colas y el scorer antes de tocar los
    umbrales. Cambiarlos exige una corrida confirmatoria nueva, de tamaño
    fijo (regla 3).
  - **Tejidos y E (agregado el 2026-11-26, antes de correr P2a):** desde
    ese día las categorías incluyen los tejidos de ICRP 103 (`T:...`) y la
    dosis efectiva `E` (`write_event_categories.py`), así que P2 valida
    también el SE del resultado principal. Los criterios no cambian.
  - **Dosis equivalente (agregado el 2026-11-26, antes de correr P2a):**
    los criterios a y b se aplican también, por separado, a la dosis
    equivalente con Q(L) (columnas `_Q` del archivo por evento), y el caso
    aprueba si pasan las dos. Sus colas son más pesadas que las de la dosis
    absorbida (Q llega a 30), y D4 se fijó mirando solo la absorbida. No
    cuesta corridas extra.
- **Costo:** del orden de 10³ núcleo-hora para los 4 casos (la sonda lo
  precisa), una sesión del laboratorio. Script: `tests/scorer_por_evento/p2_estimador.py` (2026-10-31),
  con un test sintético (`test_p2_analisis.py`). Cada caso puede ir en su
  PC:
  - `sonda` mide f y fija M;
  - `run` corre los 40·M eventos;
  - `analyze` aplica D4 y los criterios a y b, con los umbrales de
    `design_parameters.py`.

  En b, la SD entre lotes se calcula con todos los lotes y el SE solo con
  los que pasan D4: la SD es la dispersión real de una corrida de M
  eventos, y quitar los lotes con eventos grandes la achicaría.
- **Resultado esperado:** compatibilidad con 1. S2 por evento permite un
  estimador insesgado de la varianza bajo independencia y varianza finita;
  no hace exacta la varianza estimada ni valida automáticamente un IC normal.
- **Bloquea:** usar R=1. Si falla, investigar el scorer y las colas antes
  de elegir más repeticiones; no extrapolar el factor histórico 0.08/0.48.

#### Sondas de P2a (laboratorio, 2026-11-02, 24 hilos)

| Caso | Fracción con depósito | M | N = 40·M | Horas |
|---|---|---|---|---|
| sep70 | 3.1·10⁻⁴ | 1.29·10⁶ | 5.2·10⁷ | 0.6 |
| sep150 | 5.7·10⁻⁴ | 7.1·10⁵ | 2.8·10⁷ | 0.2 |
| he1000 | 2.4·10⁻³ | 1.7·10⁵ | 6.7·10⁶ | 3.0 |
| h10000 | 4.5·10⁻³ | 8.9·10⁴ | 3.6·10⁶ | 1.3 |

Cada corrida va en una PC; `run` no se parte ni se retoma, así que he1000
necesita 3 h seguidas. Estas sondas usaron `Shielding`: con la lista nueva
se repiten antes de las corridas.

#### Costo estimado de P2 con cuerpo entero (2026-10-01)

Medido con sondas de 3000 eventos en la geometría de producción actual
(mapa Elmer, bobinas, esfera de 6.94 m, x=0, 8 hilos), con ~20 s de
inicialización descontados. Es un orden de magnitud: la esfera de P1 (12–16 m)
bajará la fracción de eventos con depósito entre 3 y 5 veces.

| Caso | Costo por evento (s·núcleo) | Eventos con depósito en cuerpo entero | Eventos por lote de ~200 depósitos | K=40 lotes (h, 8 núcleos) | K=20 lotes (h) |
|---|---|---|---|---|---|
| SEP_p 300 MeV | ~0.02 | 0.6% | 33 000 | ~1 | ~0.5 |
| GCR_H 1 GeV | 0.16 | 0.5% | 40 000 | ~9 | ~4.5 |
| GCR_He 1 GeV/n | 0.73 | 1.4% | 14 000 | ~14.5 | ~7 |
| GCR_H 10 GeV | 1.5 | 2.5% | 8 000 | ~16.5 | ~8 |

- **Los 4 casos con K=40:** ~40 h, unos 1.7 días de esta máquina.
- **Con K=20:** ~20 h. Equivale a un IC de ρ de ±30% en vez de ±22%.
- **Médula roja:** cuesta unas 2–4 veces más.
- **Observación del contador R6:** en SEP_p de 300 MeV, el 1.9% de los
  primarios se corta por el límite de longitud de traza (partículas
  atrapadas en el campo). Hay que revisarlo en P1.

#### Prueba inicial del atajo intra-run (2026-10-01, exploratoria, no es P2)

Script: `geant4/ActiveShield_Sim/tests/scorer_por_evento/prueba_atajo_intrarun.py`.
Resumen: `tests/scorer_por_evento/resultados/atajo_intrarun_K10_M20000_2026-10-01.csv`.
El diseño se fijó antes de correr, en el docstring del script.

**Diseño:**
- Fantoma AM desnudo, sin campo.
- Nave reducida (esfera fuente ≈1.37 m) para que ~7% de los primarios
  toquen el fantoma.
- GCR_H a 1778 MeV, ley coseno.
- K=10 semillas de M=20000 eventos cada una.
- ρ = sqrt(media SE²)/s_between, por categoría.
- IC95 de ρ ≈ ×[0.55, 1.45], por χ² con 9 g.l. y suponiendo normalidad.

| Categoría | Eventos con depósito por semilla | ρ scorer por evento [IC95] | ρ Camino B (histórico) |
|---|---|---|---|
| total_body | 1376 | 0.86 [0.47, 1.25] | 0.11 |
| remainder_tissues | 1190 | 0.95 [0.52, 1.38] | 0.17 |
| red_bone_marrow | 489 | 0.95 [0.52, 1.38] | 0.28 |
| lung | 162 | 1.33 [0.73, 1.94] | 0.34 |
| colon | 96 | 1.04 [0.57, 1.51] | 0.46 |
| stomach | 44 | 0.86 [0.47, 1.25] | 0.34 |
| breast | 8 | 1.03 [0.56, 1.49] | 0.37 |

**Lectura:**
- Con M=20000, los 7 IC del scorer por evento contienen 1.
- El Camino B subestima el SE entre 2 y 9 veces, por ignorar la
  correlación entre vóxeles del mismo evento. Su rango es compatible con el
  factor histórico 0.08/0.48 y confirma por qué había que abandonarlo.
- En el checkpoint M=5000, total_body da 0.63 [0.34, 0.92]. Es 1 de 14
  intervalos, no independientes entre sí. Con pocos eventos con depósito
  (~340), las colas pesan más.
- **No aprueba R=1:**
  - es un solo punto, sin campo y a una sola energía;
  - el IC solo detecta errores gruesos;
  - la aproximación χ² supone normalidad.

  P2 tiene que incluir SEP, energías bajas cerca del corte, la geometría
  con campo y un número de semillas dimensionado con D4.

#### Prueba por lotes en casos difíciles (2026-10-01, exploratoria)

> Método completo, autodiagnóstico por VOV (criterio de MCNP) y su
> validación: [`metodo_autodiagnostico_incertidumbre.md`](metodo_autodiagnostico_incertidumbre.md).
> Resultado clave: las corridas con VOV < 0.1 cubren el 93.5% (esperado
> 94.7%), y las que no lo cumplen, el 67%.

Script: `tests/scorer_por_evento/prueba_lotes.py`. Resumen:
`tests/scorer_por_evento/resultados/lotes_casco_2026-10-01.csv`.

**Método.** Una corrida grande se parte por `event_id` en K lotes
disjuntos de M eventos. Como los eventos son independientes, cada lote
equivale a una corrida de M eventos.

**Geometría.** Nave reducida con el casco real de 1.5 cm de Al, sin
bobinas ni campo.

**Casos:**
- SEP_p de 70 MeV (justo sobre el corte del casco) y de 150 MeV, con
  4·10⁵ eventos;
- GCR_He de 1 GeV/n, con 2·10⁵;
- GCR_H de 10 GeV, con 2·10⁵ más una réplica de 4·10⁵ con otra semilla.

**Resultado:**
- **El SE por evento no tiene sesgo.** En los 5 casos, ρ es compatible
  con 1, incluso con 0.2 eventos con depósito por lote.
- La primera corrida de 10 GeV dio ρ = 0.65–0.85 en las categorías
  grandes. La réplica dio 0.94–1.05 con cobertura de 0.94–0.95, así que
  fue una fluctuación.
- **Lo que limita el atajo es el número de eventos con depósito por
  corrida (`n_nonzero`) y el peso del mayor evento (`max_J/S1`).** El
  promedio no tiene sesgo, pero una corrida individual puede subestimar
  mucho su SE.

| Eventos con depósito por corrida | Cobertura del IC95 de una corrida | Corridas con SE < ½ SD real |
|---|---|---|
| ≥ ~200 | 0.90–1.00 | 0 |
| ~50–150 | 0.77–0.97, según la cola | 0–0.3 |
| < ~20 | 0.12–0.80 | 0.2–0.96 |

**Ejemplo de cola pesada.** En SEP_p de 70 MeV, un solo evento aporta
el 57% del depósito en pulmón de 4·10⁵ eventos. Con 1 a 10 eventos con
depósito por corrida, la cobertura queda en 0.16–0.50.

**Consecuencia:**
- R=1 (una corrida, sin repeticiones) es válido por categoría cuando
  `n_nonzero` y `max_J/S1` pasan los umbrales D4. Con estos datos, el
  candidato para D4 es del orden de 200 eventos con depósito, a fijar
  y confirmar en P2.
- Las repeticiones no compran precisión: la precisión depende del total
  de eventos. Una sola corrida con M·R eventos rinde lo mismo que R
  corridas de M.
- El cómputo lo fija el error relativo objetivo en las categorías chicas
  (colon, estómago, mama), no la validación del SE.

### P3 — Costo y convergencia por punto de energía

- **Diseño (v1, reemplazado el 2026-11-26):** en x=0, con la configuración
  de P1, la grilla candidata de energías, checkpoints M = 2500, 5000, 10000
  y 20000. Con la esfera de 14–18 m solo ~10⁻³ de los primarios dejan dosis,
  así que esos M no alcanzan para D4; ver el diseño de abajo.
- **Métricas por punto:** costo por evento c_b; SE·√M estable entre
  checkpoints; diagnósticos de colas pesadas (D4).
- **Resultado esperado:** c_b crece fuerte con la energía (en el barrido
  viejo GCR_He bin 7 tardaba ~5 h por cada 10⁴ eventos). Puede haber colas
  pesadas en dos zonas: a baja energía (pocas partículas penetran) y a alta
  (cascadas).
- **Criterio:** fijar M_min con una tanda exploratoria y confirmarlo con
  semillas independientes. Cero depósitos no demuestra dosis/varianza cero.
  Confirmar también posiciones fuera del eje y el control: el costo y las
  colas de x=0 con campo no garantizan los del resto del barrido.
- **Bloquea:** la asignación de eventos del barrido. No se reduce M en
  ningún punto sin este resultado.

#### Diseño de P3 (2026-11-26, fijado antes de correr)

`tests/p3_costo/p3_costo.py` (README en esa carpeta).
- **Puntos:** la grilla candidata de `scripts/especies.py` (`GRID`): 21 de
  protones (2 bajo el corte del casco, 12 entre 65 y 300 MeV y 7 hasta
  100 GeV) y 10 de helio, por nucleón. Es candidata: la valida P4.
- **Magnitud:** la dosis equivalente efectiva E con Q(L) del fantoma AM
  (categoría `E`, filas `_Q`), el resultado principal de D2.
- **Pasos, por punto:**
  1. sonda de 2·10⁵ primarios, escudo en x = 0: fracción f de eventos con
     depósito en E, y checkpoints M0·2^k (k = 0..4), M0 = ⌈200/f⌉;
  2. exploración de 16·M0, escudo en x = 0: M_min es el primer checkpoint
     donde E pasa D4; σ = SE·√M en la corrida entera. Si ninguno pasa, una
     segunda exploración de 64·M0 con otra semilla; si tampoco, el punto
     queda «sin converger» y lo decide el equipo;
  3. confirmación: corridas independientes de M_min en escudo x = 0,
     escudo x = 4 m y control x = 0 (mapa con `fieldScale 0`). E tiene que
     pasar D4 en cada una; la que no pasa se repite con el doble y otra
     semilla, hasta 3 rondas (cada ronda es de tamaño fijo, regla 3).
- **Criterio:** P3 aprueba si todos los puntos quedan confirmados en las
  tres configuraciones. El M_min de un punto para la asignación es el mayor
  de las tres. Un punto sin depósitos en la sonda queda «sin depósito»:
  cero depósitos no prueba dosis cero, y lo acota P4 con las colas.
- **Salida:** `p3_resumen.json` con f, c, σ, M_min y la media y σ de cada
  configuración, que usan P4 y P6 para dimensionarse.
- **Supuestos declarados:** solo AM (AF se supone parecido); las corridas
  de exploración y confirmación quedan para el barrido si la configuración
  no cambia (regla 4).
- **Costo:** la sonda lo da por punto. Prueba en la laptop (protón de
  150 MeV, R = 16 m): f = 4.6·10⁻⁴ y una exploración de ~0.4 h en una PC de
  24 hilos.

### P4 — Validación de la grilla de energías por caso

- **Método candidato:** curva de respuesta R(E) por partícula, con
  integración espectral (detalle en `plan_barrido.md`, sección 3). La
  grilla de protones parte de la propuesta híbrida de la Fase 8 para
  SEP_p máx (2 puntos bajo ~65 MeV y 12 entre 65 y 300 MeV), más puntos
  por encima de 300 MeV para SEP_p mín y GCR_H. Los alfas parten de una
  grilla gruesa.
- **Referencia por caso:** muestreo continuo estratificado del espectro de
  cada uno de los 6 casos (no tiene error de discretización).
- **Métrica:** ε = D_curva/D_ref − 1 con IC95, por caso, categoría,
  posición (x=0 y una fuera del eje) y configuración (escudo y control).
- **Criterio:** prueba de equivalencia, IC95 de ε dentro de ±B (D3).
- **Refinamiento:** si un caso falla, se agregan puntos donde el indicador
  de error (grilla N frente a 2N, ponderado por Φ_s) es mayor, y se repite.
  Se prueba también el esquema de interpolación. Si un caso no converge
  con la curva compartida, usa su propia grilla, validada igual (para
  SEP_p máx, la candidata es la propuesta híbrida de 14 bins).
  La grilla refinada se confirma con una referencia independiente, sin
  reutilizar como validación los mismos datos empleados para elegirla.
  Incluir las colas omitidas: cubrir 99.9% del flujo no garantiza cubrir
  99.9% de la dosis. Una referencia estratificada comparte error Monte Carlo
  y error del modelo espectral, aunque evite la cuadratura monoenergética.
- **Criterio adicional, si D8 incluye el perfil temporal de SEP:** la
  misma prueba de equivalencia con los espectros instantáneos más blando y
  más duro del evento, no solo con su espectro integrado. La forma cambia
  durante el evento, y un espectro blando pesa más en las energías bajas,
  donde actúa el corte del escudo.
- **Resultado esperado:** la grilla final y el error de cada uno de los 6
  casos con su IC. Es posible que algún caso necesite más puntos que otros.
- **Bloquea:** la grilla del barrido.

#### Diseño de P4 (2026-11-26, fijado antes de correr)

`tests/p4_grilla/p4_grilla.py` (README en esa carpeta).
- **Comparaciones:** los 6 casos × tres configuraciones (escudo en x = 0 y
  x = 4 m, control en x = 0, las de P3), con E con Q(L) del fantoma AM.
- **Curva:** D_curva = Σ_j w_j R_j, con las funciones base en ln E sobre la
  grilla de la partícula recortada al espectro del caso
  (`posproceso.hat_weights`), y R_j de todas las corridas de P3 en ese
  punto y configuración más las corridas extra de P4.
- **Referencia:** muestreo estratificado del espectro del caso
  (`/gun/energyRangeMeV`, R8) en estratos fijos dentro de la grilla
  (protones: bordes en 65, 100, 200, 500, 2000 y 10000 MeV; helio: 65, 100,
  300, 1000 y 10000 MeV/n), D_ref = Σ_k W_k R̄_k.
- **Métrica:** ε = (D_curva − D_ref)/D0, con D0 la referencia del control
  en x = 0 del caso (la escala de B, como en P1). Las dos estimaciones son
  independientes.
- **Criterio:** IC95 de ε dentro de ±B en las 18 comparaciones; si una
  corrida no pasa D4 en E, esa comparación no concluye. B_SECONDARY se
  reporta y no decide. También tiene que cumplirse que la cota de las colas
  fuera de la grilla (W_abajo·R_1 + W_arriba·2·R_J, sobre D0) quede bajo
  B/4; si no, hay que ampliar la grilla.
- **Primarios:** SE(D_curva) y SE(D_ref) ≤ B/(4√2) de D0 cada uno, así que
  SE(ε) ≤ B/4 (96% de aprobar si la grilla es exacta), por 1.25, con la
  asignación de `plan_barrido.md`, sección 6 (σ y c de P3; en un estrato,
  los peores de sus puntos) y nunca bajo el M_min de P3. El comando `plan`
  da el costo antes de correr; si es demasiado, el equipo puede elegir
  SE(ε) ≤ B/3 (70% de aprobar), pero antes de correr.
- **Refinamiento:** si una comparación falla, se agregan puntos (al final de
  `especies.GRID`) cerca de los que más cambian D_curva al quitarlos (el
  indicador que da `analyze`), y la grilla nueva se confirma con una
  referencia nueva, con otras semillas.

### P5 — Validación de la reducción de varianza

- **Diseño:** en los puntos donde se proponga sesgar la fuente, comparar
  contra ley coseno sin sesgo.
- **Criterio:** prueba de equivalencia (D3) y ganancia de eficiencia
  medida (varianza × costo).
- **Resultado esperado:** ganancia grande a alta energía; a baja energía
  puede no convenir.
- **Bloquea:** usar el sesgo en el barrido. Sin aprobar, se usa ley coseno
  pura.

#### Diseño de P5 (2026-11-27, fijado antes de correr)

`tests/p5_sesgo/p5_sesgo.py` (README en esa carpeta).
- **Sesgo** (`/gun/biasSphere r alfa`, `include/SourceBias.hh`): una
  fracción 1 − α de los primarios apunta, uniforme en ángulo sólido, a una
  esfera de radio r centrada en el fantoma; el resto sigue la ley coseno.
  Cada primario lleva el peso w = p_coseno/p_mezcla ≤ 1/α, y sus
  secundarias lo heredan. La mezcla es positiva donde la ley coseno lo es
  (mezcla defensiva, Hesterberg 1995), así que la estimación es insesgada
  con o sin campo; con la energía cambia solo la eficiencia. Verificado sin
  Geant4 (ctest `source_bias`: fluencia de Cauchy en esferas de prueba en
  el blanco, alrededor y lejos de él, y media de los pesos 1) y en una
  corrida (ctest `event_stats`: herencia de los pesos y malla ponderada).
- **Candidatos:** r = 1 m (contiene a AM y a AF, de semidiagonales 0.94 y
  0.89 m) con α = 0.5 y α = 0.9. Lo que llega desde fuera del cono se
  muestrea con peso 1/α, y la prueba en la laptop (abajo) muestra que no es
  poco (el campo a baja energía, las cascadas a alta), así que no se
  prueba α < 0.5.
- **Puntos, configuraciones y referencia:** los de P3 (`especies.GRID` en
  escudo x = 0, escudo x = 4 m y control x = 0), con E con Q(L) del fantoma
  AM. La referencia de cada uno son todas sus corridas de P3 combinadas
  (ley coseno): P5 no corre ley coseno. Un punto sin referencia que pase D4
  no entra.
- **Pasos:**
  1. sonda de 2000 primarios sesgados por punto, configuración y candidato,
     con la ganancia estimada G = σ_ref²·c_ref/(σ_b²·c_b) (σ por primario,
     c en segundos de núcleo por primario); si G < 2 o la sonda no ve
     depósitos, «no conviene» y no se corre más;
  2. `plan`: M_b = max(1.25·(2σ_b/SE_ref)², 400/f_b), la mitad del SE de
     la referencia; da el costo y el SE esperado de ε̄ antes de correr;
  3. corrida de M_b primarios, con rondas extra del doble y otra semilla
     que se combinan con las anteriores (no se descarta ninguna), hasta que
     E pase D4, 3 rondas como máximo.
- **Cada corrida comprueba sus pesos** (`corrida_v2.weights_ok`): ninguna
  traza con un peso distinto del de su primario, media de los pesos a
  menos de 5 SE de 1, ninguno sobre 1/α y el sesgo anotado en la
  procedencia.
- **Equivalencia, por candidato:** ε = D_b/D_ref − 1 en cada punto y
  configuración (método delta) y su media ε̄ con pesos 1/SE². Aprueba si el
  IC95 de ε̄ queda dentro de ±B (D3) y ninguna comparación supera el z de
  Bonferroni (0.05 repartido entre todas). Una corrida que no pasa D4 no
  entra. Se reporta si SE(ε̄) > B/4 (falta precisión). El sesgo es el mismo
  código en todos los puntos, por eso alcanza una prueba conjunta;
  Bonferroni detecta un desvío grande en un punto aislado.
- **Ganancia:** G con IC95 en escala log, Var(ln G) ≈ VOV_ref + VOV_b.
- **Decisión por punto:** entre los candidatos aprobados, el de mayor G
  mínimo en las tres configuraciones, si el extremo inferior del IC95 de G
  supera 1 en las tres; si no, ley coseno. La fuente es la misma en las
  tres para que escudo y control sigan con los mismos primarios (CRN de
  P6).
- **En el barrido:** en los puntos con sesgo, σ_j y c_j de la asignación
  salen de P5, no de P3.
- **Semillas, solo de P5:** 2026600000 + 20000·(ronda − 1) +
  10000·candidato + 300·punto + 100·configuración + 2·etapa (etapa 0 sonda,
  1 corrida; punto, el índice de P3).
- **Costo:** lo da `plan` después de las sondas. Las sondas son baratas
  salvo a 100 GeV (~1.5 s-núcleo por primario sesgado).
- **Supuestos declarados:** solo AM; el blanco se centra en la caja del
  fantoma; la referencia combina corridas de P3 que siguieron una regla de
  parada (igual que P4).

#### Prueba en la laptop (2026-11-27, exploratoria, no es P5)

GCR_H, R = 16 m, fantoma AM en x = 0, mapa candidato; sesgo con r = 1 m y
α = 0.5 salvo donde se indica; semillas fuera de los bloques de los
pilotos. «Con depósito»: eventos con depósito en E. La mitad de los
primarios sesgados apunta al blanco.

| Energía | Campo | Fuente | Primarios | Con depósito | s-núcleo por primario |
|---|---|---|---|---|---|
| 150 MeV | sí | ley coseno (sonda de P3) | 200 000 | 91 | 0.0046 |
| 150 MeV | sí | sesgada | 500 | 1 | 0.0064 |
| 150 MeV | no | sesgada | 500 | 29 | 0.0054 |
| 1 GeV | sí | sesgada | 2000 | 25 | 0.026 |
| 1 GeV | sí | sesgada, r = 3 m | 2000 | 13 | 0.017 |
| 1 GeV | no | sesgada | 300 | 16 | 0.022 |
| 3 GeV | sí | sesgada | 2000 | 75 | 0.050 |
| 3 GeV | sí | sesgada, r = 3 m | 2000 | 24 | 0.045 |
| 10 GeV | sí | ley coseno | 1000 | 2 | 0.090 |
| 10 GeV | sí | sesgada | 300 | 16 | 0.147 |
| 100 GeV | sí | ley coseno | 600 | 7 | 0.88 |
| 100 GeV | sí | sesgada | 300 | 27 | 1.51 |

- **Sin campo, apuntar funciona a cualquier energía:** deposita ~11% de los
  primarios apuntados.
- **Con el campo de NIAC, apuntar en línea recta solo funciona desde unos
  3 GeV:** a 150 MeV el campo desvía a los protones mucho más que el
  semiángulo del cono (3.6° a 16 m) y casi ninguno de los apuntados llega;
  a 1 GeV llega el 2.5%; desde 3 GeV, 7–18%, como sin campo. Una esfera de
  3 m no mejora a 1–3 GeV.
- **A 100 GeV, con ley coseno, ya deposita el 1.2% de los primarios**,
  unas 25 veces la fracción de 150 MeV (con 7 eventos, una cifra gruesa):
  son cascadas en el casco y las bobinas que alcanzan al fantoma desde
  fuera del cono. Por eso los candidatos no bajan de α = 0.5.
- Son conteos, no varianzas: no dan G. Coincide con lo que esperaba el plan
  (ganancia grande a alta energía, ninguna a baja), ahora con el corte
  medido: el sesgo servirá en la cola de alta energía de GCR, que es la más
  cara por primario, y no en SEP ni en GCR bajo ~1 GeV con el campo
  encendido.

### P6 — Precisión del endpoint escudo frente a control

Equivale a la Fase 10.

- **Diseño:** un caso exigente, escudo y control con la grilla de P4 y los
  M de P3; semillas comunes (CRN) frente a independientes.
- **Métrica:** η, H_η,95 y la correlación entre escudo y control.
- **Criterio:** H_η,95 ≤ δ_η/2 (D2), con D₀ suficientemente separado de
  cero para justificar el método delta. Confirmar los casos primarios;
  un solo caso exploratorio no acredita todos los espectros/posiciones.
- **Resultado esperado:** saber si los M de P3 alcanzan para η y si CRN
  reduce la varianza.
- **Bloquea:** los M finales del barrido.

#### Diseño de P6 (2026-11-26, fijado antes de correr)

`tests/p6_eta/p6_eta.py` (README en esa carpeta).
- **Casos:** GCR_He mínimo (η chico, colas pesadas con Q(L)) y SEP_p máximo
  (η grande, con la dosis cerca del corte del casco), en x = 0, con los dos
  sexos: E = (E_AM + E_AF)/2.
- **Grilla:** la final de P4 (mientras tanto, la candidata), recortada al
  espectro del caso.
- **Primarios por punto:** la asignación de `plan_barrido.md`, sección 6,
  para un caso: M_j ∝ w_j·s_j/√c_j con s_j² = σ1_j² + r²·σ0_j² (σ y c de
  P3; r = D1/D0), escalada para que el IC95 de η tenga semiancho δ_η/2 con
  los dos sexos sin contar la covarianza de CRN (conservador), por 1.25 y
  nunca bajo el M_min de P3. Los puntos «sin depósito» de P3 entran con
  R = 0.
- **Corridas:** por caso, sexo y punto, escudo y control con la misma
  semilla (CRN) y otro control con otra semilla; se pueden partir entre PCs
  con la misma semilla por parte en escudo y control CRN.
- **Criterio:** con CRN, el IC de Fieller de η acotado y con semiancho
  ≤ δ_η/2 en los dos casos, y todas las corridas pasan D4 en E. Se reportan
  el η sin CRN, la correlación escudo-control y cuánto reduce la varianza
  la CRN (se espera mucho más en GCR, donde D1 ≈ D0).
- **Si falla:** la asignación del barrido se reescala con las σ medidas, y
  se confirma con corridas nuevas de tamaño fijo, no extendiendo estas.

### P7 — Simulación en dos etapas (propuesta, 2026-10-31)

Idea del equipo para correr los dos fantomas (D5) sin duplicar todo:
simular una vez lo costoso y reusarlo con cualquier fantoma. Es la técnica
de fuente de superficie o espacio de fases (en MCNP, SSW/SSR; en
radioterapia, los archivos de espacio de fases).

- **Superficie de registro:** entre el casco y las bobinas, por ejemplo un
  cilindro de 5.5 m de radio y ±5.5 m en z (las bobinas empiezan a
  5.67 m del eje).
  - No una esfera de 2 m alrededor del fantoma: en las posiciones cerca
    del casco (x = 4 m) se saldría del hábitat, y obligaría a una etapa 1
    por posición.
  - Afuera del casco y no sobre él, para que la etapa 2 incluya el campo
    junto al casco (0.3–0.4 T): las cargas lentas que salen del casco
    giran y vuelven a entrar en centímetros.
- **Etapa 1**, una por configuración (escudo o control × especie ×
  energía): geometría completa sin fantoma. Cada partícula que cruza la
  superficie hacia adentro se guarda (tipo, energía, posición, dirección,
  tiempo, peso y `event_id` del primario) y se mata. También se guarda N,
  el total de primarios.
- **Etapa 2**, por fantoma y posición: lo que hay dentro de la superficie
  (aire, casco, fantoma y el mapa de campo).
  - Cada evento reproduce todas las partículas de un mismo `event_id`, y
    los eventos vacíos también cuentan en N. Así S1, S2 y el SE por evento
    siguen siendo válidos, porque las partículas de una misma cascada
    están correlacionadas.
  - Cada evento de la etapa 1 se usa una sola vez por fantoma, sin
    reciclar, para no subestimar la varianza.
  - CRN: la misma semilla por `event_id` en escudo y control.
- **Qué se pierde:** lo que el fantoma manda hacia afuera de la superficie
  y vuelve a entrar (por ejemplo, retrodispersado en las bobinas). Se
  espera pequeño, pero hay que medirlo.
- **Validación (criterio fijado antes):** comparar una etapa con dos
  etapas, escudo y control, en SEP_p 150 MeV, GCR_H 1 GeV y GCR_He
  1 GeV/n. Aprueba si el IC95 de la diferencia de dosis por categoría cae
  dentro de ±B (D3).
- **Ganancia:** la etapa 1 (campo, bobinas, casco y esfera de 14–18 m) se
  paga una vez para los dos sexos y las 5 posiciones, y queda disponible
  para cualquier fantoma futuro. La etapa 2 (el fantoma) se paga igual
  por cada caso. Cuánto se ahorra depende de cuál de las dos etapas domina
  el costo, y eso lo mide la validación.
- **Relación con P5 (2026-11-27):** con el campo, el sesgo de la fuente
  solo ahorra desde unos 3 GeV (prueba en la laptop, P5). Por debajo, el
  ahorro posible es el de P7. Las dos técnicas se combinan: la etapa 1 ya
  guarda el peso de cada partícula.
- **Costo y trabajo:**
  - el almacenamiento (decenas a cientos de GB en todo el barrido) se mide
    en la primera corrida;
  - en Geant4 falta el registro en la superficie, un generador que lea el
    archivo agrupado por evento y la geometría de la etapa 2;
  - requiere decisión del equipo.

## Dependencias

```
D1–D9 + scorer nuevo
   ├─ P0 (normalización, sin campo)
   ├─ P1 (dominio y radio) ─┬─ P3 (costo y convergencia) ─┬─ P6 (η)
   │   └─ mapa final (BS)   │   P4 (energías) ────────────┤
   │      (lab., 32 GB/PC)  │   P5 (sesgo) ────────────────┘
   └─ P2 (estimador, sin campo) ─┘
```

P4 y P5 usan las corridas de P3: P4, como puntos de su curva; P5, como
referencia con ley coseno.

**Camino crítico:** P1 (desde el paso 0, geometría de NIAC) → mapa Elmer
final → P3/P4/P5 → P6. Lo que no usa
el campo (P0, P2, scorer, tests) se adelanta en paralelo, pero ninguna
corrida con campo hecha antes del mapa final es reutilizable.

## Condición para empezar el barrido

- [ ] D1–D7 y D8 si aplica decididas y registradas antes de los pilotos afectados.
- [x] Geometría de bobinas de NIAC (disposición y masa, D9; hallazgos A4 y
      B9) generada, verificada y versionada en `field/production/`
      (2026-10-31).
- [ ] Mapa de campo final (Biot-Savart volumétrico validado con Elmer,
      dominio de P1) generado, versionado en
      `field/production/` con su manifiesto y hash, y cargado en Geant4 sin
      truncamiento dentro de la esfera fuente ni del `MagnetEnvelope`.
      Candidato ±30 m generado y verificado, también en binario (`.bmap`).
      Paso 2 cerrado con la caja de Elmer calculada (2026-11-03), si el
      equipo acepta esa lectura; falta correr el paso 3 con la lista nueva.
- [ ] Lista de física de producción confirmada con P0b.
- [ ] Scorer nuevo y coordinator con procedencia, con tests.
- [ ] P0–P4 y P6 aprobados; P5 aprobado solo si se usará sesgo (si no,
      registrar «no aplica» y usar ley coseno sin sesgo).
- [ ] Parámetros pendientes de `plan_barrido.md` (sección 9) completos.

La implementación/despliegue del nuevo protocolo del coordinator y la imagen
Docker quedan para una etapa posterior; su ausencia no impide pilotos locales.
Los scripts históricos de Fases 7–10 no implementan todavía estos gates P0–P6.

Referencias de esta revisión: [ICRP 116](https://www.icrp.org/publication.asp?id=icrp+publication+116)
(coeficientes y rangos de protones/helio) y
[NIST: incertidumbre de la desviación estándar](https://www.itl.nist.gov/div898/handbook/prc/section2/prc231.htm)
(la comparación entre semillas también tiene incertidumbre; la fórmula χ²
requiere normalidad).
