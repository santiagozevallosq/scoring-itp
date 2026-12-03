"""
Prototipo académico — Scoring de alto crecimiento en mipymes atendidas por la red CITE.

Este script:
  1. Simula una cartera ficticia de empresas atendidas entre 2016 y 2025 con la misma
     estructura de variables que la propuesta de tesis (bloques M0 a M3).
  2. Construye la variable objetivo (alto crecimiento a tres años) con tramos de ventas
     en UIT y tres definiciones alternativas.
  3. Entrena regresión logística regularizada, random forest y gradient boosting (XGBoost)
     con validación temporal de origen móvil (cierres de 2020, 2021, 2022 y 2025).
  4. Calcula métricas, intervalos por remuestreo, valores SHAP y la segmentación de la
     cartera reciente, y exporta todo a JSON para el tablero estático (carpeta docs/).

TODOS LOS DATOS SON SIMULADOS. No contiene información real del ITP ni de SUNAT.
Uso:  python modelo/simular_y_entrenar.py
"""
from __future__ import annotations

import json
import os
import warnings

import numpy as np
import pandas as pd
import shap
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBClassifier

warnings.filterwarnings("ignore")
SEED = 2026
rng = np.random.default_rng(SEED)
OUT = os.path.join(os.path.dirname(__file__), "..", "docs", "data")
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------------------
# 1. Catálogos
# ---------------------------------------------------------------------------
# Nombres de CITE referenciales; la asignación de empresas es simulada.
CITES = [
    ("CITEagroindustrial Ica", "ICA", "Agroindustria", 1.3),
    ("CITEagroindustrial Chavimochic", "LA LIBERTAD", "Agroindustria", 1.1),
    ("CITEagroindustrial Majes", "AREQUIPA", "Agroindustria", 1.0),
    ("CITEagroindustrial Oxapampa", "PASCO", "Agroindustria", 0.6),
    ("CITEagroindustrial VRAEM", "AYACUCHO", "Agroindustria", 0.6),
    ("CITEagroindustrial Huallaga", "HUANUCO", "Agroindustria", 0.6),
    ("CITEagroindustrial Piura", "PIURA", "Agroindustria", 0.9),
    ("CITEproductivo Madre de Dios", "MADRE DE DIOS", "Agroindustria", 0.4),
    ("CITEproductivo Maynas", "LORETO", "Agroindustria", 0.4),
    ("CITEccal Lima", "LIMA", "Cuero y calzado", 1.4),
    ("CITEccal Arequipa", "AREQUIPA", "Cuero y calzado", 0.8),
    ("CITEccal Trujillo", "LA LIBERTAD", "Cuero y calzado", 1.0),
    ("CITEmadera Lima", "LIMA", "Madera y muebles", 1.1),
    ("CITEforestal Pucallpa", "UCAYALI", "Madera y muebles", 0.7),
    ("CITEforestal Maynas", "LORETO", "Madera y muebles", 0.5),
    ("CITEpesquero Callao", "CALLAO", "Pesca y acuicultura", 0.9),
    ("CITEpesquero amazónico Pucallpa", "UCAYALI", "Pesca y acuicultura", 0.5),
    ("CITEacuícola Ahuashiyacu", "SAN MARTIN", "Pesca y acuicultura", 0.5),
    ("CITEtextil camélidos Puno", "PUNO", "Textil y camélidos", 0.9),
    ("CITEtextil camélidos Cusco", "CUSCO", "Textil y camélidos", 0.8),
    ("CITEtextil Lima", "LIMA", "Textil y camélidos", 1.2),
    ("CITEminero ambiental Moquegua", "MOQUEGUA", "Minería y metalmecánica", 0.4),
]
DEPTOS = ["AMAZONAS", "ANCASH", "APURIMAC", "AREQUIPA", "AYACUCHO", "CAJAMARCA", "CALLAO", "CUSCO",
          "HUANCAVELICA", "HUANUCO", "ICA", "JUNIN", "LA LIBERTAD", "LAMBAYEQUE", "LIMA", "LORETO",
          "MADRE DE DIOS", "MOQUEGUA", "PASCO", "PIURA", "PUNO", "SAN MARTIN", "TACNA", "TUMBES", "UCAYALI"]
