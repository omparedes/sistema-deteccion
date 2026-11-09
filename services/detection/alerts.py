"""Alertas consultables a partir de predicciones y hechos del vector HU03."""

import uuid


def build_alerts(windows, detections):
    vectors = {row["window_id"]: row["features"] for row in windows}
    alerts = []
    for detection in detections:
        if detection["classification"] != "anomalous":
            continue
        window_id = detection["window_id"]
        score, threshold = detection["anomaly_score"], detection["threshold"]
        severity = "high" if score >= threshold + 0.10 else "medium" if score >= threshold + 0.05 else "low"
        vector = vectors[window_id]
        explanation = (
            "Actividad atípica que requiere revisión. "
            f"Total de operaciones ({vector['operation_count']}) y volumen asociado a archivos "
            f"({vector['total_bytes']} bytes). Operaciones fuera de horario ({vector['off_hours_count']}), "
            f"destinos distintos registrados ({vector['distinct_destination_count']}) y operaciones sin "
            f"destino registrado ({vector['missing_destination_count']}). Descargas ({vector['download_count']}), "
            f"subidas web ({vector['upload_count']}) y copias USB ({vector['usb_copy_count']})."
        )
        alert_id = uuid.uuid5(uuid.NAMESPACE_URL, f"alert:{detection['model_version']}:{window_id}")
        alerts.append({**detection, "alert_id": str(alert_id), "severity": severity, "status": "open",
                       "is_synthetic": True, "features": vector, "explanation": explanation})
    return alerts
