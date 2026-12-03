# Scoring de alto crecimiento · Red CITE (prototipo académico)

Prototipo del tablero de resultados de la tesis **«Scoring de alto crecimiento en mipymes atendidas por la red CITE del ITP mediante aprendizaje supervisado: desempeño predictivo, 2016–2025»** (Maestría en Inteligencia Artificial, UPC).

> **Todos los datos son simulados.** Las empresas, sus ventas, servicios y resultados fueron generados por un programa que reproduce la estructura de variables de la propuesta. Los nombres de los CITE y de las cadenas productivas son referenciales. Ninguna cifra describe a empresas reales ni el desempeño real de la red CITE.

**Tablero en línea:** https://santiagozevallosq.github.io/scoring-itp/

## Qué muestra

| Pestaña | Contenido |
|---|---|
| Resumen de la cartera | Empresas puntuadas (cohortes 2023–2025), mapa por departamento, niveles por cadena y por CITE |
| Explorador de empresas | Tabla filtrable, ficha por empresa y explicación del puntaje (SHAP); descarga en CSV |
| Simulador de capacidad | Cuántas empresas de alto crecimiento se capturan con el score frente al azar, según la capacidad de seguimiento |
| ¿Funciona el modelo? | Validación temporal, deciles, calibración, aporte de cada bloque de datos, hipótesis, auditoría por grupos y sensibilidad |

## Cómo se construye

1. **Simulación** de unas 16 000 empresas atendidas entre 2016 y 2025, con tramos de ventas en UIT, datos tributarios, de comercio exterior y de servicios recibidos.
2. **Variable objetivo:** alto crecimiento si el límite inferior del tramo de ventas en el año 3 es al menos 1,728 veces el límite superior del tramo en el año 0 (criterio Eurostat-OCDE adaptado), más tres definiciones alternativas.
3. **Modelos:** regresión logística con red elástica, random forest y XGBoost, en cuatro especificaciones anidadas (M0 base, M1 estructural, M2 mercado, M3 vínculo con el ITP), recalibrados en la cohorte de validación.
4. **Validación temporal** con origen móvil (cierres de 2020, 2021 y 2022) y modelo final al cierre de 2025, que puntúa las cohortes 2023–2025.
5. **Exportación** de resultados a `docs/data/*.json`, que el tablero estático lee.

```bash
pip install -r modelo/requirements.txt
python modelo/simular_y_entrenar.py   # regenera docs/data/cartera.json y docs/data/metricas.json
```

Para ver el tablero en local: `python -m http.server --directory docs` y abrir http://localhost:8000.

## Estructura

```
modelo/simular_y_entrenar.py   simulación, entrenamiento, métricas, SHAP y exportación
docs/                          tablero estático publicado con GitHub Pages
  index.html, style.css, app.js
  data/                        resultados en JSON y límites departamentales
  vendor/                      Plotly.js y mapa base (sin dependencias externas en la demo)
```

## Uso responsable

El score es un insumo de diagnóstico y seguimiento de la cartera. No mide el efecto de los servicios ni debe usarse para negar servicios a ninguna empresa. Con datos reales, los microdatos permanecen bajo custodia del ITP y no se publican en este repositorio.

## Créditos y licencias de terceros

- Límites departamentales: [juaneladio/peru-geojson](https://github.com/juaneladio/peru-geojson) (MPL-2.0).
- [Plotly.js](https://github.com/plotly/plotly.js) 2.35.2 y su mapa base `world_110m.json` (MIT, ver `docs/vendor/PLOTLY_LICENSE.txt`).

Autores: Eddy Santiago Zevallos Quispe y Jonathan Arturo Jurado Sandoval.
