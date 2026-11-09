"""Lecturas verificadas y proyecciones didácticas de los artefactos del experimento."""

import csv
import json
import math
from collections import Counter
from functools import lru_cache
from pathlib import Path
from statistics import median
from urllib.parse import urlsplit, urlunsplit
from .resources import demo_bundle

from services.data_pipeline.adapters import file_sha256
from services.data_pipeline.feature_run import read_valid_events
from services.data_pipeline.features import (
    FEATURE_COLUMNS, WindowPolicy, after_hours, digest, read_schedules, timestamp,
)


ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "data/private/sprint-02/run-02"
SNAPSHOT = ROOT / "data/processed/f4-a/run-03"
NORMALIZED = ROOT / "data/processed/f3-a/run-05"
RAW = ROOT / "data/generated/v2"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def verified_metrics(summary):
    metrics = summary["metrics"]
    c = metrics["confusion"]
    tn, fp, fn, tp = (c[k] for k in ("tn", "fp", "fn", "tp"))
    if (any(type(value) is not int or value < 0 for value in c.values())
            or sum(c.values()) != summary["windows"] or tp + fp != summary["anomalies"]):
        raise ValueError("Matriz de confusión incompatible con el informe.")
    expected = {"precision": tp / (tp + fp), "recall": tp / (tp + fn), "f1": 2 * tp / (2 * tp + fp + fn)}
    if any(not math.isclose(metrics[key], value, rel_tol=1e-12) for key, value in expected.items()):
        raise ValueError("Métricas incompatibles con la matriz.")
    return {"windows": summary["windows"], "anomalies": summary["anomalies"],
            "metrics": {**expected, "confusion": {k: c[k] for k in ("tn", "fp", "fn", "tp")}}}


@lru_cache(maxsize=1)
def history():
    report, manifest = read(RUN / "report.json"), read(SNAPSHOT / "run_manifest.json")
    if file_sha256(SNAPSHOT / "windows.jsonl") != report["window_snapshot_sha256"]:
        raise ValueError("El snapshot difiere de la corrida original.")
    with (SNAPSHOT / "windows.jsonl").open(encoding="utf-8") as stream:
        windows = {w["window_id"]: w for w in map(json.loads, stream)}
    detections = {d["window_id"]: d for d in read(RUN / "detections.json")}
    alerts = {a["alert_id"]: a for a in read(RUN / "alerts.json")}
    if len(windows) != 2102 or len(detections) != 281 or len(alerts) != 21:
        raise ValueError("Cobertura histórica inesperada.")
    for key, detection in detections.items():
        window = windows[key]
        if (window["metadata"]["partition"] != "test" or not window["is_synthetic"]
                or any(detection[k] != window[k] for k in ("user_id", "window_start", "window_end"))):
            raise ValueError("Predicción ajena a las ventanas de prueba.")
    for alert in alerts.values():
        detection = detections[alert["window_id"]]
        if (any(alert.get(key) != value for key, value in detection.items())
                or alert["features"] != windows[alert["window_id"]]["features"]
                or detection["classification"] != "anomalous"):
            raise ValueError("Alerta incompatible con el historial.")
    return report, manifest, windows, detections, alerts


def overview():
    bundle = demo_bundle()
    if bundle is not None:
        return bundle["overview"]
    report, manifest, windows, _, _ = history()
    quality = read(NORMALIZED / "quality_report.json")
    if file_sha256(NORMALIZED / "quality_report.json") != manifest["inputs_sha256"]["quality_report.json"]:
        raise ValueError("Reporte de calidad inesperado.")
    configurations = []
    for name, summary in report["validation"].items():
        model = summary["model"]
        configurations.append({"name": name, "selected": name == report["selected"],
            "threshold": model["threshold"], "effective_max_samples": model["effective_max_samples"],
            "parameters": {key: model["parameters"][key] for key in
                           ("n_estimators", "max_samples", "contamination", "random_state")},
            **verified_metrics(summary)})
    return {"origin": "Artefactos verificados de run-02 · métricas agregadas", "configurations": configurations,
        "test": verified_metrics(report["test"]), "selected": report["selected"],
        "partitions": dict(Counter(w["metadata"]["partition"] for w in windows.values())),
        "quality": {key: quality[key] for key in ("raw_received", "normalized_valid", "quarantine", "exact_duplicates")},
        "feature_columns": list(FEATURE_COLUMNS)}


def scored_windows():
    bundle = demo_bundle()
    if bundle is not None:
        return bundle["windows"]
    _, _, windows, detections, alerts = history()
    alert_by_window = {a["window_id"]: a for a in alerts.values()}
    items = []
    for key, detection in detections.items():
        alert = alert_by_window.get(key)
        window = windows[key]
        items.append({"id": key, "worker": window["user_id"], "start": window["window_start"],
            "end": window["window_end"], "features": window["features"], "score": detection["anomaly_score"],
            "threshold": detection["threshold"], "classification": detection["classification"],
            "priority": alert["severity"] if alert else None, "alert_id": alert["alert_id"] if alert else None,
            "status": alert["status"] if alert else None, "origin": "historical"})
    return sorted(items, key=lambda row: (-row["score"], row["id"]))


