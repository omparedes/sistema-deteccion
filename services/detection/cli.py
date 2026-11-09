"""Ejecuta el experimento, la inferencia y la importación de Sprint 2."""

import argparse
import json
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from services.data_pipeline.adapters import file_sha256
from services.data_pipeline.features import FEATURE_COLUMNS, PARTITIONS, SCHEMA_VERSION

from .alerts import build_alerts
from .evaluation import select_configuration, summarize, window_reference


REPO = Path(__file__).resolve().parents[2]
SNAPSHOT = REPO / "data/processed/f4-a/run-03"
NORMALIZED = REPO / "data/processed/f3-a/run-05/normalized.jsonl"


def load_snapshot(directory):
    from .model import read_windows

    manifest = json.loads((directory / "run_manifest.json").read_text(encoding="utf-8"))
    if (manifest["synthetic"] is not True or manifest["labels_used"] is not False
            or manifest["schema_version"] != SCHEMA_VERSION or tuple(manifest["feature_columns"]) != FEATURE_COLUMNS):
        raise ValueError("El manifiesto no corresponde al contrato de ventanas sintéticas HU03.")
    windows = read_windows(directory / "windows.jsonl", manifest["outputs_sha256"]["windows.jsonl"])
    partitions = {name: [] for name, *_ in PARTITIONS}
    for row in windows:
        partitions[row["metadata"]["partition"]].append(row)
    if len(windows) != manifest["matrix_rows"] or not all(partitions.values()):
        raise ValueError("El snapshot debe coincidir con el manifiesto y contener las tres particiones.")
    return partitions, manifest


@contextmanager
def new_output(output):
    output = output.resolve()
    private = REPO / "data/private"
    if output == REPO or (REPO in output.parents and private not in output.parents):
        raise ValueError("Guarde la corrida en data/private o fuera del repositorio.")
    if output.exists():
        raise ValueError("La salida ya existe. Indique un directorio nuevo para conservar la evidencia previa.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="sprint02-", dir=output.parent) as directory:
        staging = Path(directory)
        yield staging
        staging.rename(output)


def write_json(path, content):
    path.write_text(json.dumps(content, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def export_detections(output, windows, detections):
    alerts = build_alerts(windows, detections)
    write_json(output / "detections.json", detections)
    write_json(output / "alerts.json", alerts)
    return {"count": len(alerts), "by_severity": dict(Counter(row["severity"] for row in alerts))}


def run_experiment(snapshot, normalized, labels, output):
    import joblib
    from .model import CONFIGURATIONS, fit_model

    with new_output(output) as staging:
        partitions, manifest = load_snapshot(snapshot)
        models = {name: fit_model(name, partitions["train"]) for name in CONFIGURATIONS}

        def reference(partition):
            if labels is None:
                return None, 0
            return window_reference(normalized, manifest["inputs_sha256"]["normalized.jsonl"], labels,
                                    partitions[partition], partition)

        validation_reference, validation_event_count = reference("validation")
        validation = {name: summarize(model.predict(partitions["validation"]), validation_reference)
                      for name, model in models.items()}
        selected = select_configuration(validation)
        model = models[selected]

        test_detections = model.predict(partitions["test"])
        test_reference, test_event_count = reference("test")
        artifacts = {}
        for name in dict.fromkeys(("base", selected)):
            path = staging / f"{name}.joblib"
            joblib.dump(models[name].forest, path, compress=3)
            artifacts[name] = {"model": models[name].metadata, "sha256": file_sha256(path)}

        report = {
            "synthetic": True, "window_snapshot_sha256": manifest["outputs_sha256"]["windows.jsonl"],
            "partitions": {name: len(rows) for name, rows in partitions.items()},
            "validation": {name: {"model": models[name].metadata, **result} for name, result in validation.items()},
            "selected": selected,
            "selection_criterion": "validation_f1_then_precision_then_base" if validation_reference is not None
            else "base_without_validation_reference",
            "test": summarize(test_detections, test_reference),
            "reference_matched_events": {"validation": validation_event_count, "test": test_event_count},
            "alerts": export_detections(staging, partitions["test"], test_detections),
            "artifacts": artifacts,
        }
        write_json(staging / "report.json", report)
    return report


def run_inference(model_run, windows_file, output):
    from .model import load_model, read_windows

    with new_output(output) as staging:
        model = load_model(model_run)
        windows = read_windows(windows_file)
        detections = model.predict(windows)
        report = {"model_version": model.metadata["model_version"], "windows": len(windows),
                  "alerts": export_detections(staging, windows, detections)}
        write_json(staging / "report.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    train = commands.add_parser("experiment", help="Ajusta en train, selecciona en validación y mide en prueba.")
    train.add_argument("--snapshot", type=Path, default=SNAPSHOT)
    train.add_argument("--normalized", type=Path, default=NORMALIZED)
    train.add_argument("--labels", type=Path, help="CSV sintético reservado, solo para evaluación.")
    train.add_argument("--out", type=Path, required=True)
    infer = commands.add_parser("infer", help="Puntúa ventanas HU03 usando un modelo local existente.")
    infer.add_argument("--model-run", type=Path, required=True)
    infer.add_argument("--windows", type=Path, required=True)
    infer.add_argument("--out", type=Path, required=True)
    persist = commands.add_parser("persist", help="Valida la corrida run-02 y permite cargarla en PostgreSQL.")
    persist.add_argument("--apply", action="store_true", help="Escribe en PostgreSQL con autorización previa.")
    args = parser.parse_args()
    try:
        if args.command == "experiment":
            report = run_experiment(args.snapshot, args.normalized, args.labels, args.out)
            result = {key: report[key] for key in ("partitions", "selected", "test", "alerts")}
        elif args.command == "infer":
            result = run_inference(args.model_run, args.windows, args.out)
        else:
            from .repository import COUNTS, load_run, persist_run

            batch = load_run()
            result = persist_run(batch) if args.apply else {"mode": "local_validation", "validated": COUNTS}
    except (OSError, KeyError, ValueError) as exc:
        parser.exit(1, f"Error: {exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
