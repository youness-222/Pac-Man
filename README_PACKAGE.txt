PAC-MAN - in-package instructions
=================================
Launch:   ./pac-man config.json      (Windows: pac-man.exe config.json)

Controls
  Arrow keys / WASD   move
  P or ESC            pause menu (Resume / Main menu)
  C                   toggle CHEAT MODE (for reviewers), then:
    I invincibility   F freeze ghosts   G speed boost
    L extra life      N skip the level

Options (config.json, lines starting with # or // are comments)
  highscore_filename, level [{width,height}, ...], lives, pacgum,
  points_per_pacgum, points_per_super_pacgum, points_per_ghost,
  seed, level_max_time.
Missing or invalid values fall back to safe defaults with a message.

Requires the MiniLibX Python wheel (mlx-*.whl) to be available.
