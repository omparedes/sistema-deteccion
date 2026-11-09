import copy
import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from sklearn.ensemble import IsolationForest

from services.data_pipeline.adapters import file_sha256
from services.data_pipeline.features import FEATURE_COLUMNS, digest
from services.detection import cli
from services.detection.alerts import build_alerts
from services.detection.evaluation import select_configuration, summarize, window_reference
from services.detection.model import fit_model, load_model, read_windows


class DetectionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.partitions, _ = cli.load_snapshot(cli.SNAPSHOT)

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def write_windows(self, *rows):
        path = self.root / "windows.jsonl"
        path.write_text("\n".join(json.dumps(row) for row in rows), encoding="utf-8")
        return path

    def test_snapshot_and_invalid_window_inputs(self):
        self.assertEqual({name: len(rows) for name, rows in self.partitions.items()},
                         {"train": 1334, "validation": 487, "test": 281})
        self.assertEqual(len(FEATURE_COLUMNS), 11)
        row = self.partitions["train"][0]
        for feature, value in [("operation_count", float("inf")), ("total_bytes", float("nan")),
                               ("injected_risk_event", 1)]:
            with self.subTest(feature=feature):
                bad = copy.deepcopy(row)
                bad["features"][feature] = value
                with self.assertRaisesRegex(ValueError, "Ventana inválida"):
                    read_windows(self.write_windows(bad))
        bad = copy.deepcopy(row)
        del bad["features"]["download_count"]
        with self.assertRaisesRegex(ValueError, "INVALID_FEATURE_COLUMNS"):
            read_windows(self.write_windows(bad))
        with self.assertRaisesRegex(ValueError, "duplicada"):
            read_windows(self.write_windows(row, row))
        with self.assertRaisesRegex(ValueError, "huella"):
            read_windows(self.write_windows(row), "bad-hash")

    def test_fit_rejects_held_out_dates_even_if_relabelled(self):
        row = copy.deepcopy(self.partitions["test"][0])
        with self.assertRaisesRegex(ValueError, "exclusivamente"):
            fit_model("base", [row])
        row["metadata"]["partition"] = "train"
        with self.assertRaisesRegex(ValueError, "exclusivamente"):
            fit_model("base", [row])

    def test_experiment_selection_order_and_model_reload(self):
        run = self.root / "experiment"
        original_fit = IsolationForest.fit
        calls = []

        def fit_only_features(model, matrix):
            self.assertEqual(matrix.shape, (1334, 11))
            calls.append("fit")
            return original_fit(model, matrix)

        def reference(_normalized, _sha, _labels, _windows, partition):
            calls.append(partition)
            return None, 0

        def choose(validation):
            calls.append("selected")
            return select_configuration(validation)

        with (patch.object(IsolationForest, "fit", fit_only_features),
              patch.object(cli, "window_reference", side_effect=reference),
              patch.object(cli, "select_configuration", side_effect=choose)):
            report = cli.run_experiment(cli.SNAPSHOT, cli.NORMALIZED, self.root / "labels.csv", run)
        self.assertEqual(calls, ["fit", "fit", "validation", "selected", "test"])
        self.assertEqual(set(report["validation"]), {"base", "alternativa"})
        self.assertEqual(report["selected"], "base")
        self.assertIsNone(report["test"]["metrics"])

        test = self.partitions["test"]
        model = load_model(run)
        restored = model.predict(test)
        self.assertEqual(restored, json.loads((run / "detections.json").read_text(encoding="utf-8")))
        repeat = fit_model("base", self.partitions["train"])
        self.assertEqual(repeat.metadata, model.metadata)
        self.assertEqual(repeat.predict(test), restored)
        exported = json.loads((run / "alerts.json").read_text(encoding="utf-8"))
        self.assertEqual(exported, build_alerts(test, restored))
        self.assertEqual(len(exported), report["test"]["anomalies"])

        infer = self.root / "infer"
        summary = cli.run_inference(run, self.write_windows(*test), infer)
        self.assertEqual(summary["windows"], 281)
        self.assertEqual((run / "alerts.json").read_bytes(), (infer / "alerts.json").read_bytes())
        with self.assertRaisesRegex(ValueError, "ya existe"):
            cli.run_inference(run, self.root / "windows.jsonl", infer)

    def test_label_join_ignores_other_periods_and_rejects_partial_coverage(self):
        normalized, labels = self.root / "normalized.jsonl", self.root / "labels.csv"
        start = "2026-09-21T05:00:00Z"
        events = [
            {"source": "endpoint", "source_event_id": key, "event_id": key, "user_id": "EMP001",
             "timestamp": stamp}
            for key, stamp in [("valid-1", start), ("valid-2", start), ("held-out", "2026-09-26T05:00:00Z")]
        ]
        normalized.write_text("\n".join(json.dumps({"status": "processed", "normalized_event": event})
                                        for event in events), encoding="utf-8")
        windows = [{"user_id": "EMP001", "window_id": "window", "window_start": start,
                    "window_end": "2026-09-21T06:00:00Z", "features": {"operation_count": 2},
                    "metadata": {"partition": "validation", "input_fingerprint_sha256": digest(sorted(
                        (event["event_id"], digest(event)) for event in events[:2]))}}]

        def evaluate(selected):
            with labels.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(("source", "raw_event_id", "synthetic_label", "injected_risk_event",
                                 "employee_code", "event_timestamp", "evaluation_period"))
                writer.writerows(("endpoint", key, "SYNTHETIC_EXPERIMENTAL_ONLY", risk,
                                  "EMP001", start, "validation") for key, risk in selected)
                writer.writerow(("endpoint", "held-out", "INVALID", "INVALID", "INVALID", "INVALID", "test"))
            return window_reference(normalized, file_sha256(normalized), labels, windows, "validation")

        self.assertEqual(evaluate([("valid-1", "0"), ("valid-2", "1")]), ({"window": True}, 2))
        self.assertEqual(evaluate([]), (None, 0))
        with self.assertRaisesRegex(ValueError, "incompleta"):
            evaluate([("valid-1", "0")])

    def test_metrics_and_selection(self):
        detections = [{"window_id": str(i), "anomaly_score": 0.7 if i < 2 else 0.3,
                       "classification": "anomalous" if i < 2 else "normal"} for i in range(5)]
        metrics = summarize(detections, dict(zip("01234", [True, False, True, False, False])))["metrics"]
        self.assertEqual(metrics["confusion"], {"tn": 2, "fp": 1, "fn": 1, "tp": 1})
        self.assertEqual([metrics[k] for k in ("precision", "recall", "f1")], [0.5, 0.5, 0.5])
        self.assertIsNone(summarize(detections, None)["metrics"])
        self.assertEqual(select_configuration({"base": {"metrics": metrics},
                                               "alternativa": {"metrics": {**metrics, "f1": 0.6}}}), "alternativa")
        self.assertEqual(select_configuration({"base": {"metrics": metrics},
                                               "alternativa": {"metrics": metrics}}), "base")

    def test_alert_content_and_priorities(self):
        windows = self.partitions["test"][:4]
        detections = [{"window_id": row["window_id"], "user_id": row["user_id"],
                       "anomaly_score": score, "threshold": 0.5, "model_version": "example",
                       "classification": "anomalous" if score > 0.5 else "normal"}
                      for row, score in zip(windows, (0.5, 0.51, 0.55, 0.60))]
        alerts = build_alerts(windows, detections)
        self.assertEqual([row["severity"] for row in alerts], ["low", "medium", "high"])
        self.assertEqual(len({row["alert_id"] for row in alerts}), 3)
        for alert, row, detection in zip(alerts, windows[1:], detections[1:], strict=True):
            self.assertEqual({k: alert[k] for k in detection}, detection)
            self.assertEqual(alert["features"], row["features"])
            self.assertEqual(alert["status"], "open")
            self.assertIn(f"{row['features']['total_bytes']} bytes", alert["explanation"])


if __name__ == "__main__":
    unittest.main()
