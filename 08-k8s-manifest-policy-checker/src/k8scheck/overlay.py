"""Kustomize-like overlay rendering with a simplified strategic merge.

Merge rules (a small subset of Kubernetes strategic merge patch):
  * mappings are merged recursively;
  * lists whose items are all mappings with a 'name' key (containers, ports
    by name, env...) are merged item by item, keyed on 'name';
  * every other list, and scalars, are replaced by the patch value.
"""
from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import yaml

from .loader import Manifest, name_of


def _keyed(items: list[Any]) -> bool:
    return bool(items) and all(isinstance(i, dict) and "name" in i for i in items)


def merge(base: Any, patch: Any) -> Any:
    """Return a new value: `base` with `patch` applied (inputs are not mutated)."""
    if isinstance(base, dict) and isinstance(patch, dict):
        out = copy.deepcopy(base)
        for key, value in patch.items():
            out[key] = merge(out[key], value) if key in out else copy.deepcopy(value)
        return out
    if isinstance(base, list) and isinstance(patch, list) and _keyed(base) and _keyed(patch):
        out = copy.deepcopy(base)
        index = {item["name"]: pos for pos, item in enumerate(out)}
        for item in patch:
            if item["name"] in index:
                out[index[item["name"]]] = merge(out[index[item["name"]]], item)
            else:
                out.append(copy.deepcopy(item))
        return out
    return copy.deepcopy(patch)


def load_patches(path: Path) -> list[dict[str, Any]]:
    """Patch files are lists of {kind, name, patch} entries."""
    files = [path] if path.is_file() else sorted([*path.glob("*.yaml"), *path.glob("*.yml")])
    patches: list[dict[str, Any]] = []
    for f in files:
        data = yaml.safe_load(f.read_text(encoding="utf-8")) or []
        for entry in data:
            missing = {"kind", "name", "patch"} - entry.keys()
            if missing:
                raise ValueError(f"{f}: patch entry missing {sorted(missing)}")
            patches.append(entry)
    return patches


def apply_patches(manifests: list[Manifest], patches: list[dict[str, Any]]) -> list[Manifest]:
    """Apply patches to matching manifests. A patch matching nothing is an error:
    silently ignoring it is how a prod override gets lost."""
    result = copy.deepcopy(manifests)
    for entry in patches:
        matched = False
        for i, m in enumerate(result):
            if m.get("kind") == entry["kind"] and name_of(m) == entry["name"]:
                result[i] = merge(m, entry["patch"])
                matched = True
        if not matched:
            raise ValueError(f"patch target {entry['kind']}/{entry['name']} not found")
    return result
