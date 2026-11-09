"""Inferencia local de actividades sintéticas con el modelo seleccionado de Sprint 2."""

from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Annotated
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from services.data_pipeline.features import FEATURE_COLUMNS
from .alerts import build_alerts


RUN = Path(__file__).resolve().parents[2] / "data/private/sprint-02/run-02"
Count = Annotated[int, Field(ge=0, le=1_000_000)]


class Activity(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    worker: str = Field(pattern=r"^EMP(00[1-9]|01[0-9]|02[0-5])$")
    operations: int = Field(ge=1, le=1_000_000)
    volume_mib: Count
    off_hours: Count
    destinations: Count
    missing_destinations: Count
    downloads: Count
    uploads: Count
    usb_copies: Count

    @model_validator(mode="after")
    def consistent_counts(self):
        counts = (self.off_hours, self.missing_destinations, self.downloads, self.uploads, self.usb_copies)
        if any(count > self.operations for count in counts):
            raise ValueError("Los recuentos parciales no pueden superar el total de operaciones.")
        known = self.operations - self.missing_destinations
        if self.destinations > known or (known > 0 and self.destinations == 0):
            raise ValueError("Los destinos distintos deben corresponder a las operaciones con destino registrado.")
        if self.downloads + self.uploads + self.usb_copies > self.operations:
            raise ValueError("La suma de descargas, subidas y copias USB no puede superar el total de operaciones.")
        return self

    def features(self):
        return dict(zip(FEATURE_COLUMNS, (
            self.operations, self.volume_mib * 1024 * 1024, float(self.operations), self.off_hours,
            self.off_hours / self.operations, self.destinations, self.missing_destinations,
            self.missing_destinations / self.operations, self.downloads, self.uploads, self.usb_copies,
        ), strict=True))


class ModelUnavailable(Exception):
    pass


@lru_cache(maxsize=1)
def selected_model():
    try:
        from .model import load_model
        from .resources import demo_bundle, demo_directory

        directory = demo_directory()
        if directory is not None:
            demo_bundle()
        model = load_model(directory if directory is not None else RUN)
        if model.metadata["configuration"] != "alternativa":
            raise ValueError("Unexpected model selection")
        return model
    except (OSError, ValueError, KeyError, ImportError):
        raise ModelUnavailable() from None


def analyze(activity: Activity):
    model = selected_model()
    start = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    identifier = str(uuid4())
    window = {
        "window_id": identifier, "user_id": activity.worker,
        "window_start": start.isoformat(), "window_end": (start + timedelta(hours=1)).isoformat(),
        "metadata": {"partition": "simulation"}, "features": activity.features(),
    }
    detection = model.predict([window])[0]
    alerts = build_alerts([window], [detection])
    explanation = (
        f"La puntuación está dentro del umbral del modelo. En la ventana sintética de 60 minutos se registraron "
        f"{activity.operations} operaciones, {window['features']['total_bytes']} bytes asociados a archivos "
        f"y {activity.off_hours} operaciones fuera de horario."
    )
    return {
        "simulation_id": "SIM-" + identifier, "worker": activity.worker, "window_minutes": 60,
        "score": detection["anomaly_score"], "threshold": detection["threshold"],
        "classification": detection["classification"], "priority": alerts[0]["severity"] if alerts else None,
        "features": window["features"], "feature_columns": list(FEATURE_COLUMNS),
        "explanation": alerts[0]["explanation"] if alerts else explanation,
        "model_version": model.metadata["model_version"], "model_name": "Isolation Forest", "run": "run-02",
        "saved": False,
    }
