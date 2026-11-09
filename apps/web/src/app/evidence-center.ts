import { Component, effect, inject, input, signal } from '@angular/core';
import { Alert, formatDay, formatScore, formatTime, PRIORITIES, STATUSES } from './dashboard-data';
import { DemoData, DemoState, Trace } from './demonstration-data';
import { FEATURE_LABELS } from './laboratory';

@Component({ selector: 'app-evidence-center', templateUrl: './evidence-center.html', styleUrls: ['./demo-panels.css', './evidence-center.css'] })
export class EvidenceCenter {
  readonly alerts = input.required<Alert[]>();
  protected readonly state = inject(DemoState);
  private readonly data = inject(DemoData);
  protected readonly tab = signal('sheet');
  protected readonly sheet = signal<Trace | null>(null);
  protected readonly failed = signal(false);
  protected readonly priorities = PRIORITIES;
  protected readonly statuses = STATUSES;
  protected readonly labels = FEATURE_LABELS;
  protected readonly day = formatDay;
  protected readonly time = formatTime;
  protected readonly score = formatScore;
  protected readonly number = new Intl.NumberFormat('es-PE', { maximumFractionDigits: 6 }).format;
  protected readonly captures = [
    ['01-monitoreo.png', 'Dashboard general'], ['02-laboratorio.png', 'Laboratorio de inferencia'],
    ['03-habitual.png', 'Inferencia habitual'], ['04-anomala-alta.png', 'Inferencia anómala de prioridad alta'],
    ['05-comparador.png', 'Comparación de actividades'], ['06-trazabilidad.png', 'Trazabilidad de EMP009'],
    ['07-linea-tiempo.png', 'Línea de tiempo verificada'], ['08-vector.png', 'Ventana y once características'],
    ['09-histograma.png', 'Puntuación y umbrales'], ['10-matriz.png', 'Matriz de confusión'],
    ['11-modelos.png', 'Comparación de modelos'], ['12-experimento.png', 'Experimento completo'],
    ['13-ficha.png', 'Ficha imprimible'], ['14-perfil.png', 'Perfil descriptivo del trabajador'],
  ];
  protected readonly glossary = [
    ['Machine Learning no supervisado', 'Aprende una representación de regularidades sin usar etiquetas de incidente como objetivo de ajuste.'],
    ['Isolation Forest', 'Bosque que aísla observaciones mediante divisiones aleatorias. Una observación aislada con pocas divisiones puede recibir mayor puntuación de atipicidad.'],
    ['Entrenamiento', 'Construcción del bosque usando exclusivamente las 1.334 ventanas de entrenamiento.'],
    ['Inferencia', 'Cálculo de la puntuación de una entrada mediante el bosque guardado.'],
    ['Característica', 'Variable numérica del vector. Se usan once, en el mismo orden que en entrenamiento.'],
    ['Ventana temporal', 'Intervalo de 60 minutos [inicio, fin) que agrupa actividad de un trabajador sintético.'],
    ['Anomalía', 'Ventana cuya puntuación supera el umbral operativo. Requiere interpretación y revisión.'],
    ['Umbral', 'Límite de clasificación. El experimento seleccionado usa 0,5538245287017294.'],
    ['Precision', 'Verdaderos positivos divididos por todas las predicciones positivas. En prueba, 4/21.'],
    ['Recall', 'Verdaderos positivos divididos por todos los positivos de referencia. En prueba, 4/6.'],
    ['F1-score', 'Media armónica de Precision y Recall. En prueba, 29,63 %.'],
    ['Falso positivo', 'Predicción anómala con referencia sintética negativa. Se observaron 17 en prueba.'],
    ['Falso negativo', 'Referencia sintética positiva con predicción normal. Se observaron 2 en prueba.'],
    ['Contamination', 'Parámetro que participa en la fijación del umbral a partir de puntuaciones de entrenamiento.'],
    ['Validación', '487 ventanas usadas para comparar configuraciones y seleccionar el modelo.'],
    ['Conjunto de prueba', '281 ventanas reservadas para medir el modelo después de la selección.'],
  ];
  protected readonly modules = [
    ['Monitoreo general', 'Snapshot sanitizado de run-02. Permite estudiar las 281 predicciones y 21 alertas.', '¿Son datos empresariales observados?', 'Son datos sintéticos. La validación empresarial está pendiente.'],
    ['Laboratorio de IA', 'Entradas nuevas procesadas por FastAPI y el modelo seleccionado, con saved=false.', '¿La puntuación es una probabilidad de fuga?', 'Es una puntuación de atipicidad obtenida como −score_samples.'],
    ['Trazabilidad de actividades', 'Referencias RAW, IDs normalizados y huella de los eventos que forman la ventana.', '¿Se relacionaron solo por fecha?', 'La pertenencia se coteja con IDs, contenidos, referencias de fila y huellas originales.'],
    ['Comparador', 'Ventanas históricas, simulaciones nuevas y medianas descriptivas por trabajador.', '¿Más volumen siempre aumenta la puntuación?', 'No hay una garantía monotónica. Se muestran los resultados reales del bosque.'],
    ['Modelo y evaluación', 'Métricas agregadas del informe original y configuraciones medidas sobre validación.', '¿Por qué la alternativa fue seleccionada?', 'Obtuvo mayor F1 de validación, con un intercambio entre Precision y Recall.'],
    ['Evidencias y capacitación', 'Ficha, guiones, glosario y capturas de la aplicación implementada.', '¿La ficha confirma un incidente?', 'Documenta actividad sintética atípica que requiere revisión.'],
  ];
  constructor() {
    effect((onCleanup) => {
      const id = this.state.traceId() ?? this.alerts().find(a => a.worker === 'EMP009' && a.start === '2026-09-28T01:00:00Z')?.id ?? this.alerts()[0]?.id;
      if (!id) return;
      this.sheet.set(null); this.failed.set(false);
      const request = this.data.trace(id).subscribe({ next: data => this.sheet.set(data), error: () => this.failed.set(true) });
      onCleanup(() => request.unsubscribe());
    });
  }
  protected print() { window.print(); }
}
