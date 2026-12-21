"""Load Kubernetes manifests (multi-document YAML) from files or directories."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

Manifest = dict[str, Any]


def load_file(path: Path) -> list[Manifest]:
    """Parse one YAML file into a list of manifests, skipping empty documents."""
    with path.open(encoding="utf-8") as fh:
        docs = [d for d in yaml.safe_load_all(fh) if d]
    for doc in docs:
        if not isinstance(doc, dict) or "kind" not in doc:
            raise ValueError(f"{path}: every document must be a mapping with a 'kind'")
    return docs


def load_path(path: Path) -> list[Manifest]:
    """Load a single file or every *.yaml/*.yml file of a directory (sorted)."""
    if path.is_file():
        return load_file(path)
    files = sorted([*path.glob("*.yaml"), *path.glob("*.yml")])
    manifests: list[Manifest] = []
    for f in files:
        manifests.extend(load_file(f))
    return manifests


def name_of(manifest: Manifest) -> str:
    return manifest.get("metadata", {}).get("name", "<unnamed>")


def ref(manifest: Manifest) -> str:
    """Human readable reference such as 'Deployment/web'."""
    return f"{manifest.get('kind')}/{name_of(manifest)}"
