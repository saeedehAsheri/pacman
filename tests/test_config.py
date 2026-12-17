"""Exercise configuration parsing, validation, and boundary conditions."""

import json
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from pacman.services.config import (
    ConfigError,
    GameConfig,
    LevelConfig,
    load_config,
    validate_config,
)


@pytest.mark.parametrize(
    "value",
    [None, True, False, 0, -1, 100, "3", 3.5],
)
def test_invalid_lives(value: object) -> None:
    """Invalid lives must use the default, including Boolean values."""
    assert validate_config({"lives": value}).lives == 3


def test_valid_values() -> None:
    """Keep valid settings and ignore unknown keys."""
    config = validate_config({
        "lives": 8,
        "seed": 0,
        "points_per_ghost": 0,
        "unknown": 123,
    })

    assert config.lives == 8
    assert config.seed == 0
    assert config.points_per_ghost == 0


@pytest.mark.parametrize("raw", [None, [], 42, "hello", False])
def test_invalid_root(raw: object) -> None:
    """Use defaults for valid JSON with an invalid root structure."""
    assert validate_config(raw) == GameConfig()


def test_levels() -> None:
    """Preserve valid dimensions and replace invalid level entries."""
    config = validate_config({
        "levels": [
            {"width": 20, "height": 12},
            None,
            {"width": True, "height": 9999},
        ]
    })

    assert len(config.levels) == 10
    assert config.levels[0] == LevelConfig(20, 12)
    assert config.levels[1] == LevelConfig()
    assert config.levels[2] == LevelConfig()


def test_level_limit() -> None:
    """Bound the number of levels to protect resources."""
    assert len(validate_config({"levels": [{}] * 101}).levels) == 100


def test_comments_and_bom(tmp_path: Path) -> None:
    """Ignore comment lines but keep hashes within JSON strings."""
    path = tmp_path / "settings.json"

    path.write_text(
        '  # comment\n{"highscore_filename": "a#b.json"}',
        encoding="utf-8-sig",
    )

    assert load_config(path).highscore_filename == "a#b.json"


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"{",
        b"\xff",
        b"[" * 5000,
        b" " * (1024 * 1024 + 1),
    ],
)
def test_unreadable_content(tmp_path: Path, data: bytes) -> None:
    """Report malformed, oversized, or invalidly encoded input."""
    path = tmp_path / "bad.json"
    path.write_bytes(data)

    with pytest.raises(ConfigError):
        load_config(path)


def test_missing_or_wrong_extension(tmp_path: Path) -> None:
    """Reject missing files, directories, and non-JSON filenames."""
    directory = tmp_path / "directory.json"
    directory.mkdir()

    for path in (
        tmp_path / "missing.json",
        directory,
        tmp_path / "settings.txt",
    ):
        with pytest.raises(ConfigError):
            load_config(path)


@pytest.mark.parametrize(
    "name",
    [None, "", "  ", "a\x00b", "/", ".."],
)
def test_filename(name: object) -> None:
    """Use a safe default for invalid highscore paths."""
    config = validate_config({"highscore_filename": name})

    assert config.highscore_filename == "highscores.json"


def test_nonfinite(tmp_path: Path) -> None:
    """Replace non-finite numeric values accepted by Python's decoder."""
    path = tmp_path / "settings.json"

    path.write_text(
        '{"lives": NaN, "seed": Infinity}',
        encoding="utf-8",
    )

    assert load_config(path) == GameConfig()


def test_immutable() -> None:
    """Prevent accidental mutation of validated settings."""
    with pytest.raises(FrozenInstanceError):
        setattr(GameConfig(), "lives", 10)


def test_default_file() -> None:
    """Ensure the distributed sample agrees with the model defaults."""
    root = Path(__file__).resolve().parents[1]

    assert load_config(root / "config.json") == GameConfig()


def test_valid_json_file(tmp_path: Path) -> None:
    """Load a regular JSON document and preserve valid values."""
    path = tmp_path / "custom.json"

    path.write_text(
        json.dumps({"lives": 5}),
        encoding="utf-8",
    )

    assert load_config(path).lives == 5
