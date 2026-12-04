"""Grid helpers shared by the level builder and the ghosts' AI."""

from collections import deque
from typing import Deque, Dict, Tuple

from game.entities import Direction
from maze.maze import EAST, NORTH, SOUTH, WEST, Maze

Cell = Tuple[int, int]

DIRECTIONS = (Direction.UP, Direction.RIGHT, Direction.DOWN, Direction.LEFT)
OPPOSITE = {NORTH: SOUTH, SOUTH: NORTH, EAST: WEST, WEST: EAST}


def can_step(maze: Maze, x: int, y: int, direction: Direction) -> bool:
    """Tell whether one step from (x, y) is possible (no wall in between)."""
    nx = x + direction.dx
    ny = y + direction.dy
    if not maze.in_bounds(nx, ny) or not maze.is_walkable(nx, ny):
        return False
    if maze.has_wall(x, y, direction.wall):
        return False
    return not maze.has_wall(nx, ny, OPPOSITE[direction.wall])


def distances_from(maze: Maze, start: Cell) -> Dict[Cell, int]:
    """Breadth-first walking distance from start to every reachable cell."""
    dist: Dict[Cell, int] = {start: 0}
    queue: Deque[Cell] = deque([start])
    while queue:
        x, y = queue.popleft()
        for direction in DIRECTIONS:
            if not can_step(maze, x, y, direction):
                continue
            nxt = (x + direction.dx, y + direction.dy)
            if nxt not in dist:
                dist[nxt] = dist[(x, y)] + 1
                queue.append(nxt)
    return dist
