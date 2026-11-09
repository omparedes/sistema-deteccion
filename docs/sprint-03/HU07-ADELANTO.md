# HU07 · Adelanto del dashboard de anomalías

La segunda entrega integra los recursos de demostración en el clon. Consulta la [guía Windows](../entrega/INICIO-WINDOWS.md) y las [pruebas locales](../entrega/PRUEBAS-LOCALES.md) para ejecutar el centro sin credenciales.

**Estado al 6 de noviembre de 2026** · Iniciada, versión funcional para demostración local. Los 8 SP siguen siendo la estimación de la historia completa.

**Ampliación del 7 de noviembre de 2026** · Centro integrado de seis secciones implementado para la revisión del responsable. La aceptación y el cierre formal de HU07 continúan pendientes. Se conserva el registro previo del adelanto.

## Avance y evidencias

| Fecha | Tarea realizada | Evidencia | Estado |
|---|---|---|---|
| 2026-11-06 | Revisar frontend, API y resultados persistidos del Sprint 2 | `apps/web` tenía un README y la API ofrecía `/health`. La corrida `run-02` conserva las predicciones y alertas verificadas. | Realizada |
| 2026-11-06 | Inicializar Angular dentro de `apps/web` y preparar la proyección de datos | [Frontend](../../apps/web/README.md) y [exportador](../../scripts/dashboard/export_snapshot.py). | Implementada |
| 2026-11-06 | Mostrar indicadores, registro, búsqueda, filtros y detalle | [Página principal](../../apps/web/src/app/app.html) e [inspector](../../apps/web/src/app/alert-detail.html). | Implementada |
| 2026-11-06 | Graficar puntuaciones, prioridades y clasificación de prueba | [Visualizaciones](../../apps/web/src/app/dashboard-charts.html) calculadas desde el snapshot. | Implementada |
| 2026-11-06 | Compilar, probar en navegador y preparar evidencia visual | Compilación Angular de producción, [cinco pruebas Chromium](../../apps/web/tests/dashboard.browser.cjs) y captura de la vista a 1440 px. | Verificada |
| 2026-11-06 | Incorporar el laboratorio de inferencia local con el modelo seleccionado | [Servicio de inferencia](../../services/detection/laboratory.py), endpoint FastAPI y [sección Angular](../../apps/web/src/app/laboratory.html). | Implementada y verificada |

El snapshot toma de `run-02` las 281 puntuaciones y clasificaciones de prueba y las 21 alertas con sus estados, prioridades, explicaciones y hechos observados. El exportador coteja la huella de las 2.102 ventanas originales de HU03 y valida el vínculo de cada alerta con su predicción y ventana. Los identificadores de trabajadores son sintéticos y las horas se muestran en Lima. Los estados corresponden a la corrida capturada.

La consulta histórica obtiene la proyección por HTTP local mediante un servicio separado. El backend expone `/health` y el endpoint de inferencia local `/api/lab/analyze`. La conexión del historial con un endpoint de solo lectura queda para una etapa autorizada si se incorpora al criterio de cierre.

## Verificación de la demostración

- La lista ofrece los 21 registros y los gráficos concilian 260 ventanas normales y 21 anómalas. Por prioridad hay 0 altas, 8 medias y 13 bajas. Las 21 alertas del snapshot están abiertas.
- Chromium verificó filtros por prioridad y estado, búsqueda por trabajador e identificador, selección mediante teclado, detalle y puntuación correspondientes, y recuperación tras un error de carga. Se comprobó el ancho de página en 1440, 1280 y 390 px.
- Las peticiones observadas se limitaron al origen local. Se cotejaron el JSON servido con el bundle y los campos autorizados con `run-02`. Las huellas de `run-02` y HU03 coincidieron con las verificadas previamente.

## Demostración junto al notebook del Sprint 2

1. Inicia el dashboard siguiendo la [guía](../../apps/web/README.md). Identifica el snapshot V2 y las 2.102 ventanas de HU03.
2. Relaciona las 281 predicciones con la partición de prueba mostrada en el [notebook](../../demo/notebook/Sprint_02_Isolation_Forest.ipynb). Señala el umbral del modelo y las distribuciones que muestra el tablero.
3. Filtra por prioridad media y abre una alerta. Compara su puntuación, hora, explicación y características con la evidencia del Sprint 2.
4. Limpia los filtros para recuperar los 21 registros. Explica que son señales de revisión sobre actividad sintética.

