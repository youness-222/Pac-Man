"""Configuration: load a JSON-with-comments file and validate it."""

import copy
import json
from typing import Any, Dict, List

DEFAULT_SIZE = 20
MIN_SIZE = 5
MAX_SIZE = 100

DEFAULT_CONFIG: Dict[str, Any] = {
    "highscore_filename": "highscore.json",
    "level": [{"width": 40, "height": 40}],
    "lives": 3,
    "pacgum": 42,
    "points_per_pacgum": 10,
    "points_per_super_pacgum": 50,
    "points_per_ghost": 200,
    "seed": 42,
    "level_max_time": 90,
}


def read_config_file(path: str) -> Dict[str, Any]:
    """Read a JSON file with '#' and '//' comment lines.

    Any problem is reported with a clear message and gives an empty dict.
    """
    try:
        with open(path, "r", encoding="utf-8") as file:
            lines = [ln for ln in file
                     if not ln.strip().startswith(("#", "//"))]
    except FileNotFoundError:
        print(f"[config] Warning: file '{path}' not found, using defaults")
        return {}
    except (OSError, UnicodeDecodeError) as err:
        print(f"[config] Warning: cannot read '{path}' ({err}), "
              "using defaults")
        return {}
    text = "".join(lines)
    if not text.strip():
        print("[config] Warning: empty file, using defaults")
        return {}
    try:
        data = json.loads(text)
    except json.JSONDecodeError as err:
        print(f"[config] Warning: invalid JSON ({err}), using defaults")
        return {}
    if not isinstance(data, dict):
        print("[config] Warning: root must be a JSON object, "
              "using defaults")
        return {}
    return data


def load_config(path: str) -> Dict[str, Any]:
    """Read and validate the configuration file."""
    return DataParsing().parse_config(read_config_file(path),
                                      copy.deepcopy(DEFAULT_CONFIG))


class DataParsing:
    """Validate every parameter, falling back to a default when invalid."""

    def parse_config(self, input_json: Dict[str, Any],
                     default_para: Dict[str, Any]) -> Dict[str, Any]:
        """Return a clean configuration (unknown keys are ignored)."""
        p = self.parse_int
        d = default_para
        return {
            "highscore_filename": self.parse_string(
                input_json, d, "highscore_filename"),
            "level": self.parse_level(input_json, d),
            "lives": p(input_json, d, "lives", 1, 10),
            "pacgum": p(input_json, d, "pacgum", 10, 1000),
            "points_per_pacgum": p(input_json, d, "points_per_pacgum",
                                   1, 100),
            "points_per_super_pacgum": p(
                input_json, d, "points_per_super_pacgum", 10, 500),
            "points_per_ghost": p(input_json, d, "points_per_ghost",
                                  50, 1000),
            "seed": p(input_json, d, "seed", 0, 99999),
            "level_max_time": p(input_json, d, "level_max_time", 30, 600),
        }

    def parse_level(self, input_json: Dict[str, Any],
                    default_para: Dict[str, Any]) -> List[Dict[str, int]]:
        """Validate the list of level sizes."""
        levels = input_json.get("level")
        if not isinstance(levels, list) or not levels:
            print("[config] 'level' missing or invalid, using default")
            return list(default_para["level"])
        result: List[Dict[str, int]] = []
        for index, item in enumerate(levels):
            if not isinstance(item, dict):
                print(f"[config] level {index} is not an object, skipped")
                continue
            result.append({
                "width": self.parse_dimension(item, "width", index),
                "height": self.parse_dimension(item, "height", index),
            })
        if not result:
            print("[config] no valid level, using default")
            return list(default_para["level"])
        return result

    def parse_dimension(self, item: Dict[str, Any], key: str,
                        index: int) -> int:
        """Validate one level width or height."""
        value = item.get(key)
        if (isinstance(value, bool) or not isinstance(value, int)
                or not MIN_SIZE <= value <= MAX_SIZE):
            print(f"[config] level {index}: '{key}' invalid, "
                  f"using {DEFAULT_SIZE}")
            return DEFAULT_SIZE
        return value

    def parse_int(self, input_json: Dict[str, Any],
                  default_para: Dict[str, Any], key: str,
                  min_val: int, max_val: int) -> int:
        """Validate one integer parameter, or return its default."""
        default: int = default_para[key]
        value = input_json.get(key)
        if (isinstance(value, bool) or not isinstance(value, int)
                or not min_val <= value <= max_val):
            print(f"[config] '{key}' missing or invalid, using {default}")
            return default
        return value

    def parse_string(self, input_json: Dict[str, Any],
                     default_para: Dict[str, Any], key: str) -> str:
        """Validate one non-empty string parameter."""
        default: str = default_para[key]
        value = input_json.get(key)
        if not isinstance(value, str) or not value.strip():
            print(f"[config] '{key}' missing or invalid, using '{default}'")
            return default
        return value
