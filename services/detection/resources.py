"""Recursos explícitos del modo de entrega; nunca conecta con una base de datos."""

import hashlib
import json
import os
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def demo_directory():
    configured = os.environ.get("HU07_DEMO_DIR")
    if configured:
        return Path(configured).resolve()
    default = ROOT / "demo/hu07"
    return default if default.is_dir() else None


@lru_cache(maxsize=1)
def demo_bundle():
    directory = demo_directory()
    if directory is None:
        return None
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    expected = {"bundle.json", "report.json", "alternativa.joblib"}
    if manifest.get("schema") != "hu07-delivery-v1" or set(manifest["files"]) != expected:
        raise ValueError("Manifiesto de entrega incompatible.")
    for name, digest in manifest["files"].items():
        if hashlib.sha256((directory / name).read_bytes()).hexdigest() != digest:
            raise ValueError("Un recurso de entrega no coincide con su huella.")
    bundle = json.loads((directory / "bundle.json").read_text(encoding="utf-8"))
    if (len(bundle["windows"]) != 281 or len(bundle["traces"]) != 21
            or sum(p["window_count"] for p in bundle["profiles"].values()) != 2102):
        raise ValueError("Cobertura de entrega incompatible.")
    return bundle
