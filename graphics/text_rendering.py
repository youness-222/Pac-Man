"""Draw bitmap-font text directly into an MLX image."""

import json
import os
from typing import Any, Dict, List, Tuple

from .draw_tools import Color, MlxImage, fill_rect

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FONT_PATH = os.path.join(BASE_DIR, "font.json")


def load_font(path: str) -> Dict[str, Any]:
    """Load the bitmap font description."""
    with open(path, "r", encoding="utf-8") as f:
        data: Dict[str, Any] = json.load(f)
    return data


_font_data = load_font(FONT_PATH)
FONT: Dict[str, List[str]] = _font_data["glyphs"]
GLYPH_HEIGHT: int = _font_data["height"]
LETTER_SPACING: int = _font_data["letter_spacing"]
SPACE_WIDTH: int = _font_data["space_width"]


def get_glyph(char: str) -> List[str]:
    """Bitmap of a character (single-case font). Empty if unknown."""
    return FONT.get(char) or FONT.get(char.upper()) or []


def glyph_width(char: str) -> int:
    """Width of one glyph in font pixels."""
    bitmap = get_glyph(char)
    return len(bitmap[0]) if bitmap else SPACE_WIDTH


def text_width(text: str, scale: int = 1) -> int:
    """Pixel width of one line of text."""
    if not text:
        return 0
    columns = (sum(glyph_width(c) for c in text)
               + LETTER_SPACING * (len(text) - 1))
    return columns * scale


def text_height(scale: int = 1) -> int:
    """Pixel height of one line of text."""
    return GLYPH_HEIGHT * scale


def draw_text(dst: MlxImage, x: int, y: int, text: str,
              color: Color, scale: int = 3) -> None:
    """Draw bitmap-font text directly; '\\n' starts a new line."""
    line_height = GLYPH_HEIGHT + LETTER_SPACING
    for line_number, line in enumerate(text.split("\n")):
        cursor_x = x
        for char in line:
            bitmap = get_glyph(char)
            for row, bits in enumerate(bitmap):
                for column, bit in enumerate(bits):
                    if bit == "1":
                        fill_rect(dst, cursor_x + column * scale,
                                  y + (line_number * line_height + row) * scale,
                                  scale, scale, color)
            cursor_x += (glyph_width(char) + LETTER_SPACING) * scale


def draw_centered(dst: MlxImage, cx: int, y: int, text: str,
                  color: Color, scale: int = 3) -> None:
    """Draw text horizontally centred on x = cx."""
    draw_text(dst, cx - text_width(text, scale) // 2, y, text, color,
              scale)
