"""Persistent run state in SQLite (the 'metadata database')."""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import date
from typing import Any

PENDING, RUNNING, SUCCESS = "pending", "running", "success"
FAILED, SKIPPED, UPSTREAM_FAILED = "failed", "skipped", "upstream_failed"
TERMINAL = {SUCCESS, FAILED, SKIPPED, UPSTREAM_FAILED}

SCHEMA = """
CREATE TABLE IF NOT EXISTS dag_runs (
    dag TEXT NOT NULL, logical_date TEXT NOT NULL, state TEXT NOT NULL,
    PRIMARY KEY (dag, logical_date)
);
CREATE TABLE IF NOT EXISTS task_instances (
    dag TEXT NOT NULL, logical_date TEXT NOT NULL, task_id TEXT NOT NULL,
    state TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
    result TEXT, error TEXT,
    PRIMARY KEY (dag, logical_date, task_id)
);
"""


class StateStore:
    """Thread-safe wrapper: worker threads report results through one lock."""

    def __init__(self, path: str = ":memory:"):
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._lock = threading.Lock()
        with self._lock:
            self._conn.executescript(SCHEMA)

    def _exec(self, sql: str, params: tuple = ()):
        with self._lock:
            cur = self._conn.execute(sql, params)
            self._conn.commit()
            return cur.fetchall()

    # ---- task instances -------------------------------------------------
    def set_task(self, dag: str, d: date, task_id: str, state: str, *,
                 attempts: int = 0, result: Any = None, error: str | None = None) -> None:
        # json.dumps with default=str keeps exotic return values storable.
        payload = json.dumps(result, default=str) if result is not None else None
        self._exec(
            "INSERT INTO task_instances (dag, logical_date, task_id, state, attempts, result, error) "
            "VALUES (?,?,?,?,?,?,?) ON CONFLICT(dag, logical_date, task_id) DO UPDATE SET "
            "state=excluded.state, attempts=excluded.attempts, result=excluded.result, error=excluded.error",
            (dag, d.isoformat(), task_id, state, attempts, payload, error),
        )

    def task_states(self, dag: str, d: date) -> dict[str, str]:
        rows = self._exec("SELECT task_id, state FROM task_instances WHERE dag=? AND logical_date=?",
                          (dag, d.isoformat()))
        return dict(rows)

    def task_info(self, dag: str, d: date) -> dict[str, dict]:
        rows = self._exec("SELECT task_id, state, attempts, result, error FROM task_instances "
                          "WHERE dag=? AND logical_date=?", (dag, d.isoformat()))
        return {r[0]: {"state": r[1], "attempts": r[2],
                       "result": json.loads(r[3]) if r[3] is not None else None, "error": r[4]}
                for r in rows}

    def results(self, dag: str, d: date) -> dict[str, Any]:
        return {tid: i["result"] for tid, i in self.task_info(dag, d).items()
                if i["state"] == SUCCESS}

    def reset_unsuccessful(self, dag: str, d: date) -> None:
        """Forget everything that is not a success so a re-run retries it."""
        self._exec("DELETE FROM task_instances WHERE dag=? AND logical_date=? AND state != ?",
                   (dag, d.isoformat(), SUCCESS))

    def clear_run(self, dag: str, d: date) -> None:
        """Full reset of one run (like `airflow tasks clear`)."""
        self._exec("DELETE FROM task_instances WHERE dag=? AND logical_date=?", (dag, d.isoformat()))
        self._exec("DELETE FROM dag_runs WHERE dag=? AND logical_date=?", (dag, d.isoformat()))

    # ---- dag runs -------------------------------------------------------
    def set_run(self, dag: str, d: date, state: str) -> None:
        self._exec("INSERT INTO dag_runs (dag, logical_date, state) VALUES (?,?,?) "
                   "ON CONFLICT(dag, logical_date) DO UPDATE SET state=excluded.state",
                   (dag, d.isoformat(), state))

    def run_state(self, dag: str, d: date) -> str | None:
        rows = self._exec("SELECT state FROM dag_runs WHERE dag=? AND logical_date=?",
                          (dag, d.isoformat()))
        return rows[0][0] if rows else None

    def runs(self, dag: str) -> list[tuple[date, str]]:
        rows = self._exec("SELECT logical_date, state FROM dag_runs WHERE dag=? ORDER BY logical_date",
                          (dag,))
        return [(date.fromisoformat(r[0]), r[1]) for r in rows]
