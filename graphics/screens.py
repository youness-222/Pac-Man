"""Secondary screens: high scores, instructions and name entry."""

from typing import Any, Dict, List, Tuple

from game.highscore import MAX_NAME_LENGTH
from .draw_tools import HEIGHT, WIDTH, MlxImage, clear_image
from .text_rendering import draw_centered, draw_text, text_width

YELLOW = (255, 220, 0)
WHITE = (255, 255, 255)
GRAY = (150, 150, 150)

INSTRUCTIONS: List[Tuple[str, str]] = [
    ("ARROWS / WASD", "MOVE PAC-MAN"),
    ("P", "PAUSE / RESUME"),
    ("ESC", "OPEN THE PAUSE MENU"),
    ("", ""),
    ("PACGUM", "SMALL DOT: EARN POINTS"),
    ("SUPER PACGUM", "POWER PELLET: GHOSTS BECOME EDIBLE"),
    ("EDIBLE GHOST", "EAT IT FOR BONUS POINTS"),
    ("OBJECTIVE", "EAT ALL PACGUMS BEFORE THE TIME RUNS OUT"),
    ("WARNING", "TOUCHING A GHOST COSTS A LIFE"),
    ("", ""),
    ("C", "TOGGLE CHEAT MODE (FOR REVIEWERS)"),
    ("I", "CHEAT: INVINCIBILITY"),
    ("F", "CHEAT: FREEZE GHOSTS"),
    ("G", "CHEAT: PLAYER SPEED BOOST"),
    ("L", "CHEAT: EXTRA LIFE"),
    ("N", "CHEAT: SKIP THE LEVEL"),
]


def draw_scores_screen(screen: MlxImage,
                       scores: List[Dict[str, Any]]) -> None:
    """Draw the top-10 table."""
    clear_image(screen, (0, 0, 0))
    cx = WIDTH // 2
    draw_centered(screen, cx, 50, "HIGH SCORES", YELLOW, 6)
    if not scores:
        draw_centered(screen, cx, HEIGHT // 2 - 15, "NO SCORES YET",
                      WHITE, 4)
    for i, entry in enumerate(scores[:10]):
        y = 180 + i * 60
        draw_text(screen, cx - 400, y, f"{i + 1}.", WHITE, 4)
        draw_text(screen, cx - 280, y, str(entry["name"]), WHITE, 4)
        score = str(entry["score"])
        draw_text(screen, cx + 400 - text_width(score, 4), y, score,
                  YELLOW, 4)
    draw_centered(screen, cx, HEIGHT - 50,
                  "PRESS ESC OR ENTER TO RETURN", GRAY, 2)


def draw_instructions_screen(screen: MlxImage) -> None:
    """Draw the controls and the rules."""
    clear_image(screen, (0, 0, 0))
    cx = WIDTH // 2
    draw_centered(screen, cx, 40, "HOW TO PLAY", YELLOW, 5)
    for i, (key, text) in enumerate(INSTRUCTIONS):
        if not key:
            continue
        y = 130 + i * 38
        draw_text(screen, cx - 480, y, key, YELLOW, 2)
        draw_text(screen, cx - 130, y, text, WHITE, 2)
    draw_centered(screen, cx, HEIGHT - 50,
                  "PRESS ESC OR ENTER TO RETURN", GRAY, 2)


def draw_name_entry_screen(screen: MlxImage, score: int, name: str,
                           tick: int) -> None:
    """Draw the name prompt shown after a win or a loss."""
    clear_image(screen, (0, 0, 0))
    cx = WIDTH // 2
    draw_centered(screen, cx, 150, "ENTER YOUR NAME", YELLOW, 6)
    draw_centered(screen, cx, 280, f"SCORE {score}", WHITE, 4)
    cursor = "_" if (tick // 30) % 2 == 0 and \
        len(name) < MAX_NAME_LENGTH else " "
    draw_centered(screen, cx, 420, (name + cursor) or "_", WHITE, 6)
    draw_centered(screen, cx, 560,
                  "LETTERS, DIGITS AND SPACES - MAX 10 CHARACTERS",
                  GRAY, 2)
    draw_centered(screen, cx, HEIGHT - 80,
                  "ENTER TO SAVE     ESC TO SKIP", GRAY, 2)
