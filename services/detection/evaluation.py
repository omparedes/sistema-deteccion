"""Referencia sintética y métricas por ventana, separadas del ajuste."""

import csv
import hashlib
import json
from collections import defaultdict

from services.data_pipeline.features import WindowPolicy, digest, timestamp


def window_reference(normalized_path, expected_sha256, label_path, windows, partition):
    if partition not in {"validation", "test"} or any(
        row["metadata"]["partition"] != partition for row in windows
    ):
        raise ValueError("La referencia se consulta para una sola partición de evaluación.")

    slots = {(row["user_id"], timestamp(row["window_start"])): row for row in windows}
    policy = WindowPolicy()
    event_links, fingerprints = {}, defaultdict(list)
    checksum = hashlib.sha256()
    with normalized_path.open("rb") as stream:
        for line in stream:
            checksum.update(line)
            record = json.loads(line)
            event = record["normalized_event"]
            slot = policy.assign(event["timestamp"])
            if slot is None or slot[0] != partition:
                continue
            window = slots.get((event["user_id"], slot[1]))
            key = (event["source"], event["source_event_id"])
            if (record["status"] != "processed" or window is None or key in event_links
                    or timestamp(window["window_end"]) != slot[2]):
                raise ValueError("Evento normalizado fuera del snapshot de ventanas o duplicado.")
            window_id = window["window_id"]
            event_links[key] = (window_id, event["user_id"], timestamp(event["timestamp"]))
            fingerprints[window_id].append((event["event_id"], digest(event)))
    if checksum.hexdigest() != expected_sha256:
        raise ValueError("Los normalizados difieren de la entrada declarada por HU03.")
    for row in windows:
        entries = fingerprints[row["window_id"]]
        if (len(entries) != row["features"]["operation_count"]
                or digest(sorted(entries)) != row["metadata"]["input_fingerprint_sha256"]):
            raise ValueError("La membresía de eventos de una ventana difiere de HU03.")

    reference = dict.fromkeys((row["window_id"] for row in windows), False)
    seen = set()
    with label_path.open(encoding="utf-8-sig", newline="") as stream:
        labels = csv.DictReader(stream)
        required = {"source", "raw_event_id", "synthetic_label", "injected_risk_event",
                    "employee_code", "event_timestamp", "evaluation_period"}
        if not required.issubset(labels.fieldnames or ()):
            raise ValueError("Formato de referencia sintética incompatible.")
        for row in labels:
            key = (row["source"], row["raw_event_id"])
            if key not in event_links:
                # Solo se interpretan etiquetas de eventos de la partición solicitada.
                continue
            window_id, user_id, occurred_at = event_links[key]
            label = row["injected_risk_event"]
            if (key in seen or label not in {"0", "1"}
                    or row["synthetic_label"] != "SYNTHETIC_EXPERIMENTAL_ONLY"
                    or row["evaluation_period"] != partition or row["employee_code"] != user_id
                    or timestamp(row["event_timestamp"]) != occurred_at):
                raise ValueError("Referencia experimental duplicada o incompatible con los normalizados.")
            seen.add(key)
            reference[window_id] |= label == "1"
    if not seen:
        return None, 0
    if len(seen) != len(event_links):
        raise ValueError(f"Referencia incompleta: {len(seen)} de {len(event_links)} eventos válidos.")
    return reference, len(seen)


def summarize(detections, reference=None):
    if reference is not None and set(reference) != {row["window_id"] for row in detections}:
        raise ValueError("La referencia debe cubrir exactamente las ventanas evaluadas.")
    scores = sorted(row["anomaly_score"] for row in detections)
    positives = {row["window_id"] for row in detections if row["classification"] == "anomalous"}
    summary = {
        "windows": len(scores), "anomalies": len(positives), "alert_rate": len(positives) / len(scores),
        "score_min": scores[0], "score_mean": sum(scores) / len(scores), "score_max": scores[-1],
        "metrics": None,
    }
    if reference is not None:
        actual = {key for key, value in reference.items() if value}
        tp, fp, fn = len(actual & positives), len(positives - actual), len(actual - positives)
        summary["metrics"] = {
            "confusion": {"tn": len(scores) - tp - fp - fn, "fp": fp, "fn": fn, "tp": tp},
            "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn) if tp + fn else None,
            "f1": 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else None,
        }
    return summary


def select_configuration(validation):
    if validation["base"]["metrics"] is None:
        return "base"

    def rank(name):
        metrics = validation[name]["metrics"]
        return tuple(metrics[key] if metrics[key] is not None else -1 for key in ("f1", "precision"))

    return max(("base", "alternativa"), key=rank)
