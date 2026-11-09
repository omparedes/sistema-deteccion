"""API del prototipo y laboratorio local de inferencia sintética."""
from fastapi import FastAPI, HTTPException

from services.detection.laboratory import Activity, ModelUnavailable, analyze

app = FastAPI(title="API de detección de anomalías", version="0.1.0")


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "ok", "phase": "scaffold"}


@app.post("/api/lab/analyze", tags=["laboratorio"])
def analyze_activity(activity: Activity):
    try:
        return analyze(activity)
    except ModelUnavailable:
        raise HTTPException(status_code=503, detail="El modelo local de run-02 no está disponible o es incompatible.") from None


def demo_read(function, *args):
    try:
        return function(*args)
    except KeyError:
        raise HTTPException(status_code=404, detail="Registro histórico no disponible.") from None
    except (OSError, ValueError):
        raise HTTPException(status_code=503, detail="Los artefactos verificados de la demostración no están disponibles.") from None


@app.get("/api/demo/overview", tags=["demostración"])
def experiment_overview():
    from services.detection.demonstration import overview
    return demo_read(overview)


@app.get("/api/demo/windows", tags=["demostración"])
def historical_windows():
    from services.detection.demonstration import scored_windows
    return demo_read(scored_windows)


@app.get("/api/demo/profile/{worker}", tags=["demostración"])
def worker_profile(worker: str):
    from services.detection.demonstration import profile
    return demo_read(profile, worker)


@app.get("/api/demo/trace/{alert_id}", tags=["demostración"])
def alert_trace(alert_id: str):
    from services.detection.demonstration import trace
    return demo_read(trace, alert_id)