DEPTO_NOMBRE = {
    "AMAZONAS": "Amazonas", "ANCASH": "Áncash", "APURIMAC": "Apurímac", "AREQUIPA": "Arequipa",
    "AYACUCHO": "Ayacucho", "CAJAMARCA": "Cajamarca", "CALLAO": "Callao", "CUSCO": "Cusco",
    "HUANCAVELICA": "Huancavelica", "HUANUCO": "Huánuco", "ICA": "Ica", "JUNIN": "Junín",
    "LA LIBERTAD": "La Libertad", "LAMBAYEQUE": "Lambayeque", "LIMA": "Lima", "LORETO": "Loreto",
    "MADRE DE DIOS": "Madre de Dios", "MOQUEGUA": "Moquegua", "PASCO": "Pasco", "PIURA": "Piura",
    "PUNO": "Puno", "SAN MARTIN": "San Martín", "TACNA": "Tacna", "TUMBES": "Tumbes", "UCAYALI": "Ucayali",
}
MACRO = {}
for d in ["LIMA", "CALLAO"]:
    MACRO[d] = "Lima y Callao"
for d in ["TUMBES", "PIURA", "LAMBAYEQUE", "LA LIBERTAD", "CAJAMARCA", "ANCASH", "AMAZONAS"]:
    MACRO[d] = "Norte"
for d in ["JUNIN", "PASCO", "HUANUCO", "HUANCAVELICA", "AYACUCHO", "ICA"]:
    MACRO[d] = "Centro"
for d in ["AREQUIPA", "MOQUEGUA", "TACNA", "PUNO", "CUSCO", "APURIMAC"]:
    MACRO[d] = "Sur"
for d in ["LORETO", "UCAYALI", "SAN MARTIN", "MADRE DE DIOS"]:
    MACRO[d] = "Oriente"

# Tramos de ventas anuales en UIT (el último solo puede observarse en el año 3)
BOUNDS = [0, 5, 13, 25, 50, 100, 150, 300, 500, 850, 1700, 2300, np.inf]
TRAMO_LABEL = ["0–5", "5–13", "13–25", "25–50", "50–100", "100–150", "150–300", "300–500",
               "500–850", "850–1700", "1700–2300", "Más de 2300"]
LOWER = np.array(BOUNDS[:-1], dtype=float)
UPPER = np.array(BOUNDS[1:], dtype=float)
MID = np.where(np.isinf(UPPER), 3000.0, (LOWER + UPPER) / 2)


def estrato_de(tramo):
    t = np.asarray(tramo)
    return np.select([t <= 5, t <= 9, t <= 10], [0, 1, 2], 3)  # micro, pequeña, mediana, grande


ESTRATO_NOMBRE = ["Micro", "Pequeña", "Mediana", "Grande"]
SERVICIOS = ["Capacitación", "Asistencia técnica", "Ensayos de laboratorio", "Soporte productivo", "I+D+i"]
DIVISIONES = {
    "Agroindustria": (["C10 Alimentos", "C11 Bebidas", "A01 Agricultura"], [0.55, 0.15, 0.30]),
    "Cuero y calzado": (["C15 Cuero y calzado"], [1.0]),
    "Madera y muebles": (["C16 Madera", "C31 Muebles", "A02 Silvicultura"], [0.45, 0.35, 0.20]),
    "Pesca y acuicultura": (["C10 Alimentos", "A03 Pesca y acuicultura"], [0.6, 0.4]),
    "Textil y camélidos": (["C13 Textiles", "C14 Prendas de vestir"], [0.5, 0.5]),
    "Minería y metalmecánica": (["B07 Minerales metalíferos", "C25 Productos metálicos"], [0.5, 0.5]),
}
SECCION = {"A": "A Agropecuario y pesca", "B": "B Minería", "C": "C Manufactura"}


def sigmoid(x):
    return 1 / (1 + np.exp(-x))


# ---------------------------------------------------------------------------
# 2. Simulación de la cartera
# ---------------------------------------------------------------------------
COHORTES = {2016: 1100, 2017: 1250, 2018: 1400, 2019: 1500, 2020: 1050,
            2021: 1600, 2022: 1800, 2023: 1950, 2024: 2100, 2025: 2200}
cohorte = np.concatenate([[y] * n for y, n in COHORTES.items()])
N = len(cohorte)
w = np.array([c[3] for c in CITES]); w = w / w.sum()
ci = rng.choice(len(CITES), size=N, p=w)
cite = np.array([CITES[i][0] for i in ci])
cadena = np.array([CITES[i][2] for i in ci])
depto = np.array([CITES[i][1] if rng.random() < 0.85 else rng.choice(DEPTOS) for i in ci])
macro = np.array([MACRO[d] for d in depto])

