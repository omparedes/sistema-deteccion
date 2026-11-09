# Pruebas locales

Ejecuta la suite desde un clon completo con Python 3.13.9 y Node.js 24.15.0. Completa primero la [instalación](INICIO-WINDOWS.md).

## Python y verificación del modelo

```powershell
.\.venv\Scripts\python.exe -m pip install -r services/data_pipeline/requirements.txt -r scripts/db/requirements-dev.txt "httpx==0.28.1"
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

El comando verifica ingestión, normalización, características, configuración, SQL sin conexión, entrenamiento aislado, generación de alertas, endpoints, recursos congelados y el modelo real. Los ajustes de prueba escriben únicamente en directorios temporales. Un error en las huellas, los escenarios o los conteos indica que el entorno o los recursos difieren de la referencia.

La suite informa como omitidas las integraciones con PostgreSQL que requieren credenciales, autorización o PGlite, y las pruebas del lote operativo que requieren los artefactos reservados de `run-02`. Para la demostración conserva desactivadas las variables `RUN_PIPELINE_INTEGRATION`, `RUN_NORMALIZATION_INTEGRATION`, `RUN_FEATURE_INTEGRATION`, `RUN_REVISION_INTEGRATION` y `SPRINT02_TEST_PGLITE_PORT`. Los informes históricos de esas integraciones se conservan por separado.

## Angular y navegador

```powershell
npm.cmd --prefix apps/web run build
npm.cmd --prefix apps/web run test:browser
```

Inicia los dos servidores antes de la prueba de navegador. La suite usa Edge. Puedes indicar otro Chromium con `HU07_CHROMIUM` y una URL local alternativa con `HU07_URL`. Espera una compilación válida y diez pruebas de navegador aprobadas. Las comprobaciones cubren navegación, filtros, detalle, gráficos, inferencias, validación de entradas, trazabilidad, perfiles, evaluación, impresión y recorridos. Si una petición falla, consulta el puerto y la terminal del servicio correspondiente.

La suite guarda capturas de prueba fuera de `public`. La variable `HU07_EVIDENCE_DIR` permite elegir su directorio.

## Notebooks

Abre ambos notebooks con el kernel de `.venv` y ejecuta todas sus celdas. La [guía de notebooks](../../demo/notebook/README.md) distingue el ajuste reproducible y la consulta de resultados congelados. Espera que el notebook del modelo coteje las 281 puntuaciones y las 21 alertas. La recalculación supervisada de Precision, Recall y F1 requiere etiquetas de referencia reservadas.