## Cierre pendiente

Queda validar la demostración con el responsable y contrastar el alcance con los criterios de aceptación definitivos de HU07. El alcance actual cubre la vista local y su interacción. El backlog conserva los 8 SP previstos para la historia completa.

## Laboratorio de detección

La sección analiza entradas sintéticas nuevas en ventanas de 60 minutos. El backend carga una vez el artefacto seleccionado de `run-02`, validando su huella y las versiones del entorno mediante el cargador del Sprint 2. Reutiliza `Model.predict` y `build_alerts` para obtener puntuación, clasificación y prioridad. El trabajador y el identificador de simulación se conservan como metadatos. Los volúmenes se introducen en MiB enteros y se convierten a bytes usando 1 MiB = 1.048.576 bytes.

| Entrada | Habitual | Inusual | Alto volumen |
|---|---:|---:|---:|
| Trabajador sintético | EMP002 | EMP009 | EMP020 |
| Operaciones | 9 | 18 | 180 |
| Volumen en MiB | 4 | 350 | 50.000 |
| Operaciones fuera de horario | 0 | 16 | 170 |
| Destinos distintos | 1 | 3 | 12 |
| Operaciones sin destino | 1 | 0 | 8 |
| Descargas | 2 | 0 | 80 |
| Subidas web | 0 | 15 | 70 |
| Copias USB | 0 | 0 | 25 |

| Escenario | Puntuación obtenida | Clasificación | Prioridad |
|---|---:|---|---|
| Actividad habitual | 0,3722844823266079 | Normal | Sin alerta |
| Actividad inusual | 0,717799396921058 | Anómala | Alta |
| Alto volumen | 0,8463144030314408 | Anómala | Alta |

El umbral original es **0,5538245287017294**. La lógica vigente asigna prioridad alta a partir de **0,6538245287017294**. Los dos escenarios anómalos superaron ese valor al ejecutarse contra el modelo real. Las explicaciones describen los recuentos de entrada y sus características derivadas. Cada respuesta lleva `saved=false` y la interfaz la identifica como simulación local.

Pasaron tres pruebas de API y siete de navegador, incluidas las cinco del dashboard histórico. Se verificaron el vector de once variables, sus proporciones y orden, la paridad exacta con el motor del Sprint 2, el uso del modelo seleccionado, las validaciones y los errores de conexión. Las pruebas bloquean explícitamente cualquier llamada a entrenamiento o conexión a base de datos durante la inferencia. Las capturas del formulario, el resultado normal, la anomalía y la prioridad alta se entregan como evidencia visual.

### Demostración del laboratorio en tres minutos

1. **0:00–0:30.** Identifica el historial de prueba y desplázate al laboratorio. Explica la ventana de 60 minutos y el carácter sintético de los datos.
2. **0:30–1:15.** Selecciona «Actividad habitual» y pulsa «Analizar con Isolation Forest». Compara 0,372284 con el umbral 0,553825 y revisa las once características.
3. **1:15–2:00.** Analiza «Actividad inusual». Muestra su puntuación real, la clasificación anómala y la prioridad alta obtenida con la regla vigente.
4. **2:00–2:40.** Analiza «Alto volumen» y explica los valores de entrada. El modelo produce una señal de revisión sobre la actividad sintética.
5. **2:40–3:00.** Señala «No guardado en Supabase» y vuelve a los indicadores históricos de 281 predicciones y 21 alertas.

## Centro integral · ejecución del 7 de noviembre de 2026

El menú organiza Monitoreo general, Laboratorio de IA, Trazabilidad, Comparador, Modelo y evaluación, y Evidencias y capacitación. Las instancias se conservan al navegar para retener formularios, resultados y selección. Las simulaciones existen en memoria y los datos históricos se leen de los artefactos locales verificados.

