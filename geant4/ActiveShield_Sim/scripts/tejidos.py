"""Tejidos de la dosis efectiva (ICRP 103) en los fantomas de ICRP 110, y los
pesos por órgano de la categoría lineal que da E en cada evento
(docs/bitacora/plan_barrido.md, sección 4).

Cada tejido T recibe la energía de sus órganos con un peso c_o, y su dosis es
H_T = Σ c_o e_o / Σ c_o m_o. La dosis efectiva es lineal en la energía de
cada órgano:

    E = Σ_T w_T H_T = Σ_o k_o e_o,   k_o = Σ_T w_T c_{T,o} / m_T,

con los restantes como media aritmética de sus 13 tejidos. Por eso E puede
ser una categoría más del scorer por evento (pesos k_o, en 1/kg): su SE sale
del total por evento, con las correlaciones entre órganos de una misma
cascada incluidas. Con las columnas _Q del scorer, E es la dosis equivalente
efectiva con Q(L) (ICRP 123); para ambos sexos, E = (E_AM + E_AF)/2 se arma
en el post-proceso.

Definiciones (nombres de tejido de ICRP 116):
- médula roja: esponjosas pesadas con la fracción de médula activa de cada
  hueso (*_spongiosa.dat), como el resto del proyecto;
- superficie ósea (Endost-BS): dosis media en esponjosas y cavidades
  medulares, pesada por masa (aproximación declarada; w_T = 0.01);
- colon: paredes del colon derecho, izquierdo y rectosigmoide (con el recto),
  como en P0; pulmones: tejido y sangre, como en P0;
- mama: tejido adiposo y glandular, el blanco «Breast» = Breast-a + Breast-g
  de ICRP 110 (Tabla 4.2 de ICRP 116, de donde salen su E y sus coeficientes),
  como en P0 (corregido el 2026-11-29; antes solo el glandular);
- gónadas: testículos (AM) u ovarios (AF); entre los restantes, próstata (AM)
  o útero (AF).
"""
W_T = {"R-marrow": 0.12, "Colon": 0.12, "Lungs": 0.12, "St-wall": 0.12, "Breast": 0.12, "Remainder": 0.12,
       "Gonads": 0.08, "UB-wall": 0.04, "Oesophagus": 0.04, "Liver": 0.04, "Thyroid": 0.04,
       "Endost-BS": 0.01, "Brain": 0.01, "S-glands": 0.01, "Skin": 0.01}
REMAINDER = ("Adrenals", "ET", "GB-wall", "Ht-wall", "Kidneys", "Lymph", "Muscle", "O-mucosa", "Pancreas",
             "Prostate-Uterus", "SI-wall", "Spleen", "Thymus")
# organ_id de ICRP 110 (AM_organs.dat y AF_organs.dat tienen la misma lista).
ORGANS = {
    "Colon": [76, 78, 80, 82, 84, 86], "Lungs": [96, 97, 98, 99], "St-wall": [72], "Breast": [62, 63, 64, 65],
    "UB-wall": [137], "Oesophagus": [110], "Liver": [95], "Thyroid": [132], "Brain": [61], "S-glands": [120, 121],
    "Skin": [122, 123, 124, 125], "Adrenals": [1, 2], "ET": [3, 4], "GB-wall": [70], "Ht-wall": [87],
    "Kidneys": [89, 90, 91, 92, 93, 94], "Lymph": [100, 101, 102, 103, 104, 105], "Muscle": [106, 107, 108, 109],
    "O-mucosa": [5, 6], "Pancreas": [113], "SI-wall": [74], "Spleen": [127], "Thymus": [131],
}
SEX_ORGANS = {"male": {"Gonads": [129, 130], "Prostate-Uterus": [115]},
              "female": {"Gonads": [111, 112], "Prostate-Uterus": [139]}}


def tissue_weights(metadata, rbm_fraction, sex):
    """{tejido: [(organ_id, c_o)]}. metadata: {organ_id: (nombre, tissue_number)};
    rbm_fraction: {organ_id: fracción de médula roja} (esponjosas)."""
    tissues = {name: [(o, 1.0) for o in ids] for name, ids in ORGANS.items()}
    tissues.update({name: [(o, 1.0) for o in ids] for name, ids in SEX_ORGANS[sex].items()})
    tissues["R-marrow"] = [(o, f) for o, f in sorted(rbm_fraction.items()) if f > 0]
    tissues["Endost-BS"] = [(o, 1.0) for o, (name, _) in sorted(metadata.items())
                            if "spongiosa" in name or "medullary cavity" in name]
    return tissues


def tissue_masses(tissues, masses):
    return {name: sum(c*masses.get(o, 0.0) for o, c in organs) for name, organs in tissues.items()}


def effective_weights(tissues, masses):
    """{organ_id: k_o} de E (1/kg): E de un evento = Σ_o k_o·e_o."""
    m = tissue_masses(tissues, masses)
    weights = {}

    def add(tissue, factor):
        for o, c in tissues[tissue]:
            weights[o] = weights.get(o, 0.0) + factor*c/m[tissue]
    for tissue, w in W_T.items():
        if tissue == "Remainder":
            for t in REMAINDER:
                add(t, w/len(REMAINDER))
        else:
            add(tissue, w)
    return weights


def remainder_weights(tissues, masses):
    """{organ_id: peso} de la dosis de los restantes (media aritmética de los 13), en 1/kg."""
    m = tissue_masses(tissues, masses)
    weights = {}
    for t in REMAINDER:
        for o, c in tissues[t]:
            weights[o] = weights.get(o, 0.0) + c/(len(REMAINDER)*m[t])
    return weights
