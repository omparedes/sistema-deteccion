# Sprint 2 · Isolation Forest y alertas

La segunda entrega incorpora el [modelo seleccionado](../../demo/hu07), el [notebook reproducible](../../demo/notebook/Sprint_02_Isolation_Forest.ipynb) y las métricas agregadas congeladas. La evaluación supervisada exacta requiere la referencia sintética reservada.

## Plan de trabajo

**Objetivo.** Entrenar un modelo global de Isolation Forest con las ventanas de HU03, comparar dos configuraciones con validación temporal y generar alertas consultables para las anomalías de prueba. El compromiso es de **26 SP**.

| Historia | SP | Tareas y criterio funcional | Prueba y evidencia mínima |
|---|---:|---|---|
| HU04 · Modelo base | 13 | Leer el snapshot de HU03 y comprobar su integridad. Validar las once variables, entrenar solo con `train` y guardar un modelo cargable con parámetros, semilla y versión. | Conteos por partición, rechazo de entradas inválidas, reproducibilidad y paridad de inferencia antes y después de cargar. |
| HU05 · Ajuste y evaluación | 8 | Comparar base y alternativa con `validation`. Fijar configuración y umbral antes de medir `test`. Usar etiquetas sintéticas reservadas exclusivamente para las métricas. | Tabla comparativa, cobertura del cruce de referencia y matriz de confusión, precisión, recall y F1 donde la referencia sea utilizable. |
| HU06 · Alertas | 5 | Exportar un resultado por ventana evaluada y una alerta abierta por detección anómala, con identificador estable, ventana, trabajador sintético, intervalo, puntuación, prioridad y hechos observables. | Conciliar anomalías con alertas, comprobar ventanas normales y repetir la inferencia con IDs estables. |

Dependencias: snapshot V2 ya procesado por HU02–HU03, Python 3.13 y dependencias del motor. La evaluación supervisada requiere la referencia sintética reservada y los eventos normalizados de la misma corrida. La demostración técnica es local.

Riesgos: un cruce incompleto con la referencia invalidaría las métricas; por eso se comprueban la cobertura y las huellas de los eventos usados en cada ventana. El generador introduce ráfagas y casos legítimos atípicos, de modo que el desempeño puede variar entre períodos. Un error de permisos o de correspondencia de IDs en PostgreSQL afectaría una futura carga, independientemente de la evaluación local.

## Protocolo fijado antes de medir

