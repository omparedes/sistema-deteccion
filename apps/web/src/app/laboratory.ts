import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { formatScore, Priority, PRIORITIES } from './dashboard-data';
import { DemoState } from './demonstration-data';

type NumericField = 'operations' | 'volume_mib' | 'off_hours' | 'destinations' |
  'missing_destinations' | 'downloads' | 'uploads' | 'usb_copies';
export type Activity = { worker: string } & Record<NumericField, number | null>;
export interface Simulation {
  simulation_id: string;
  worker: string;
  score: number;
  threshold: number;
  classification: 'normal' | 'anomalous';
  priority: Priority | null;
  features: Record<string, number>;
  feature_columns: string[];
  explanation: string;
  saved: false;
  run: string;
  model_name: string;
}

export const SCENARIOS: { name: string; caption: string; activity: Activity }[] = [
  { name: 'Actividad habitual', caption: 'Pocas operaciones en horario laboral', activity: {
    worker: 'EMP002', operations: 9, volume_mib: 4, off_hours: 0, destinations: 1,
    missing_destinations: 1, downloads: 2, uploads: 0, usb_copies: 0,
  } },
  { name: 'Actividad inusual', caption: 'Subidas web y actividad fuera de horario', activity: {
    worker: 'EMP009', operations: 18, volume_mib: 350, off_hours: 16, destinations: 3,
    missing_destinations: 0, downloads: 0, uploads: 15, usb_copies: 0,
  } },
  { name: 'Alto volumen', caption: 'Muchas operaciones fuera de horario', activity: {
    worker: 'EMP020', operations: 180, volume_mib: 50000, off_hours: 170, destinations: 12,
    missing_destinations: 8, downloads: 80, uploads: 70, usb_copies: 25,
  } },
];

export const FEATURE_LABELS: Record<string, string> = {
  operation_count: 'Operaciones', total_bytes: 'Volumen en bytes', operations_per_hour: 'Operaciones por hora',
  off_hours_count: 'Fuera de horario', off_hours_ratio: 'Proporción fuera de horario',
  distinct_destination_count: 'Destinos distintos', missing_destination_count: 'Sin destino',
  missing_destination_ratio: 'Proporción sin destino', download_count: 'Descargas',
  upload_count: 'Subidas web', usb_copy_count: 'Copias USB',
};

@Component({
  selector: 'app-laboratory',
  templateUrl: './laboratory.html',
  styleUrl: './laboratory.css',
})
export class Laboratory {
  private readonly http = inject(HttpClient);
  protected readonly state = inject(DemoState);
  protected readonly scenarios = SCENARIOS;
  protected readonly activity = signal<Activity>({ ...SCENARIOS[0].activity });
  protected readonly activeScenario = signal<string | null>(SCENARIOS[0].name);
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  protected readonly result = signal<Simulation | null>(null);
  protected readonly priorities = PRIORITIES;
  protected readonly formatScore = formatScore;
  protected readonly featureLabels = FEATURE_LABELS;
  protected readonly formatValue = new Intl.NumberFormat('es-PE', { maximumFractionDigits: 6 }).format;
  protected readonly workers = Array.from({ length: 25 }, (_, i) => `EMP${String(i + 1).padStart(3, '0')}`);
  protected readonly fields: { key: NumericField; label: string; min: number; hint?: string }[] = [
    { key: 'operations', label: 'Operaciones', min: 1 },
    { key: 'volume_mib', label: 'Volumen de archivos (MiB)', min: 0, hint: '1 MiB = 1.048.576 bytes' },
    { key: 'off_hours', label: 'Operaciones fuera de horario', min: 0 },
    { key: 'destinations', label: 'Destinos distintos registrados', min: 0 },
    { key: 'missing_destinations', label: 'Operaciones sin destino', min: 0 },
    { key: 'downloads', label: 'Descargas', min: 0 },
    { key: 'uploads', label: 'Subidas web', min: 0 },
    { key: 'usb_copies', label: 'Copias USB', min: 0 },
  ];

  protected chooseScenario(index: number) {
    const scenario = SCENARIOS[index];
    this.activity.set({ ...scenario.activity });
    this.activeScenario.set(scenario.name);
    this.result.set(null);
    this.error.set('');
  }

  protected updateWorker(value: string) {
    this.activity.update((activity) => ({ ...activity, worker: value }));
    this.invalidateResult();
  }

  protected updateNumber(key: NumericField, target: EventTarget | null) {
    const value = (target as HTMLInputElement).valueAsNumber;
    this.activity.update((activity) => ({ ...activity, [key]: Number.isFinite(value) ? value : null }));
    this.invalidateResult();
  }

  private invalidateResult() {
    this.activeScenario.set(null);
    this.result.set(null);
    this.error.set('');
  }

  protected analyze(form: HTMLFormElement) {
    if (!form.reportValidity() || this.busy()) return;
    this.busy.set(true);
    this.result.set(null);
    this.error.set('');
    this.http.post<Simulation>('/api/lab/analyze', this.activity()).subscribe({
      next: (result) => { this.result.set(result); this.state.add(result); this.busy.set(false); },
      error: (response: HttpErrorResponse) => {
        const detail = response.error?.detail;
        const message = Array.isArray(detail) ? detail[0]?.msg : detail;
        this.error.set(typeof message === 'string'
          ? message.replace(/^Value error, /, '')
          : 'No se pudo completar el análisis. Comprueba que la API local está en ejecución y vuelve a intentar.');
        this.busy.set(false);
      },
    });
  }
}
