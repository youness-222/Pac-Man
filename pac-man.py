"""Pac-Man entry point.

Usage: python3 pac-man.py config.json
"""

import sys

from game.config_loader import DataParsing


def main() -> int:
    """Load the configuration and run the game."""
    if len(sys.argv) != 2:
        print("[config] Error: invalid number of arguments.\n"
              "Usage: python3 pac-man.py config.json")
        return 1
    config = DataParsing().load_config(sys.argv[1])
    try:
        from graphics.app import run
        from graphics.mlx_backend import MlxError
    except ImportError as err:
        print(f"[pac-man] Missing dependency or module: {err}")
        return 1
    try:
        run(config)
    except KeyboardInterrupt:
        print("\n[pac-man] Interrupted.")
    except MlxError as err:
        print(f"[pac-man] Graphics error: {err}")
        return 1
    except Exception as err:
        print(f"[pac-man] Fatal error: {err!r}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())