ventas0 = np.clip(rng.lognormal(np.log(16), 1.3, N), 0.5, 2299)
tramo0 = np.digitize(ventas0, BOUNDS[1:-1])
antig = np.clip(rng.gamma(2.0, 3.5, N), 0, 40).round(1)
pj = (rng.random(N) < sigmoid(-1.2 + 0.55 * np.log(ventas0))).astype(int)
tipo_contrib = np.where(pj == 1, "Persona jurídica", "Persona natural con negocio")
u = rng.random(N)
regimen = np.where(ventas0 < 25, np.select([u < 0.4, u < 0.7], ["NRUS", "RER"], "MYPE Tributario"),
           np.where(ventas0 < 1700, np.select([u < 0.25, u < 0.85], ["RER", "MYPE Tributario"], "General"),
                    np.where(u < 0.3, "MYPE Tributario", "General")))
regimen = np.where((pj == 1) & (regimen == "NRUS"), "MYPE Tributario", regimen)
habido = (rng.random(N) < 0.93).astype(int)
division = np.array([rng.choice(DIVISIONES[c][0], p=DIVISIONES[c][1]) for c in cadena])
sector = np.array([SECCION[d[0]] for d in division])

cad_exp = pd.Series(cadena).map({"Agroindustria": 0.8, "Textil y camélidos": 0.5, "Pesca y acuicultura": 0.4}).fillna(0).values
exportador = (rng.random(N) < sigmoid(-3.6 + 0.55 * np.log(ventas0) + cad_exp)).astype(int)
importador = (rng.random(N) < sigmoid(-3.3 + 0.5 * np.log(ventas0))).astype(int)
n_mercados = np.where(exportador == 1, 1 + rng.poisson(0.3 + 0.12 * np.log(ventas0)), 0)
anios_exp = np.where(exportador == 1, np.minimum(rng.integers(0, 9, N), np.floor(antig)), 0).astype(int)

n_serv = 1 + rng.poisson(0.9 + 0.3 * pj)
variedad = np.minimum(n_serv, 1 + rng.binomial(3, 0.25, N))
tipo_serv = rng.choice(SERVICIOS, size=N, p=[0.38, 0.27, 0.15, 0.15, 0.05])
mes = rng.integers(1, 13, N)

# Crecimiento latente a tres años (log del cociente de ventas)
ef_serv = pd.Series(tipo_serv).map({"Asistencia técnica": 0.25, "I+D+i": 0.55, "Ensayos de laboratorio": 0.20,
                                     "Soporte productivo": 0.12, "Capacitación": 0.0}).values
ef_macro = pd.Series(macro).map({"Lima y Callao": 0.10, "Sur": 0.05, "Norte": 0.05, "Centro": 0.0, "Oriente": -0.05}).values
ef_cad = pd.Series(cadena).map({"Agroindustria": 0.10, "Pesca y acuicultura": 0.05, "Cuero y calzado": -0.05,
                                 "Madera y muebles": -0.05}).fillna(0).values
pandemia = ((cohorte >= 2017) & (cohorte <= 2020)).astype(int)
mu = (-0.30 - 0.035 * antig + 0.45 * exportador + 0.12 * np.clip(n_mercados - 1, 0, 4) + 0.15 * importador
      + 0.25 * pj + 0.20 * (variedad - 1) + 0.08 * np.minimum(n_serv, 6) + ef_serv + ef_macro + ef_cad
      + 0.25 * exportador * (cadena == "Agroindustria") - 0.08 * np.log(ventas0)
      - 0.15 * (regimen == "NRUS") - 0.25 * pandemia + rng.normal(0, 0.45, N))
log_g = mu + rng.normal(0, 0.75, N)
cesa = rng.random(N) < sigmoid(-1.6 - 0.25 * np.log(ventas0) - 0.03 * antig + 0.3 * pandemia)
ventas3 = ventas0 * np.exp(log_g)
tramo3 = np.digitize(ventas3, BOUNDS[1:-1])

