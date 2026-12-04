"""Application: main menu, game loop, name entry and other screens.

MiniLibX drives the program: mlx_hook / mlx_mouse_hook / mlx_loop_hook
callbacks call the handlers below, and mlx_loop() runs until closed.
"""

import os
import time
from enum import Enum, auto
from typing import Any, Dict, List, Optional, Tuple

from game.entities import Direction
from game.game_state import GamePhase, GameState
from game.highscore import (MAX_NAME_LENGTH, add_score, is_name_char,
                            load_scores)
from . import keys
from .constants import BUTTONS, HEIGHT, WIDTH
from .draw_tools import (MlxImage, clear_image, new_image, release_sprite,
                         set_backend)
from .game_view import PAUSE_ITEMS, GameView
from .hud import release_hud
from .mlx_backend import MlxBackend
from .screens import (draw_instructions_screen, draw_name_entry_screen,
                      draw_scores_screen)
from .schemas import draw_menu
from .text_rendering import clear_text_cache, draw_centered

FPS = 90                     # target frames per second (hook rate)
ANIM_RATE = 90               # animation ticks per second (fixed speed)
FRAME_TIME = 1.0 / FPS
MENU_COLOR = (0, 0, 0)
ENTER_KEYS = (keys.K_RETURN, keys.K_KP_ENTER)

MOVE_KEYS = {
    keys.K_UP: Direction.UP, keys.K_W: Direction.UP,
    keys.K_DOWN: Direction.DOWN, keys.K_S: Direction.DOWN,
    keys.K_LEFT: Direction.LEFT, keys.K_A: Direction.LEFT,
    keys.K_RIGHT: Direction.RIGHT, keys.K_D: Direction.RIGHT,
}
CHEAT_KEYS = {
    keys.K_I: "invincible", keys.K_F: "freeze", keys.K_G: "fast",
    keys.K_L: "life", keys.K_N: "skip",
}


class AppScreen(Enum):
    """Which screen is currently displayed."""

    MENU = auto()
    GAME = auto()
    NAME_ENTRY = auto()
    LOADING = auto()
    SCORES = auto()
    INSTRUCTIONS = auto()