| Funcionalidad solicitada | Estado dentro del encargo | Ubicación y evidencia |
|---|---|---|
| 01 · Trazabilidad de una anomalía | Implementada y verificada | Trazabilidad · [lector](../../services/detection/demonstration.py), [vista](../../apps/web/src/app/trace-view.html). EMP009 conserva doce eventos, sus referencias RAW y el vector original. |
| 02 · Comparador de dos actividades | Implementada y verificada | Comparador · [componente](../../apps/web/src/app/activity-comparison.ts). Admite dos simulaciones, dos históricas o una de cada origen. |
| 03 · Panel de evaluación | Implementado y verificado | Modelo y evaluación → Evaluación de prueba · [vista](../../apps/web/src/app/model-evaluation.html). Matriz 258/17/2/4 y métricas originales. |
| 04 · Línea de tiempo | Implementada y verificada | Trazabilidad · [vista temporal](../../apps/web/src/app/trace-view.html). Los puntos conservan marcas reales y horario calculado con el directorio original. |
| 05 · Explicación visual de puntuación | Implementada y verificada | Laboratorio y Monitoreo · [histograma](../../apps/web/src/app/dashboard-charts.html). Umbrales de anomalía y prioridad alta, más marcador seleccionado. |
| 06 · Modelo base frente al seleccionado | Implementada y verificada | Modelo y evaluación → Comparación de modelos. Ambas configuraciones muestran validación sobre 487 ventanas. |
| 07 · Reproducción paso a paso | Implementada y verificada | Trazabilidad. Ocho etapas con Anterior, Siguiente, Reiniciar y Ver explicación. Se identifica como reproducción histórica. |
| 08 · Perfil de trabajador | Implementado y verificado | Comparador → Perfil del trabajador. EMP009 tiene 72 ventanas descriptivas, 14 puntuadas y dos anomalías de prueba. |
| 09 · Parámetros didácticos | Implementados y verificados | Modelo y evaluación → Parámetros. Explicaciones de las dos configuraciones y sus límites de interpretación. |
| 10 · Falso positivo | Agregado y análisis privado verificados | Evaluación de prueba muestra 17 y su definición. Un caso individual de la evaluación real está únicamente en el notebook privado. |
| 11 · Falso negativo | Agregado y análisis privado verificados | Evaluación de prueba muestra dos y su efecto sobre Recall. El caso individual permanece en el notebook privado. |
| 12 · Ficha de alerta | Implementada y verificada | Evidencias → Ficha de alerta · [vista](../../apps/web/src/app/evidence-center.html). Impresión HTML y PDF de una página comprobados. |
| 13 · Escenarios guiados | Implementados y verificados | Laboratorio · [componente existente ampliado](../../apps/web/src/app/laboratory.ts). Reinicio y comparación de inferencias nuevas. |
| 14 · Experimento completo | Implementado y verificado | Modelo y evaluación → Experimento completo. Siete etapas desde preparación hasta demostración, basadas en los artefactos guardados. |

### Origen y verificación de la trazabilidad

El lector reutiliza `read_valid_events`, `WindowPolicy`, `read_schedules` y `after_hours`. Los candidatos por trabajador e intervalo se cotejan con la huella de IDs y contenidos guardada por HU03. Cada evento contiene una referencia `csv-sha256:hash:fila`. Para mostrar RAW se comprueba el SHA-256 del CSV, la fila lógica y la identidad original del evento. Si una fuente RAW falta o cambia, su proyección se marca como no disponible.

En EMP009, la ventana local del 27 de septiembre de 20:00 a 21:00 reúne doce subidas web fuera de horario y 213.116.071 bytes. Su puntuación histórica 0,641203 conserva prioridad media. La ficha y las etapas leen este resultado guardado. El escenario nuevo EMP009 del laboratorio tiene otro vector y obtiene 0,717799 con prioridad alta. El identificador del trabajador queda fuera del vector del modelo.

### Endpoints y archivos

Se conservan `POST /api/lab/analyze` y `GET /health`. Se añadieron exclusivamente lecturas locales:

- `GET /api/demo/overview` presenta calidad, particiones, configuraciones y métricas agregadas.
- `GET /api/demo/windows` presenta las 281 ventanas de prueba con sus puntuaciones originales.
- `GET /api/demo/profile/{worker}` describe las ventanas disponibles y sus medianas, incluyendo la referencia de entrenamiento.
- `GET /api/demo/trace/{alert_id}` presenta la proyección segura de la alerta, su vector y los eventos con pertenencia verificada.

Archivos nuevos de código y pruebas de esta ampliación:

- `services/detection/demonstration.py` y `tests/test_demonstration.py`.
- `apps/web/src/app/demonstration-data.ts` centraliza los contratos, la selección y el estado de navegación.
- `model-evaluation.ts`, `model-evaluation.html`, `trace-view.ts`, `trace-view.html`, `trace-view.css`, `activity-comparison.ts`, `activity-comparison.html`, `activity-comparison.css`, `evidence-center.ts`, `evidence-center.html` y `evidence-center.css`, todos dentro de `apps/web/src/app/`.
- `apps/web/src/app/demo-panels.css`, `navigation.css` y `apps/web/tests/demonstration.browser.cjs`.

