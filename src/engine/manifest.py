"""Run manifest: which sources produced which tables, and the cross-table check results."""

import hashlib
import json
import logging
import os
import tempfile
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from engine import __version__
from engine.checks import CheckResult
from engine.config import Settings
from engine.schemas import TableSpec

logger = logging.getLogger(__name__)

_HASH_CACHE = "hash_cache.json"
_CHUNK = 8 * 1024 * 1024


@dataclass
class Manifest:
    settings: Settings
    cmuns: list[str]
    started: datetime = field(default_factory=lambda: datetime.now(UTC))
    sources: dict[Path, None] = field(default_factory=dict)
    tables: list[dict[str, Any]] = field(default_factory=list)
    checks: list[CheckResult] = field(default_factory=list)
    reports: dict[str, Any] = field(default_factory=dict)
    status: str = "running"
    error: str | None = None
    stage: str = "ingest"  # "ingest" (stage 1), "models" or "evaluate" (stage 2)

    @property
    def run_id(self) -> str:
        return self.started.strftime("%Y%m%dT%H%M%SZ")

    def add_source(self, path: Path) -> None:
        self.sources[Path(path)] = None

    def add_table(self, spec: TableSpec, cmun: str | None, rows: int, path: Path) -> None:
        self.tables.append(
            {
                "table": spec.name,
                "cmun": cmun,
                "rows": rows,
                "schema_version": spec.version,
                "path": str(path.relative_to(self.settings.data_dir)),
            }
        )

    def write(self) -> Path:
        """Hash the sources (cached by size and mtime) and write ``manifests/<run-id>.json``."""
        directory = self.settings.manifest_dir
        directory.mkdir(parents=True, exist_ok=True)
        cache_path = directory / _HASH_CACHE
        cache = _load_cache(cache_path)

        sources = [self._describe(path, cache) for path in self.sources]
        _atomic_write(cache_path, json.dumps(cache, indent=2, sort_keys=True))

        finished = datetime.now(UTC)
        document = {
            "run_id": self.run_id,
            "stage": self.stage,
            "status": self.status,
            "error": self.error,
            "engine_version": __version__,
            "started": self.started.isoformat(),
            "duration_s": round((finished - self.started).total_seconds(), 2),
            "cmuns": self.cmuns,
            "sources": sources,
            "tables": self.tables,
            "checks": [check.to_dict() for check in self.checks],
            "reports": self.reports,
        }
        suffix = "" if self.stage == "ingest" else f"-{self.stage}"
        path = directory / f"{self.run_id}{suffix}.json"
        _atomic_write(path, json.dumps(document, indent=2, ensure_ascii=False, default=str))
        return path

    def _describe(self, path: Path, cache: dict[str, str]) -> dict[str, Any]:
        stat = path.stat()
        key = f"{path}|{stat.st_size}|{stat.st_mtime_ns}"
        if key not in cache:
            cache[key] = _sha256(path)
        return {
            "path": str(path.relative_to(self.settings.raw_dir))
            if path.is_relative_to(self.settings.raw_dir)
            else str(path.relative_to(self.settings.reference_dir.parent)),
            "bytes": stat.st_size,
            "sha256": cache[key],
        }


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(_CHUNK):
            digest.update(chunk)
    return digest.hexdigest()


def _load_cache(path: Path) -> dict[str, str]:
    """Hash cache; a missing or unreadable cache is treated as empty (hashes are recomputed)."""
    if not path.is_file():
        return {}
    try:
        cache = json.loads(path.read_text())
    except (json.JSONDecodeError, UnicodeDecodeError):
        logger.warning("Ignoring unreadable hash cache %s", path)
        return {}
    return cache if isinstance(cache, dict) else {}


def _atomic_write(path: Path, text: str) -> None:
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)
