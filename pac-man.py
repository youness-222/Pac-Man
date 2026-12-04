"""Pac-Man entry point.

Usage: python3 pac-man.py config.json
"""

import sys

from game.config_loader import load_config


def main() -> int:
    """Load the configuration and run the game. Never shows a traceback."""
    if len(sys.argv) != 2:
        print("[config] Error: invalid number of arguments.\n"
              "Usage: python3 pac-man.py config.json")
        return 1
    config = load_config(sys.argv[1])  # config
    try:
        from graphics.app import run
    except ImportError as err:
        print(f"[pac-man] Missing dependency or module: {err}")
        return 1
    try:
        run(config)
    except KeyboardInterrupt:
        print("\n[pac-man] Interrupted.")
    except Exception as err:
        print(f"[pac-man] Fatal error: {err}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
