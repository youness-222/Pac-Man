"""Calculate maze placement and draw its walls into the current frame."""

from dataclasses import dataclass
from typing import Tuple

from maze.maze import CLOSED, EAST, NORTH, SOUTH, WEST, Maze
from .draw_tools import HEIGHT, WIDTH, MlxImage, fill_rect

WALL_COLOR = (33, 33, 222)
CLOSED_COLOR = (20, 20, 140)      # the isolated '42' cells
MAX_WALL = 8                      # thickest wall, in pixels


@dataclass
class MazeView:
    """A maze and its pixel size and position on screen."""

    maze: Maze
    x: int          # screen position of the image's top-left corner
    y: int
    cell: int       # cell size in pixels
    wall: int       # wall thickness in pixels

    def cell_to_screen(self, cx: int, cy: int) -> Tuple[int, int]:
        """Top-left screen pixel of cell (cx, cy)."""
        return self.x + cx * self.cell, self.y + cy * self.cell

    def cell_center(self, cx: int, cy: int) -> Tuple[int, int]:
        """Center of the free space of cell (cx, cy)."""
        px, py = self.cell_to_screen(cx, cy)
        half = (self.cell + self.wall) // 2
        return px + half, py + half


def _wall_north(maze: Maze, x: int, y: int) -> bool:
    """Wall on the north side (robust if neighbours disagree)."""
    return bool(maze.has_wall(x, y, NORTH)
                or (y > 0 and maze.has_wall(x, y - 1, SOUTH)))


def _wall_west(maze: Maze, x: int, y: int) -> bool:
    """Wall on the west side (robust if neighbours disagree)."""
    return bool(maze.has_wall(x, y, WEST)
                or (x > 0 and maze.has_wall(x - 1, y, EAST)))


def build_maze_view(maze: Maze, top_margin: int = 0) -> MazeView:
    """Calculate the maze size and position on the screen."""
    cell = max(4, min((WIDTH - MAX_WALL) // maze.width,
                      (HEIGHT - top_margin - MAX_WALL) // maze.height))
    wall = min(MAX_WALL, max(2, cell // 6))
    img_w = maze.width * cell + wall
    img_h = maze.height * cell + wall
    ox = (WIDTH - img_w) // 2
    oy = top_margin + (HEIGHT - top_margin - img_h) // 2
    return MazeView(maze, ox, oy, cell, wall)


def draw_maze(screen: MlxImage, view: MazeView) -> None:
    """Draw the maze walls directly into the frame."""
    maze, cell, wall = view.maze, view.cell, view.wall
    for y in range(maze.height):
        for x in range(maze.width):
            px = view.x + x * cell
            py = view.y + y * cell
            if maze.walls[y][x] == CLOSED:
                fill_rect(screen, px, py, cell, cell, CLOSED_COLOR)
            if _wall_north(maze, x, y):
                fill_rect(screen, px, py, cell + wall, wall, WALL_COLOR)
            if _wall_west(maze, x, y):
                fill_rect(screen, px, py, wall, cell + wall, WALL_COLOR)
            if x == maze.width - 1 and maze.has_wall(x, y, EAST):
                fill_rect(screen, px + cell, py, wall, cell + wall,
                          WALL_COLOR)
            if y == maze.height - 1 and maze.has_wall(x, y, SOUTH):
                fill_rect(screen, px, py + cell, cell + wall, wall,
                          WALL_COLOR)
