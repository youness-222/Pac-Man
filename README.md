*This project has been created as part of the 42 curriculum by <login1>[, <login2>[, <login3>]].*

# Pac-Man

## Description
A complete Pac-Man in Python on top of MiniLibX (the 42 Python wrapper): main menu, 10+ levels, 4 ghosts with BFS AI, pacgums and
super-pacgums, lives, timer, pause menu, persistent top-10 highscores,
name entry and a cheat mode for reviewers. Mazes come from the assigned
A-Maze-ing package (used as-is, `PERFECT=False`).

## Instructions
```
# 1. install the school MiniLibX wheel:  pip install mlx-2.2-py3-none-any.whl
make install     # flake8, mypy, pyinstaller
make assets      # one-off: convert graphics/images/*.png to .xpm
make run         # python3 pac-man.py config.json
make debug       # run under pdb
make lint        # flake8 + mypy
make package     # PyInstaller build in dist/ (see build.sh)
make clean
```
Controls: arrows/WASD move, P or ESC pause menu.
Cheat mode: press `C` in game, then `I` invincible, `F` freeze ghosts,
`G` speed boost, `L` extra life, `N` skip level.

## Configuration
JSON file; lines starting with `#` or `//` are comments. Invalid or
missing values are replaced by defaults with a message (never a traceback);
unknown keys are ignored.

| key | default | range |
|---|---|---|
| highscore_filename | highscore.json | non-empty string |
| level | [{40x40}] | list of {width, height}, 5..100 each |
| lives | 3 | 1..10 |
| pacgum | 42 | 10..1000 (pacgums per level) |
| points_per_pacgum | 10 | 1..100 |
| points_per_super_pacgum | 50 | 10..500 |
| points_per_ghost | 200 | 50..1000 |
| seed | 42 | 0..99999 (level 1 only) |
| level_max_time | 90 | 30..600 seconds |

The game has `max(10, len(level))` levels; the last size is reused.

## Highscore
`game/highscore.py` stores the top 10 in a JSON file (`{"scores": [...]}`),
loaded at start and saved after the name-entry screen (written atomically).
Names: max 10 chars, letters/digits/spaces only; scores: non-negative ints.
A missing/corrupted file gives an empty table. JSON was chosen because it
is human-readable and needs no dependency.

## Maze Generation
`maze/maze_loader.load_maze(width, height, seed)` wraps the assigned
A-Maze-ing package (not modified). Level 1 uses the config seed, later
levels a random seed. Any generator error is caught and shown in the menu.
`game/level.py` places the player at the walkable cell nearest to the
centre, ghosts and super-pacgums in the 4 corners, and pacgums only on
cells reachable from the player.

## Implementation
- Ghosts: BFS distance map from the player; chase = step to the lowest
  distance, edible = step to the highest (they flee). Some ghosts move
  randomly part of the time. Eaten ghosts return to their corner for 5 s.
- Collisions detect same-cell contact and cell swaps.
- Time limit reached = game over. Score and lives persist between levels.
- Graphics use only MiniLibX: all pixels live in `mlx_new_image` buffers
  (written through `mlx_get_data_addr`, honouring bpp/size_line/format);
  one frame image is shown per tick with `mlx_put_image_to_window`.
  Input uses `mlx_hook`/`mlx_mouse_hook`, timing `mlx_loop_hook`,
  sprites are XPM loaded with `mlx_xpm_file_to_image`, text uses our own
  bitmap font. All MLX calls are isolated in `graphics/mlx_backend.py`.

## General Software Architecture
- `pac-man.py`: entry point, config loading, error handling.
- `game/`: `config_loader`, `entities` (Direction, Player, Ghost),
  `pathing` (BFS), `level`, `game_state` (simulation, cheats),
  `highscore`.
- `graphics/`: `mlx_backend` (only MiniLibX calls), `keys`, `app` (screens + hooks), `game_view`, `hud`, `maze_drawing`,
  `sprites`, `screens`, `movement`, `text_rendering`, `draw_tools`.
- Rendering only reads `GameState`; it never changes the simulation.

## Project Management
See [project_management/](project_management/).

## Resources
- MiniLibX Python manual, MiniLibX man page, BFS (any algorithms textbook), Pac-Man
  ghost behaviour articles.
- AI use: <describe honestly: which tasks and which files you used AI for>.
