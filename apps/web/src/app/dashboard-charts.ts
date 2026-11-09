import { Component, computed, input } from '@angular/core';
import { Alert, formatScore, Prediction, PRIORITIES, Priority } from './dashboard-data';

const BIN_WIDTH = 0.05;
const PLOT_LEFT = 35;
const PLOT_WIDTH = 462;
const PLOT_HEIGHT = 117;
const PLOT_BOTTOM = 130;

@Component({
  selector: 'app-dashboard-charts',
  templateUrl: './dashboard-charts.html',
  styleUrl: './dashboard-charts.css',
})
export class DashboardCharts {
  readonly predictions = input.required<Prediction[]>();
  readonly alerts = input.required<Alert[]>();
  readonly threshold = input.required<number>();
  readonly compact = input(false);
  readonly selectedScore = input<number | null>(null);
  readonly scoreLabel = input('');
  readonly formatScore = formatScore;
  readonly plotBottom = PLOT_BOTTOM;
  readonly plotLeft = PLOT_LEFT;
  readonly plotRight = PLOT_LEFT + PLOT_WIDTH;

  readonly composition = computed(() => {
    const predictions = this.predictions();
    const anomalous = predictions.filter((row) => row.anomalous).length;
    return { normal: predictions.length - anomalous, anomalous, share: anomalous / (predictions.length || 1) };
  });

  readonly priorityCounts = computed(() => {
    const counts: Record<Priority, number> = { high: 0, medium: 0, low: 0 };
    for (const alert of this.alerts()) counts[alert.priority]++;
    const max = Math.max(1, ...Object.values(counts));
    return (Object.keys(PRIORITIES) as Priority[]).map((priority) => ({
      priority, label: PRIORITIES[priority], count: counts[priority], width: counts[priority] * 100 / max,
    }));
  });

  readonly histogram = computed(() => {
    const predictions = this.predictions();
    const values = [...predictions.map(({ score }) => score), this.threshold(), this.threshold() + 0.10,
      this.selectedScore() ?? this.threshold()];
    const first = Math.floor(Math.min(...values) / BIN_WIDTH);
    const last = Math.max(first + 1, Math.ceil(Math.max(...values) / BIN_WIDTH));
    const width = PLOT_WIDTH / (last - first);
    const bins = Array.from({ length: last - first }, () => ({ normal: 0, anomalous: 0 }));
    for (const row of predictions) {
      const index = Math.min(bins.length - 1, Math.floor(row.score / BIN_WIDTH) - first);
      bins[index][row.anomalous ? 'anomalous' : 'normal']++;
    }
    const peak = Math.max(1, ...bins.map((bin) => bin.normal + bin.anomalous));
    const step = Math.ceil(peak / 4);
    const height = (count: number) => PLOT_HEIGHT * count / (step * 4);
    return {
      thresholdX: PLOT_LEFT + (this.threshold() / BIN_WIDTH - first) * width,
      highX: PLOT_LEFT + ((this.threshold() + 0.10) / BIN_WIDTH - first) * width,
      selectedX: this.selectedScore() === null ? null : PLOT_LEFT + (this.selectedScore()! / BIN_WIDTH - first) * width,
      ticks: Array.from({ length: 5 }, (_, i) => ({ value: i * step, y: PLOT_BOTTOM - height(i * step) })),
      edges: Array.from({ length: bins.length + 1 }, (_, i) => ({
        label: ((i + first) * BIN_WIDTH).toFixed(2), x: PLOT_LEFT + i * width,
      })),
      bars: bins.map((bin, i) => ({
        ...bin, x: PLOT_LEFT + (i + 0.18) * width, width: width * 0.64,
        normalHeight: height(bin.normal), anomalousHeight: height(bin.anomalous),
        label: `${((i + first) * BIN_WIDTH).toFixed(2)}–${((i + first + 1) * BIN_WIDTH).toFixed(2)}`,
      })),
    };
  });
}
