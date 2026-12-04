"""Screen size and the main-menu buttons."""

from typing import List

from .draw_tools import HEIGHT, WIDTH
from .schemas import Button

__all__ = ["WIDTH", "HEIGHT", "BUTTONS"]

GREEN = (0, 255, 0)
bx = (WIDTH - 400) // 2  # centre the buttons horizontally

BUTTONS: List[Button] = [
    Button(bx, 330, 400, 90, GREEN, "Start", "start"),
    Button(bx, 440, 400, 90, GREEN, "High Scores", "scores"),
    Button(bx, 550, 400, 90, GREEN, "Instructions", "instructions"),
    Button(bx, 660, 400, 90, GREEN, "Exit", "exit"),
]
