"""Project indexing engine."""

from __future__ import annotations

import hashlib
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path

from athena.contracts.memory import IndexResult
from athena.memory.chunker import chunk_text
from athena.memory.embedding_service import EmbeddingService
from athena.memory.indexers import python as python_indexer
from athena.memory.indexers import typescript as typescript_indexer
from athena.memory.repository_graph import RepositoryGraph
from athena.memory.store import MemoryStore
from athena.memory.vector_store import VectorStore


class Indexer:
    def __init__(
        self,
        workspace_root: Path,
        store: MemoryStore,
        graph: RepositoryGraph,
        *,
        vector_store: VectorStore | None = None,
        embedding_service: EmbeddingService | None = None,
        include_patterns: list[str] | None = None,
        exclude_dirs: set[str] | None = None,
        max_file_bytes: int = 524288,
    ) -> None:
        self._workspace_root = workspace_root
        self._store = store
        self._graph = graph
        self._vector_store = vector_store
        self._embedding_service = embedding_service
        self._include_patterns = include_patterns or [
            "**/*.py",
            "**/*.ts",
            "**/*.tsx",
            "**/*.js",
            "**/*.jsx",
            "**/*.md",
        ]
        self._exclude_dirs = exclude_dirs or {
            "node_modules",
            ".git",
            ".athena",
            "dist",
            "build",
            ".venv",
            "venv",
        }
        self._max_file_bytes = max_file_bytes

    async def full_index(self) -> IndexResult:
        started = time.perf_counter()
        files_processed = 0
        modules: set[str] = set()
        for pattern in self._include_patterns:
            for path in self._workspace_root.glob(pattern):
                if not path.is_file() or self._is_excluded(path):
                    continue
                rel = path.relative_to(self._workspace_root).as_posix()
                module_id = await self._index_file(path, rel)
                if module_id:
                    modules.add(module_id)
                    files_processed += 1
        commit = self._current_commit()
        summary = f"Indexed {files_processed} files across {len(modules)} modules."
        await self._store.execute(
            """
            UPDATE index_state
            SET last_full_index_at = ?, last_incremental_at = ?, last_indexed_commit = ?,
                files_indexed = ?, modules_indexed = ?, architecture_summary = ?
            WHERE id = 1
            """,
            (
                datetime.now(tz=UTC).isoformat(),
                datetime.now(tz=UTC).isoformat(),
                commit,
                files_processed,
                len(modules),
                summary,
            ),
        )
        duration_ms = int((time.perf_counter() - started) * 1000)
        return IndexResult(
            status="completed",
            mode="full",
            files_processed=files_processed,
            modules_updated=len(modules),
            duration_ms=duration_ms,
            commit=commit,
        )

    async def incremental_index(self, since_commit: str | None = None) -> IndexResult:
        if since_commit is None:
            row = await self._store.fetchone("SELECT last_indexed_commit FROM index_state WHERE id = 1")
            since_commit = row["last_indexed_commit"] if row else None
        if since_commit is None:
            return await self.full_index()
        changed = self._changed_files(since_commit)
        if not changed:
            return IndexResult(
                status="completed",
                mode="incremental",
                files_processed=0,
                commit=self._current_commit(),
            )
        started = time.perf_counter()
        processed = 0
        for status, rel in changed:
            path = self._workspace_root / rel
            if status == "D":
                await self._store.execute("DELETE FROM files WHERE path = ?", (rel,))
                if self._vector_store is not None:
                    await self._vector_store.delete_for_file(rel)
                await self._store.execute("DELETE FROM symbols WHERE file_path = ?", (rel,))
                processed += 1
                continue
            if not path.exists() or self._is_excluded(path):
                continue
            await self._index_file(path, rel)
            processed += 1
        commit = self._current_commit()
        await self._store.execute(
            """
            UPDATE index_state
            SET last_incremental_at = ?, last_indexed_commit = ?, files_indexed = files_indexed + ?
            WHERE id = 1
            """,
            (datetime.now(tz=UTC).isoformat(), commit, processed),
        )
        duration_ms = int((time.perf_counter() - started) * 1000)
        return IndexResult(
            status="completed",
            mode="incremental",
            files_processed=processed,
            duration_ms=duration_ms,
            commit=commit,
        )

    async def index_files(self, paths: list[str]) -> IndexResult:
        return await self.incremental_index(None)

    async def _index_file(self, path: Path, rel: str) -> str | None:
        if path.stat().st_size > self._max_file_bytes:
            return None
        module_id = self._module_id_for(path)
        content = path.read_text(encoding="utf-8", errors="replace")
        content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
        await self._store.execute(
            """
            INSERT INTO files (path, content_hash, language, module_id, size_bytes, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(path) DO UPDATE SET
                content_hash = excluded.content_hash,
                language = excluded.language,
                module_id = excluded.module_id,
                size_bytes = excluded.size_bytes,
                updated_at = excluded.updated_at
            """,
            (
                rel,
                content_hash,
                path.suffix.lstrip("."),
                module_id,
                path.stat().st_size,
                datetime.now(tz=UTC).isoformat(),
            ),
        )
        await self._store.execute(
            """
            INSERT INTO modules (id, name, path, summary)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name = excluded.name,
                path = excluded.path
            """,
            (module_id, module_id.split("/")[-1], str(path.parent.relative_to(self._workspace_root)), None),
        )
        await self._graph.upsert_edge(module_id, rel, "BELONGS_TO")
        await self._index_imports(rel, content, module_id)
        await self._index_symbols(rel, content, path.suffix.lstrip("."))
        await self._index_embeddings(rel, content, content_hash)
        return module_id

    async def _index_embeddings(self, rel: str, content: str, content_hash: str) -> None:
        if self._vector_store is None or self._embedding_service is None:
            return
        existing = await self._store.fetchone(
            "SELECT content_hash FROM embeddings WHERE file_path = ? LIMIT 1",
            (rel,),
        )
        if existing and existing["content_hash"] == content_hash:
            return
        chunks = chunk_text(content)
        if not chunks:
            return
        texts = [chunk.text for chunk in chunks]
        embeddings = await self._embedding_service.embed(texts)
        payload = [
            (chunk.index, chunk.text, embedding)
            for chunk, embedding in zip(chunks, embeddings, strict=True)
        ]
        await self._vector_store.upsert_file_chunks(rel, content_hash, payload)

    async def _index_symbols(self, rel: str, content: str, language: str) -> None:
        await self._store.execute("DELETE FROM symbols WHERE file_path = ?", (rel,))
        if language == "py":
            symbols = python_indexer.extract_symbols(content)
        elif language in {"ts", "tsx", "js", "jsx"}:
            symbols = typescript_indexer.extract_symbols(content)
        else:
            return
        for symbol in symbols:
            symbol_id = f"{rel}:{symbol.kind}:{symbol.name}:{symbol.line}"
            await self._store.execute(
                """
                INSERT INTO symbols (id, name, kind, file_path, line)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name = excluded.name,
                    kind = excluded.kind,
                    file_path = excluded.file_path,
                    line = excluded.line
                """,
                (symbol_id, symbol.name, symbol.kind, rel, symbol.line),
            )
            module_id = str(Path(rel).parent.as_posix() or ".")
            await self._graph.upsert_edge(module_id, symbol_id, "APPLIES_TO")

    async def _index_imports(self, rel: str, content: str, module_id: str) -> None:
        for line in content.splitlines():
            stripped = line.strip()
            if stripped.startswith("import ") or stripped.startswith("from "):
                target = stripped.split()[1].split(".")[0].replace("'", "").replace('"', "")
                if target:
                    await self._graph.upsert_edge(module_id, target, "IMPORTS")

    def _module_id_for(self, path: Path) -> str:
        rel_parent = path.parent.relative_to(self._workspace_root)
        return rel_parent.as_posix() or "."

    def _is_excluded(self, path: Path) -> bool:
        return any(part in self._exclude_dirs for part in path.parts)

    def _current_commit(self) -> str | None:
        try:
            result = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=self._workspace_root,
                check=True,
                capture_output=True,
                text=True,
            )
            return result.stdout.strip()
        except (subprocess.CalledProcessError, FileNotFoundError):
            return None

    def _changed_files(self, since_commit: str | None) -> list[tuple[str, str]]:
        if since_commit is None:
            return []
        try:
            result = subprocess.run(
                ["git", "diff", "--name-status", since_commit, "HEAD"],
                cwd=self._workspace_root,
                check=True,
                capture_output=True,
                text=True,
            )
        except (subprocess.CalledProcessError, FileNotFoundError):
            return []
        changed: list[tuple[str, str]] = []
        for line in result.stdout.splitlines():
            if not line.strip():
                continue
            parts = line.split("\t")
            if len(parts) >= 2:
                changed.append((parts[0], parts[1]))
        return changed
