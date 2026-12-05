"""SQLite (WAL) persistence for run metadata via aiosqlite."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import aiosqlite

from .run_models import RunRecord, RunStatus

_SCHEMA_STATEMENTS = (
    """
    CREATE TABLE IF NOT EXISTS runs (
        run_id TEXT PRIMARY KEY,
        kind TEXT NOT NULL,
        status TEXT NOT NULL,
        parameters_json TEXT NOT NULL,
        parameter_fingerprint TEXT NOT NULL,
        idempotency_key TEXT,
        client_address TEXT,
        created_at TEXT NOT NULL,
        started_at TEXT,
        finished_at TEXT,
        completed_steps INTEGER NOT NULL DEFAULT 0,
        total_steps INTEGER NOT NULL DEFAULT 0,
        current_step TEXT,
        result_summary_json TEXT
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_runs_status_created_at ON runs (status, created_at DESC, run_id DESC)",
    "CREATE INDEX IF NOT EXISTS idx_runs_created_at ON runs (created_at DESC, run_id DESC)",
    "CREATE UNIQUE INDEX IF NOT EXISTS uq_runs_idempotency_key ON runs (idempotency_key)"
    " WHERE idempotency_key IS NOT NULL",
)
_COLUMNS = (
    "run_id, kind, status, parameters_json, parameter_fingerprint, idempotency_key, client_address, created_at,"
    " started_at, finished_at, completed_steps, total_steps, current_step, result_summary_json"
)


class RunStore:
    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path
        self._connection: aiosqlite.Connection | None = None
        # WAL lets a second connection read while the writer commits, so list/detail queries
        # never queue behind progress writes on the single writer thread.
        self._read_connection: aiosqlite.Connection | None = None

    async def open(self) -> None:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = await aiosqlite.connect(self.database_path)
        self._connection.row_factory = aiosqlite.Row
        for pragma in ("journal_mode=WAL", "synchronous=NORMAL", "busy_timeout=5000", "foreign_keys=ON"):
            await self._connection.execute(f"PRAGMA {pragma}")
        for statement in _SCHEMA_STATEMENTS:
            await self._connection.execute(statement)
        await self._connection.commit()
        self._read_connection = await aiosqlite.connect(self.database_path)
        self._read_connection.row_factory = aiosqlite.Row
        await self._read_connection.execute("PRAGMA query_only=ON")

    async def close(self) -> None:
        for open_connection in (self._read_connection, self._connection):
            if open_connection is not None:
                await open_connection.close()
        self._connection = self._read_connection = None

    @property
    def connection(self) -> aiosqlite.Connection:
        if self._connection is None:
            raise RuntimeError("run store is not open")
        return self._connection

    @property
    def read_connection(self) -> aiosqlite.Connection:
        if self._read_connection is None:
            raise RuntimeError("run store is not open")
        return self._read_connection

    async def insert_run(self, run: RunRecord) -> None:
        await self.connection.execute(
            f"INSERT INTO runs ({_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", _to_row(run)
        )
        await self.connection.commit()

    async def save_run(self, run: RunRecord) -> None:
        await self.connection.execute(
            """UPDATE runs SET status = ?, started_at = ?, finished_at = ?, completed_steps = ?, total_steps = ?,
               current_step = ?, result_summary_json = ? WHERE run_id = ?""",
            (
                run.status,
                run.started_at,
                run.finished_at,
                run.completed_steps,
                run.total_steps,
                run.current_step,
                json.dumps(run.result_summary) if run.result_summary is not None else None,
                run.run_id,
            ),
        )
        await self.connection.commit()

    async def find_run_by_id(self, run_id: str) -> RunRecord | None:
        async with self.read_connection.execute(f"SELECT {_COLUMNS} FROM runs WHERE run_id = ?", (run_id,)) as cursor:
            row = await cursor.fetchone()
        return _from_row(row) if row else None

    async def find_run_by_idempotency_key(self, idempotency_key: str) -> RunRecord | None:
        async with self.read_connection.execute(
            f"SELECT {_COLUMNS} FROM runs WHERE idempotency_key = ?", (idempotency_key,)
        ) as cursor:
            row = await cursor.fetchone()
        return _from_row(row) if row else None

    async def find_runs_by_status(self, status: str) -> list[RunRecord]:
        async with self.read_connection.execute(
            f"SELECT {_COLUMNS} FROM runs WHERE status = ? ORDER BY created_at ASC, run_id ASC", (status,)
        ) as cursor:
            rows = await cursor.fetchall()
        return [_from_row(row) for row in rows]

    async def find_runs_page(
        self, *, page_size: int, status: str | None, after: tuple[str, str] | None
    ) -> tuple[list[RunRecord], int]:
        """Newest first. ``after`` is the (created_at, run_id) of the last row of the previous page."""
        conditions: list[str] = []
        parameters: list[Any] = []
        if status:
            conditions.append("status = ?")
            parameters.append(status)
        count_where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        async with self.read_connection.execute(f"SELECT COUNT(*) FROM runs {count_where}", parameters) as cursor:
            total_count = (await cursor.fetchone())[0]
        if after:
            conditions.append("(created_at < ? OR (created_at = ? AND run_id < ?))")
            parameters.extend([after[0], after[0], after[1]])
        page_where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        async with self.read_connection.execute(
            f"SELECT {_COLUMNS} FROM runs {page_where} ORDER BY created_at DESC, run_id DESC LIMIT ?",
            [*parameters, page_size],
        ) as cursor:
            rows = await cursor.fetchall()
        return [_from_row(row) for row in rows], total_count

    async def mark_orphaned_runs_failed(self, finished_at: str) -> list[str]:
        orphaned_runs = await self.find_runs_by_status(RunStatus.RUNNING)
        for orphaned_run in orphaned_runs:
            orphaned_run.status = RunStatus.FAILED
            orphaned_run.finished_at = finished_at
            orphaned_run.result_summary = {
                **(orphaned_run.result_summary or {}),
                "errorCode": "SERVICE_RESTARTED",
                "errorMessage": "The service restarted while this run was in progress.",
            }
            await self.save_run(orphaned_run)
        return [orphaned_run.run_id for orphaned_run in orphaned_runs]


def _to_row(run: RunRecord) -> tuple[Any, ...]:
    return (
        run.run_id,
        run.kind,
        run.status,
        json.dumps(run.parameters),
        run.parameter_fingerprint,
        run.idempotency_key,
        run.client_address,
        run.created_at,
        run.started_at,
        run.finished_at,
        run.completed_steps,
        run.total_steps,
        run.current_step,
        json.dumps(run.result_summary) if run.result_summary is not None else None,
    )


def _from_row(row: aiosqlite.Row) -> RunRecord:
    return RunRecord(
        run_id=row["run_id"],
        kind=row["kind"],
        status=row["status"],
        parameters=json.loads(row["parameters_json"]),
        parameter_fingerprint=row["parameter_fingerprint"],
        idempotency_key=row["idempotency_key"],
        client_address=row["client_address"],
        created_at=row["created_at"],
        started_at=row["started_at"],
        finished_at=row["finished_at"],
        completed_steps=row["completed_steps"],
        total_steps=row["total_steps"],
        current_step=row["current_step"],
        result_summary=json.loads(row["result_summary_json"]) if row["result_summary_json"] else None,
    )
