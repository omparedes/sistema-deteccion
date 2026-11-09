"""Exporta al frontend una proyección local de la corrida verificada de Sprint 2."""

import hashlib
import json
import re
from pathlib import Path
from uuid import UUID


REPO = Path(__file__).resolve().parents[2]
RUN = REPO / "data/private/sprint-02/run-02"
WINDOWS = REPO / "data/processed/f4-a/run-03/windows.jsonl"
OUTPUT = REPO / "apps/web/public/dashboard-snapshot.json"
FACTS = (
    "operation_count", "total_bytes", "off_hours_count", "distinct_destination_count",
    "missing_destination_count", "download_count", "upload_count", "usb_copy_count",
)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def build_snapshot():
    report = read(RUN / "report.json")
    model = report["artifacts"][report["selected"]]["model"]
    threshold = model["threshold"]
    require(report["synthetic"] is True and model["algorithm"] == "IsolationForest"
            and type(threshold) in (int, float) and 0 <= threshold <= 1, "Modelo de origen inesperado.")
    source = WINDOWS.read_bytes()
    require(hashlib.sha256(source).hexdigest() == report["window_snapshot_sha256"], "Huella de HU03 inesperada.")
    windows = [json.loads(line) for line in source.splitlines()]
    test = {row["window_id"]: row for row in windows if row["metadata"]["partition"] == "test"}
    detections = read(RUN / "detections.json")
    require(len(windows) == sum(report["partitions"].values()) == 2102
            and len(detections) == len(test) == report["partitions"]["test"] == 281
            and {row["window_id"] for row in detections} == test.keys(), "Cobertura de V2 inesperada.")

    predictions, anomalous = [], {}
    for row in detections:
        score, window = row["anomaly_score"], test[row["window_id"]]
        require(window["is_synthetic"] is True and row["partition"] == "test"
                and row["model_version"] == model["model_version"] and row["threshold"] == threshold
                and type(score) in (int, float) and 0 <= score <= 1
                and row["classification"] == ("anomalous" if score > threshold else "normal")
                and all(row[key] == window[key] for key in ("user_id", "window_start", "window_end")),
                "Predicción ajena a la corrida verificada.")
        predictions.append({"score": score, "anomalous": row["classification"] == "anomalous"})
        if predictions[-1]["anomalous"]:
            anomalous[row["window_id"]] = row

    alerts, identifiers = [], set()
    for row in read(RUN / "alerts.json"):
        detection = anomalous.pop(row["window_id"], None)
        identifier = str(UUID(row["alert_id"]))
        facts = {key: row["features"][key] for key in FACTS}
        require(detection is not None and all(row.get(key) == value for key, value in detection.items())
                and identifier not in identifiers and row["is_synthetic"] is True
                and re.fullmatch(r"EMP\d{3}", row["user_id"])
                and row["severity"] in {"high", "medium", "low"}
                and row["status"] in {"open", "reviewing", "closed"}
                and facts == {key: test[row["window_id"]]["features"][key] for key in FACTS}
                and all(type(value) is int and value >= 0 for value in facts.values())
                and row["explanation"].startswith("Actividad atípica que requiere revisión."),
                "Alerta incompatible con las detecciones o el vector original.")
        identifiers.add(identifier)
        alerts.append({"id": identifier, "worker": row["user_id"], "start": row["window_start"],
                       "end": row["window_end"], "score": row["anomaly_score"], "priority": row["severity"],
                       "status": row["status"], "explanation": row["explanation"], "facts": facts})
    require(len(alerts) == report["alerts"]["count"] == 21 and not anomalous,
            "Las alertas no cubren las anomalías de prueba.")

    return {"mode": "snapshot", "dataset": "V2", "run": "run-02", "windowCount": len(windows),
            "model": {"name": "Isolation Forest", "threshold": threshold},
            "period": {"start": min(row["window_start"] for row in test.values()),
                       "end": max(row["window_end"] for row in test.values())},
            "predictions": predictions, "alerts": sorted(alerts, key=lambda row: (-row["score"], row["id"]))}


if __name__ == "__main__":
    snapshot = build_snapshot()
    OUTPUT.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"Snapshot local: {snapshot['windowCount']} ventanas, "
          f"{len(snapshot['predictions'])} puntuaciones de prueba y {len(snapshot['alerts'])} alertas.")
