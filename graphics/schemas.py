"""Menu buttons."""

import os
from .draw_tools import Color, draw_rounded_rect
from .text_rendering import draw_text, text_height, text_width
from typing import Dict, List, Tuple
from .constants import WIDTH
from .draw_tools import MlxImage
from .text_rendering import draw_centered

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
IMAGES_DIR = os.path.join(BASE_DIR, "images")


class Button:
    """A rounded button, rendered once into an image."""

    def __init__(self, x: int, y: int, width: int, height: int,
                 color: Color, text: str, action: str,
                 radius: int = 25, text_scale: int = 3) -> None:
        """Store geometry, label and the action name it triggers."""
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.color = color
        self.text = text
        self.action = action
        self.radius = radius
        self.text_scale = text_scale

    def draw(self, screen: MlxImage, hovered: bool = False) -> None:
        """Draw the button and its label into the frame."""
        r, g, b = self.color
        color = (r * 3 // 4, g * 3 // 4, b * 3 // 4) if hovered else self.color
        draw_rounded_rect(screen, self.x, self.y, self.width, self.height,
                          self.radius, color)
        tw = text_width(self.text, self.text_scale)
        th = text_height(self.text_scale)
        draw_text(screen, self.x + (self.width - tw) // 2,
                  self.y + (self.height - th) // 2, self.text,
                  (0, 0, 0), self.text_scale)

    def contains(self, mouse_x: int, mouse_y: int) -> bool:
        """Tell whether a point is inside the button."""
        return (self.x <= mouse_x <= self.x + self.width
                and self.y <= mouse_y <= self.y + self.height)


def draw_menu(screen: MlxImage, buttons: List[Button],
              mouse: Tuple[int, int]) -> None:
    """Draw the title and the buttons."""
    draw_centered(screen, WIDTH // 2, 70, "PAC-MAN", (254, 229, 20), 12)
    for button in buttons:
        button.draw(screen, button.contains(*mouse))
