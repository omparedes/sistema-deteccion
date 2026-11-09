"""Verificación esencial del paquete aislado; no entrena ni abre conexiones."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from services.detection import demonstration as demo, resources
from services.detection import laboratory
from services.detection.laboratory import Activity, analyze, selected_model


class DeliveryTest(unittest.TestCase):
    def test_resources_and_real_inference_without_private_inputs(self):
        with (patch.object(demo, "history", side_effect=AssertionError("No private history")),
              patch.object(laboratory, "RUN", resources.ROOT / "unavailable-private-run"),
              patch("socket.create_connection", side_effect=AssertionError("No network")),
              patch("sklearn.ensemble.IsolationForest.fit", side_effect=AssertionError("No training"))):
            overview = demo.overview()
            self.assertEqual(overview["partitions"], {"train": 1334, "validation": 487, "test": 281})
            self.assertEqual(overview["test"]["metrics"]["confusion"], {"tn": 258, "fp": 17, "fn": 2, "tp": 4})
            self.assertEqual(len(demo.scored_windows()), 281)
            trace = demo.trace("3be686b1-fe7e-5196-9aad-014e32ff0bec")
            self.assertEqual(len(trace["events"]), 12)
            self.assertEqual(sum(e["bytes"] for e in trace["events"]), 213116071)
            self.assertTrue(trace["membership_verified"] and trace["raw_available"])
            self.assertEqual(sum(demo.profile(f"EMP{i:03d}")["window_count"] for i in range(1, 26)), 2102)
            samples = [("EMP002", 9, 4, 0, 1, 1, 2, 0, 0, .3722844823266079, "normal"),
                       ("EMP009", 18, 350, 16, 3, 0, 0, 15, 0, .717799396921058, "anomalous"),
                       ("EMP020", 180, 50000, 170, 12, 8, 80, 70, 25, .8463144030314408, "anomalous")]
            for worker, n, volume, off, dest, missing, down, up, usb, score, classification in samples:
                result = analyze(Activity(worker=worker, operations=n, volume_mib=volume, off_hours=off,
                    destinations=dest, missing_destinations=missing, downloads=down, uploads=up, usb_copies=usb))
                self.assertAlmostEqual(result["score"], score, places=12)
                self.assertEqual(result["threshold"], .5538245287017294)
                self.assertEqual(result["classification"], classification)
                self.assertEqual(result["run"], "run-02")
                self.assertFalse(result["saved"])
            self.assertEqual(selected_model().metadata["parameters"]["n_estimators"], 200)

    def test_missing_or_changed_bundle_does_not_fall_back_to_private(self):
        with tempfile.TemporaryDirectory() as temporary:
            with patch.dict(os.environ, {"HU07_DEMO_DIR": temporary}):
                resources.demo_bundle.cache_clear()
                with self.assertRaises(FileNotFoundError):
                    resources.demo_bundle()
                (Path(temporary) / "manifest.json").write_text(json.dumps({"schema": "invalid"}))
                with self.assertRaises(ValueError):
                    resources.demo_bundle()
        resources.demo_bundle.cache_clear()


if __name__ == "__main__":
    unittest.main()
