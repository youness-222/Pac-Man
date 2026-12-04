# Risks and mitigation
- Assigned maze package fails or changes -> loader isolates it, errors caught.
- Graphics library not MLX-like -> only put_pixel/images/blit/clear used.
- Crash during review -> all file/config/generator errors handled.
- Ghosts too hard/easy -> speeds are constants in game/game_state.py.
- Time pressure -> cheat mode lets reviewers test every feature quickly.
