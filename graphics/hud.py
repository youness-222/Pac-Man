"""Draw score, level, time, hearts and cheat status above the maze."""

from game.game_state import GameState
from .draw_tools import WIDTH, MlxImage, fill_rect
from .text_rendering import draw_centered, draw_text, text_height

HUD_HEIGHT = 80          # the maze is built with top_margin=HUD_HEIGHT
HUD_MARGIN = 40
TEXT_SCALE = 3
HEART_SCALE = 3
HEART_GAP = 6
TEXT_COLOR = (255, 255, 255)
HEART_COLOR = (255, 0, 0)
CHEAT_COLOR = (255, 120, 0)

HEART = [
    "0110110",
    "1111111",
    "1111111",
    "0111110",
    "0011100",
    "0001000",
]
HEART_W = len(HEART[0]) * HEART_SCALE
HEART_H = len(HEART) * HEART_SCALE


def _draw_heart(screen: MlxImage, x: int, y: int) -> None:
    """Draw one heart directly from its small bitmap."""
    for row, bits in enumerate(HEART):
        for column, bit in enumerate(bits):
            if bit == "1":
                fill_rect(screen, x + column * HEART_SCALE,
                          y + row * HEART_SCALE,
                          HEART_SCALE, HEART_SCALE, HEART_COLOR)


def _on_off(value: bool) -> str:
    """Return ON or OFF."""
    return "ON" if value else "OFF"


def draw_hud(screen: MlxImage, game_state: GameState) -> None:
    """Score left, level and time in the middle, hearts on the right."""
    y = (HUD_HEIGHT - text_height(TEXT_SCALE)) // 2

    draw_text(screen, HUD_MARGIN, y, f"SCORE {game_state.score}",
              TEXT_COLOR, TEXT_SCALE)
    draw_centered(screen, WIDTH * 2 // 5, y,
                  f"LEVEL {game_state.level_number}", TEXT_COLOR,
                  TEXT_SCALE)
    draw_centered(screen, WIDTH * 3 // 5, y,
                  f"TIME {int(game_state.time_left)}", TEXT_COLOR,
                  TEXT_SCALE)

    lives = max(0, game_state.player.lives)
    total = lives * HEART_W + max(0, lives - 1) * HEART_GAP
    x = WIDTH - HUD_MARGIN - total
    hy = (HUD_HEIGHT - HEART_H) // 2
    for _ in range(lives):
        _draw_heart(screen, x, hy)
        x += HEART_W + HEART_GAP

    if game_state.cheat_enabled:
        text = (f"CHEAT MODE  I:INVINCIBLE {_on_off(game_state.invincible)}"
                f"  F:FREEZE {_on_off(game_state.freeze_ghosts)}"
                f"  G:FAST {_on_off(game_state.fast_player)}"
                "  L:LIFE  N:SKIP")
        draw_centered(screen, WIDTH // 2, 2, text, CHEAT_COLOR, 2)
