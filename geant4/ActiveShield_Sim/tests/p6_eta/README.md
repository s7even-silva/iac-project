# P6: precisión de η con CRN (preparado, sin correr)

`p6_eta.py` mide el IC95 de η = 1 − D1/D0 para la dosis equivalente
efectiva E con Q(L) de los dos sexos, en GCR_He mínimo y SEP_p máximo en
x = 0, con números aleatorios comunes (escudo y control con la misma
semilla) y sin ellos. Diseño y criterio en `docs/bitacora/plan_piloto.md`
(P6), fijados el 2026-11-26 antes de correr.

```bash
cd geant4/ActiveShield_Sim
# 1. Plan: primarios por punto desde P3 (y la grilla final de P4, si la hay).
python3 tests/p6_eta/p6_eta.py plan --out-dir DIR --p3 P3/p3_resumen.json [--grid grilla.json]
# 2. Corridas por caso y sexo; cada una se puede partir entre PCs.
python3 tests/p6_eta/p6_eta.py run --out-dir DIR --field-map $MAPA --case GCR_He_min --sex male \
    [--points 1000 3000] [--parts 4 --part 1]
# 3. Analizar.
python3 tests/p6_eta/p6_eta.py analyze --out-dir DIR
```

Cada punto corre tres veces: escudo, control con la misma semilla (CRN) y
control con otra (independiente); los eventos se alinean por (parte,
`event_id`). `analyze` escribe `p6_resumen.json`. Desde el 2026-11-29, `analyze` revisa antes la procedencia de las corridas (T9, `scripts/procedencia.py`: un solo código de simulación, sin binarios sucios ni corridas repetidas).

`test_p6_analisis.py` comprueba el análisis con corridas sintéticas.
