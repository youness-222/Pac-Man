"""Draws one frame of the running game from a GameState (read only)."""
import time
from typing import Dict, List, Tuple, Union

from game.entities import Direction, Ghost, Player
from game.game_state import (GHOST_STEP, PLAYER_STEP, GamePhase, GameState,
                             ghost_step)
from .draw_tools import (HEIGHT, WIDTH, Image, MlxImage, blit, clear_image,
                         draw_image, new_image, release_sprite)
from .maze_drawing import build_maze_view, draw_maze
from .hud import HUD_HEIGHT, draw_hud
from .sprites import build_pacman_sprites, build_ghost_sprites, build_pellet
from .text_rendering import draw_centered


Cell = Tuple[int, int]

PELLET_COLOR = (255, 184, 174)
SUPER_COLOR = (255, 255, 255)
TITLE_COLOR = (254, 229, 20)
WHITE = (255, 255, 255)
GRAY = (170, 170, 170)
PANEL_W = 900
PANEL_H = 340
PAUSE_ITEMS = ("RESUME", "MAIN MENU")


class Track:
    """One entity sliding from cell `src` to cell `dst`."""

    def __init__(self, src: Cell, dst: Cell, start: float) -> None:
        """Store the cells and the start time."""
        self.src = src
        self.dst = dst
        self.start = start


