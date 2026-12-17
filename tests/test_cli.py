"""Test the actual command-line entry point in a subprocess."""

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _run(*args: str) -> subprocess.CompletedProcess[str]:
    """Execute the project using the current Python interpreter."""
    return subprocess.run(
        [sys.executable, str(ROOT / "pac-man.py"), *args],
        capture_output=True,
        text=True,
        timeout=10,
        cwd=ROOT,
    )


@pytest.mark.parametrize("args", [(), ("a.json", "b.json")])
def test_argument_count(args: tuple[str, ...]) -> None:
    """Reject anything except exactly one argument."""
    result = _run(*args)

    assert result.returncode == 2
    assert "Usage" in result.stderr
    assert "Traceback" not in result.stderr


def test_missing_file(tmp_path: Path) -> None:
    """Exit cleanly for a nonexistent configuration."""
    result = _run(str(tmp_path / "missing.json"))

    assert result.returncode == 1
    assert "Error" in result.stderr
    assert "Traceback" not in result.stderr


def test_success() -> None:
    """Accept the project's default configuration."""
    result = _run("config.json")

    assert result.returncode == 0
    assert "10 levels" in result.stdout
