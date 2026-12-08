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

## Cálculo de la puntuación y de los resultados

### De los eventos al vector de entrada

La unidad de análisis es una ventana de 60 minutos por trabajador sintético, con intervalo $[inicio, fin)$. Se agrupan los eventos normalizados válidos en horas UTC y se omiten las ventanas vacías. Para cada ventana, $n$ es el número de eventos, $M$ los minutos de exposición, $`b_i`$ el tamaño en bytes asociado al evento $i$, $H$ el número de eventos fuera del horario del trabajador en Lima (incluidos los fines de semana) y $K$ el número de eventos con destino nulo, vacío o compuesto solo por espacios. El modelo recibe ventanas completas con cobertura cerrada, por lo que en esta corrida $M=60$. [Extracción y orden de las características](../../services/data_pipeline/features.py)

| Característica | Cálculo por ventana |
|---|---|
| `operation_count` | $n$ |
| `total_bytes` | $`\sum_{i=1}^{n} b_i`$, suma de tamaños asociados a las operaciones |
| `operations_per_hour` | $60n/M$ |
| `off_hours_count` | $H$ |
| `off_hours_ratio` | $H/n$ |
| `distinct_destination_count` | Número de valores distintos entre los destinos registrados |
| `missing_destination_count` | $K$ |
| `missing_destination_ratio` | $K/n$ |
| `download_count` | Número de operaciones `file_download` |
| `upload_count` | Número de operaciones `web_upload` |
| `usb_copy_count` | Número de operaciones `usb_copy` |

Se utiliza un bosque global entrenado con las 1.334 ventanas de entrenamiento. Recibe los once valores en el orden de la tabla, sin escalado adicional. La configuración seleccionada usa $T=200$ árboles y una submuestra de $\psi=512$ ventanas por árbol, con semilla 42. Las etiquetas sintéticas reservadas se usan únicamente para evaluar las predicciones en validación y prueba. [Preparación de la matriz y ajuste](../../services/detection/model.py)

### Puntuación de Isolation Forest

