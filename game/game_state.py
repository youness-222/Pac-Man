from enum import Enum
from typing import Any, Dict, List, Tuple
from game.entities import Direction, Ghost, Player, GhostState
from game.level import Level
import time


MIN_LEVELS = 10
GHOST_NAMES = ("blinky", "pinky", "inky", "clyde")
EDIBLE_DURATION = 7
RESPAWN_DELAY = 5.0

PLAYER_STEP = 0.12 
GHOST_STEP = 0.20    

class GamePhase(Enum):
    """Where the game currently is."""

    PLAYING = "playing"
    PAUSED = "paused"
    GAME_OVER = "game_over"
    VICTORY = "victory"


class GameState:
    """Everything about a running game; the UI reads it, never edits it."""

    def __init__(self, config: Dict[str, Any]) -> None:
        """Start a new game from a validated config.

        Args:
            config: the dict returned by the config parser.
        """
        self.config = config
        self.total_levels = max(MIN_LEVELS, len(config["level"]))
        self.score = 0
        self.phase = GamePhase.PLAYING
        self.level_number = 1
        self.time_left = 0.0
        self.level: Level
        self.player: Player
        self.ghosts: List[Ghost]

        self.paused_at: float
        self.edible_until: float
        self.start_time: float

        self.last_player_move_time: float
        self.last_ghost_move_time: float

        self.new_game()

    def new_game(self) -> None:
        """Reset the score and lives and start level 1."""
        self.score = 0
        self.phase = GamePhase.PLAYING
        self._start_level(1, self.config["lives"])

    def set_direction(self, direction: Direction) -> None:
        """Remember the direction the player asked for (UI command)."""
        if self.phase is GamePhase.PLAYING:
            self.player.next_direction = direction

    def toggle_pause(self) -> None:
        """Pause a running game, or resume a paused one (UI command)."""
        if self.phase is GamePhase.PLAYING:
            self.phase = GamePhase.PAUSED
            self.paused_at = time.monotonic()

        elif self.phase is GamePhase.PAUSED:
            self.phase = GamePhase.PLAYING
            pause_duration = time.monotonic() - self.paused_at
            self.start_time += pause_duration

            if self.edible_until > 0.0:
                self.edible_until += pause_duration

            for ghost in self.ghosts:
                if ghost.respawn_timer > 0.0:
                    ghost.respawn_timer += pause_duration

            self.last_player_move_time += pause_duration
            self.last_ghost_move_time+= pause_duration
            self.paused_at = 0.0

    def update(self) -> None:
        if self.phase is not GamePhase.PLAYING:
            return

        now = time.monotonic()
        elapsed = now - self.start_time
        self.time_left = max(0.0, self.level.level_max_time - elapsed)

        if self.time_left <= 0.0:
            self.phase = GamePhase.GAME_OVER
            return

        if now - self.last_player_move_time >= PLAYER_STEP:
            self.last_player_move_time = now
            self._move_player()
            self._eat_pacgum()
            self._eat_super_pacgum()
            if self._collision_check():
                return
            self._check_level_clear()

        self._update_edible_timer()

        if now - self.last_ghost_move_time >= GHOST_STEP:
            self.last_ghost_move_time = now
            self._ghosts_movement()
            self._collision_check()


    def _size_for(self, number: int) -> Tuple[int, int]:
        """Return (width, height) of a level; the last size is repeated."""
        sizes = self.config["level"]
        entry = sizes[min(number - 1, len(sizes) - 1)]
        return entry["width"], entry["height"]

    def _start_level(self, number: int, lives: int) -> None:

        self.paused_at = 0.0
        self.edible_until = 0.0
        self.ghosts = []

        width, height = self._size_for(number)
        seed = self.config["seed"] if number == 1 else 0

        self.level = Level(
            number,
            width,
            height,
            seed,
            self.config["pacgum"],
            self.config["level_max_time"],
        )
        # init the player obj
        px, py = self.level.player_spawn
        self.player = Player(px, py, lives)

        # init the ghosts objs
        for ghost_position, ghost_name in zip(
            self.level.ghost_spawns, GHOST_NAMES
        ):
            x, y = ghost_position
            self.ghosts.append(Ghost(x, y, ghost_name))

        self.level_number = number
        self.time_left = float(self.level.level_max_time)
        self.start_time = time.monotonic()
        self.last_player_move_time = self.start_time
        self.last_ghost_move_time = self.start_time

    def _move_player(self) -> None:
        cx = self.player.x
        cy = self.player.y
        maze = self.level.maze

        if self.player.next_direction is not None:
            dx, dy, wall = self.player.next_direction.value
            nx = cx + dx
            ny = cy + dy
            if (maze.is_open(cx, cy, wall) and maze.is_inside(nx, ny)):
                self.player.direction = self.player.next_direction

        if self.player.direction is not None:
            dx, dy, wall = self.player.direction.value
            nx = cx + dx
            ny = cy + dy
            if (maze.is_open(cx, cy, wall) and maze.is_inside(nx, ny)):
                self.player.x = nx
                self.player.y = ny

    def _eat_pacgum(self):

        if self.player.position in self.level.pacgums:
            self.level.pacgums.remove(self.player.position)
            self.score += self.config["points_per_pacgum"]

    def _update_edible_timer(self) -> None:

        if self.edible_until > 0.0 and time.monotonic() >= self.edible_until:

            for ghost in self.ghosts:
                #i did put this cond to protect if already
                #there is a ghost in respawning state
                if ghost.state is GhostState.EDIBLE:
                    ghost.state = GhostState.CHASE
            self.edible_until = 0.0

    def _eat_super_pacgum(self):

        if self.player.position not in self.level.super_pacgums:
            return

        self.level.super_pacgums.remove(self.player.position)
        self.score += self.config["points_per_super_pacgum"]
        self.edible_until = time.monotonic() + EDIBLE_DURATION

        for ghost in self.ghosts:
            #cond for respawning ghosts case 
            if ghost.state is GhostState.CHASE:
                ghost.state = GhostState.EDIBLE

    def _check_level_clear(self) -> None:
        """moving to the next level or victory when pacgums are cleared."""
        if self.level.pacgums or self.level.super_pacgums:
            return

        if self.level_number < self.total_levels:
            self._start_level(self.level_number + 1, self.player.lives)
        else:
            self.phase = GamePhase.VICTORY

    def _collision_check(self) -> bool:
        """Handle ghost-player collision and return True if the player died."""

        for ghost in self.ghosts:

            if (ghost.position != self.player.position
                    or ghost.state is GhostState.RESPAWNING):
                continue
            if ghost.state is GhostState.EDIBLE:
                self.score += self.config["points_per_ghost"]
                ghost.state = GhostState.RESPAWNING
                continue
            # CHASE: the player loses a life
            self.player.lives -= 1
            if self.player.lives <= 0:
                self.phase = GamePhase.GAME_OVER
                return True
            
            self.player.respawn()
            self.player.next_direction = None
            self.player.direction = Direction.LEFT
            self.edible_until = 0.0

            for other in self.ghosts:
                other.respawn()
                other.state = GhostState.CHASE
                other.respawn_timer = 0.0
            return True
        return False


    def _next_direction(self, start: tuple[int, int], target: tuple[int, int])-> List[Direction] | None:

        if start == target:
            return None

        queue: List[Tuple[Tuple[int, int], List[Direction]]] = [((start), [])]
        visited: set[Tuple[int, int]] = {start}

        while queue:
            (cx, cy), path = queue.pop(0)

            if (cx, cy) == target:
                return path

            for direction in Direction:
                dx, dy, side = direction.value

                if self.level.maze.is_open(cx, cy, side):
                    nx = cx + dx
                    ny = cy + dy
                    if self.level.maze.is_inside(nx, ny):
                        if (nx, ny) not in  visited:
                            new_path = path + [direction]

                            queue.append(((nx, ny), new_path))
                            visited.add((nx, ny))
        return None 
    
    def _chase_target(self, ghost: Ghost) -> Tuple[int, int]:
        """Return the cell this ghost tries to reach while chasing."""
        px, py = self.player.position
        dx, dy, _ = self.player.direction.value

        if ghost.name == "pinky":
            tx, ty = px + dx * 4, py + dy * 4
        elif ghost.name == "inky":
            tx, ty = px - dx * 4, py - dy * 4
        elif ghost.name == "clyde":
            distance = abs(ghost.x - px) + abs(ghost.y - py)
            if distance > 8:
                return px, py
            return ghost.spawn
        else:
            return px, py  # blinky

        if self.level.maze.is_walkable(tx, ty):
            return tx, ty
        return px, py

    def _run_away_direction(self, ghost: Ghost) -> Direction | None:
        """Return the open move that gets the ghost farthest from the player."""

        maze = self.level.maze
        px, py = self.player.position
        best: Direction | None = None
        best_dist = -1

        for direction in Direction:
            dx, dy, side = direction.value
            nx = ghost.x + dx
            ny = ghost.y + dy

            if not maze.is_open(ghost.x, ghost.y, side):
                continue
            if not maze.is_inside(nx, ny):
                continue

            dist = abs(nx - px) + abs(ny - py)
            #if dist was == 0 that mean no dist bitween 
            #ghost and player so that we set dist with -1
            if dist > best_dist:
                best_dist = dist
                best = direction

        return best

    def _ghosts_movement(self) -> None:
        """Move every ghost one cell, depending on its state"""

        now = time.monotonic()

        for ghost in self.ghosts:

            if ghost.state is GhostState.CHASE:
                target = self._chase_target(ghost)
                path = self._next_direction(ghost.position, target)
                ghost.direction = path[0] if path else None

            #run away from the player
            elif ghost.state is GhostState.EDIBLE:
                ghost.direction = self._run_away_direction(ghost)

            #BFS back to its corner wait RESPAWN_DELAY, then CHASE
            elif ghost.state is GhostState.RESPAWNING:
                path = self._next_direction(ghost.position, ghost.spawn)
                if path:
                    # still walking back to its corner
                    ghost.direction = path[0]
                else:
                    # arrived at the corner: wait, then come back to life
                    ghost.direction = None
                    #reached now to the spawn position 
                    if ghost.respawn_timer == 0.0:
                        ghost.respawn_timer = now + RESPAWN_DELAY
                    #already in the spawn position     
                    elif now >= ghost.respawn_timer:
                        ghost.respawn_timer = 0.0
                        ghost.state = GhostState.CHASE

            if ghost.direction is not None:
                dx, dy, _ = ghost.direction.value
                ghost.x += dx
                ghost.y += dy