"""Ajuste e inferencia de Isolation Forest sobre el contrato de HU03."""

import hashlib
import json
import platform
import uuid
from dataclasses import dataclass
from importlib.metadata import version

import joblib
import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.utils.validation import check_is_fitted

from services.data_pipeline.adapters import file_sha256
from services.data_pipeline.features import (
    FEATURE_COLUMNS, PARTITIONS, SCHEMA_VERSION, digest, timestamp, validate_window,
)


CONFIGURATIONS = {
    "base": {"n_estimators": 100, "max_samples": "auto", "contamination": "auto"},
    "alternativa": {"n_estimators": 200, "max_samples": 512, "contamination": 0.05},
}


def runtime_versions():
    return {"python": platform.python_version(), **{
        name: version(name) for name in ("scikit-learn", "numpy", "scipy", "joblib", "threadpoolctl")
    }}


def read_windows(path, expected_sha256=None):
    contents = path.read_bytes()
    if expected_sha256 and hashlib.sha256(contents).hexdigest() != expected_sha256:
        raise ValueError("La huella del archivo de ventanas difiere del manifiesto HU03.")
    windows = []
    ids, slots = set(), set()
    for line, content in enumerate(contents.decode("utf-8-sig").splitlines(), 1):
        try:
            window = validate_window(json.loads(content))
            metadata = window["metadata"]
            if (metadata["schema_version"] != SCHEMA_VERSION or metadata["model_eligible"] is not True
                    or not isinstance(window["user_id"], str)):
                raise ValueError("Se requiere una ventana sintética completa y elegible de features-v1.")
            start = timestamp(window["window_start"])
            if start.minute or start.second or start.microsecond:
                raise ValueError("La ventana debe comenzar en una hora UTC exacta.")
            window_id = uuid.UUID(window["window_id"])
            slot = (window["user_id"], start)
            if window_id in ids or slot in slots:
                raise ValueError("Ventana duplicada.")
        except (ValueError, KeyError, TypeError, AttributeError, OverflowError) as exc:
            raise ValueError(f"Ventana inválida en línea {line}: {exc}") from None
        ids.add(window_id)
        slots.add(slot)
        windows.append(window)
    if not windows:
        raise ValueError("El archivo de ventanas está vacío.")
    return windows


def feature_matrix(windows):
    if any(set(row["features"]) != set(FEATURE_COLUMNS) for row in windows):
        raise ValueError("El modelo requiere exactamente las once características de HU03.")
    matrix = np.asarray([[row["features"][name] for name in FEATURE_COLUMNS] for row in windows],
                        dtype=np.float64)
    if matrix.ndim != 2 or not np.isfinite(matrix).all() or np.abs(matrix).max() > np.finfo(np.float32).max:
        raise ValueError("Se requiere una matriz no vacía con valores finitos representables por el modelo.")
    return matrix


@dataclass(frozen=True)
class Model:
    forest: IsolationForest
    metadata: dict

    def predict(self, windows):
        scores = -self.forest.score_samples(feature_matrix(windows))
        threshold = self.metadata["threshold"]
        return [
            {"window_id": row["window_id"], "user_id": row["user_id"],
             "window_start": row["window_start"], "window_end": row["window_end"],
             "partition": row["metadata"]["partition"], "model_version": self.metadata["model_version"],
             "anomaly_score": float(score), "threshold": threshold,
             "classification": "anomalous" if score > threshold else "normal"}
            for row, score in zip(windows, scores, strict=True)
        ]


def fit_model(name, training):
    _, first, last = PARTITIONS[0]
    if not training or any(
        row["metadata"]["partition"] != "train"
        or not first <= timestamp(row["window_start"]) < timestamp(row["window_end"]) <= last
        for row in training
    ):
        raise ValueError("El ajuste requiere exclusivamente ventanas de entrenamiento.")
    matrix = feature_matrix(training)
    forest = IsolationForest(**CONFIGURATIONS[name], random_state=42, n_jobs=1)
    forest.fit(matrix)
    metadata = {
        "algorithm": "IsolationForest", "configuration": name, "parameters": forest.get_params(),
        "versions": runtime_versions(), "feature_schema_version": SCHEMA_VERSION,
        "feature_columns": list(FEATURE_COLUMNS), "training_windows": len(training),
        "training_matrix_sha256": digest(matrix.tolist()), "effective_max_samples": forest.max_samples_,
        "threshold": float(-forest.offset_),
    }
    return Model(forest, {**metadata, "model_version": digest(metadata)})


def load_model(run, name=None):
    """Carga artefactos joblib generados localmente y de procedencia confiable."""
    report = json.loads((run / "report.json").read_text(encoding="utf-8"))
    name = name or report["selected"]
    artifact = report["artifacts"][name]
    metadata = artifact["model"]
    path = run / f"{name}.joblib"
    if (name not in CONFIGURATIONS or metadata["versions"] != runtime_versions()
            or metadata["feature_schema_version"] != SCHEMA_VERSION
            or tuple(metadata["feature_columns"]) != FEATURE_COLUMNS
            or file_sha256(path) != artifact["sha256"]):
        raise ValueError("Modelo incompatible con el entorno o huella de artefacto incorrecta.")
    forest = joblib.load(path)
    check_is_fitted(forest)
    if (not isinstance(forest, IsolationForest) or forest.n_features_in_ != len(FEATURE_COLUMNS)
            or float(-forest.offset_) != metadata["threshold"]):
        raise ValueError("El modelo cargado no coincide con sus metadatos.")
    return Model(forest, metadata)
