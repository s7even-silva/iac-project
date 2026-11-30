# Checklist: extraer espectros reales (OLTARIS: BON2020 + Historical SPE)

> **Nota (2026-10-01, v2):** copiado de `geant4/GCR_SEP_Sim/` al sacar ese
> piloto de `main`. Los seis CSV de `data/sources/oltaris/` son idénticos a
> los de v1 y son los que usa `ActiveShield_Sim` (CMake los copia a
> `build/data/`). Las menciones a `gcrsim`, `select_spectrum_source.py`,
> `spenvis/`, `run_sweep.py` y `RunAction.cc` describen el piloto v1, que
> está en el tag [`v1-archivo`](https://github.com/s7even-silva/iac-project/tree/v1-archivo/geant4/GCR_SEP_Sim).
> En la v2 la normalización la hace `scripts/aggregate_organ_doses.py`.

Guía para no tener que volver a correr las herramientas por falta de un dato. Guarda todo en `geant4/ActiveShield_Sim/data/sources/oltaris/raw_exports/` (crear la carpeta si no existe) antes de reformatear a CSV.

**Cambio de plan (2026-09-08):** se aprobó el acceso a OLTARIS. Reemplaza el plan intermedio con SPENVIS (ISO-15390 para GCR, ESP-PSYCHIC para SEP) — `data/sources/spenvis/` se conserva como plan B, no se borra. Modelos activos ahora: **Badhwar-O'Neill 2020** para GCR, **evento histórico** para SEP (no el modelo probabilístico ESP-PSYCHIC). Ver la carpeta [`data/sources/oltaris/README.md`](../data/sources/oltaris/README.md) para el detalle técnico de cómo activar esta fuente una vez llena.

**Por qué importa anotar todo esto:** vamos a necesitar los mismos datos más adelante para (a) calcular los pesos por bin de energía (`W[s,i]`, ver `ActiveShield_Sim/docs/modelo_realista.md`), (b) la normalización a dosis absoluta en `RunAction.cc`, y (c) la sección de Métodos del artículo — si falta una unidad o un supuesto, hay que volver a entrar a la herramienta.

Herramienta: https://oltaris.larc.nasa.gov/

**Nota sobre el formato ahora que se decidió simular por bins (no muestreo continuo):** pide la tabla **lo más granular posible** (muchos puntos de energía), no una curva suavizada — se va a integrar numéricamente sobre los bordes de bin que se definan después, y cuantos más puntos tenga la tabla original, más precisa sale esa integración.

**⚠️ Cambio de prioridad (2026-09-08): por ahora solo exportar los casos de dosis más alta por especie.** Se prioriza simular primero las condiciones más severas — **GCR en mínimo solar** (ahí el flujo GCR es más alto, ver README.md) y **SEP en el evento máximo (Oct 1989)** — en vez de los 4 casos completos. Eso significa exportar **3 archivos, no 6**: H-mínimo y He-mínimo de GCR, y proton-Oct1989 de SEP. Las secciones de **GCR máximo** y **SEP mínimo (Feb 1956)** quedan marcadas como "diferido" más abajo — se completan después si hay tiempo, no se necesitan para la primera corrida de producción.

---

## Parte 1 — GCR (Environment Definition: GCR, Free Space 1AU)

**✅ Ambas fases completadas** — mínimo (2026-09-08) y máximo (2026-09-10, con la limitación de fecha de BON2020 anotada más abajo).

**✅ Mínimo completado (2026-09-08).** Verificado parseando los `.dat` crudos (el
export siempre trae la plantilla genérica de 59 especies, pero el dato real
de la corrida cae en el índice = Z del ion pedido con "Select Specific Ion"
— confirmado con captura de pantalla del selector "Select Nucleus [Z]"):

> **Corrección (2026-11-30):** la regla «índice = Z» no es general. En el
> export completo de Li (Z = 3) el dato está en el bloque 7, cuya etiqueta
> es «Li7»: OLTARIS pone el espectro en el bloque del isótopo, con su
> etiqueta correcta. Para H coincide (bloque 1, «proton»). Para He, la nota
> de abajo dice bloque 2 («deuteron»); lo esperable sería «alpha» (bloque
> 5). Los `.dat` completos de H y He no se guardaron, así que no se puede
> revisar. El He del CSV es físicamente plausible como alfa: a 1 GeV/n, el
> flujo de He es 0.09 veces el de H (el de deuterio sería unas 0.03 veces).
> **Confirmado (2026-11-30):** en el export nuevo, el He está en el bloque
> «alpha», y `gcr_alpha_solarmin.csv` coincide cifra por cifra con él (y
> `gcr_proton_solarmin.csv` con «proton»). La nota de abajo sobre el
> bloque 2 estaba mal; los datos siempre fueron los del alfa.

- [x] GCR Model: **Badhwar-O'Neill 2020**.
- [x] **"Select Specific Ion"** marcado — una corrida para **H** (Z=1, dato real en índice 1 "proton") y otra para **He** (Z=2, dato real en índice 2 — la plantilla lo etiqueta "deuteron" pero es Helio real, ver nota de índice-por-Z arriba).
- [x] Defined by: **Date** (no "Historical Solar Min/Max").
- [x] Fecha para **mínimo solar**: **31/12/2019 – 01/01/2020**.
- [x] **"Mission duration in days" = 1**. Resuelto: no cambia este export — el `.dat` de He con duración 1 día salió idéntico, cifra por cifra, al export anterior con otra duración. Consistente con que la unidad ya es un *flujo por día* (no una fluencia acumulada de la misión) — el campo probablemente solo afecta outputs de dosis/fluencia acumulada que no usamos aquí.
- [x] **"Save external differential flux for space environment?" = Sí**.
- [x] Pantalla de Geometry/Response Functions: sin marcar ninguna Response Function, geometría mínima para dejar correr.
- [x] Cantidad exportada: **flujo diferencial** (`Boundary Flux`, no integral).
- [x] **Unidades**: `particles/((EU*-day-cm2))`, EU* = MeV/amu (H y He no son fotón/electrón/positrón).
- [x] Rango de energía exportado: **1.000000E-02 a 1.000000E+06 MeV/amu**, 125 puntos.
- [x] Archivos reformateados en `data/sources/oltaris/`:
  - `gcr_proton_solarmin.csv`
  - `gcr_alpha_solarmin.csv`
  - Crudos (con nota de dónde está el detalle completo) en `data/sources/oltaris/raw_exports/oltaris_BON2020_{H,He}_solarmin_raw.txt`.
- [x] Captura de pantalla de la configuración (resumen de proyecto de OLTARIS, más confiable que la pantalla de input porque es lo que OLTARIS registró como corrido). Transcrito aquí para no depender de la imagen:
  - Proyecto H: `GCR, Free Space 1AU · GCR Model: BO-20 · Dates: December 31, 2019 to January 1, 2020 · Mission Duration: 1.0 days · Specific ion: Hydrogen [Z=1] · Geometry: zero sphere (42 rays, density-based) · Responses: none`.
  - Proyecto He: idéntico al de H salvo `Specific ion: Helium [Z=2]`.

**✅ GCR máximo solar completado (2026-09-10), con una salvedad importante de fecha.**

Al intentar usar la fecha originalmente planeada (enero 2024–julio 2025), **BON2020 en OLTARIS no la acepta — el usuario confirmó que el modelo "solo valida hasta enero del 2023"**. Se usó entonces la fecha más tardía disponible dentro de ese límite: **14–15 de enero de 2023**. Esto **no es el pico real del ciclo 25** (que según NOAA/SWPC ocurrió más tarde, hacia 2024-2025) — es la mejor aproximación al máximo solar que la herramienta permite exportar con BON2020. Dejar esto explícito en Métodos: la fecha se eligió por limitación de la herramienta, no porque sea el máximo real.

Los dos archivos llegaron con el campo "Job Name" mal etiquetado como "H_min"/"He_min" (residuo de una corrida de mínimo anterior, no se actualizó antes de correr) — el contenido real sí corresponde a enero 2023, verificado dos veces: (a) el usuario confirmó explícitamente la fecha usada, y (b) el flujo GCR resultante es ~2× más bajo que el de mínimo solar (dic-2019), consistente con que enero-2023 tiene más actividad solar que el mínimo real (el flujo GCR es inversamente proporcional a la actividad solar).

- [x] Mismos pasos que el mínimo (modelo, "Select Specific Ion" H y He por separado, "Defined by: Date", duración 1 día, toggle "Sí").
- [x] Fecha: **14–15/01/2023** (límite de BON2020 en OLTARIS, no el pico real del ciclo).
- [x] Verificado índice=Z en ambos (H→índice 1, He→índice 2), mismo método que el mínimo.
- [x] Archivos reformateados en `data/sources/oltaris/gcr_proton_solarmax.csv` / `gcr_alpha_solarmax.csv`; crudos (recortados, con nota de la limitación de fecha) en `raw_exports/oltaris_BON2020_{H,He}_solarmax_raw.txt`.

---

## Parte 2 — SEP (Environment Definition: SPE, Free Space 1AU)

**Prioridad ahora: solo el evento máximo (Oct 1989)** — es el caso de mayor dosis, ver README.md. El evento mínimo (Feb 1956) queda diferido, ver nota al final de esta parte.

**A diferencia de GCR, aquí no hay un selector "max/min" simétrico** — OLTARIS ofrece un catálogo de eventos históricos puntuales bajo "Historical SPE", cada uno seleccionable con checkbox + factor de multiplicación (dejar en 1.0). Máximo y mínimo son **dos eventos distintos**, no el mismo evento con distinta fase:

| Fase | Evento elegido | Por qué |
|---|---|---|
| **Máximo (prioridad ahora)** | **Octubre 1989** (checkbox "Oct 1989") | Peor caso estándar en el rango 5-100 MeV (el mismo que usa CREME-96 como referencia); ~4-19×10⁹ p/cm² >30 MeV según la fuente. |
| **Mínimo (diferido)** | **Febrero 1956, ajuste LaRC** (checkbox "Feb 1956 (LaRC)") | El más pequeño de los eventos catalogados en OLTARIS con dato comparable, ~1×10⁹ p/cm² >30 MeV — 5 a 20 veces menor que los demás. Se descartó usar "sin evento" para el mínimo: da dosis ≈0 y anula la comparación de efectividad del campo magnético para ese cuarto de la matriz de escenarios (campo×posición no tendría nada que atenuar). |

Notas sobre la elección:
- Marcar **un solo evento por corrida** (no combinar varios checkboxes) — más simple de citar en Métodos.
- Hay dos ajustes distintos para Feb 1956 (Webber y LaRC) — se eligió **LaRC**, anotarlo así en Métodos.
- Carrington 1859 (las dos opciones "hard fit"/"soft fit") es el evento más grande de la lista, pero es una reconstrucción por proxies (no medido directamente) — no se usa aquí, se dejó como referencia de extremo superior si en algún momento se quiere una tercera comparación.

### ⚠️ Paso crítico, fácil de pasar por alto

En la pantalla **"Environment Definition: SPE, Free Space 1AU"**, el campo **"Save external differential flux for space environment?" está en "No" por defecto — cambiarlo a "Sí".** Ese toggle es lo que exporta el **espectro incidente crudo** que necesitamos.

**No usar** el checkbox "Differential Flux/Fluence" de la siguiente pantalla ("Geometry" / "Response Functions") como fuente del CSV — ese es el flujo **después** de atravesar el blindaje slab/esfera que se configure ahí mismo en OLTARIS. Usarlo aplicaría blindaje dos veces (una vez en OLTARIS, otra en nuestro propio Geant4). En esa pantalla no hace falta marcar nada en particular — cualquier geometría mínima (ej. Slab) alcanza para que el sistema deje correr y exportar.

**✅ Completado (2026-09-08).**

- [x] Corrida **"SEP máximo"** (Oct 1989): "Save external differential flux" = **Sí**. Exportado.
- [x] Especie exportada: **protón** confirmado — es la única con datos reales (índice 1 del `.dat`); neutron/deuteron/triton/helion/alpha vienen todos en `1e-20` (sin dato).
- [x] **Unidades**: `Boundary Fluence`, `particles/((EU*-cm2))`, EU*=MeV (protón) — es una **fluencia** de evento puntual, no un flujo por tiempo (consistente con la fórmula de dosis SEP sin factor de tiempo).
- [x] Rango de energía exportado: **1.000000E-02 a 2.500000E+03 MeV**, 100 puntos.
- [x] Archivo reformateado en `data/sources/oltaris/sep_proton_solarmax.csv`; crudo (con nota de dónde está el detalle completo) en `data/sources/oltaris/raw_exports/oltaris_SPE_oct1989_proton_raw.txt`.
- [x] Captura de pantalla de la configuración (resumen de proyecto de OLTARIS). Transcrito: `SPE, Free Space 1AU · SPE: Oct 1989 multiplier=1.0 · Geometry: zero sphere (42 rays, density-based) · Responses: none` (Proyecto "SEP_max_1989").

**✅ SEP mínimo completado (2026-09-10).**

- [x] Corrida **"SEP mínimo"** (Feb 1956, ajuste LaRC): "Save external differential flux" = **Sí**.
- [x] Especie exportada: **protón** confirmado — mismo patrón que Oct 1989 (índice 1 real, el resto en `1e-20`).
- [x] **Unidades**: idénticas a Oct 1989 (`Boundary Fluence`, `particles/((EU*-cm2))`, EU*=MeV).
- [x] Rango de energía: **1.000000E-02 a 2.500000E+03 MeV**, 100 puntos (mismo arreglo que Oct 1989).
- [x] Pico de fluencia ~1400× menor que Oct 1989 — consistente con ser el evento más pequeño de los catalogados con dato comparable (ver comparación en Parte 2 arriba).
- [x] Archivo reformateado en `data/sources/oltaris/sep_proton_solarmin.csv`; crudo en `raw_exports/oltaris_SPE_feb1956_LaRC_proton_raw.txt`.

Con un evento histórico puntual, la interpretación de dosis sigue siendo **dosis aguda de un evento**, sin factor de tiempo — consistente con la fórmula ya anotada en `AGENTS.md`: `dosis_Gy_del_evento = dosis_sim × (fluencia_evento × área_fuente) / N`.

---

## Al terminar (estado: 6 de 6 archivos listos — completo)

**✅ Los 6 archivos ya están reformateados y en el repo:**
`gcr_proton_solarmin.csv`, `gcr_alpha_solarmin.csv` (2026-09-08, fecha
31/12/2019-01/01/2020), `gcr_proton_solarmax.csv`, `gcr_alpha_solarmax.csv`
(2026-09-10, fecha 14-15/01/2023 por el límite de BON2020 — ver nota en
Parte 1), `sep_proton_solarmax.csv` (2026-09-08, Oct 1989),
`sep_proton_solarmin.csv` (2026-09-10, Feb 1956 LaRC). Crudos correspondientes
en `raw_exports/`. Activado y probado con `gcrsim` (piloto de cada una de las
4 combinaciones modelo×fase, sin errores, dosis físicamente coherentes: GCR
más alto en mínimo que en máximo, SEP más alto en Oct1989 que en Feb1956).

Pendiente aún:

1. ~~Reformateo de los exports crudos a CSV~~ — hecho, 6/6.
2. El cálculo de los pesos por bin (`W[s,i]`) a partir de estos espectros, una vez que se fijen los bordes de bin (puntos 6-7 de la lista de pendientes) — esto es para el pipeline por bins de `ActiveShield_Sim`; `GCR_SEP_Sim` (el piloto) ya usa estos espectros por muestreo continuo, sin bins.
3. ~~La normalización a dosis absoluta en `RunAction.cc`~~ — implementada en `GCR_SEP_Sim` (2026-09-09), ver `AGENTS.md` sección "Dosis absoluta".
4. El párrafo de Métodos describiendo exactamente qué modelo (BON2020, fechas de mínimo y máximo solar — incluyendo la limitación de BON2020 para el máximo; eventos Oct 1989/Feb 1956 de SEP), y qué unidades se usaron.
5. ~~Capturas de pantalla de la configuración de OLTARIS~~ — hecho.
6. ~~Decidir si correr solo el subconjunto prioritario o el barrido completo~~ — ya no aplica: con los 6 archivos reales, `select_spectrum_source.py oltaris` (sin `--only`) y `run_sweep.py` sin `--priority-only` corren el barrido completo de 140 combinaciones. `--priority-only` sigue disponible si por tiempo de cómputo se prefiere correr solo los 2 casos de mayor dosis primero.

---

## Iones de Z = 3 a 28 (tarea 3 de la hoja de ruta; hecha el 2026-11-30)

Para saber cuánto pesan los iones pesados en la dosis
(`docs/bitacora/hoja_de_ruta.md`, tarea 3) faltan sus espectros de BON2020.
El resto está listo: los coeficientes de DDCC, el plegado
(`scripts/peso_iones.py`) y el conversor de los exports
(`scripts/oltaris_a_csv.py`).

**Qué exportar:** lo mismo que para H y He (Parte 1), un proyecto por Z con
«Select Specific Ion»:
- GCR Model: Badhwar-O'Neill 2020; Free Space 1AU; Defined by: Date.
- **Mínimo solar primero:** 31/12/2019 – 01/01/2020 (la fase de dosis más
  alta). El máximo (14–15/01/2023) se puede dejar para después: el
  resultado de la tarea sale por fase.
- Mission duration: 1 día; «Save external differential flux» = Sí;
  geometría «Thk Distrib», «zero sphere», como antes.
- Response Functions: solo **Dose Equivalent** con factor de calidad
  **ICRP 60** (2026-11-30): da la dosis equivalente con Q(L) en un punto de
  tejido sin cuerpo (HZETRN), un control independiente del orden de los Z.
  No es comparable en valor absoluto con lo nuestro (promedio en órganos,
  con el cuerpo). Las demás, sin marcar.
- Nombre del proyecto con su Z (`bon2020_z3_min` …), para no repetir la
  confusión del «Job Name» de H y He.
- Z = 3 (Li) a 28 (Ni): 26 exports por fase, más H y He de nuevo con la
  dosis equivalente marcada (el total de la dosis puntual y la confirmación
  del bloque de He, arriba).

**Cómo guardarlos:**
1. El Boundary Flux (`hi_flux.dat`, completo, sin recortar) en
   `data/sources/oltaris/raw_exports/oltaris_BON2020_Z<Z>_solar<fase>_raw.txt`,
   y el zip de todas las tablas (dosis equivalente frente a la profundidad
   en aluminio, total y por partícula) en
   `raw_exports/oltaris_BON2020_Z<Z>_solar<fase>_tablas.zip`. Z sin ceros
   a la izquierda (`Z3`, `Z26`), como los CSV.
2. Convertirlo, desde `geant4/ActiveShield_Sim`:

   ```bash
   python3 scripts/oltaris_a_csv.py data/sources/oltaris/raw_exports/oltaris_BON2020_Z26_solarmin_raw.txt \
       --z 26 --fase min > data/sources/oltaris/gcr_Z26_solarmin.csv
   ```

   El conversor exige un solo bloque con datos, de un isótopo de ese Z (con
   Li: el bloque 7, «Li7»), y anota el isótopo en el CSV. Si el export trae
   varios, los lista y no escribe nada: pasa si se exportó sin «Select
   Specific Ion».

   **Hecho para el mínimo solar (2026-11-30).** El usuario exportó cada ion
por separado (Z = 1–22 y 24–27; OLTARIS no ofrece V, Z = 23) y uno con
todos los iones juntos (sin «Select Specific Ion»). Los individuales
coinciden cifra por cifra con los bloques del export de todos, así que
los CSV `gcr_Z<Z>_solarmin.csv` (Z = 3–28) salen de ese único export, con
`--todos`, y en el repo se guarda solo él (más el de Li, el primero):

   ```bash
   for z in $(seq 3 28); do python3 scripts/oltaris_a_csv.py \
       data/sources/oltaris/raw_exports/oltaris_BON2020_todos_solarmin_raw.txt --todos --z $z --fase min \
       > data/sources/oltaris/gcr_Z${z}_solarmin.csv; done
   ```

   El export de todos usa un isótopo por Z (V49, Ni58, ...), a veces otro
   que el de DDCC y el generador (V51, Ni59); como la energía es por
   nucleón, no cambia el espectro. Resultado en `docs/bitacora/hoja_de_ruta.md`,
   «Peso de los iones (tarea 3)». **Máximo solar (2026-11-30):** un solo
   export de todos los iones (14–15/01/2023), convertido igual con
   `--fase max` a `gcr_Z<Z>_solarmax.csv`; sus H y He coinciden con los CSV
   de H y He del máximo.
3. `python3 scripts/peso_iones.py` da la tabla por Z y la fracción de Z = 3–28
   en la dosis equivalente efectiva con Q(L), y avisa qué Z faltan.

Con los CSV en `data/sources/oltaris/` (y `cmake` vuelto a correr, que los
copia a `build/data/`), el generador también puede muestrear esos espectros
(`/gun/species GCR_Fe` sin energía fija).
