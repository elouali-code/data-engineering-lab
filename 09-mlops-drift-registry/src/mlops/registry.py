"""A tiny file-based model registry (MLflow-registry-like semantics).

Layout::

    registry/
      index.json                  # {"production": 2, "next_version": 4}
      v1/model.joblib
      v1/meta.json                # metrics, params, stage, reference data, lineage
      v2/...

Stages: ``none`` (just registered) -> ``staging`` -> ``production`` -> ``archived``.
Exactly one version is in production at a time; promoting archives the previous
champion, which makes rollback a one-line pointer move.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import joblib

STAGES = ("none", "staging", "production", "archived")


class RegistryError(Exception):
    pass


class ModelRegistry:
    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self._index_path = self.root / "index.json"
        if not self._index_path.exists():
            self._write_index({"production": None, "next_version": 1, "history": []})

    # -- index helpers -------------------------------------------------
    def _read_index(self) -> dict:
        return json.loads(self._index_path.read_text())

    def _write_index(self, idx: dict) -> None:
        tmp = self._index_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(idx, indent=2))
        tmp.replace(self._index_path)  # atomic on POSIX

    def _dir(self, version: int) -> Path:
        d = self.root / f"v{version}"
        if not d.exists():
            raise RegistryError(f"unknown version {version}")
        return d

    # -- public API ----------------------------------------------------
    def register(self, model: Any, metrics: dict, params: dict | None = None,
                 reference: Any = None, parent: int | None = None) -> int:
        idx = self._read_index()
        version = idx["next_version"]
        d = self.root / f"v{version}"
        d.mkdir()
        joblib.dump(model, d / "model.joblib")
        if reference is not None:
            joblib.dump(reference, d / "reference.joblib")
        meta = {
            "version": version,
            "stage": "none",
            "metrics": metrics,
            "params": params or {},
            "parent": parent,
            "created_at": time.time(),
        }
        (d / "meta.json").write_text(json.dumps(meta, indent=2))
        idx["next_version"] = version + 1
        self._write_index(idx)
        return version

    def meta(self, version: int) -> dict:
        return json.loads((self._dir(version) / "meta.json").read_text())

    def _set_stage(self, version: int, stage: str) -> None:
        if stage not in STAGES:
            raise RegistryError(f"invalid stage {stage!r}")
        meta = self.meta(version)
        meta["stage"] = stage
        (self._dir(version) / "meta.json").write_text(json.dumps(meta, indent=2))

    def load(self, version: int) -> Any:
        return joblib.load(self._dir(version) / "model.joblib")

    def load_reference(self, version: int) -> Any:
        return joblib.load(self._dir(version) / "reference.joblib")

    @property
    def production_version(self) -> int | None:
        return self._read_index()["production"]

    def load_production(self) -> Any:
        v = self.production_version
        if v is None:
            raise RegistryError("no production model")
        return self.load(v)

    def to_staging(self, version: int) -> None:
        if self.meta(version)["stage"] != "none":
            raise RegistryError("only freshly registered versions can move to staging")
        self._set_stage(version, "staging")

    def promote(self, version: int, reason: str = "") -> None:
        """Make ``version`` the production model, archiving the old champion."""
        if self.meta(version)["stage"] not in ("staging", "archived"):
            raise RegistryError("promote requires a staging (or archived, for rollback) version")
        idx = self._read_index()
        old = idx["production"]
        if old is not None:
            self._set_stage(old, "archived")
        self._set_stage(version, "production")
        idx["production"] = version
        idx["history"].append({"version": version, "previous": old, "reason": reason, "at": time.time()})
        self._write_index(idx)

    def reject(self, version: int) -> None:
        self._set_stage(version, "archived")

    def rollback(self) -> int:
        """Re-promote the version that was production before the current one."""
        idx = self._read_index()
        if not idx["history"] or idx["history"][-1]["previous"] is None:
            raise RegistryError("nothing to roll back to")
        previous = idx["history"][-1]["previous"]
        current = idx["production"]
        self._set_stage(current, "archived")
        self._set_stage(previous, "production")
        idx["production"] = previous
        idx["history"].append({"version": previous, "previous": current, "reason": "rollback", "at": time.time()})
        self._write_index(idx)
        return previous

    def list_versions(self) -> list[dict]:
        n = self._read_index()["next_version"]
        return [self.meta(v) for v in range(1, n)]
