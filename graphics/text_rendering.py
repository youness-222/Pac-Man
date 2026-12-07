"""Bitmap-font text. Each string is rendered once into an MLX image."""

import json
import os
from collections import OrderedDict
from typing import Any, Dict, List, Tuple

from .draw_tools import Color, MlxImage, Span, blit, new_image

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FONT_PATH = os.path.join(BASE_DIR, "font.json")
CACHE_SIZE = 256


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

_cache: "OrderedDict[Tuple[str, Color, int], MlxImage]" = OrderedDict()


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


def _line_row_bits(line: str, row: int) -> str:
    """Font-pixel bits of one glyph row across a whole line of text."""
    parts = []
    for char in line:
        bitmap = get_glyph(char)
        width = glyph_width(char)
        parts.append(bitmap[row] if row < len(bitmap) else "0" * width)
    return ("0" * LETTER_SPACING).join(parts)


def render_text(text: str, color: Color, scale: int) -> MlxImage:
    """Render text into an MLX image (cached, glyph bits scaled up)."""
    key = (text, color, scale)
    cached = _cache.get(key)
    if cached is not None:
        _cache.move_to_end(key)
        return cached
    lines = text.split("\n")
    line_h = (GLYPH_HEIGHT + LETTER_SPACING) * scale
    width = max(1, max(text_width(line, scale) for line in lines))
    height = max(1, text_height(scale) + (len(lines) - 1) * line_h)
    image = new_image(width, height)
    pixel = image.pack(color)
    rows: List[List[Span]] = [[] for _ in range(height)]
    for n, line in enumerate(lines):
        for row in range(GLYPH_HEIGHT):
            bits = _line_row_bits(line, row)
            col = 0
            while col < len(bits):
                if bits[col] != "1":
                    col += 1
                    continue
                start = col
                while col < len(bits) and bits[col] == "1":
                    col += 1
                span = (start * scale, pixel * ((col - start) * scale))
                for dy in range(scale):
                    rows[n * line_h + row * scale + dy].append(span)
    image.write_spans(rows)
    _cache[key] = image
    if len(_cache) > CACHE_SIZE:
        _, oldest = _cache.popitem(last=False)
        oldest.destroy()
    return image


def clear_text_cache() -> None:
    """Destroy every cached text image."""
    while _cache:
        _, image = _cache.popitem()
        image.destroy()


def draw_text(dst: MlxImage, x: int, y: int, text: str,
              color: Color, scale: int = 3) -> None:
    """Draw text into an image. '\\n' starts a new line."""
    blit(dst, render_text(text, color, scale), x, y)


def draw_centered(dst: MlxImage, cx: int, y: int, text: str,
                  color: Color, scale: int = 3) -> None:
    """Draw text horizontally centred on x = cx."""
    draw_text(dst, cx - text_width(text, scale) // 2, y, text, color,
              scale)
