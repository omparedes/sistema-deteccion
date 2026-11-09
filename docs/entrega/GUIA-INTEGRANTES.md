# Guía breve para los dos integrantes

El sistema demuestra un flujo de investigación con datos sintéticos. Una anomalía indica actividad atípica que requiere revisión; no confirma una fuga. La validación con una empresa real permanece pendiente.

**Sprint 1** recibe tres fuentes CSV diferentes, conserva procedencia RAW, normaliza identidades, fechas y tamaños, separa errores y duplicados, y calcula once características por trabajador y ventana de 60 minutos. Se obtuvieron 2.102 ventanas: 1.334 de entrenamiento, 487 de validación y 281 de prueba.

**Sprint 2** entrenó Isolation Forest únicamente con las ventanas de entrenamiento. Este algoritmo usa divisiones aleatorias para aislar observaciones; algunas actividades atípicas se aíslan con recorridos más cortos. Se compararon dos configuraciones en validación. La seleccionada tiene 200 árboles, `max_samples=512`, `contamination=0.05` y semilla 42. Los resultados ya guardados produjeron 21 alertas entre 281 ventanas de prueba. La persistencia en Supabase se verificó anteriormente; la modalidad entregable funciona sin ella.

**HU07** permite explorar los resultados y realizar nuevas inferencias. Sus seis secciones son Monitoreo de anomalías, Laboratorio de detección, Trazabilidad de actividades, Comparador, Modelo y evaluación, y Evidencias y capacitación. Cuenta con catorce funciones implementadas; la aceptación académica formal sigue pendiente. No implica implementar HU08/HU09.

Para iniciar, seguir [INICIO-WINDOWS](INICIO-WINDOWS.md): instalar requisitos, abrir API en 8007 y Angular en 4207. No ejecutar generadores, entrenamiento ni scripts SQL para la exposición.

En una alerta revisar trabajador sintético, intervalo Lima, volumen, operaciones, puntuación, prioridad y explicación. En Trazabilidad, EMP009 permite seguir doce eventos auténticos del conjunto sintético, su referencia de archivo/fila, normalización, ventana, vector y resultado histórico. La interfaz consulta proyecciones verificadas de esas relaciones. Los CSV originales sintéticos se conservan en el repositorio.

El laboratorio transforma los recuentos introducidos en las mismas once características y llama al bosque guardado. `score = -score_samples`; el umbral es `-offset_ = 0,5538245287017294`. Una puntuación estrictamente mayor se clasifica anómala. El nivel alto empieza en umbral + 0,10 y el medio en umbral + 0,05; estas bandas presentan prioridad operativa, no probabilidades ni explicación causal del bosque. El nuevo resultado no se guarda en PostgreSQL. Los escenarios habitual, anómalo y alto producen aproximadamente 0,372284 / 0,717799 / 0,846314.

Para explicar evaluación, distinguir la selección en validación de la medición final en prueba. En prueba hubo 258 verdaderos negativos, 17 falsos positivos, 2 falsos negativos y 4 verdaderos positivos. Precision = 4/21 = 19,05 %; Recall = 4/6 = 66,67 %; F1 = 8/27 = 29,63 %. Son métricas agregadas de referencia sintética y muestran limitaciones relevantes. Las etiquetas individuales no se distribuyen ni se utilizan como características.

El perfil resume ventanas sintéticas; solo muestra puntuaciones donde ya existen predicciones guardadas de prueba. El comparador permite enfrentar dos actividades y sus once valores; aumentar un único valor no garantiza un incremento monotónico de puntuación. La ficha es un recurso imprimible y los gráficos históricos son una instantánea del experimento.

Para diez minutos, el primer integrante puede explicar fuentes, normalización, ventanas y trazabilidad; el segundo, modelo, laboratorio, comparación y métricas. Ambos deben practicar iniciar el sistema e interpretar una alerta. Usar el recorrido guiado de diez minutos y terminar mostrando limitaciones y revisión humana. La distribución de tareas es una propuesta de práctica, no evidencia de reuniones realizadas.
