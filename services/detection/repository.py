"""Importación de la corrida sintética aprobada de Sprint 2."""

import json
import uuid
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

import psycopg
from psycopg.types.json import Jsonb

from services.data_pipeline.config import load_settings
from services.data_pipeline.database_check import _error_code
from services.data_pipeline.features import FEATURE_COLUMNS, SCHEMA_VERSION, digest, timestamp
from services.data_pipeline.adapters import file_sha256
from services.data_pipeline.operational import validate_identity


REPO = Path(__file__).resolve().parents[2]
RUN = REPO / "data/private/sprint-02/run-02"
WINDOWS = REPO / "data/processed/f4-a/run-03/windows.jsonl"
WRITER_ENV = RUN.parent / "detector.env"
SOURCE = "synthetic-v2/run-02"
COUNTS = {"model_versions": 1, "detection_results": 281, "alerts": 21}


class PersistenceError(ValueError):
    pass


@dataclass(frozen=True)
class Batch:
    model: tuple
    detections: list[tuple]
    alerts: list[tuple]
    windows: dict


def load_run(run=RUN, windows_file=WINDOWS):
    report = json.loads((run / "report.json").read_text(encoding="utf-8"))
    metadata = report["artifacts"][report["selected"]]["model"]
    algorithm, model_version, threshold = (metadata[k] for k in ("algorithm", "model_version", "threshold"))
    settings = {k: metadata["parameters"][k] for k in ("n_estimators", "max_samples", "contamination", "random_state")}
    if (report["synthetic"] is not True or report["selected"] != "alternativa"
            or algorithm != "IsolationForest" or metadata["configuration"] != report["selected"]
            or metadata["feature_schema_version"] != SCHEMA_VERSION
            or tuple(metadata["feature_columns"]) != FEATURE_COLUMNS
            or settings != {"n_estimators": 200, "max_samples": 512, "contamination": 0.05, "random_state": 42}
            or type(threshold) not in (int, float) or not 0 <= threshold <= 1
            or digest({k: v for k, v in metadata.items() if k != "model_version"}) != model_version
            or file_sha256(windows_file) != report["window_snapshot_sha256"]):
        raise PersistenceError("Los metadatos o el snapshot difieren de la corrida sintética seleccionada.")
    model_id = uuid.uuid5(uuid.NAMESPACE_URL, f"model:{algorithm}:{model_version}")
    parameters = {**settings, "threshold": threshold, "source": SOURCE,
                  "scikit_learn_version": metadata["versions"]["scikit-learn"]}

    windows = {}
    with windows_file.open(encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            if row["metadata"]["partition"] != "test":
                continue
            window_id = uuid.UUID(row["window_id"])
            if row["is_synthetic"] is not True or row["metadata"]["model_eligible"] is not True or window_id in windows:
                raise PersistenceError("Ventana de prueba inválida o duplicada.")
            windows[window_id] = (row["user_id"], timestamp(row["window_start"]), timestamp(row["window_end"]),
                                  row["pipeline_version"], row["features"], row["metadata"]["input_fingerprint_sha256"])

    saved = json.loads((run / "detections.json").read_text(encoding="utf-8"))
    detections, anomalous, seen = [], {}, set()
    for row in saved:
        window_id = uuid.UUID(row["window_id"])
        window, score = windows.get(window_id), row["anomaly_score"]
        if (window is None or window_id in seen or row["partition"] != "test"
                or (row["user_id"], timestamp(row["window_start"]), timestamp(row["window_end"])) != window[:3]
                or row["model_version"] != model_version or row["threshold"] != threshold
                or type(score) not in (int, float) or not 0 <= score <= 1
                or row["classification"] != ("anomalous" if score > threshold else "normal")):
            raise PersistenceError("Predicción inválida, duplicada o ajena a la prueba de run-02.")
        seen.add(window_id)
        detection_id = uuid.uuid5(uuid.NAMESPACE_URL, f"detection:{model_version}:{window_id}")
        detections.append((detection_id, window_id, model_id, score))
        if row["classification"] == "anomalous":
            anomalous[window_id] = (detection_id, row)
    if len(detections) != COUNTS["detection_results"] or seen != windows.keys():
        raise PersistenceError("Se requieren exactamente las 281 predicciones de prueba.")

    alerts = []
    for row in json.loads((run / "alerts.json").read_text(encoding="utf-8")):
        window_id = uuid.UUID(row["window_id"])
        match = anomalous.pop(window_id, None)
        alert_id = uuid.UUID(row["alert_id"])
        if (match is None or any(row.get(k) != v for k, v in match[1].items())
                or alert_id != uuid.uuid5(uuid.NAMESPACE_URL, f"alert:{model_version}:{window_id}")
                or row["is_synthetic"] is not True or row["status"] != "open"
                or row["severity"] not in {"low", "medium", "high"} or row["features"] != windows[window_id][4]
                or not isinstance(row["explanation"], str) or not row["explanation"].strip()):
            raise PersistenceError("Alerta inválida, duplicada o sin detección anómala correspondiente.")
        alerts.append((alert_id, match[0], row["severity"], row["status"], row["explanation"]))
    if len(alerts) != COUNTS["alerts"] or anomalous:
        raise PersistenceError("Se requieren exactamente las 21 alertas de las predicciones anómalas.")
    return Batch((model_id, algorithm, model_version, parameters, SCHEMA_VERSION), detections, alerts, windows)


def check_windows(connection, batch):
    connection.execute("SET LOCAL ROLE pipeline_featurizer")
    rows = connection.execute("""
        SELECT f.id,a.actor_code,f.window_start,f.window_end,f.pipeline_version,
               f.features->'vector',f.features->'metadata'->>'input_fingerprint_sha256'
        FROM public.active_feature_windows f JOIN public.actors a ON a.id=f.actor_id
        WHERE f.id=ANY(%s) AND f.is_synthetic AND a.is_synthetic
          AND f.features->'metadata'->>'partition'='test'
    """, (list(batch.windows),)).fetchall()
    if {row[0]: row[1:] for row in rows} != batch.windows:
        raise PersistenceError("Las ventanas activas de PostgreSQL difieren de la corrida local.")


def write_batch(connection, batch):
    """Una transacción, incluidas las comprobaciones posteriores a los INSERT."""
    with connection.transaction(), connection.cursor() as cursor:
        # Conservar todos los dígitos necesarios al cotejar double precision por texto.
        cursor.execute("SET LOCAL extra_float_digits = 3")
        cursor.execute("""
            INSERT INTO public.model_versions (id,model_name,model_version,parameters,feature_schema_version)
            VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING
        """, (*batch.model[:3], Jsonb(batch.model[3]), batch.model[4]))
        inserted = {"model_versions": cursor.rowcount}
        cursor.execute("""
            INSERT INTO public.detection_results (id,feature_window_id,model_version_id,anomaly_score)
            SELECT * FROM unnest(%s::uuid[],%s::uuid[],%s::uuid[],%s::double precision[])
            ON CONFLICT (id) DO NOTHING
        """, tuple(list(column) for column in zip(*batch.detections, strict=True)))
        inserted["detection_results"] = cursor.rowcount
        cursor.execute("""
            INSERT INTO public.alerts (id,detection_result_id,severity,status,explanation)
            SELECT * FROM unnest(%s::uuid[],%s::uuid[],%s::text[],%s::text[],%s::text[])
            ON CONFLICT (id) DO NOTHING
        """, tuple(list(column) for column in zip(*batch.alerts, strict=True)))
        inserted["alerts"] = cursor.rowcount

        models = cursor.execute("SELECT id,model_name,model_version,parameters,feature_schema_version "
                                "FROM public.model_versions").fetchall()
        detections = cursor.execute("SELECT id,feature_window_id,model_version_id,anomaly_score "
                                    "FROM public.detection_results").fetchall()
        alerts = cursor.execute("SELECT id,detection_result_id,severity,explanation FROM public.alerts").fetchall()
        # El estado se puede modificar en una revisión posterior y se conserva al repetir la carga.
        if (models != [batch.model] or set(detections) != set(batch.detections)
                or set(alerts) != {(row[0], row[1], row[2], row[4]) for row in batch.alerts}):
            raise PersistenceError("El contenido persistido difiere de run-02. Se revirtió el lote.")
    return {"inserted": inserted, "present": COUNTS}


def persist_run(batch):
    try:
        reader = load_settings(pipeline=True)
        writer = load_settings(env_file=WRITER_ENV, environ={})
        reader_url, writer_url = urlsplit(reader.database_url), urlsplit(writer.database_url)
        if (writer.sslmode != "verify-full" or writer_url.hostname != reader_url.hostname
                or writer_url.username != reader_url.username.replace("pipeline_runner", "pipeline_detector", 1)):
            raise PersistenceError("Se requiere pipeline_detector con TLS verify-full en el mismo proyecto que pipeline_runner.")

        with psycopg.connect(**reader.connection_options(), autocommit=True, prepare_threshold=None) as connection:
            connection.read_only = True
            with connection.transaction():
                if connection.execute("SHOW transaction_read_only").fetchone()[0] != "on":
                    raise PersistenceError("La prevalidación requiere una transacción de solo lectura.")
                validate_identity(connection)
                check_windows(connection, batch)

        with psycopg.connect(**writer.connection_options(), autocommit=True, prepare_threshold=None) as connection:
            if not connection.pgconn.ssl_in_use:
                raise PersistenceError("La cuenta escritora requiere TLS activo.")
            identity = connection.execute("""
                SELECT current_user='pipeline_detector' AND session_user=current_user
                   AND NOT (rolsuper OR rolbypassrls OR rolcreatedb OR rolcreaterole OR rolreplication)
                   AND NOT EXISTS (SELECT 1 FROM pg_auth_members WHERE member=r.oid)
                   AND row_security_active('public.model_versions') AND row_security_active('public.detection_results')
                   AND row_security_active('public.alerts')
                FROM pg_roles r WHERE rolname=current_user
            """).fetchone()
            if identity != (True,):
                raise PersistenceError("La cuenta escritora no cumple los permisos mínimos o RLS requerida.")
            return write_batch(connection, batch)
    except psycopg.Error as exc:
        raise PersistenceError(_error_code(exc)) from None