class App:
    """Owns the MLX window and routes callbacks, updates and drawing."""

    def __init__(self, config: Dict[str, Any]) -> None:
        """mlx_init + window + frame buffer; load the high scores."""
        self.gfx = MlxBackend(WIDTH, HEIGHT, "Pac-Man")
        set_backend(self.gfx)     #<------------i am here
        self.config = config
        self.frame: MlxImage = new_image(WIDTH, HEIGHT)
        self.scores_file: str = config["highscore_filename"]
        self.scores = load_scores(self.scores_file)
        self.screen = AppScreen.MENU
        self.game: Optional[GameState] = None
        self.view: Optional[GameView] = None
        self.name = ""
        self.message = ""
        self.mouse: Tuple[int, int] = (0, 0)
        self.tick = 0
        self.frames = 0
        self.last_time = time.monotonic()
        self._last_signature: Any = None
        self._pending_start = False

    # ---------------------------------------------------------------
    # MLX callbacks (adapters to the handlers below)
    # ---------------------------------------------------------------

    def _on_key_press(self, keycode: int) -> None:
        """mlx_hook(KeyPress): route a key to the current screen."""

        if self.screen is AppScreen.GAME:
            self._game_event(keycode)
        elif self.screen is AppScreen.NAME_ENTRY:
            self._name_event(keycode)
        elif self.screen in (AppScreen.SCORES, AppScreen.INSTRUCTIONS):
            if keycode in ENTER_KEYS + (keys.K_ESCAPE,):
                self.screen = AppScreen.MENU


    def _on_mouse(self, button: int, x: int, y: int) -> None:
        """mlx_mouse_hook: a mouse button was pressed."""
        if self.screen is AppScreen.MENU:
            self._menu_event(button, x, y)
        elif self.screen in (AppScreen.SCORES, AppScreen.INSTRUCTIONS):
            self.screen = AppScreen.MENU

    def _on_motion(self, x: int, y: int) -> None:
        """mlx_hook(MotionNotify): remember the latest mouse position."""
        self.mouse = (x, y)

    def _on_close(self) -> None:
        """mlx_hook(DestroyNotify): the window was closed."""
        self.gfx.loop_exit()

    def _on_frame(self) -> None:
        """mlx_loop_hook: update every tick, draw/put only on change."""
        now = time.monotonic()
        elapsed = now - self.last_time
        if elapsed < FRAME_TIME:
            if FRAME_TIME - elapsed > 0.003:
                time.sleep(0.001)   # never block the MLX event pump long
            return
        self.last_time = now
        self.tick += 1
        self.frames += 1
        self._update(elapsed, elapsed * ANIM_RATE)
        signature = self._signature()
        if signature == self._last_signature:
            return                  # nothing visible changed: skip put
        self._last_signature = signature
        self._draw()
        self.gfx.put_image(self.frame.handle, 0, 0)
        if self._pending_start:
            self._pending_start = False
            self._start_game()

    def _hover_index(self) -> int:
        """Index of the menu button under the mouse (-1 if none)."""
        for index, entry in enumerate(BUTTONS):
            if entry.contains(*self.mouse):
                return index
        return -1

    def _signature(self) -> Any:
        """Everything that changes what is drawn (compared per tick)."""
        screen, game, view = self.screen, self.game, self.view
        if screen is AppScreen.MENU:
            return (screen, self.tick // 2, self._hover_index(),
                    self.message)
        if screen is AppScreen.GAME and game and view:
            if game.phase is GamePhase.PLAYING:
                return (screen, self.frames)      # entities slide: redraw
            return (screen, game.phase, game.score, int(game.time_left),
                    game.level_number, game.player.position,
                    game.player.direction, game.player.lives,
                    tuple((g.position, g.state) for g in game.ghosts),
                    len(game.level.pacgums), len(game.level.super_pacgums),
                    self.tick // 6 % 2, self.tick // 20 % 2,
                    view.pause_choice, game.cheat_enabled,
                    game.invincible, game.freeze_ghosts, game.fast_player)
        if screen is AppScreen.NAME_ENTRY and game:
            return (screen, self.name, self.tick // 30 % 2, game.score)
        if screen is AppScreen.SCORES:
            return (screen, tuple((e["name"], e["score"])
                                  for e in self.scores))
        return (screen,)

    # ---------------------------------------------------------------
    # Event handlers
    # ---------------------------------------------------------------

    def _menu_event(self, button: int, x: int, y: int) -> None:
        """Handle a click on the main-menu buttons."""
        if button != keys.BUTTON_LEFT:
            return
        for entry in BUTTONS:
            if not entry.contains(x, y):
                continue
            if entry.action == "start":
                self.screen = AppScreen.LOADING     # shown before the work
                self._pending_start = True
            elif entry.action == "scores":
                self.scores = load_scores(self.scores_file)
                self.screen = AppScreen.SCORES
            elif entry.action == "instructions":
                self.screen = AppScreen.INSTRUCTIONS
            elif entry.action == "exit":
                self.gfx.loop_exit()
            break

    def _start_game(self) -> None:
        """Create a game; a failing maze generator must not crash us."""
        try:
            game = GameState(self.config)       # maze generator + level
            view = GameView(game)               # maze image + sprites
        except Exception as err:
            self.message = "COULD NOT START THE GAME (SEE TERMINAL)"
            print(f"[game] Cannot start: {err}")
            self.screen = AppScreen.MENU
            return
        self.message = ""
        self.game, self.view = game, view
        self.screen = AppScreen.GAME

    def _game_event(self, key: int) -> None:
        """Handle keys while a game is displayed."""
        game, view = self.game, self.view
        if game is None or view is None:
            self.screen = AppScreen.MENU
            return
        if game.phase in (GamePhase.GAME_OVER, GamePhase.VICTORY):
            if key in ENTER_KEYS + (keys.K_ESCAPE,):
                self.name = ""
                self.screen = AppScreen.NAME_ENTRY
        elif game.phase is GamePhase.PAUSED:
            self._pause_event(game, view, key)
        elif key in (keys.K_ESCAPE, keys.K_P):
            view.pause_choice = 0
            game.toggle_pause()
        elif key in MOVE_KEYS:
            game.set_direction(MOVE_KEYS[key])
        elif key == keys.K_C:
            game.toggle_cheat()
        elif key in CHEAT_KEYS:
            game.cheat_command(CHEAT_KEYS[key])

    def _pause_event(self, game: GameState, view: GameView,
                     key: int) -> None:
        """Navigate the pause menu."""
        count = len(PAUSE_ITEMS)
        if key in (keys.K_UP, keys.K_W):
            view.pause_choice = (view.pause_choice - 1) % count
        elif key in (keys.K_DOWN, keys.K_S):
            view.pause_choice = (view.pause_choice + 1) % count
        elif key in (keys.K_P, keys.K_ESCAPE):
            game.toggle_pause()
        elif key in ENTER_KEYS + (keys.K_SPACE,):
            if view.pause_choice == 0:
                game.toggle_pause()
            else:
                self._close_game()

    def _name_event(self, key: int) -> None:
        """Type the player's name, then save the score."""
        if key == keys.K_ESCAPE:
            self._finish_game(save=False)
        elif key in ENTER_KEYS:
            self._finish_game(save=True)
        elif key == keys.K_BACKSPACE:
            self.name = self.name[:-1]
        else:
            char = keys.key_to_char(key)
            if (char and is_name_char(char)
                    and len(self.name) < MAX_NAME_LENGTH):
                self.name += char

    def _close_game(self) -> None:
        """Free the game images and return to the menu."""
        if self.view is not None:
            self.view.release()
        self.game = self.view = None
        self.screen = AppScreen.MENU

    def _finish_game(self, save: bool) -> None:
        """Save the score (optionally) and go back to the main menu."""
        if save and self.game is not None:
            self.scores = add_score(self.scores_file, self.name,
                                    self.game.score)
        self._close_game()

    # ---------------------------------------------------------------
    # Update and draw
    # ---------------------------------------------------------------

    def _update(self, delta_time: float, scale: float = 1.0) -> None:
        """Advance the running game and the menu animation."""
        game, view = self.game, self.view
        if (self.screen is AppScreen.GAME and game is not None
                and view is not None and game.phase is GamePhase.PLAYING):
            view.begin_step(game)
            game.update(delta_time)

    def _draw(self) -> None:
        """Draw the current screen into the frame buffer."""
        frame = self.frame
        if self.screen is AppScreen.GAME and self.game and self.view:
            clear_image(frame, (0, 0, 0))
            self.view.draw(frame, self.game, self.tick, 1.0)
        elif self.screen is AppScreen.MENU:
            clear_image(frame, MENU_COLOR)
            draw_menu(frame, BUTTONS, self.mouse)
            if self.message:
                draw_centered(frame, WIDTH // 2, HEIGHT - 80,
                              self.message, (255, 80, 80), 3)
        elif self.screen is AppScreen.LOADING:
            clear_image(frame, MENU_COLOR)
            draw_centered(frame, WIDTH // 2, HEIGHT // 2 - 30,
                          "LOADING...", (254, 229, 20), 6)
        elif self.screen is AppScreen.SCORES:
            draw_scores_screen(frame, self.scores)
        elif self.screen is AppScreen.INSTRUCTIONS:
            draw_instructions_screen(frame)
        elif self.screen is AppScreen.NAME_ENTRY and self.game:
            draw_name_entry_screen(frame, self.game.score, self.name,
                                   self.tick)

    # ---------------------------------------------------------------
    # Main loop and cleanup
    # ---------------------------------------------------------------

    def run(self) -> None:
        """Register the MLX hooks and enter mlx_loop()."""
        g: MlxBackend= self.gfx
        g.hook(keys.EVENT_KEY_PRESS, keys.MASK_KEY_PRESS,    # listen for pressed key
               self._on_key_press)
        g.hook(keys.EVENT_MOTION, keys.MASK_POINTER_MOTION,      # remember the last mouse position
               self._on_motion)
        g.hook(keys.EVENT_DESTROY, 0, self._on_close)    # Listen for game closure
        g.mouse_hook(self._on_mouse)
        g.loop_hook(self._on_frame)
        self.last_time = time.monotonic()
        try:
            g.loop()
        finally:
            self.shutdown()

    def shutdown(self) -> None:
        """Destroy every image, the window, then release MiniLibX."""
        self._close_game()
        for entry in BUTTONS:
            entry.release()
        clear_text_cache()
        release_hud()
        self.frame.destroy()
        self.gfx.shutdown()


def run(config: Dict[str, Any]) -> None:
    """Run the whole application."""
    App(config).run()
