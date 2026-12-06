"""The ONLY module that talks to MiniLibX.

Every call below is a MiniLibX function exposed by the 42 Python wrapper
(`from mlx import Mlx`): mlx_init, mlx_new_window, mlx_new_image,
mlx_get_data_addr, mlx_put_image_to_window, mlx_xpm_file_to_image,
mlx_destroy_image, mlx_destroy_window, mlx_release, mlx_hook,
mlx_mouse_hook, mlx_loop_hook, mlx_loop, mlx_loop_exit.
"""

import importlib
import re
from typing import Any, Callable, Optional, Tuple
import traceback

DataAddr = Tuple[memoryview, int, int, int]


class MlxError(Exception):
    """Raised when MiniLibX is missing or a MiniLibX call fails."""


def xpm_size(path: str) -> Tuple[int, int]:
    """Read (width, height) from the header of an XPM file."""
    with open(path, "r", encoding="utf-8") as file:
        text = file.read()
    match = re.search(r'"\s*(\d+)\s+(\d+)\s+\d+\s+\d+', text)
    if match is None:
        raise MlxError(f"'{path}' is not a valid XPM file")
    return int(match.group(1)), int(match.group(2))


class MlxBackend:
    """Window, images and callbacks, one-to-one with MiniLibX calls."""

    def __init__(self, width: int, height: int, title: str) -> None:
        """mlx_init() then mlx_new_window()."""
        try:
            module = importlib.import_module("mlx")
            self._m: Any = module.Mlx()
        except ImportError as err:
            raise MlxError("MiniLibX Python module 'mlx' not found "
                           "(install the school mlx wheel)") from err
        except AttributeError as err:
            raise MlxError("the installed 'mlx' module is not MiniLibX "
                           "(PyPI 'mlx' is a different library)") from err
        self.mlx_ptr = self._m.mlx_init()
        if not self.mlx_ptr:
            raise MlxError("mlx_init() failed (no display?)")
        self.win_ptr = self._m.mlx_new_window(self.mlx_ptr, width, height,
                                              title)
        if not self.win_ptr:
            raise MlxError("mlx_new_window() failed")
        self._closed = False

    # ---- images -------------------------------------------------------

    def new_image(self, width: int, height: int) -> Any:
        """mlx_new_image()."""
        handle = self._m.mlx_new_image(self.mlx_ptr, width, height)
        if not handle:
            raise MlxError(f"mlx_new_image({width}, {height}) failed")
        return handle

    def get_data_addr(self, handle: Any) -> DataAddr:
        """mlx_get_data_addr() -> (buffer, bits_per_pixel, size_line, fmt)."""
        data, bpp, line, fmt = self._m.mlx_get_data_addr(handle)
        return data, bpp, line, fmt

    def put_image(self, handle: Any, x: int, y: int) -> None:
        """mlx_put_image_to_window()."""
        self._m.mlx_put_image_to_window(self.mlx_ptr, self.win_ptr,
                                        handle, x, y)

    def destroy_image(self, handle: Any) -> None:
        """mlx_destroy_image()."""
        self._m.mlx_destroy_image(self.mlx_ptr, handle)

    def load_xpm(self, path: str) -> Tuple[Any, int, int]:
        """mlx_xpm_file_to_image() -> (image, width, height)."""
        try:
            result = self._m.mlx_xpm_file_to_image(self.mlx_ptr, path)
        except OSError as err:
            raise MlxError(f"cannot load '{path}': {err}") from err
        size: Optional[Tuple[int, int]] = None
        if isinstance(result, tuple):
            handle = result[0]
            if len(result) >= 3:
                size = (int(result[1]), int(result[2]))
        else:
            handle = result
        if not handle:
            raise MlxError(f"mlx_xpm_file_to_image failed for '{path}'")
        width, height = size if size else xpm_size(path)
        return handle, width, height

    # ---- callbacks ----------------------------------------------------

    def _guard (self, func: Callable[..., None]) -> Callable[..., int]:
        """Never let an exception cross the C boundary."""

        def wrapper (*args: Any) -> int:
            try:
                func(*args[:-1])
            except Exception as err:
                traceback.print_exc()
                print(f"[pac-man] Fatal error: {err}")
                self.loop_exit()
                return 0

        return wrapper

    def hook(self, event: int, mask: int,
             func: Callable[..., None]) -> None:
        """mlx_hook(win, event, mask, callback, param)."""
        self._m.mlx_hook(self.win_ptr, event, mask, self._guard(func), None)

    def mouse_hook(self, func: Callable[[int, int, int], None]) -> None:
        """mlx_mouse_hook(win, callback(button, x, y), param)."""
        self._m.mlx_mouse_hook(self.win_ptr, self._guard(func), None)

    def loop_hook(self, func: Callable[[], None]) -> None:
        """mlx_loop_hook(mlx, callback, param)."""
        self._m.mlx_loop_hook(self.mlx_ptr, self._guard(func), None)

    def loop(self) -> None:
        """mlx_loop() (returns after mlx_loop_exit)."""
        self._m.mlx_loop(self.mlx_ptr)

    def loop_exit(self) -> None:
        """mlx_loop_exit()."""
        self._m.mlx_loop_exit(self.mlx_ptr)

    def shutdown(self) -> None:
        """mlx_destroy_window() then mlx_release() (only once)."""
        if self._closed:
            return
        self._closed = True
        self._m.mlx_destroy_window(self.mlx_ptr, self.win_ptr)
        self._m.mlx_release(self.mlx_ptr)