"""The single source of truth for the whole gameplay simulation."""

import random
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple, Union

from game.entities import Direction, Ghost, GhostState, Player
from game.level import Level
from game.pathing import DIRECTIONS, can_step, distances_from
from maze.maze import Maze

Cell = Tuple[int, int]

MIN_LEVELS = 10
MAX_LIVES = 9
GHOST_NAMES = ("blinky", "pinky", "inky", "clyde")
# Chance that a ghost wanders randomly instead of chasing (variety).
RANDOM_MOVE = {"blinky": 0.0, "pinky": 0.1, "inky": 0.25, "clyde": 0.4}

PLAYER_MOVE_INTERVAL = 0.15
FAST_PLAYER_INTERVAL = 0.07
GHOST_MOVE_INTERVAL = 0.50
EDIBLE_MOVE_INTERVAL = 0.40
GHOST_EDIBLE_DURATION = 7.0
GHOST_RESPAWN_DURATION = 5.0
MAX_DELTA = 0.1


class GamePhase(Enum):
    """High level state of a running game."""

    PLAYING = "playing"
    PAUSED = "paused"
    GAME_OVER = "game_over"
    VICTORY = "victory"


class GameState:
    """Everything that happens during a game, independent of rendering."""

    def __init__(self, config: Dict[str, Any]) -> None:
        """Create a game and start level 1."""
        self.config = config
        self.total_levels = max(MIN_LEVELS, len(config["level"]))
        self.score = 0
        self.phase = GamePhase.PLAYING
        self.level_number = 1
        self.time_left = 0.0

        self.cheat_enabled = False
        self.invincible = False
        self.freeze_ghosts = False
        self.fast_player = False

        self.level: Level
        self.maze: Maze
        self.player: Player
        self.ghosts: List[Ghost]

        self._player_timer = 0.0
        self._edible_timer = 0.0
        self._dist_cache: Optional[Tuple[Cell, Dict[Cell, int]]] = None
        self.new_game()

    # ---------------------------------------------------------------
    # Initialisation
    # ---------------------------------------------------------------

    def new_game(self) -> None:
        """Reset score and cheats, then start level 1."""
        self.score = 0
        self.phase = GamePhase.PLAYING
        self.cheat_enabled = False
        self.invincible = False
        self.freeze_ghosts = False
        self.fast_player = False
        self._start_level(1, self.config["lives"])

    def _size_for(self, number: int) -> Tuple[int, int]:
        """Return (width, height) of a level; the last size is reused."""
        sizes = self.config["level"]
        entry = sizes[min(number - 1, len(sizes) - 1)]
        return entry["width"], entry["height"]

    def _start_level(self, number: int, lives: int) -> None:
        """Build a level. Level 1 uses the fixed seed, others are random."""
        width, height = self._size_for(number)
        seed = (self.config["seed"] if number == 1
                else random.randrange(1, 1000000))
        level = Level(number, width, height, seed, self.config["pacgum"],
                      self.config["level_max_time"])
        self.level = level
        self.maze = level.maze
        self.level_number = number
        self.player = Player(*level.player_spawn, lives)
        self.ghosts = [Ghost(gx, gy, name) for (gx, gy), name
                       in zip(level.ghost_spawns, GHOST_NAMES)]
        self.time_left = float(level.time_limit)
        self._player_timer = 0.0
        self._edible_timer = 0.0
        self._dist_cache = None

    # ---------------------------------------------------------------
    # Player input and cheats
    # ---------------------------------------------------------------

    def set_direction(self, direction: Direction) -> None:
        """Remember the direction the player wants to take."""
        if self.phase is GamePhase.PLAYING:
            self.player.next_direction = direction

    def toggle_pause(self) -> None:
        """Pause or resume the game."""
        if self.phase is GamePhase.PLAYING:
            self.phase = GamePhase.PAUSED
        elif self.phase is GamePhase.PAUSED:
            self.phase = GamePhase.PLAYING

    def toggle_cheat(self) -> None:
        """Turn the cheat mode on or off (off clears every cheat)."""
        self.cheat_enabled = not self.cheat_enabled
        if not self.cheat_enabled:
            self.invincible = False
            self.freeze_ghosts = False
            self.fast_player = False

    def cheat_command(self, command: str) -> None:
        """Run one cheat: invincible, freeze, fast, life or skip."""
        if not self.cheat_enabled or self.phase is not GamePhase.PLAYING:
            return
        if command == "invincible":
            self.invincible = not self.invincible
        elif command == "freeze":
            self.freeze_ghosts = not self.freeze_ghosts
        elif command == "fast":
            self.fast_player = not self.fast_player
        elif command == "life":
            self.player.lives = min(MAX_LIVES, self.player.lives + 1)
        elif command == "skip":
            self.level.pacgums.clear()
            self._check_level_completion()

    # ---------------------------------------------------------------
    # Main update
    # ---------------------------------------------------------------

    def update(self, delta_time: float) -> None:
        """Advance the simulation by delta_time seconds."""
        if self.phase is not GamePhase.PLAYING:
            return
        dt = min(max(delta_time, 0.0), MAX_DELTA)

        self.time_left = max(0.0, self.time_left - dt)
        if self.time_left <= 0:
            self.phase = GamePhase.GAME_OVER
            return

        self._update_edible_timer(dt)
        self._update_player(dt)
        self._check_collisions()
        if self.phase is not GamePhase.PLAYING:
            return

        self._collect_pellets()
        if self._check_level_completion():
            return

        for ghost in self.ghosts:
            self._update_ghost(ghost, dt)
        self._check_collisions()

    def _update_edible_timer(self, dt: float) -> None:
        """Count down the power-pellet effect."""
        if self._edible_timer <= 0:
            return
        self._edible_timer = max(0.0, self._edible_timer - dt)
        if self._edible_timer == 0:
            for ghost in self.ghosts:
                if ghost.state is GhostState.EDIBLE:
                    ghost.state = GhostState.CHASE

    def move_interval(self, entity: Union[Player, Ghost]) -> float:
        """Seconds an entity takes per cell (used to animate the view)."""
        if isinstance(entity, Player):
            return (FAST_PLAYER_INTERVAL if self.fast_player
                    else PLAYER_MOVE_INTERVAL)
        return (EDIBLE_MOVE_INTERVAL if entity.state is GhostState.EDIBLE
                else GHOST_MOVE_INTERVAL)

    # ---------------------------------------------------------------
    # Player movement
    # ---------------------------------------------------------------

    def _update_player(self, dt: float) -> None:
        """Move the player one cell per interval."""
        interval = (FAST_PLAYER_INTERVAL if self.fast_player
                    else PLAYER_MOVE_INTERVAL)
        self._player_timer += dt
        while self._player_timer >= interval:
            self._player_timer -= interval
            self._move_player()

    def _move_player(self) -> None:
        """Turn if the requested direction is free, then keep moving."""
        player = self.player
        wanted = player.next_direction
        if wanted is not None and can_step(self.maze, player.x, player.y,
                                           wanted):
            player.direction = wanted
        if can_step(self.maze, player.x, player.y, player.direction):
            player.move(player.direction)

    # ---------------------------------------------------------------
    # Ghosts
    # ---------------------------------------------------------------

    def _distances_to_player(self) -> Dict[Cell, int]:
        """Walking distance from the player to every cell (cached)."""
        pos = self.player.position
        if self._dist_cache is None or self._dist_cache[0] != pos:
            self._dist_cache = (pos, distances_from(self.maze, pos))
        return self._dist_cache[1]

    def _choose_direction(self, ghost: Ghost) -> Optional[Direction]:
        """Chase the player (BFS) or flee from him when edible."""
        options = [d for d in DIRECTIONS
                   if can_step(self.maze, ghost.x, ghost.y, d)]
        if not options:
            return None
        edible = ghost.state is GhostState.EDIBLE
        if not edible and random.random() < RANDOM_MOVE[ghost.name]:
            return random.choice(options)
        dist = self._distances_to_player()
        scored = [(dist[(ghost.x + d.dx, ghost.y + d.dy)], d)
                  for d in options if (ghost.x + d.dx, ghost.y + d.dy)
                  in dist]
        if not scored:
            return random.choice(options)
        best = max(s for s, _ in scored) if edible else min(
            s for s, _ in scored)
        return random.choice([d for s, d in scored if s == best])

    def _update_ghost(self, ghost: Ghost, dt: float) -> None:
        """Handle the respawn timer and the movement of one ghost."""
        if ghost.state is GhostState.RESPAWNING:
            ghost.respawn_timer -= dt
            if ghost.respawn_timer <= 0:
                ghost.state = GhostState.CHASE
                ghost.move_timer = 0.0
            return
        if self.freeze_ghosts:
            return
        interval = (EDIBLE_MOVE_INTERVAL if ghost.state is GhostState.EDIBLE
                    else GHOST_MOVE_INTERVAL)
        ghost.move_timer += dt
        if ghost.move_timer < interval:
            return
        ghost.move_timer -= interval
        direction = self._choose_direction(ghost)
        if direction is not None:
            ghost.move(direction)

    # ---------------------------------------------------------------
    # Pellets, collisions, lives, levels
    # ---------------------------------------------------------------

    def _collect_pellets(self) -> None:
        """Eat the pellet under the player, if any."""
        position = self.player.position
        if position in self.level.pacgums:
            self.level.pacgums.remove(position)
            self.score += self.config["points_per_pacgum"]
        if position in self.level.super_pacgums:
            self.level.super_pacgums.remove(position)
            self.score += self.config["points_per_super_pacgum"]
            self._edible_timer = GHOST_EDIBLE_DURATION
            for ghost in self.ghosts:
                if ghost.state is GhostState.CHASE:
                    ghost.state = GhostState.EDIBLE

    def _check_collisions(self) -> None:
        """Detect player/ghost contact, including swapping cells."""
        player = self.player
        for ghost in self.ghosts:
            if ghost.state is GhostState.RESPAWNING:
                continue
            same = ghost.position == player.position
            swapped = (ghost.position == player.prev
                       and ghost.prev == player.position)
            if not (same or swapped):
                continue
            if ghost.state is GhostState.EDIBLE:
                self.score += self.config["points_per_ghost"]
                ghost.respawn()
                ghost.state = GhostState.RESPAWNING
                ghost.respawn_timer = GHOST_RESPAWN_DURATION
            elif not self.invincible:
                self._lose_life()
                return

    def _lose_life(self) -> None:
        """Remove a life; respawn everyone or end the game."""
        self.player.lives -= 1
        if self.player.lives <= 0:
            self.player.lives = 0
            self.phase = GamePhase.GAME_OVER
            return
        self.player.respawn()
        self.player.direction = Direction.LEFT
        self.player.next_direction = None
        for ghost in self.ghosts:
            ghost.respawn()
            ghost.state = GhostState.CHASE
            ghost.respawn_timer = 0.0
            ghost.move_timer = 0.0
        self._player_timer = 0.0
        self._edible_timer = 0.0

    def _check_level_completion(self) -> bool:
        """Go to the next level when every pacgum is eaten.

        Returns True when the level changed or the game ended.
        """
        if self.level.pacgums:
            return False
        if self.level_number >= self.total_levels:
            self.phase = GamePhase.VICTORY
            return True
        try:
            self._start_level(self.level_number + 1, self.player.lives)
        except Exception as err:
            print(f"[game] Cannot build next level: {err}")
            self.phase = GamePhase.VICTORY
        return True