y_principal = ((LOWER[tramo3] >= 1.728 * UPPER[tramo0]) & ~cesa).astype(int)
y_medios = ((MID[tramo3] / MID[tramo0] >= 1.728) & ~cesa).astype(int)
y_estrato = ((estrato_de(tramo3) > estrato_de(tramo0)) & ~cesa).astype(int)
salto = np.where(cesa, -99, tramo3 - tramo0) + rng.random(N) * 0.01
y_top10 = np.zeros(N, dtype=int)
for c in COHORTES:
    m = cohorte == c
    thr = np.quantile(salto[m], 0.9)
    y_top10[m] = ((salto[m] >= thr) & (salto[m] > 0.5)).astype(int)

df = pd.DataFrame(dict(
    id=[f"EMP-{i + 1:05d}" for i in range(N)], cohorte=cohorte, cite=cite, cadena=cadena, departamento=depto,
    macroregion=macro, tramo0=tramo0, antiguedad=antig, sector=sector, division=division, regimen=regimen,
    tipo_contrib=tipo_contrib, habido=habido, exportador=exportador, importador=importador, n_mercados=n_mercados,
    anios_export=anios_exp, tipo_servicio=tipo_serv, n_servicios=n_serv, variedad=variedad, mes=mes,
    y_principal=y_principal, y_medios=y_medios, y_estrato=y_estrato, y_top10=y_top10,
))
df["estrato"] = [ESTRATO_NOMBRE[e] for e in estrato_de(df.tramo0)]
DEFS = {"y_principal": "Principal (límites de tramo, × 1,728)", "y_medios": "Puntos medios de tramo ≥ 1,728",
        "y_estrato": "Ascenso de estrato", "y_top10": "10 % con mayor ascenso de tramo"}

# ---------------------------------------------------------------------------
# 3. Especificaciones y modelos
# ---------------------------------------------------------------------------
SPECS = {
    "M0": dict(num=["tramo0", "antiguedad"], cat=["sector"]),
    "M1": dict(num=["tramo0", "antiguedad", "habido"], cat=["sector", "division", "departamento", "regimen", "tipo_contrib"]),
    "M2": dict(num=["tramo0", "antiguedad", "habido", "exportador", "importador", "n_mercados", "anios_export"],
               cat=["sector", "division", "departamento", "regimen", "tipo_contrib"]),
    "M3": dict(num=["tramo0", "antiguedad", "habido", "exportador", "importador", "n_mercados", "anios_export",
                    "n_servicios", "variedad", "mes"],
               cat=["sector", "division", "departamento", "regimen", "tipo_contrib", "tipo_servicio", "cite", "cadena"]),
}
BLOQUE = {"tramo0": "Base", "antiguedad": "Base", "sector": "Base",
          "habido": "Estructural", "division": "Estructural", "departamento": "Estructural",
          "regimen": "Estructural", "tipo_contrib": "Estructural",
          "exportador": "Mercado", "importador": "Mercado", "n_mercados": "Mercado", "anios_export": "Mercado",
          "n_servicios": "Vínculo ITP", "variedad": "Vínculo ITP", "mes": "Vínculo ITP",
          "tipo_servicio": "Vínculo ITP", "cite": "Vínculo ITP", "cadena": "Vínculo ITP"}
VAR_NOMBRE = {"tramo0": "Tramo de ventas inicial", "antiguedad": "Antigüedad", "sector": "Sector (sección CIIU)",
              "habido": "Domicilio habido", "division": "División CIIU", "departamento": "Departamento",
              "regimen": "Régimen tributario", "tipo_contrib": "Tipo de contribuyente", "exportador": "Exportador",
              "importador": "Importador", "n_mercados": "Mercados de destino", "anios_export": "Años exportando",
              "n_servicios": "Servicios en el año 0", "variedad": "Tipos de servicio", "mes": "Mes de primera atención",
              "tipo_servicio": "Servicio principal", "cite": "CITE de atención", "cadena": "Cadena productiva"}


def prep(spec, scale):
    num = SPECS[spec]["num"]; cat = SPECS[spec]["cat"]
    return ColumnTransformer([
        ("num", StandardScaler() if scale else "passthrough", num),
        ("cat", OneHotEncoder(handle_unknown="ignore", min_frequency=20, sparse_output=False), cat),
    ])


def candidatos(family, pos_w):
    if family == "LR":
        return [LogisticRegression(penalty="elasticnet", solver="saga", l1_ratio=0.5, C=C,
                                   class_weight="balanced", max_iter=4000) for C in (0.05, 0.3, 1.0)]
    if family == "RF":
        return [RandomForestClassifier(n_estimators=300, min_samples_leaf=l, max_features="sqrt",
                                       class_weight="balanced_subsample", n_jobs=-1, random_state=SEED)
                for l in (20, 50)]
    return [XGBClassifier(n_estimators=300, max_depth=d, learning_rate=0.05, subsample=0.8, colsample_bytree=0.8,
                          min_child_weight=5, scale_pos_weight=pos_w, eval_metric="logloss", random_state=SEED,
                          n_jobs=4) for d in (3, 4)]


def logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def ajustar(family, spec, tr, va, target):
    """Elige hiperparámetros por AUC-PR en validación y recalibra (Platt) sobre validación."""
    pos_w = (1 - tr[target].mean()) / max(tr[target].mean(), 1e-3)
    best = None
    for est in candidatos(family, pos_w):
        pipe = Pipeline([("prep", prep(spec, family == "LR")), ("m", est)])
        pipe.fit(tr, tr[target])
        pv = pipe.predict_proba(va)[:, 1]
        ap = average_precision_score(va[target], pv)
        if best is None or ap > best[0]:
            best = (ap, pipe, pv)
    _, pipe, pv = best
    cal = LogisticRegression(C=1e6).fit(logit(pv).reshape(-1, 1), va[target])
    return pipe, cal


def predecir(pipe, cal, d):
    return cal.predict_proba(logit(pipe.predict_proba(d)[:, 1]).reshape(-1, 1))[:, 1]


def calib(y, p):
    m = LogisticRegression(C=1e6).fit(logit(p).reshape(-1, 1), y)
    return float(m.coef_[0][0]), float(m.intercept_[0])


def metricas(y, p):
    y = np.asarray(y); p = np.asarray(p)
    base = y.mean()
    order = np.argsort(-p)
    k = max(1, int(round(len(y) * 0.1)))
    dec = np.array_split(order, 10)
    slope, inter = calib(y, p)
    return dict(
        n=int(len(y)), eventos=int(y.sum()), tasa_base=float(base),
        auc_pr=float(average_precision_score(y, p)), auc_roc=float(roc_auc_score(y, p)),
        brier=float(brier_score_loss(y, p)), pendiente=slope, intercepto=inter,
        razon_decil=float(y[order[:k]].mean() / base),
        deciles_obs=[float(y[d].mean()) for d in dec], deciles_pred=[float(p[d].mean()) for d in dec],
    )


ORIGENES = {2020: ([2016], [2017], [2020]), 2021: ([2016, 2017], [2018], [2021]),
            2022: ([2016, 2017, 2018], [2019], [2022])}
FAM_NOMBRE = {"LR": "Regresión logística", "RF": "Random forest", "XGB": "Gradient boosting"}

resultados = []
preds_2022 = {}
for orig, (trc, vac, tec) in ORIGENES.items():
    tr, va, te = df[df.cohorte.isin(trc)], df[df.cohorte.isin(vac)], df[df.cohorte.isin(tec)]
    for fam in ["LR", "RF", "XGB"]:
        for spec in SPECS:
            pipe, cal = ajustar(fam, spec, tr, va, "y_principal")
            p = predecir(pipe, cal, te)
            m = metricas(te.y_principal.values, p)
            m.update(origen=orig, familia=fam, spec=spec)
            resultados.append(m)
            if orig == 2022:
                preds_2022[(fam, spec)] = (p, predecir(pipe, cal, va))
            print(orig, fam, spec, f"AUC-PR={m['auc_pr']:.3f} AUC={m['auc_roc']:.3f} razón={m['razon_decil']:.2f}")

# ---------------------------------------------------------------------------
# 4. Contraste de hipótesis en el origen 2022 (remuestreo pareado)
# ---------------------------------------------------------------------------
te22 = df[df.cohorte == 2022].reset_index(drop=True)
va22 = df[df.cohorte == 2019].reset_index(drop=True)
y22 = te22.y_principal.values
B = 2000
idx = rng.integers(0, len(y22), size=(B, len(y22)))


def boot_diff(pa, pb):
    obs = average_precision_score(y22, pa) - average_precision_score(y22, pb)
    d = []
    for b in idx:
        if y22[b].sum() == 0:
            continue
        d.append(average_precision_score(y22[b], pa[b]) - average_precision_score(y22[b], pb[b]))
    lo, hi = np.percentile(d, [2.5, 97.5])
    return dict(dif=float(obs), ic_bajo=float(lo), ic_alto=float(hi), respaldada=bool(lo > 0))