class GameView:
    """Everything graphical about a game: maze image, sprites, overlays."""

    def __init__(self, game_state: GameState) -> None:
        """Build the images for the first level."""
        self.pause_choice = 0
        self._panel = new_image(PANEL_W, PANEL_H)    # opaque black panel
        clear_image(self._panel, (0, 0, 0))
        self._sprites: List[Image] = []
        self._tracks: Dict[str, Track] = {}
        self._bind(game_state)

    def _bind(self, game_state: GameState) -> None:
        """(Re)build the maze image and sprites for the current level."""
        self._release_level()
        self._tracks = {}
        self.level = game_state.level
        self.maze_view = build_maze_view(self.level.maze, HUD_HEIGHT)
        cell, wall = self.maze_view.cell, self.maze_view.wall
        size = max(6, cell - 2 * wall)
        self.pacman = build_pacman_sprites(size)
        self.ghosts = build_ghost_sprites(size)
        self.pellet = build_pellet(max(2, cell // 10), PELLET_COLOR)
        self.super_pellet = build_pellet(max(3, cell // 4), SUPER_COLOR)
        self._sprites = ([s for fs in self.pacman.values() for s in fs]
                         + [s for g in self.ghosts.values()
                            for s in g.values()]
                         + [self.pellet, self.super_pellet])

    def _release_level(self) -> None:
        """Destroy the MLX images of the previous level."""
        for sprite in self._sprites:
            release_sprite(sprite)
        self._sprites = []
        if hasattr(self, "maze_view"):
            self.maze_view.image.destroy()

    def sync (self, game_state: GameState) -> None:
        """Rebuild the images if the game moved on to another level."""
        if game_state.level is not self.level:
            self._bind(game_state)

    def release(self) -> None:
        """Destroy every MLX image owned by the view."""
        self._release_level()
        self._panel.destroy()

    def _between(self, prev: Cell, curr: Cell,
                 t: float) -> Tuple[int, int]:
        """Pixel position t (0..1) of the way from cell prev to curr."""
        x0, y0 = self.maze_view.cell_center(*prev)
        x1, y1 = self.maze_view.cell_center(*curr)
        return int(x0 + (x1 - x0) * t), int(y0 + (y1 - y0) * t)

    def _slide(self, key: str, entity: Union[Player, Ghost],
               game_state: GameState, now: float) -> Tuple[int, int]:
        """Pixel position of an entity, sliding between its two cells."""
        cell = entity.position
        track = self._tracks.get(key)
        interval = self._interval(entity, game_state)
        if track is None or track.dst != cell:
            old = track.dst if track else cell
            near = abs(old[0] - cell[0]) + abs(old[1] - cell[1]) == 1
            track = Track(old if near else cell, cell, now)
            self._tracks[key] = track
        t = min(1.0, (now - track.start) / interval)
        return self._between(track.src, track.dst, t)

    def _blit_centered(self, screen: MlxImage, sprite: Image,
                       cx: int, cy: int) -> None:
        """Draw a sprite centred on a pixel."""
        draw_image(screen, sprite, cx - sprite["w"] // 2,
                   cy - sprite["h"] // 2)

    def draw(self, screen: MlxImage, game_state: GameState,
             tick: int, progress: float) -> None:
        """Draw the whole frame, back to front."""
        self.sync(game_state)
        draw_maze(screen, self.maze_view)
        self._draw_pellets(screen, game_state, tick)
        self._draw_ghosts(screen, game_state, progress)
        self._draw_player(screen, game_state, tick, progress)
        draw_hud(screen, game_state)
        self._draw_overlay(screen, game_state)

    def _draw_pellets(self, screen: MlxImage,
                      game_state: GameState, tick: int) -> None:
        """Draw pacgums and the blinking super pacgums."""
        for cell in game_state.level.pacgums:
            cx, cy = self.maze_view.cell_center(*cell)
            self._blit_centered(screen, self.pellet, cx, cy)
        if (tick // 20) % 2 == 0:
            for cell in game_state.level.super_pacgums:
                cx, cy = self.maze_view.cell_center(*cell)
                self._blit_centered(screen, self.super_pellet, cx, cy)

    def _draw_ghosts(self, screen: MlxImage, game_state: GameState,
                     progress: float) -> None:
        """Draw the four ghosts in their current state."""
        now = time.monotonic()
        for ghost in game_state.ghosts:
            sprite = self.ghosts[ghost.name][ghost.state]
            cx, cy = self._slide(ghost.name, ghost, game_state, now)
            self._blit_centered(screen, sprite, cx, cy)

    def _draw_player(self, screen: MlxImage, game_state: GameState,
                     tick: int, progress: float) -> None:
        """Draw Pac-Man facing his direction."""
        player = game_state.player
        frame = self.pacman[player.direction][(tick // 6) % 2]
        cx, cy = self._slide("player", player, game_state,
                             time.monotonic())
        self._blit_centered(screen, frame, cx, cy)

    def _draw_overlay(self, screen: MlxImage,
                      game_state: GameState) -> None:
        """Draw the pause menu or the game-over / victory panel."""
        phase = game_state.phase
        if phase is GamePhase.PLAYING:
            return
        cx = WIDTH // 2
        px, py = (WIDTH - PANEL_W) // 2, (HEIGHT - PANEL_H) // 2
        blit(screen, self._panel, px, py)
        top = py + 30
        score = f"FINAL SCORE {game_state.score}"

        if phase is GamePhase.PAUSED:
            draw_centered(screen, cx, top, "PAUSED", TITLE_COLOR, 8)
            for i, label in enumerate(PAUSE_ITEMS):
                selected = i == self.pause_choice
                color = TITLE_COLOR if selected else WHITE
                y = top + 130 + i * 70
                draw_centered(screen, cx, y, label, color, 4)
                if selected:
                    draw_centered(screen, cx - 190, y, ">", color, 4)
            draw_centered(screen, cx, top + 270,
                          "UP DOWN + ENTER     P TO RESUME", GRAY, 2)
        elif phase is GamePhase.GAME_OVER:
            draw_centered(screen, cx, top, "GAME OVER", TITLE_COLOR, 8)
            draw_centered(screen, cx, top + 130, score, WHITE, 4)
            draw_centered(screen, cx, top + 240,
                          "PRESS ENTER TO SAVE YOUR SCORE", GRAY, 2)
        else:
            draw_centered(screen, cx, top, "VICTORY", TITLE_COLOR, 8)
            draw_centered(screen, cx, top + 110, "CONGRATULATIONS!",
                          WHITE, 4)
            draw_centered(screen, cx, top + 170, score, WHITE, 4)
            draw_centered(screen, cx, top + 250,
                          "PRESS ENTER TO SAVE YOUR SCORE", GRAY, 2)


    @staticmethod
    def _interval (entity: Union[Player, Ghost], game_state: GameState) -> float:
        """Seconds an entity takes to cross one cell."""
        if isinstance(entity, Player):
            return PLAYER_STEP / 2 if game_state.fast_player else PLAYER_STEP
        return ghost_step(entity)