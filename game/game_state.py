from enum import Enum
from typing import Any, Dict, List, Tuple
from game.entities import Direction, Ghost, Player, GhostState
from game.level import Level
import time


MIN_LEVELS = 10
GHOST_NAMES = ("blinky", "pinky", "inky", "clyde")
EDIBLE_DURATION = 7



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
            self.paused_at = 0.0

    def update(self) -> None:
        if self.phase is not GamePhase.PLAYING:
            return

        elapsed = time.monotonic() - self.start_time
        self.time_left = max(0.0, self.level.level_max_time - elapsed)

        if self.time_left <= 0.0:
            self.phase = GamePhase.GAME_OVER
            return

        self._move_player()
        self._eat_pacgum()
        self._update_edible_timer()
        self._eat_super_pacgum()
        if self._collision_check():
            return
        self._check_level_clear()
        self._ghosts_movement()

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

        for ghost in self.ghosts:
            if ghost.position == self.player.position:

                # there is two cases if the collision with a ghost

                # the ghost was in the CHASE case
                if ghost.state == GhostState.CHASE:
                    self.player.lives -= 1
                    if self.player.lives <= 0:
                        self.phase = GamePhase.GAME_OVER
                        return True

                    self.player.respawn()
                    self.player.next_direction = None
                    self.player.direction = Direction.LEFT
                    self.edible_until = 0.0

                    for ghost in self.ghosts:
                        ghost.respawn()
                        ghost.state = GhostState.CHASE

                    return True
                # the ghost was in the EDIBLE case
                elif ghost.state is GhostState.EDIBLE:
                    self.score += self.config["points_per_ghost"]
                    ghost.state = GhostState.RESPAWNING
        # return false direct after looping on the all
        # ghosts positins if there no collision
        return False


    def _next_direction(self, start: tuple[int, int], target: tuple[int, int])-> List[Direction] | None:
        """the BFS helper to find the next move"""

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

    def _chase_target(self, ghost: Ghost)-> Tuple[int, int]:

        if ghost.name == "blinky":
            return self.player.position
        
        elif ghost.name == "pinky":
            pass
        elif ghost.name == "inky":
            pass
        elif ghost.name == "clyde":
            pass
        else:
            return self.player.position


    def _ghosts_movement(self)->None:

        for ghost in self.ghosts:
            
            if ghost.state == GhostState.CHASE:
                target = self._chase_target(ghost)
                path = self._next_direction(ghost.position, target)
                if path:
                    ghost.direction = path[0]
                else:
                    ghost.direction = None

            elif ghost.state == GhostState.EDIBLE:
                target = self._chase_target(ghost)
                path = self._next_direction(ghost.position, target)
                if path:
                    ghost.direction = path[0]
                else:
                    ghost.direction = None

            elif ghost.state == GhostState.RESPAWNING:
                path = self._next_direction(ghost.position, ghost.spawn())
                if path:
                    ghost.direction = path[0]
                else:
                    ghost.direction = None

            if ghost.direction is not None:
                dx, dy, _ = ghost.direction.value
                ghost.x += dx
                ghost.y += dy
