"""Inferencia real y validaciones del laboratorio. Nunca ajusta el modelo."""

import unittest
from unittest.mock import patch

import httpx
from sklearn.ensemble import IsolationForest

from apps.api.app.main import app
from services.data_pipeline.features import FEATURE_COLUMNS
from services.detection.alerts import build_alerts
from services.detection.laboratory import Activity, ModelUnavailable, analyze, selected_model
from services.detection.model import feature_matrix


SCENARIOS = [
    {"worker": "EMP002", "operations": 9, "volume_mib": 4, "off_hours": 0, "destinations": 1,
     "missing_destinations": 1, "downloads": 2, "uploads": 0, "usb_copies": 0},
    {"worker": "EMP009", "operations": 18, "volume_mib": 350, "off_hours": 16, "destinations": 3,
     "missing_destinations": 0, "downloads": 0, "uploads": 15, "usb_copies": 0},
    {"worker": "EMP020", "operations": 180, "volume_mib": 50000, "off_hours": 170, "destinations": 12,
     "missing_destinations": 8, "downloads": 80, "uploads": 70, "usb_copies": 25},
]


class LaboratoryTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")
        self.addAsyncCleanup(self.client.aclose)

    async def test_scenarios_reuse_the_selected_model_and_original_engine(self):
        with (patch.object(IsolationForest, "fit", side_effect=AssertionError("El laboratorio no entrena")),
              patch("psycopg.connect", side_effect=AssertionError("El laboratorio no conecta a DB"))):
            model = selected_model()
            self.assertIs(model, selected_model())
            self.assertEqual((model.forest.n_estimators, model.forest.max_samples, model.forest.contamination),
                             (200, 512, 0.05))
            for index, scenario in enumerate(SCENARIOS):
                response = await self.client.post("/api/lab/analyze", json=scenario)
                self.assertEqual(response.status_code, 200)
                result = response.json()
                vector = Activity(**scenario).features()
                window = {"features": vector, "window_id": "test", "user_id": scenario["worker"],
                          "window_start": "test", "window_end": "test", "metadata": {"partition": "simulation"}}
                expected = model.predict([window])[0]
                expected_alerts = build_alerts([window], [expected])
                self.assertEqual(tuple(result["feature_columns"]), FEATURE_COLUMNS)
                self.assertEqual(result["features"], vector)
                self.assertEqual(result["score"], float(-model.forest.score_samples(feature_matrix([window]))[0]))
                self.assertEqual(result["threshold"], model.metadata["threshold"])
                self.assertEqual(result["classification"], expected["classification"])
                self.assertEqual(result["priority"], expected_alerts[0]["severity"] if expected_alerts else None)
                self.assertEqual(result["model_version"], model.metadata["model_version"])
                self.assertAlmostEqual(result["score"], (0.3722844823266079, 0.717799396921058, 0.8463144030314408)[index], places=12)
                self.assertIs(result["saved"], False)
                if index == 0:
                    self.assertEqual(result["classification"], "normal")
                print("Escenario", index + 1, {key: result[key] for key in ("score", "threshold", "classification", "priority")})

    async def test_invalid_inputs_and_model_unavailable_are_controlled(self):
        for change in ({"operations": 0}, {"off_hours": 10}, {"destinations": 9}, {"volume_mib": -1},
                       {"downloads": 9, "uploads": 1}, {"operations": True}, {"volume_mib": 1.5},
                       {"worker": "REAL-USER"}, {"ground_truth": 1}):
            with self.subTest(change=change):
                response = await self.client.post("/api/lab/analyze", json={**SCENARIOS[0], **change})
                self.assertEqual(response.status_code, 422)
        with patch("services.detection.laboratory.selected_model", side_effect=ModelUnavailable):
            response = await self.client.post("/api/lab/analyze", json=SCENARIOS[0])
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json()["detail"], "El modelo local de run-02 no está disponible o es incompatible.")

    async def test_worker_is_metadata_and_ratios_follow_one_hour(self):
        normal = Activity(**SCENARIOS[0])
        other = normal.model_copy(update={"worker": "EMP025"})
        self.assertEqual(analyze(normal)["score"], analyze(other)["score"])
        features = normal.features()
        self.assertNotIn("worker", features)
        self.assertEqual(features["total_bytes"], 4 * 1024 * 1024)
        self.assertEqual(features["operations_per_hour"], 9)
        self.assertEqual(features["missing_destination_ratio"], 1 / 9)


if __name__ == "__main__":
    unittest.main()
