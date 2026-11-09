import { Component, computed, effect, inject, input, signal } from '@angular/core';
import { Alert, formatDay, formatScore, formatTime, PRIORITIES, STATUSES } from './dashboard-data';
import { DemoData, DemoState, Trace } from './demonstration-data';
import { FEATURE_LABELS } from './laboratory';

@Component({ selector: 'app-trace-view', templateUrl: './trace-view.html', styleUrls: ['./demo-panels.css', './trace-view.css'] })
export class TraceView {
  readonly alerts = input.required<Alert[]>();
  protected readonly state = inject(DemoState);
  private readonly data = inject(DemoData);
  protected readonly trace = signal<Trace | null>(null);
  protected readonly failed = signal(false);
  protected readonly step = signal(0);
  protected readonly eventIndex = signal(0);
  protected readonly explain = signal(false);
  protected readonly labels = FEATURE_LABELS;
  protected readonly priorities = PRIORITIES;
  protected readonly statuses = STATUSES;
  protected readonly number = new Intl.NumberFormat('es-PE', { maximumFractionDigits: 6 }).format;
  protected readonly score = formatScore;
  protected readonly day = formatDay;
  protected readonly time = formatTime;
  protected readonly eventTime = (iso: string) => new Intl.DateTimeFormat('es-PE', {
    timeZone: 'America/Lima', hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23',
  }).format(new Date(iso));
  protected readonly steps = ['Fuente', 'Evento RAW', 'Normalizado', 'Ventana de 60 minutos', 'Once características', 'Inferencia histórica', 'Puntuación', 'Alerta'];
  protected readonly explanations = [
    'Los CSV sintéticos tienen formatos distintos. La fuente y la fila se identifican mediante el hash del archivo original.',
    'El enlace RAW usa la referencia de archivo y número de fila. La exportación comprueba el archivo original; la entrega reducida consulta su proyección sanitizada verificada.',
    'La normalización conserva la identidad del evento y su referencia RAW. Unifica fechas UTC, operaciones y tamaños en bytes.',
    'La exportación coteja los eventos con la huella de IDs y contenidos registrada al construir la ventana.',
    'El vector numérico procede de la ventana original. Las tasas usan la exposición de 60 minutos y las proporciones dividen por el total de operaciones.',
    'La clasificación procede de la corrida histórica run-02. El recorrido permite consultar el resultado guardado y estudiar su procedimiento.',
    'La aplicación muestra −score_samples. Se compara con −offset_. El criterio anómalo es una desigualdad estricta.',
    'La alerta guarda una señal de actividad atípica para revisión. Su explicación describe hechos del vector, sin atribuir causalidad al modelo.',
  ];
  protected readonly currentEvent = computed(() => this.trace()?.events.at(this.eventIndex()) ?? null);
  protected readonly rawEntries = computed(() => Object.entries(this.currentEvent()?.raw ?? {}));
  protected readonly points = computed(() => {
    const trace = this.trace();
    if (!trace) return [];
    const start = Date.parse(trace.alert.window_start), duration = Date.parse(trace.alert.window_end) - start;
    return trace.events.map((event, index) => ({ ...event, index,
      x: 120 + 850 * (Date.parse(event.timestamp) - start) / duration,
      y: event.operation === 'file_download' ? 34 : event.operation === 'web_upload' ? 64 : event.operation === 'usb_copy' ? 94 : 124,
    }));
  });
  constructor() {
    effect((onCleanup) => {
      const id = this.state.traceId() ?? this.alerts().find(a => a.worker === 'EMP009' && a.start === '2026-09-28T01:00:00Z')?.id ?? this.alerts()[0]?.id;
      if (!id) return;
      this.trace.set(null); this.failed.set(false); this.eventIndex.set(0); this.step.set(0);
      const request = this.data.trace(id).subscribe({ next: (trace) => this.trace.set(trace), error: () => this.failed.set(true) });
      onCleanup(() => request.unsubscribe());
    });
  }
  protected choose(id: string) { this.state.traceId.set(id); }
  protected printSheet() {
    const trace = this.trace();
    if (trace) this.state.traceId.set(trace.alert.alert_id);
    this.state.active.set('evidence');
  }
}
