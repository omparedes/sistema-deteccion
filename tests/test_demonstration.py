"""Contratos de lectura, trazabilidad y agregados del centro HU07."""

import json
import unittest
from pathlib import Path
from statistics import median
from unittest.mock import patch

import httpx
from sklearn.ensemble import IsolationForest

from apps.api.app.main import app

WINDOWS = Path(__file__).resolve().parents[1] / "data/processed/f4-a/run-03/windows.jsonl"


class DemonstrationTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.enterContext(patch.object(IsolationForest, "fit", side_effect=AssertionError("No training")))
        self.enterContext(patch("psycopg.connect", side_effect=AssertionError("No DB")))
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")
        self.addAsyncCleanup(self.client.aclose)

    async def test_evaluation_uses_consistent_original_aggregates(self):
        response = await self.client.get("/api/demo/overview")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["partitions"], {"train": 1334, "validation": 487, "test": 281})
        metrics = data["test"]["metrics"]
        self.assertEqual(metrics["confusion"], {"tn": 258, "fp": 17, "fn": 2, "tp": 4})
        self.assertEqual((metrics["precision"], metrics["recall"], metrics["f1"]), (4 / 21, 4 / 6, 8 / 27))
        self.assertEqual([r["windows"] for r in data["configurations"]], [487, 487])
        self.assertEqual([r["anomalies"] for r in data["configurations"]], [55, 25])

    async def test_emp009_trace_proves_raw_event_membership(self):
        with WINDOWS.open(encoding="utf-8") as stream:
            window = next(w for w in map(json.loads, stream)
                          if w["user_id"] == "EMP009" and w["window_start"] == "2026-09-28T01:00:00Z")
        response = await self.client.get("/api/demo/trace/3be686b1-fe7e-5196-9aad-014e32ff0bec")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["membership_verified"] and data["raw_available"])
        self.assertEqual(len(data["events"]), 12)
        self.assertEqual(len({e["id"] for e in data["events"]}), 12)
        self.assertEqual(sum(e["bytes"] for e in data["events"]), 213116071)
        self.assertEqual(sum(e["off_hours"] for e in data["events"]), 12)
        self.assertEqual({e["operation"] for e in data["events"]}, {"web_upload"})
        self.assertEqual(data["window_id"], window["window_id"])
        self.assertEqual(data["features"], window["features"])
        self.assertEqual(data["alert"]["anomaly_score"], 0.6412030977362755)
        self.assertEqual(data["alert"]["severity"], "medium")
        for event in data["events"]:
            self.assertIn(event["source_id"], event["raw"].values())
            self.assertGreaterEqual(event["timestamp"], window["window_start"])
            self.assertLess(event["timestamp"], window["window_end"])

    async def test_profile_covers_real_windows_and_preserves_unscored_periods(self):
        response = await self.client.get("/api/demo/profile/EMP009")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual((data["window_count"], data["scored_count"], data["training_windows"]), (72, 14, 1334))
        self.assertEqual(data["median"]["operation_count"], median(w["features"]["operation_count"] for w in data["windows"]))
        self.assertTrue(all(w["detection"] is None for w in data["windows"] if w["partition"] != "test"))
        windows = (await self.client.get("/api/demo/windows")).json()
        self.assertEqual(len(windows), 281)
        self.assertEqual(sum(w["classification"] == "anomalous" for w in windows), 21)
        self.assertEqual(sum(w["alert_id"] is not None for w in windows), 21)

    async def test_read_endpoints_exclude_reserved_individual_evaluation(self):
        for route in ("overview", "windows", "profile/EMP009"):
            response = await self.client.get("/api/demo/" + route)
            self.assertEqual(response.status_code, 200)
            blob = response.text.lower()
            for marker in ("ground_truth", "injected_risk_event", "synthetic_label", "scenario_type", "database_url"):
                self.assertNotIn(marker, blob)
        self.assertEqual((await self.client.get("/api/demo/profile/REAL-USER")).status_code, 404)
        self.assertEqual((await self.client.get("/api/demo/trace/nonexistent")).status_code, 404)


if __name__ == "__main__":
    unittest.main()