# mejor ensamble en M3 según validación no aplica aquí: se informa el de mayor AUC-PR en validación
r22 = [r for r in resultados if r["origen"] == 2022]
ens = max(["RF", "XGB"], key=lambda f: average_precision_score(va22.y_principal, preds_2022[(f, "M3")][1]))
h4 = next(r for r in r22 if r["familia"] == ens and r["spec"] == "M3")
hipotesis = {
    "H1": dict(texto="Los tres bloques superan al modelo base", **boot_diff(preds_2022[(ens, "M3")][0], preds_2022[(ens, "M0")][0])),
    "H2": dict(texto="El vínculo con el ITP añade capacidad predictiva", **boot_diff(preds_2022[(ens, "M3")][0], preds_2022[(ens, "M2")][0])),
    "H3": dict(texto="Los ensambles superan a la regresión logística", **boot_diff(preds_2022[(ens, "M3")][0], preds_2022[("LR", "M3")][0])),
    "H4": dict(texto="El decil superior concentra ≥ 2 veces la tasa base y está calibrado",
               razon=h4["razon_decil"], pendiente=h4["pendiente"],
               respaldada=bool(h4["razon_decil"] >= 2 and 0.8 <= h4["pendiente"] <= 1.2)),
}
print("Ensamble elegido:", ens, json.dumps(hipotesis, ensure_ascii=False, indent=1))

# Curvas del simulador de capacidad (cohorte de prueba 2022)
curvas = {}
for spec in SPECS:
    p = preds_2022[(ens, spec)][0]
    curvas[f"{ens}-{spec}"] = np.cumsum(y22[np.argsort(-p)]).astype(int).tolist()
curvas["LR-M3"] = np.cumsum(y22[np.argsort(-preds_2022[("LR", "M3")][0])]).astype(int).tolist()

# Cortes de niveles (fijados en validación) y auditoría por subgrupos
pv22 = preds_2022[(ens, "M3")][1]
c_alto, c_medio = np.quantile(pv22, 0.9), np.quantile(pv22, 0.7)
p22 = preds_2022[(ens, "M3")][0]
te22["p"] = p22
te22["nivel"] = np.where(p22 >= c_alto, "Alto", np.where(p22 >= c_medio, "Medio", "Bajo"))
niveles_prueba = {nv: dict(n=int((te22.nivel == nv).sum()), tasa=float(te22[te22.nivel == nv].y_principal.mean()))
                  for nv in ["Alto", "Medio", "Bajo"]}


def auditoria(col):
    out = []
    for g, d in te22.groupby(col):
        auc = float(roc_auc_score(d.y_principal, d.p)) if d.y_principal.nunique() == 2 and d.y_principal.sum() >= 5 else None
        out.append(dict(grupo=g, n=int(len(d)), tasa_base=float(d.y_principal.mean()), auc_roc=auc,
                        pct_alto=float((d.nivel == "Alto").mean()),
                        tasa_alto=float(d[d.nivel == "Alto"].y_principal.mean()) if (d.nivel == "Alto").any() else None))
    return sorted(out, key=lambda r: -r["n"])


equidad = {"Estrato": auditoria("estrato"), "Macrorregión": auditoria("macroregion"), "Cadena productiva": auditoria("cadena")}

# Sensibilidad a la definición del desenlace (origen 2022, ensamble M3)
tr22 = df[df.cohorte.isin([2016, 2017, 2018])]
defin = []
for t, nombre in DEFS.items():
    pipe, cal = ajustar(ens, "M3", tr22, va22, t)
    p = predecir(pipe, cal, te22)
    m = metricas(te22[t].values, p)
    defin.append(dict(clave=t, nombre=nombre, tasa_base=m["tasa_base"], auc_pr=m["auc_pr"],
                      auc_roc=m["auc_roc"], razon_decil=m["razon_decil"]))

# ---------------------------------------------------------------------------
# 5. Modelo final (cierre de 2025) y cartera reciente
# ---------------------------------------------------------------------------
trf, vaf = df[df.cohorte.between(2016, 2021)], df[df.cohorte == 2022]
cart = df[df.cohorte >= 2023].reset_index(drop=True)
final = {}
for spec in ["M0", "M3"]:
    pipe, cal = ajustar("XGB", spec, trf, vaf, "y_principal")
    final[spec] = (pipe, cal, predecir(pipe, cal, vaf))
    cart[f"p_{spec}"] = predecir(pipe, cal, cart)
