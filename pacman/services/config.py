"""Load and validate game configuration independently of the game UI."""

import json
import logging
from dataclasses import dataclass
from pathlib import Path

LOGGER = logging.getLogger(__name__)
MIN_LEVELS = 10
MAX_LEVELS = 100
MAX_CONFIG_BYTES = 1024 * 1024

# Application safety limits, not the external generator's API limits.
MIN_DIMENSION = 5
MAX_DIMENSION = 64


class ConfigError(Exception):
    """Indicate a configuration file that cannot be loaded."""


@dataclass(frozen=True)
class LevelConfig:
    """Describe one level's requested maze dimensions."""

    width: int = 15
    height: int = 15


@dataclass(frozen=True)
class GameConfig:
    """Hold validated, immutable settings for a complete game session."""

    lives: int = 3
    seed: int = 42
    highscore_filename: str = "highscores.json"
    points_per_pacgum: int = 10
    points_per_super_pacgum: int = 50
    points_per_ghost: int = 200
    pacgum: int = 42
    level_max_time: int = 90
    frightened_time: int = 7
    ghost_respawn_time: int = 5
    levels: tuple[LevelConfig, ...] = (LevelConfig(),) * MIN_LEVELS


def _integer(
    data: dict[str, object],
    key: str,
    default: int,
    minimum: int,
    maximum: int,
    prefix: str = "",
) -> int:
    """Return a bounded integer or its default, logging corrections."""
    value = data.get(key)

    if not isinstance(value, int) or isinstance(value, bool):
        LOGGER.warning("%s%s: missing or invalid; using %d",
                       prefix, key, default)
        return default

    if value < minimum or value > maximum:
        LOGGER.warning("%s%s: outside allowed range; using %d",
                       prefix, key, default)
        return default

    return value


def _filename(data: dict[str, object]) -> str:
    """Validate the highscore path string without touching the file."""
    value = data.get("highscore_filename")

    if (isinstance(value, str) and value.strip()
            and not any(
                ord(char) < 32 or ord(char) == 127
                or 0xD800 <= ord(char) <= 0xDFFF
                for char in value
            )
            and len(value) <= 4096
            and Path(value).name not in ("", ".", "..")):
        return value

    LOGGER.warning("highscore_filename: invalid; using highscores.json")
    return "highscores.json"


def _levels(value: object) -> tuple[LevelConfig, ...]:
    """Normalize level entries while preserving valid supplied levels."""
    if not isinstance(value, list):
        LOGGER.warning("levels: missing or invalid; using defaults")
        return (LevelConfig(),) * MIN_LEVELS

    result: list[LevelConfig] = []

    if len(value) > MAX_LEVELS:
        LOGGER.warning("levels: keeping the first %d entries", MAX_LEVELS)

    for index, entry in enumerate(value[:MAX_LEVELS]):
        if not isinstance(entry, dict):
            LOGGER.warning("levels[%d]: invalid; using defaults", index)
            result.append(LevelConfig())
            continue

        prefix = f"levels[{index}]."

        result.append(LevelConfig(
            width=_integer(entry, "width", 15, MIN_DIMENSION,
                           MAX_DIMENSION, prefix),
            height=_integer(entry, "height", 15, MIN_DIMENSION,
                            MAX_DIMENSION, prefix),
        ))

    if len(result) < MIN_LEVELS:
        LOGGER.warning("levels: filling to %d levels", MIN_LEVELS)
        result.extend([LevelConfig()] * (MIN_LEVELS - len(result)))

    return tuple(result)


def validate_config(raw: object) -> GameConfig:
    """Convert decoded JSON to safe settings, ignoring unknown keys."""
    if not isinstance(raw, dict):
        LOGGER.warning("Configuration root is not an object; using defaults")
        return GameConfig()

    return GameConfig(
        lives=_integer(raw, "lives", 3, 1, 99),
        seed=_integer(raw, "seed", 42, 0, 2**32 - 1),
        highscore_filename=_filename(raw),
        points_per_pacgum=_integer(raw, "points_per_pacgum", 10, 0, 10**6),
        points_per_super_pacgum=_integer(
            raw, "points_per_super_pacgum", 50, 0, 10**6),
        points_per_ghost=_integer(raw, "points_per_ghost", 200, 0, 10**6),
        pacgum=_integer(raw, "pacgum", 42, 1, 10**6),
        level_max_time=_integer(raw, "level_max_time", 90, 1, 3600),
        frightened_time=_integer(raw, "frightened_time", 7, 1, 300),
        ghost_respawn_time=_integer(raw, "ghost_respawn_time", 5, 1, 300),
        levels=_levels(raw.get("levels")),
    )


def load_config(path: Path) -> GameConfig:
    """Read a JSON file with full-line hash comments and validate it."""
    if path.suffix.lower() != ".json":
        raise ConfigError("Configuration must be a .json file")

    try:
        if not path.is_file():
            raise ConfigError("Configuration is missing or not a file")

        with path.open("rb") as stream:
            content = stream.read(MAX_CONFIG_BYTES + 1)

        if len(content) > MAX_CONFIG_BYTES:
            raise ConfigError("Configuration file exceeds 1 MiB")

        text = content.decode("utf-8-sig")

    except (OSError, UnicodeError, ValueError) as exc:
        raise ConfigError(f"Cannot read configuration: {exc}") from exc

    # Replace comment lines with blank lines to preserve JSON line numbers.
    cleaned = "\n".join(
        "" if line.lstrip().startswith("#") else line
        for line in text.split("\n")
    )

    try:
        raw: object = json.loads(cleaned)
    except (ValueError, RecursionError) as exc:
        raise ConfigError(f"Invalid JSON: {exc}") from exc

    return validate_config(raw)
