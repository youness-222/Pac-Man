"""Keycodes and button numbers delivered by the MLX hooks.
be adjusted if the target MLX implementation uses other numbers.
"""

K_ESCAPE = 65307
K_RETURN = 65293
K_KP_ENTER = 65421
K_BACKSPACE = 65288
K_SPACE = 32
K_LEFT = 65361
K_UP = 65362
K_RIGHT = 65363
K_DOWN = 65364

K_A, K_C, K_D, K_F, K_G = ord("a"), ord("c"), ord("d"), ord("f"), ord("g")
K_I, K_L, K_N, K_P, K_S, K_W = (ord("i"), ord("l"), ord("n"), ord("p"),
                                ord("s"), ord("w"))

BUTTON_LEFT = 1

# X11 event numbers / masks used with mlx_hook()
EVENT_KEY_PRESS = 2
EVENT_MOTION = 6
EVENT_DESTROY = 17
MASK_KEY_PRESS = 1 << 0
MASK_POINTER_MOTION = 1 << 6


def key_to_char(keycode: int) -> str:
    """Printable ASCII character of a keycode ('' when not printable)."""
    if not 32 <= keycode <= 126:
        return ""
    return chr(keycode)