cortes = {}
for spec in ["M0", "M3"]:
    pv = final[spec][2]
    a, m_ = np.quantile(pv, 0.9), np.quantile(pv, 0.7)
    cortes[spec] = dict(alto=float(a), medio=float(m_))
    cart[f"nivel_{spec}"] = np.where(cart[f"p_{spec}"] >= a, "Alto", np.where(cart[f"p_{spec}"] >= m_, "Medio", "Bajo"))

# SHAP del modelo final M3, agregado por variable original
pipe = final["M3"][0]
Xc = pipe.named_steps["prep"].transform(cart)
names = pipe.named_steps["prep"].get_feature_names_out()
sv = shap.TreeExplainer(pipe.named_steps["m"]).shap_values(Xc)
var_of = []
for n in names:
    raw = n.split("__", 1)[1]
    var_of.append(next(v for v in sorted(VAR_NOMBRE, key=len, reverse=True) if raw == v or raw.startswith(v + "_")))
vars_ = list(dict.fromkeys(var_of))
S = np.zeros((len(cart), len(vars_)))
for j, v in enumerate(var_of):
    S[:, vars_.index(v)] += sv[:, j]


def valor_legible(v, r):
    x = r[v]
    if v == "tramo0":
        return f"{TRAMO_LABEL[int(x)]} UIT"
    if v == "antiguedad":
        return f"{x:.0f} años"
    if v in ("habido", "exportador", "importador"):
        return "sí" if x == 1 else "no"
    if v == "departamento":
        return DEPTO_NOMBRE[x]
    if v == "mes":
        return ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "set", "oct", "nov", "dic"][int(x) - 1]
    return str(x)


imp_var = np.abs(S).mean(0)
importancia = sorted([dict(variable=VAR_NOMBRE[v], bloque=BLOQUE[v], valor=float(imp_var[i])) for i, v in enumerate(vars_)],
                     key=lambda r: -r["valor"])
imp_bloque = {}
for r in importancia:
    imp_bloque[r["bloque"]] = imp_bloque.get(r["bloque"], 0) + r["valor"]

filas = []
for i, r in cart.iterrows():
    top = np.argsort(-np.abs(S[i]))[:5]
    expl = [[f"{VAR_NOMBRE[vars_[j]]}: {valor_legible(vars_[j], r)}", round(float(S[i, j]), 3)] for j in top]
    filas.append([r.id, int(r.cohorte), r.cite, r.cadena, r.departamento, r.macroregion, r.estrato,
                  TRAMO_LABEL[int(r.tramo0)], float(r.antiguedad), int(r.exportador), int(r.n_servicios),
                  r.tipo_servicio, r.regimen, round(float(r.p_M3), 4), r.nivel_M3, round(float(r.p_M0), 4),
                  r.nivel_M0, expl])

cartera = dict(columnas=["id", "cohorte", "cite", "cadena", "departamento", "macroregion", "estrato", "tramo",
                         "antiguedad", "exportador", "n_servicios", "servicio", "regimen", "p_M3", "nivel_M3",
                         "p_M0", "nivel_M0", "explicacion"], filas=filas)

meta = dict(
    generado="Datos simulados — prototipo académico", semilla=SEED, n_total=int(N),
    cohortes={str(k): int(v) for k, v in COHORTES.items()},
    tasa_base_por_cohorte={str(c): float(df[df.cohorte == c].y_principal.mean()) for c in range(2016, 2023)},
    ensamble=ens, ensamble_nombre=FAM_NOMBRE[ens], cortes=cortes, niveles_prueba_2022=niveles_prueba,
    depto_nombre=DEPTO_NOMBRE,
)
with open(os.path.join(OUT, "cartera.json"), "w", encoding="utf-8") as f:
    json.dump(cartera, f, ensure_ascii=False, separators=(",", ":"))
with open(os.path.join(OUT, "metricas.json"), "w", encoding="utf-8") as f:
    json.dump(dict(meta=meta, resultados=resultados, hipotesis=hipotesis, curvas=curvas, equidad=equidad,
                   definiciones=defin, importancia=importancia, importancia_bloque=imp_bloque,
                   familias=FAM_NOMBRE), f, ensure_ascii=False, separators=(",", ":"))
print("Tasa base (principal) por cohorte:", meta["tasa_base_por_cohorte"])
print("Cartera puntuada:", len(cart), "| Niveles M3:", cart.nivel_M3.value_counts().to_dict())