Archivos actualizados de esta ampliación:

- `apps/api/app/main.py` integra los endpoints de lectura.
- Los componentes `app`, `laboratory` y `dashboard-charts`, la hoja `src/styles.css` y `.gitignore` de `apps/web` integran navegación, comparación, umbrales e impresión.
- `apps/web/tests/dashboard.browser.cjs`, `laboratory.browser.cjs` y `tests/test_laboratory.py` verifican la navegación y las referencias de inferencia conservadas.
- Este informe, `apps/web/README.md`, el backlog y el estado interno registran el avance real.

Se reutilizaron las dependencias existentes. El análisis individual de errores está en `data/private/hu07/error-analysis.ipynb`, ejecutado con la referencia sintética de prueba y las predicciones guardadas. Sus salidas quedan en la carpeta privada.

### Pruebas, evidencia y límites

Pasaron siete pruebas de backend y diez de navegador, además de la compilación de producción. Se probaron menús, conservación del formulario, clasificación y puntuaciones de los tres escenarios, comparación de orígenes, perfil, etapas, selección de eventos, matrices, errores de conexión, impresión y recorridos. Las vistas se comprobaron a 1920 px y 390 px. La pertenencia de eventos y los valores de evaluación se cotejaron con los artefactos originales.

Las catorce capturas se organizan en `apps/web/public/evidence/`. Cada nombre tiene una versión de 1920 × 1080 y otra `.full.png` con el contenido completo. El manifiesto registra su origen. `ficha-EMP009.pdf` contiene una página. Los enlaces del centro de evidencias permiten abrir y descargar las capturas. Estos archivos generados están excluidos de Git.

Las capturas se generaron fuera del directorio observado por el servidor de desarrollo y se copiaron después de las pruebas, para evitar recargas automáticas durante la captura. Se corrigieron etiquetas accesibles de los selectores y esperas de actualización de Angular detectadas durante la validación.

El historial representa el snapshot verificado y las simulaciones son inferencias locales en memoria. Las ventanas de entrenamiento y validación del perfil conservan sus características, pero no reciben puntuaciones nuevas. Los casos individuales con etiquetas están disponibles exclusivamente en el notebook privado. La evaluación usa datos sintéticos y seis positivos de prueba, lo que limita las conclusiones sobre actividad empresarial.

### Recorrido de capacitación de diez minutos

| Tramo | Contenido | Apoyo y reparto sugerido |
|---|---|---|
| 0:00–1:00 | Problema de investigación y alcance sintético | Integrante 1 presenta el contexto de consultoría de software y la necesidad de revisar actividades atípicas. |
| 1:00–2:00 | Preparación, ventanas y particiones | Experimento completo, con las cifras originales. |
| 2:00–3:00 | Entrenamiento y selección | Dos configuraciones, criterio F1 de validación y separación del test. |
| 3:00–4:00 | Evaluación y errores | Matriz, Precision, Recall y límite de seis positivos. |
| 4:00–5:00 | Dashboard y registro de alertas | Integrante 2 muestra origen, filtros y estado del snapshot. |
| 5:00–6:30 | Inferencia habitual y anómala | Laboratorio con respuestas reales y gráfico de puntuación. |
| 6:30–8:00 | Trazabilidad de EMP009 | Ambos explican RAW, normalizado, huella de eventos, vector y resultado histórico. |
| 8:00–9:00 | Comparación y perfil | Actividades con orígenes diferenciados y medianas descriptivas. |
| 9:00–10:00 | Ficha, límites y próximos pasos | Identificar el material sintético, la revisión humana y la validación empresarial pendiente. |

La guía por módulo, dieciséis términos de glosario y preguntas de exposición están en Evidencias y capacitación. Los controles de recorrido de tres y diez minutos navegan por la aplicación y permiten volver a la navegación libre.

### Pendientes de aceptación de HU07

Corresponde al responsable revisar las pantallas y el material, confirmar los criterios académicos definitivos y registrar su aceptación real. Los 8 SP conservan la estimación original. La ampliación implementa las catorce funcionalidades dentro del alcance de demostración autorizado.
