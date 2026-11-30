# Verificación de la fuente, la normalización y la malla (2026-09-30 / 10-01)

Pruebas que respaldan las correcciones de la auditoría
(`docs/bitacora/auditoria_2026-09-30.md`) y la sección "Verificaciones ya
hechas" de `docs/bitacora/plan_piloto.md`. Requieren el binario compilado
con `/gun/angularDistribution`.

Los macros se corren desde un directorio de build que tenga `ICRPdata/` y
`data/` (por ejemplo `build/`, o una carpeta con enlaces simbólicos a
ellos), porque `ICRP110.out` y los volcados se escriben en el directorio
actual y se sobrescriben entre corridas.

| Archivo | Qué hace | Resultado obtenido |
|---|---|---|
| `test_t2_t3_t10.py` (ctest `source_normalization`, 2026-11-27) | Tests automáticos T2, T3 y T10 de `plan_barrido.md`, en una nave chica sin campo (~2 min con 4 hilos): cruces de geantinos en cubos de 50 cm en el centro y en x = 1 m frente a N/(πR²); dosis de cuerpo entero en x = 1 m frente a x = 0 (protones de 90–110 MeV, mismas semillas); mismos primarios por event_id y la misma corrida con 2 hilos idéntica evento por evento. | Cruces/esperado 1.008 ± 0.006 y 1.001 ± 0.006; dosis x = 1 m / x = 0 = 0.960 ± 0.023 (con otras semillas, 0.979 ± 0.024: sin efecto de la posición a este nivel). Desde el 2026-11-29 revisa también la procedencia de las 4 corridas con `procedencia.check_runs` (T9 sobre salida real). |
| `test_iones.py` (ctest `ion_source`, 2026-11-29) | Fuente de iones del GCR en la misma nave chica (~45 s): Fe56 con 1 GeV/n fijo (300 primarios), con un estrato de 900–1100 MeV/n sobre un espectro de prueba, y sin energía fija ni su espectro (quitado de una copia de `data/`). | Todos los primarios con depósito tienen 56 GeV y hay depósito de iones de Z > 2 primarios; el estrato queda en [900, 1100] MeV/n; sin espectro aborta con `NoSpectrum`. |
| `montecarlo_fuente.py` | Replica en Python el algoritmo de `SampleIsotropicPosition()` (ley coseno y radial) y mide la fluencia en esferas de 30 cm, 4·10⁶ primarios. No usa Geant4. | Ley coseno: 0.990, 1.014, 1.025 y 1.000 de N/(πR²) en x = 0, 1, 2 y 4 m. Radial: 803, 24.6, 6.1 y 1.5. |
| `normalizacion_caja.mac` + `comparar_normalizacion.py` | Protones de 1778 MeV, sin casco (0.001 cm), sin bobinas ni campo, 10⁶ primarios. Cruces y traza en una caja de 50 cm en x=1.5 m, filtro 1000–1800 MeV. | Cruces/esperado = 1.010 ± 0.020; traza/esperada = 1.019 (~5 min con 7 hilos). |
| `dosis_fantoma_desnudo.mac` + `comparar_dosis_analitica.py` | Misma configuración, 4·10⁴ primarios; dosis de cuerpo entero frente a Φ·S/ρ (Bethe). Pasar N como segundo argumento. | 1.83 veces la pura ionización. La corrida de 10⁶ de la fila anterior da 1.72. |
| `comparacion_mallas_y_mapas.py`, `correr_comparacion.sh`, `analizar_comparacion.py` | T1: malla de scoring (x=0 frente a x=1 m, sin campo, 1778 MeV, 30k). T2: dosis con el mapa Biot-Savart frente a Elmer (562 MeV, x=0, 3 semillas por mapa, ley coseno; control con apuntado radial). Salidas en `build/verificacion_fuente/`. | T1: 0.91. T2: Biot-Savart/Elmer = 0.93 ± 0.08 (ley coseno) y 1.03 (radial). ~1 h 10 min en total. |

Nota: hasta el 2026-10-01 `ICRP110UserScoreWriter` dividía por `joule`
cualquier magnitud que volcaba, y `comparar_normalizacion.py` multiplicaba
por 6.2415e12. Desde el arreglo T5, las magnitudes que no son depósito de
energía se vuelcan en su propia unidad (mm, cuentas) y el script las lee tal
cual. Los resultados de la tabla se obtuvieron antes del cambio.

Uso:

```bash
cd geant4/ActiveShield_Sim/build
./ICRP110phantoms ../tests/verificacion_fuente/normalizacion_caja.mac
python3 ../tests/verificacion_fuente/comparar_normalizacion.py
./ICRP110phantoms ../tests/verificacion_fuente/dosis_fantoma_desnudo.mac
cd .. && python3 tests/verificacion_fuente/comparar_dosis_analitica.py build/ICRP110.out 40000
python3 tests/verificacion_fuente/montecarlo_fuente.py
bash tests/verificacion_fuente/correr_comparacion.sh && python3 tests/verificacion_fuente/analizar_comparacion.py
```
