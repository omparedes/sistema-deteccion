import { HttpClient } from '@angular/common/http';
import { Component, computed, inject, signal } from '@angular/core';
import { forkJoin, Subscription } from 'rxjs';
import { DemoData, DemoState, HistoricalWindow, Profile } from './demonstration-data';
import { FEATURE_LABELS, SCENARIOS, Simulation } from './laboratory';
import { formatDay, formatScore, formatTime, PRIORITIES } from './dashboard-data';

interface Candidate {
  id: string; worker: string; name: string; origin: string; features: Record<string, number>;
  score: number; threshold: number; classification: 'normal' | 'anomalous'; priority: keyof typeof PRIORITIES | null;
}

@Component({ selector: 'app-activity-comparison', templateUrl: './activity-comparison.html', styleUrls: ['./demo-panels.css', './activity-comparison.css'] })
export class ActivityComparison {
  protected readonly tab = signal('activities');
  protected readonly state = inject(DemoState);
  private readonly data = inject(DemoData);
  private readonly http = inject(HttpClient);
  protected readonly historical = signal<HistoricalWindow[]>([]);
  protected readonly leftId = signal('');
  protected readonly rightId = signal('');
  protected readonly profile = signal<Profile | null>(null);
  protected readonly selectedWindow = signal('');
  protected readonly failed = signal('');
  protected readonly busy = signal(false);
  protected readonly labels = FEATURE_LABELS;
  protected readonly keys = Object.keys(FEATURE_LABELS);
  protected readonly priorities = PRIORITIES;
  protected readonly score = formatScore;
  protected readonly day = formatDay;
  protected readonly time = formatTime;
  protected readonly value = new Intl.NumberFormat('es-PE', { maximumFractionDigits: 6 }).format;
  protected readonly workers = Array.from({ length: 25 }, (_, i) => `EMP${String(i + 1).padStart(3, '0')}`);
  private profileRequest?: Subscription;

  protected readonly candidates = computed<Candidate[]>(() => [
    ...this.state.simulations().map((row, i) => ({ ...row, id: row.simulation_id,
      name: `Simulación ${i + 1} · ${row.worker} · ${formatScore(row.score)}`, origin: 'Simulación nueva · sin guardar' })),
    ...this.historical().map(row => ({ ...row, name: `Histórica · ${row.worker} · ${formatDay(row.start)} ${formatTime(row.start)} · ${formatScore(row.score)}`, origin: 'Histórica · prueba / run-02' })),
  ]);
  protected readonly left = computed(() => this.candidates().find(r => r.id === this.leftId()) ?? this.candidates().at(0) ?? null);
  protected readonly right = computed(() => this.candidates().find(r => r.id === this.rightId()) ?? this.candidates().at(1) ?? null);
  protected readonly pair = computed(() => [this.left(), this.right()]);
  protected readonly differences = computed(() => {
    const a = this.left(), b = this.right();
    return a && b ? this.keys.map(key => ({ key, a: a.features[key], b: b.features[key], delta: b.features[key] - a.features[key], max: Math.max(a.features[key], b.features[key], 1) })) : [];
  });
  protected readonly current = computed(() => this.profile()?.windows.find(w => w.id === this.selectedWindow()) ?? this.profile()?.windows.at(0) ?? null);
  protected readonly operationBars = computed(() => {
    const windows = this.profile()?.windows ?? [];
    const max = Math.max(1, ...windows.map(w => w.features['operation_count']));
    return windows.map(w => ({ ...w, height: 100 * w.features['operation_count'] / max }));
  });

  constructor() {
    this.data.windows.subscribe({ next: (rows) => this.historical.set(rows), error: () => this.failed.set('No se pudieron leer las ventanas históricas.') });
    this.loadProfile('EMP009');
  }
  protected analyzePresets() {
    this.busy.set(true); this.failed.set('');
    forkJoin(SCENARIOS.map(s => this.http.post<Simulation>('/api/lab/analyze', s.activity))).subscribe({
      next: (rows) => {
        for (const row of rows) this.state.add(row);
        this.leftId.set(rows[0].simulation_id); this.rightId.set(rows[1].simulation_id); this.busy.set(false);
      },
      error: () => { this.failed.set('No se pudieron analizar los escenarios. Comprueba la API local.'); this.busy.set(false); },
    });
  }
  protected loadProfile(worker: string) {
    this.profileRequest?.unsubscribe(); this.profile.set(null);
    this.profileRequest = this.data.profile(worker).subscribe({ next: (data) => { this.profile.set(data); this.selectedWindow.set(''); }, error: () => this.failed.set('El perfil seleccionado no está disponible.') });
  }
}
