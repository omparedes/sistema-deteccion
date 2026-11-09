import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { AlertDetail } from './alert-detail';
import { DashboardCharts } from './dashboard-charts';
import { Laboratory } from './laboratory';
import { DemoState, SECTIONS } from './demonstration-data';
import { ModelEvaluation } from './model-evaluation';
import { TraceView } from './trace-view';
import { ActivityComparison } from './activity-comparison';
import { EvidenceCenter } from './evidence-center';
import {
  AlertStatus, DashboardData, DashboardSnapshot, formatDay, formatNumber, formatScore, formatTime,
  PRIORITIES, Priority, STATUSES,
} from './dashboard-data';

@Component({
  selector: 'app-root',
  imports: [DashboardCharts, AlertDetail, Laboratory, ModelEvaluation, TraceView, ActivityComparison, EvidenceCenter],
  templateUrl: './app.html',
  styleUrls: ['./app.css', './navigation.css']
})
export class App implements OnInit {
  protected readonly state = inject(DemoState);
  protected readonly sections = SECTIONS;
  protected readonly sectionTitle = computed(() => this.state.active() === 'monitor' ? 'Monitoreo de anomalías' : SECTIONS.find(s => s.id === this.state.active())!.label);
  private readonly data = inject(DashboardData);
  protected readonly snapshot = signal<DashboardSnapshot | null>(null);
  protected readonly failed = signal(false);
  protected readonly query = signal('');
  protected readonly priority = signal<Priority | ''>('');
  protected readonly status = signal<AlertStatus | ''>('');
  protected readonly selectedId = signal<string | null>(null);
  protected readonly priorities = PRIORITIES;
  protected readonly statuses = STATUSES;
  protected readonly priorityKeys = Object.keys(PRIORITIES) as Priority[];
  protected readonly statusKeys = Object.keys(STATUSES) as AlertStatus[];
  protected readonly formatDay = formatDay;
  protected readonly formatTime = formatTime;
  protected readonly formatNumber = formatNumber;
  protected readonly formatScore = formatScore;

  protected readonly statusCounts = computed(() => {
    const counts: Record<AlertStatus, number> = { open: 0, reviewing: 0, closed: 0 };
    for (const alert of this.snapshot()?.alerts ?? []) counts[alert.status]++;
    return counts;
  });

  protected readonly visibleAlerts = computed(() => {
    const text = this.query().trim().toLocaleLowerCase('es-PE');
    return (this.snapshot()?.alerts ?? []).filter((alert) =>
      (!this.priority() || alert.priority === this.priority()) &&
      (!this.status() || alert.status === this.status()) &&
      (!text || `${alert.id} ${alert.worker} ${alert.explanation}`.toLocaleLowerCase('es-PE').includes(text)),
    );
  });

  protected readonly selectedAlert = computed(() => {
    const rows = this.visibleAlerts();
    return rows.find((row) => row.id === this.selectedId()) ?? rows.at(0) ?? null;
  });

  ngOnInit() { this.load(); }

  protected load() {
    this.failed.set(false);
    this.data.load().subscribe({
      next: (snapshot) => this.snapshot.set(snapshot),
      error: () => this.failed.set(true),
    });
  }

  protected setPriority(value: string) { this.priority.set(value as Priority | ''); }
  protected setStatus(value: string) { this.status.set(value as AlertStatus | ''); }

  protected clearFilters() {
    this.query.set('');
    this.priority.set('');
    this.status.set('');
  }
}