- Entrenar con las 1.334 ventanas del 1 al 20 de septiembre de 2026 en Lima. Usar las once variables de HU03 en el orden del contrato. Los diagnósticos, los metadatos de identidad y tiempo y la referencia reservada quedan fuera de `fit`.
- Comparar en las 487 ventanas del 21 al 25 de septiembre. Ambas configuraciones usan `random_state=42`, `n_jobs=1` y los demás parámetros por defecto. Base: `n_estimators=100`, `max_samples='auto'`, `contamination='auto'`. Alternativa: `n_estimators=200`, `max_samples=512`, `contamination=0.05`. Cada umbral procede del `offset_` de su propio ajuste en entrenamiento.
- Definir puntuación como `-score_samples` y umbral como `-offset_`. Una ventana es anómala si su puntuación supera estrictamente el umbral. Las puntuaciones son índices de atipicidad. [Referencia de IsolationForest](https://scikit-learn.org/1.6/modules/generated/sklearn.ensemble.IsolationForest.html)
- Definir positivo experimental como una ventana que contiene al menos un evento normalizado válido marcado como riesgo inyectado en la referencia. Cruzar por fuente e ID original y comprobar trabajador, instante y pertenencia al intervalo. Una ventana con todos sus eventos referenciados y ninguno marcado es negativa experimental. El cruce omite duplicados y cuarentena por construcción.
- Elegir por mayor F1 de validación, luego mayor precisión y, si persiste el empate, el modelo base. Sin referencia usable de validación, conservar el base como punto de referencia predefinido y comparar descriptivamente tasas y puntuaciones. Una referencia parcial o inconsistente genera error para evitar una evaluación parcial silenciosa.
- Evaluar solo el modelo elegido en las 281 ventanas del 26 al 30 de septiembre. Abrir el conjunto de referencia de prueba para métricas después de la selección. Informar los conteos `TN`, `FP`, `FN`, `TP`, precisión, recall y F1 con su cobertura. Si un denominador es cero, reportar la métrica como no definida. Sin referencia, informar tasas y resumen de puntuaciones.
- Para alertas, la prioridad es alta si `puntuación - umbral ≥ 0,10`, media si `≥ 0,05` y baja en las demás anomalías. La descripción usa valores observados del vector. Las prioridades expresan distancia al umbral de este prototipo. Una alerta indica actividad atípica que requiere revisión.

## Resultados verificados con V2

El manifiesto HU03, la matriz y `windows.jsonl` corresponden a la corrida `f4-a/run-03`. Se cotejaron los 2.102 vectores del JSONL con el CSV, fila por fila. La huella de los normalizados de `f3-a/run-05` coincide con la declarada por HU03. El informe de calidad de HU02 registra 20.000 ocurrencias RAW, 19.264 eventos válidos, 378 cuarentenas y 358 duplicados. HU03 registra 25 trabajadores sintéticos y 2.102 ventanas con once variables, distribuidas en 1.334 de entrenamiento, 487 de validación y 281 de prueba.

| Evaluación | Umbral | Anomalías | Tasa | Precisión | Recall | F1 | TN / FP / FN / TP |
|---|---:|---:|---:|---:|---:|---:|---|
| Validación · base | 0,500000 | 55 / 487 | 11,29 % | 14,55 % | 72,73 % | 24,24 % | 429 / 47 / 3 / 8 |
| Validación · alternativa | 0,553825 | 25 / 487 | 5,13 % | 24,00 % | 54,55 % | 33,33 % | 457 / 19 / 5 / 6 |
| Prueba · alternativa elegida | 0,553825 | 21 / 281 | 7,47 % | 19,05 % | 66,67 % | 29,63 % | 258 / 17 / 2 / 4 |

Se seleccionó la alternativa por su mayor F1 de validación. La base utilizó 256 muestras efectivas por árbol. El cruce abarcó los 4.516 eventos válidos de validación y los 2.626 de prueba. En la prueba final se generaron 21 alertas abiertas, 13 de prioridad baja y 8 de media. Las 260 ventanas normales carecen de alerta.

| Trabajador sintético | Intervalo UTC | Puntuación y prioridad | Hechos del vector |
|---|---|---|---|
| EMP009 | 28 de septiembre, 01:00–02:00 | 0,641203 · media | 12 operaciones fuera de horario, 12 subidas web y 213.116.071 bytes asociados a archivos |
| EMP006 | 30 de septiembre, 02:00–03:00 | 0,593129 · baja | 14 operaciones fuera de horario, una descarga y 6.002.818 bytes asociados a archivos |

El resultado recuperó 4 de los 6 positivos experimentales de prueba y 17 de las 21 alertas quedaron fuera de ese criterio. La referencia representa riesgo inyectado por el generador y el conjunto contiene pocos positivos. Las prioridades son heurísticas de revisión. La validación empresarial sigue pendiente de autorización y ejecución.

## Evidencia y demostración

| Historia | Evidencia verificable |
|---|---|
| HU04 | `report.json` y los dos modelos joblib de la corrida local `data/private/sprint-02/run-02`, con Python 3.13.9, scikit-learn 1.6.1 y huella de la matriz de entrenamiento. |
| HU05 | `report.json` contiene la cobertura de referencia y métricas agregadas. Las pruebas comprueban el orden ajuste, validación, selección y prueba. |
| HU06 | `detections.json` y `alerts.json` contienen resultados locales trazables. La inferencia recargada reproduce las detecciones y los IDs de alerta del conjunto de prueba. |

Pasaron las seis pruebas de Sprint 2 y 192 pruebas de regresión del conjunto existente. Seis integraciones permanecieron desactivadas. Se excluyeron las pruebas del generador para conservar el alcance de solo lectura de V2. La ejecución amplia también excluyó una prueba HTTP que no concluyó en el entorno y una prueba de enlaces duros a la que Windows denegó acceso. Dos corridas supervisadas produjeron modelos, informes y detecciones idénticos. El modo sin referencia se ejecutó con selección de la base y métricas supervisadas sin calcular.

En el [notebook](../../demo/notebook/Sprint_02_Isolation_Forest.ipynb), dedica aproximadamente dos minutos a las 2.102 ventanas y sus cortes, dos al ajuste y al umbral, tres a comparar configuraciones y leer la matriz final, y tres a abrir alertas y explicar sus variables. Por defecto carga la corrida verificada. Para mostrar un nuevo ajuste, usa la opción del notebook y un directorio nuevo, o sigue la [guía de la CLI](../../services/detection/README.md).

## Persistencia verificada en PostgreSQL

Se revisaron el DDL versionado y la evidencia del Sprint 1. `model_versions` admite parámetros y versión de esquema. `detection_results` referencia la ventana y el modelo y admite la puntuación. `alerts` referencia la detección y admite prioridad, estado y explicación. El código de HU03 persiste el UUID del snapshot como `feature_windows.id`.

La migración 0012 se aplicó en una transacción independiente. La cuenta `pipeline_detector` tiene permisos de lectura e inserción por columna y seis políticas RLS sobre las tres tablas del Sprint 2. La clasificación se deriva de la puntuación y el umbral registrado. [SQL aplicado](../../scripts/db/migrations/0012_sprint02_detection_access.sql)

En Supabase se verificaron **1 modelo, 281 detecciones y 21 alertas** de `run-02`. La repetición insertó cero filas y `pipeline_detector` consultó las 21 alertas con RLS activa. Las huellas de las filas del Sprint 1 coincidieron antes y después de las cargas, incluidas las 2.102 ventanas. Los datos persistidos se limitaron a los campos operativos de modelo, detecciones y alertas.

Pasaron cinco pruebas locales del importador en PostgreSQL 17.5 mediante PGlite en memoria. Cubrieron la carga, la repetición, la conservación de una alerta cerrada, la reversión ante una alerta inválida y los permisos. La lectura de puntuaciones en Supabase usa precisión suficiente dentro de la transacción para cotejar los valores originales. [Guía de persistencia](../../services/detection/README.md#importación-de-la-corrida-verificada-a-postgresql)