En cada nodo se elige una característica y se establece un corte aleatorio entre su mínimo y máximo en ese nodo. Una ventana se compara con esos cortes hasta llegar a una hoja. Para el árbol $t$, $`d_t(x)`$ cuenta los cortes recorridos por la ventana $x$ y $`m_t(x)`$ cuenta las muestras de entrenamiento que llegaron a esa hoja. La longitud corregida del recorrido es $`h_t(x)=d_t(x)+c(m_t(x))`$. La función $c$ estima las divisiones adicionales a partir del tamaño de la hoja. En scikit-learn 1.6.1 se calcula así, con $\ln$ como logaritmo natural y $\gamma\approx0.5772156649$ como constante de Euler–Mascheroni. [Liu, Ting y Zhou (2008), *Isolation Forest*](https://doi.org/10.1109/ICDM.2008.17) · [Implementación de scikit-learn 1.6.1](https://github.com/scikit-learn/scikit-learn/blob/1.6.1/sklearn/ensemble/_iforest.py#L582-L614)

```math
c(m)=\begin{cases}
0 & m\leq 1 \cr
1 & m=2 \cr
2[\ln(m-1)+\gamma]-\dfrac{2(m-1)}{m} & m\gt 2
\end{cases}
```

El modelo promedia las longitudes corregidas de los $T$ árboles y normaliza ese promedio con $c(\psi)$, calculado a partir del tamaño de la submuestra de cada árbol. Una menor longitud promedio produce una mayor puntuación de atipicidad. En el código, la puntuación que muestra el sistema se calcula como `s(x) = -score_samples(x)`. [Cálculo en scikit-learn 1.6.1](https://github.com/scikit-learn/scikit-learn/blob/1.6.1/sklearn/ensemble/_iforest.py#L493-L576) · [Inferencia del prototipo](../../services/detection/model.py)

```math
\begin{aligned}
\bar h(x) &= \frac{1}{T}\sum_{t=1}^{T} h_t(x) \cr
s(x) &= 2^{-\bar h(x)/c(\psi)}
\end{aligned}
```

### Umbral, decisión y prioridad

Con `contamination=0.05`, scikit-learn calcula `offset_` como el percentil 5 de los valores de `score_samples` de **entrenamiento**. El sistema define el umbral en su propia escala como `-offset_`. El modelo base, con `contamination='auto'`, usa directamente $\tau=0.5$. El umbral de la configuración seleccionada se conserva al evaluar validación y prueba. El parámetro `0.05` fija el corte en entrenamiento y la tasa observada puede variar en cada partición. [Cálculo de `offset_` en scikit-learn 1.6.1](https://github.com/scikit-learn/scikit-learn/blob/1.6.1/sklearn/ensemble/_iforest.py#L337-L348) · [Metadatos del modelo seleccionado](../../demo/hu07/report.json)

Para reproducir el corte, se ordenan los 1.334 valores de `score_samples` de menor a mayor. La posición del percentil, contando desde cero, es $(1334-1)\times0.05=66.65$. Se interpola entre los valores de los índices 66 y 67, aproximadamente $-0.5540531424445408$ y $-0.5537014289940616$, con pesos $0.35$ y $0.65$. Al invertir el signo del resultado se obtiene el umbral que usa el prototipo.

```math
\begin{aligned}
\tau &= 0.5538245287017294 \cr
\hat y(x) &= \begin{cases}
1 & s(x)\gt\tau \quad\text{(anómala)} \cr
0 & s(x)\leq\tau \quad\text{(normal)}
\end{cases}
\end{aligned}
```

Para una ventana anómala, la prioridad depende del margen $\Delta=s(x)-\tau$. Es **baja** si $0\lt\Delta\lt 0.05$, **media** si $0.05\leq\Delta\lt 0.10$ y **alta** si $\Delta\geq 0.10$. La puntuación es un índice de atipicidad y la prioridad orienta la revisión de la actividad. [Generación de alertas](../../services/detection/alerts.py)

### Ejemplo reproducido con una ventana sintética de prueba

Para **EMP009**, el 28 de septiembre de 2026 de 01:00 a 02:00 UTC (27 de septiembre, de 20:00 a 21:00 en Lima), los once valores en el orden de la tabla son $x=(12, 213116071, 12, 12, 1, 1, 1, 1/12, 0, 12, 0)$. Por ejemplo, la frecuencia es $60\times12/60=12$ operaciones por hora y la proporción fuera de horario es $12/12=1$.

Al recorrer el modelo guardado, el primer árbol llega a una hoja de una muestra en 3 cortes, así que $`h_1=3+c(1)=3`$. El segundo llega a otra hoja de una muestra en 7 cortes, así que $`h_2=7`$. La suma de las longitudes corregidas de los 200 árboles es aproximadamente $1491.445295$. De ahí se obtiene $\bar h(x)\approx1491.445295/200=7.45722648$ y $c(512)\approx11.63107676$.

```math
\begin{aligned}
s(x) &\approx 2^{-7.45722648/11.63107676}=0.64120310 \cr
\Delta &\approx 0.64120310-0.55382453=0.08737857
\end{aligned}
```

La puntuación supera el umbral y el margen está entre 0,05 y 0,10, por lo que la ventana genera una alerta de prioridad media. El sistema aplica los cortes con la precisión del cálculo y redondea los valores al mostrarlos. [Artefacto del bosque ajustado](../../demo/hu07/alternativa.joblib) · [Ventanas sintéticas V2](../../data/processed/f4-a/run-03/windows.jsonl)

### De las predicciones a las métricas de prueba

La referencia experimental marca como positiva una ventana con al menos un evento válido etiquetado como riesgo inyectado. Se cruza esa referencia con la decisión $\hat y(x)$ y se cuentan los verdaderos positivos ($TP$), falsos positivos ($FP$), falsos negativos ($FN$) y verdaderos negativos ($TN$). En las 281 ventanas de prueba se obtuvieron $TP=4$, $FP=17$, $FN=2$ y $TN=258$. [Cálculo de métricas](../../services/detection/evaluation.py)

| Resultado | Fórmula | Sustitución en prueba |
|---|---|---|
| Tasa de alertas | $(TP+FP)/(TP+FP+FN+TN)$ | $`21/281=7.47\%`$ |
| Precisión | $TP/(TP+FP)$ | $`4/21=19.05\%`$ |
| Sensibilidad (*recall*) | $TP/(TP+FN)$ | $`4/6=66.67\%`$ |
| F1 | $2TP/(2TP+FP+FN)$ | $`8/27=29.63\%`$ |

Los porcentajes se redondean a dos decimales. La alternativa se eligió antes de evaluar la prueba, por su F1 de validación de 33,33 % frente al 24,24 % de la base. Las métricas miden la recuperación de anomalías con referencia sintética en este experimento.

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
