"""Persistent top-10 highscore table stored in a JSON file."""

import json
import os
from typing import Any, Dict, List, Optional

MAX_SCORES = 10
MAX_NAME_LENGTH = 10
DEFAULT_NAME = "PLAYER"

Entry = Dict[str, Any]


def is_name_char(char: str) -> bool:
    """Tell whether a typed character is allowed in a name."""
    return (len(char) == 1 and char.isascii()
            and (char.isalnum() or char == " "))


def sanitize_name(raw: object) -> str:
    """Keep only letters, digits and spaces; max 10 characters."""
    text = raw if isinstance(raw, str) else ""
    kept = "".join(c for c in text if is_name_char(c))
    return kept.strip()[:MAX_NAME_LENGTH].strip() or DEFAULT_NAME


def _clean_entry(raw: object) -> Optional[Entry]:
    """Validate one stored entry, or return None if it is unusable."""
    if not isinstance(raw, dict):
        return None
    score = raw.get("score")
    if isinstance(score, bool) or not isinstance(score, int) or score < 0:
        return None
    return {"name": sanitize_name(raw.get("name")), "score": score}


def _top(entries: List[Entry]) -> List[Entry]:
    """Sort by score (best first) and keep the top 10."""
    return sorted(entries, key=lambda e: e["score"],
                  reverse=True)[:MAX_SCORES]


def load_scores(filename: str) -> List[Entry]:
    """Load the table; a missing or corrupted file gives an empty table."""
    try:
        with open(filename, "r", encoding="utf-8") as file:
            data = json.load(file)
    except FileNotFoundError:
        return []
    except (OSError, ValueError) as err:
        print(f"[highscore] Cannot read '{filename}': {err}")
        return []
    if isinstance(data, dict):
        data = data.get("scores", [])
    if not isinstance(data, list):
        print(f"[highscore] '{filename}' has an invalid format, ignored")
        return []
    entries = [e for e in map(_clean_entry, data) if e is not None]
    return _top(entries)


def save_scores(filename: str, scores: List[Entry]) -> bool:
    """Write the table to disk (atomically). Return True on success."""
    tmp = filename + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as file:
            json.dump({"scores": scores}, file, indent=2)
        os.replace(tmp, filename)
    except OSError as err:
        print(f"[highscore] Cannot save '{filename}': {err}")
        return False
    return True


def add_score(filename: str, name: str, score: int) -> List[Entry]:
    """Insert a score, keep the top 10, save, and return the new table."""
    scores = load_scores(filename)
    scores.append({"name": sanitize_name(name), "score": max(0, int(score))})
    scores = _top(scores)
    save_scores(filename, scores)
    return scores
