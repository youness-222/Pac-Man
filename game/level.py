"""One level: the maze plus where everything starts."""

import random
from collections import deque
from typing import Deque, List, Set, Tuple

from game.pathing import DIRECTIONS, distances_from
from maze.maze import Maze
from maze.maze_loader import load_maze

Cell = Tuple[int, int]


class Level:
    """Static layout of a level: maze, spawn cells and pellets."""

    def __init__(self, number: int, width: int, height: int, seed: int,
                 pacgum_count: int, time_limit: int) -> None:
        """Build the maze, pick the spawn cells and place the pellets."""
        self.number = number
        self.time_limit = time_limit
        self.maze: Maze = load_maze(width, height, seed)
        w, h = self.maze.width, self.maze.height

        corners = [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)]
        self.ghost_spawns: List[Cell] = [
            self._nearest_walkable(c) for c in corners
        ]
        self.player_spawn: Cell = self._nearest_walkable((w // 2, h // 2))

        reachable = set(distances_from(self.maze, self.player_spawn))
        self.super_pacgums: List[Cell] = []
        for cell in self.ghost_spawns:
            if cell in reachable and cell != self.player_spawn:
                if cell not in self.super_pacgums:
                    self.super_pacgums.append(cell)
        self.pacgums: List[Cell] = self._place_pacgums(
            pacgum_count, reachable, random.Random(seed))

    def _nearest_walkable(self, start: Cell) -> Cell:
        """Return the closest walkable cell to start (BFS over the grid)."""
        queue: Deque[Cell] = deque([start])
        seen: Set[Cell] = {start}
        while queue:
            x, y = queue.popleft()
            if self.maze.is_walkable(x, y):
                return x, y
            for d in DIRECTIONS:
                nxt = (x + d.dx, y + d.dy)
                if nxt not in seen and self.maze.in_bounds(*nxt):
                    seen.add(nxt)
                    queue.append(nxt)
        return start

    def _place_pacgums(self, count: int, reachable: Set[Cell],
                       rng: random.Random) -> List[Cell]:
        """Place pacgums randomly on reachable, free corridor cells."""
        reserved = set(self.ghost_spawns) | {self.player_spawn}
        free = sorted(reachable - reserved)
        return rng.sample(free, min(count, len(free)))
