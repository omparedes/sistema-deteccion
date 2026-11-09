# Motor de detección del Sprint 2

El motor consume ventanas sintéticas completas de HU03 y ajusta Isolation Forest con las once características del contrato. La CLI funciona por lotes y escribe artefactos, predicciones y alertas locales. El [informe del Sprint 2](../../docs/sprint-02/SPRINT-02.md) describe el protocolo, los resultados y la demostración.

El artefacto seleccionado de run-02 y su informe mínimo están en `demo/hu07`. Las métricas agregadas históricas se muestran en el [notebook público](../../demo/notebook/Sprint_02_Isolation_Forest.ipynb) y en la aplicación. Su recálculo supervisado requiere la referencia reservada.

## Ejecución desde la raíz del repositorio

Usa Python 3.13.9 y el entorno de referencia para reproducir y cargar los modelos guardados.

```powershell
python -m pip install -r services/detection/requirements.txt
python -m services.detection.cli experiment --out data/private/sprint-02/demo-local
```

`experiment` lee `data/processed/f4-a/run-03` de forma predeterminada. Sin referencia reservada compara las dos configuraciones con tasas y puntuaciones de validación, conserva la base y exporta las detecciones y alertas de prueba. Para reproducir la evaluación supervisada, en el entorno autorizado agrega `--labels data/generated/v2/private_eval/ground_truth.csv` y elige un directorio de salida nuevo. El cruce de referencia usa por defecto `data/processed/f3-a/run-05/normalized.jsonl`.

`report.json` guarda métricas agregadas, versiones, huellas, parámetros y umbrales. `base.joblib` y, cuando se elige la alternativa, `alternativa.joblib` contienen los modelos ajustados. `detections.json` registra una predicción por ventana de prueba y `alerts.json` registra una alerta por anomalía. Guarda las corridas en `data/private/`. Carga artefactos joblib únicamente cuando su procedencia sea confiable. [Persistencia de modelos en scikit-learn](https://scikit-learn.org/1.6/model_persistence.html)

Para inferencia por lotes se puede pasar cualquier subconjunto compatible con el contrato y el calendario actual de HU03. Este ejemplo puntúa las 2.102 ventanas con el modelo ya elegido. Sus resultados son de inferencia y no constituyen una nueva evaluación sobre datos independientes.

```powershell
python -m services.detection.cli infer --model-run demo/hu07 --windows data/processed/f4-a/run-03/windows.jsonl --out data/private/sprint-02/demo-inferencia
python -m unittest discover -s tests -p test_detection.py -v
```

Cada ejecución requiere un directorio nuevo. Los IDs de alerta permanecen estables para la misma versión de modelo y ventana. La CLI genera el JSON completo en un directorio temporal antes de mover la corrida a su ubicación final.

## Importación de la corrida verificada a PostgreSQL

La suborden `persist` lee `report.json`, `detections.json` y `alerts.json` de `data/private/sprint-02/run-02`. Reutiliza el snapshot HU03 como comprobación de identidad y procedencia. El entorno de persistencia usa Psycopg desde [las dependencias del pipeline](../data_pipeline/requirements.txt).

```powershell
python -m services.detection.cli persist
```

El comando anterior valida localmente el lote de 1 modelo, 281 detecciones y 21 alertas. La [migración 0012](../../scripts/db/migrations/0012_sprint02_detection_access.sql) requiere autorización y una transacción independiente. Crea una cuenta `pipeline_detector` sin contraseña inicial y con lectura e inserción acotadas mediante RLS. Conserva el rol `pipeline_runner` para la comprobación de ventanas en una conexión de solo lectura.

Una vez autorizada y aplicada la migración, configura por separado la credencial escritora en `data/private/sprint-02/detector.env`, con `DATABASE_URL` y `DATABASE_SSL_ROOT_CERT`. Usa el mismo endpoint Supabase que la cuenta operativa y `sslmode=verify-full`. Con autorización de escritura, ejecuta `python -m services.detection.cli persist --apply`. El resumen informa filas nuevas y presentes. La repetición conserva los estados de alertas revisadas.

La [prueba de integración](../../tests/test_detection_repository.py) se puede ejecutar con PGlite 0.3.15 y PGlite Socket 0.0.20 en memoria y enlazado a `127.0.0.1`. Define `SPRINT02_TEST_PGLITE_PORT` con el puerto local y ejecuta `python -m unittest discover -s tests -p test_detection_repository.py -v`. El puerto activa únicamente la prueba con el motor local y la base debe estar vacía.
