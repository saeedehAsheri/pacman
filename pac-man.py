"""Validate the command line and start the configuration phase."""

import logging
import sys
from pathlib import Path
from typing import Sequence

from pacman.services.config import ConfigError, load_config


def main(argv: Sequence[str]) -> int:
    """Return an exit code after loading the requested configuration."""
    logging.basicConfig(
        level=logging.WARNING,
        format="%(levelname)s: %(message)s",
    )

    if len(argv) != 1:
        print(
            "Usage: python3 pac-man.py config.json",
            file=sys.stderr,
        )
        return 2

    try:
        config = load_config(Path(argv[0]))
    except ConfigError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(f"Configuration loaded: {len(config.levels)} levels")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
