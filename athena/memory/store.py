"""SQLite storage for Athena memory and history."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import aiosqlite
from athena.exceptions import IndexError as AthenaIndexError


class MemoryStore:
    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path
        self._connection: aiosqlite.Connection | None = None

    @property
    def db_path(self) -> Path:
        return self._db_path

    async def initialize(self) -> None:
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = await aiosqlite.connect(self._db_path)
        self._connection.row_factory = aiosqlite.Row
        await self._connection.execute("PRAGMA journal_mode=WAL")
        await self.migrate()

    async def migrate(self) -> None:
        migrations_dir = Path(__file__).resolve().parent / "migrations"
        if not migrations_dir.exists():
            raise AthenaIndexError(f"Missing migrations directory: {migrations_dir}")
        for migration in sorted(migrations_dir.glob("*.sql")):
            sql = migration.read_text(encoding="utf-8")
            statements = [stmt.strip() for stmt in sql.split(";") if stmt.strip()]
            for statement in statements:
                await self._connection.execute(statement)
        await self._connection.commit()

    async def close(self) -> None:
        if self._connection is not None:
            await self._connection.close()
            self._connection = None

    async def execute(self, sql: str, params: tuple[Any, ...] = ()) -> None:
        await self._ensure_connection()
        await self._connection.execute(sql, params)
        await self._connection.commit()

    async def fetchone(self, sql: str, params: tuple[Any, ...] = ()) -> aiosqlite.Row | None:
        await self._ensure_connection()
        cursor = await self._connection.execute(sql, params)
        return await cursor.fetchone()

    async def fetchall(self, sql: str, params: tuple[Any, ...] = ()) -> list[aiosqlite.Row]:
        await self._ensure_connection()
        cursor = await self._connection.execute(sql, params)
        rows = await cursor.fetchall()
        return list(rows)

    async def _ensure_connection(self) -> None:
        if self._connection is None:
            await self.initialize()