def profile(worker):
    bundle = demo_bundle()
    if bundle is not None:
        return bundle["profiles"][worker]
    _, _, windows, _, _ = history()
    selected = [w for w in windows.values() if w["user_id"] == worker]
    if not selected:
        raise KeyError(worker)
    training = [w for w in windows.values() if w["metadata"]["partition"] == "train"]
    medians = lambda rows: {key: median(w["features"][key] for w in rows) for key in FEATURE_COLUMNS}
    scores = {r["id"]: r for r in scored_windows() if r["worker"] == worker}
    return {"worker": worker, "window_count": len(selected), "scored_count": len(scores),
        "anomaly_count": sum(r["classification"] == "anomalous" for r in scores.values()),
        "median": medians(selected), "training_median": medians(training), "training_windows": len(training),
        "windows": [{"id": w["window_id"], "start": w["window_start"], "end": w["window_end"],
                     "partition": w["metadata"]["partition"], "features": w["features"],
                     "detection": scores.get(w["window_id"])} for w in selected]}


def safe_destination(value):
    if not value:
        return None
    parsed = urlsplit(value)
    if parsed.scheme in {"http", "https"}:
        if parsed.hostname and parsed.hostname.endswith((".invalid", ".internal")):
            return urlunsplit((parsed.scheme, parsed.hostname, parsed.path, "", ""))
        return "Destino omitido"
    if value.startswith(("USB-SYNTHETIC", "C:\\", "\\\\", "/srv/")):
        return value
    return "Destino omitido"


@lru_cache(maxsize=21)
def trace(alert_id):
    bundle = demo_bundle()
    if bundle is not None:
        return bundle["traces"][alert_id]
    _, manifest, windows, _, alerts = history()
    alert = alerts[alert_id]
    window = windows[alert["window_id"]]
    if file_sha256(NORMALIZED / "normalized.jsonl") != manifest["inputs_sha256"]["normalized.jsonl"]:
        raise ValueError("Los eventos difieren de la entrada HU03.")
    policy = WindowPolicy()
    start, end = timestamp(window["window_start"]), timestamp(window["window_end"])
    events = []
    for event in read_valid_events(NORMALIZED / "normalized.jsonl", manifest["context"], Counter()):
        slot = policy.assign(event["timestamp"])
        if event["user_id"] == window["user_id"] and slot is not None and slot[1:] == (start, end):
            events.append(event)
    membership = digest(sorted((event["event_id"], digest(event)) for event in events))
    if membership != window["metadata"]["input_fingerprint_sha256"] or len(events) != window["features"]["operation_count"]:
        raise ValueError("No se pudo verificar la pertenencia exacta de los eventos a HU03.")
    schedules, directory_hash = read_schedules(RAW / "employees_directory.csv")
    if directory_hash != manifest["context"]["directory_sha256"]:
        raise ValueError("Directorio sintético incompatible.")
    raw_rows = {}
    for filename, expected in manifest["source_files_sha256"].items():
        path = RAW / filename
        if not path.is_file() or file_sha256(path) != expected:
            continue
        with path.open(encoding="utf-8-sig", newline="") as stream:
            for ordinal, row in enumerate(csv.DictReader(stream), 1):
                raw_rows[f"csv-sha256:{expected}:{ordinal}"] = (filename, ordinal, row)
    projected = []
    for event in sorted(events, key=lambda e: (e["timestamp"], e["event_id"])):
        raw = raw_rows.get(event["raw_event_reference"])
        identity_key = {"endpoint": "id_evento", "cloud": "recordId", "transfer": "TransferId"}[event["source"]]
        if raw is not None and raw[2].get(identity_key) != event["source_event_id"]:
            raise ValueError("La identidad del evento no coincide con la fila RAW referenciada.")
        # Identificadores, tiempos, tamaños y operación originales de las fuentes sintéticas.
        allowed = {"id_evento", "FECHA", "USUARIO", "ACCION", "TAMANO", "UNIDAD", "recordId", "eventTime",
                   "actorId", "activity", "sizeBytes", "TransferId", "TimeStamp", "Account", "TransferMethod", "Size"}
        projected.append({"id": event["event_id"], "source_id": event["source_event_id"], "source": event["source"],
            "timestamp": event["timestamp"], "operation": event["operation"], "bytes": event["file_size_bytes"],
            "destination": safe_destination(event.get("destination_path")),
            "off_hours": after_hours(event["timestamp"], schedules[window["user_id"]]),
            "raw_reference": event["raw_event_reference"], "raw_available": raw is not None,
            "raw_file": raw[0] if raw else None, "raw_row": raw[1] if raw else None,
            "raw": {key: value for key, value in raw[2].items() if key in allowed} if raw else None})
    if sum(e["bytes"] for e in projected) != window["features"]["total_bytes"]:
        raise ValueError("El volumen de los eventos no concuerda con el vector.")
    return {"alert": {key: alert[key] for key in ("alert_id", "user_id", "window_start", "window_end", "anomaly_score",
                "threshold", "classification", "severity", "status", "explanation")},
        "window_id": window["window_id"], "features": window["features"], "feature_columns": list(FEATURE_COLUMNS),
        "events": projected, "membership_verified": True,
        "raw_available": all(e["raw_available"] for e in projected),
        "origin": "Reproducción didáctica de operaciones históricas · V2 / run-02"}
