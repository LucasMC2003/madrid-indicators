"""Settings and package hygiene. REFACTOR_SPEC guarantees #4-#6."""

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

import engine
from engine.config import DataDirError, Settings

ENGINE_SRC = Path(engine.__file__).parent


def test_data_dir_is_read_from_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("ENGINE_DATA_DIR", str(tmp_path))

    settings = Settings()

    assert settings.raw_dir == tmp_path / "raw"
    assert settings.silver_dir == tmp_path / "silver"


def test_missing_raw_dir_fails_with_actionable_message(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path / "nowhere")

    with pytest.raises(DataDirError, match="ENGINE_DATA_DIR"):
        settings.require_raw_dir()


def test_existing_raw_dir_is_returned(tmp_path: Path) -> None:
    (tmp_path / "raw").mkdir()

    assert Settings(data_dir=tmp_path).require_raw_dir() == tmp_path / "raw"


@pytest.mark.parametrize("pattern", [r"/Users/", r"[A-Z]:\\\\", r"sys\.path"])
def test_engine_source_has_no_absolute_paths_or_sys_path_hacks(pattern: str) -> None:
    offenders = [
        str(p.relative_to(ENGINE_SRC))
        for p in ENGINE_SRC.rglob("*.py")
        if re.search(pattern, p.read_text(encoding="utf-8"))
    ]

    assert offenders == []


def test_engine_imports_from_any_directory_without_pythonpath(tmp_path: Path) -> None:
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}

    result = subprocess.run(
        [sys.executable, "-c", "import engine, engine.config; print(engine.__version__)"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
