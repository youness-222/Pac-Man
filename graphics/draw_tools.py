"""MLX image buffers and drawing primitives.

Every pixel lives in an image allocated with mlx_new_image(); it is read and
written through the buffer returned by mlx_get_data_addr(), respecting the
reported bits_per_pixel, size_line (row padding) and pixel format. Only the
final frame is shown, with one mlx_put_image_to_window() call.
"""

from typing import Any, Dict, List, Optional, Tuple

from .mlx_backend import MlxBackend, MlxError

WIDTH = 1800
HEIGHT = 1020

Color = Tuple[int, int, int]
Rgba = Tuple[int, int, int, int]
Sprite = Dict[str, Any]
Image = Sprite       # A sprite is width, height, and RGBA pixels

# XPM has no alpha channel semantics that are identical on every MLX build,
# so transparent pixels are stored in the XPM as this key colour.
TRANSPARENT_KEY: Color = (255, 0, 255)

_backend: Optional[MlxBackend] = None


def set_backend(backend: Optional[MlxBackend]) -> None:
    """Register the MLX backend used to allocate images."""
    global _backend
    _backend = backend


def get_backend() -> MlxBackend:
    """Return the registered MLX backend."""
    if _backend is None:
        raise MlxError("graphics backend not initialised")
    return _backend


class MlxImage:
    """An MLX image: size, pixel buffer, bpp, line length, pixel format."""

    def __init__(self, width: int, height: int) -> None:
        """mlx_new_image() + mlx_get_data_addr()."""
        backend = get_backend()
        self.w = width
        self.h = height
        self.handle: Any = backend.new_image(width, height)
        data, bpp, line, fmt = backend.get_data_addr(self.handle)
        self.buf: memoryview = data if data.format == "B" \
            else data.cast("B")
        if bpp not in (24, 32):
            raise MlxError(f"unsupported image depth: {bpp} bits")
        self.bpp = bpp
        self.bytespp = bpp // 8
        self.line = line          # bytes per row (may include padding)
        self.fmt = fmt            # 0 = B8G8R8A8, 1 = A8R8G8B8

    def pack(self, color: Color, alpha: int = 255) -> bytes:
        """Encode one colour as the bytes of one pixel."""
        r, g, b = color
        if self.bytespp == 3:
            return bytes((b, g, r)) if self.fmt == 0 else bytes((r, g, b))
        if self.fmt == 0:
            return bytes((b, g, r, alpha))
        return bytes((alpha, r, g, b))

    def unpack(self, raw: bytes) -> Color:
        """Decode the bytes of one pixel into (r, g, b)."""
        if self.bytespp == 3:
            return ((raw[2], raw[1], raw[0]) if self.fmt == 0
                    else (raw[0], raw[1], raw[2]))
        return ((raw[2], raw[1], raw[0]) if self.fmt == 0
                else (raw[1], raw[2], raw[3]))

    def offset(self, x: int, y: int) -> int:
        """Byte offset of pixel (x, y) in the buffer."""
        return y * self.line + x * self.bytespp

    def destroy(self) -> None:
        """mlx_destroy_image()."""
        if self.handle is not None:
            get_backend().destroy_image(self.handle)
            self.handle = None


def new_image(width: int, height: int) -> MlxImage:
    """Allocate an MLX image."""
    return MlxImage(max(1, width), max(1, height))


def clear_image(img: MlxImage, color: Color) -> None:
    """Fill the whole image with one colour (row by row)."""
    row = img.pack(color) * img.w
    if img.line == len(row):
        img.buf[:len(row) * img.h] = row * img.h
        return
    for y in range(img.h):
        start = y * img.line
        img.buf[start:start + len(row)] = row


def put_pixel(img: MlxImage, x: int, y: int, color: Color) -> None:
    """Write one pixel, with the bounds check MLX leaves to us."""
    if 0 <= x < img.w and 0 <= y < img.h:
        start = img.offset(x, y)
        img.buf[start:start + img.bytespp] = img.pack(color)


def get_pixel(img: MlxImage, x: int, y: int) -> Color:
    """Read one pixel."""
    start = img.offset(x, y)
    return img.unpack(bytes(img.buf[start:start + img.bytespp]))


def fill_rect(img: MlxImage, x: int, y: int, w: int, h: int,
              color: Color) -> None:
    """Fill a rectangle with the image buffer (clipped)."""
    x0, x1 = max(0, x), min(img.w, x + w)
    if x1 <= x0:
        return
    row = img.pack(color) * (x1 - x0)
    for j in range(max(0, y), min(img.h, y + h)):
        start = img.offset(x0, j)
        img.buf[start:start + len(row)] = row


def draw_rounded_rect(img: MlxImage, x: int, y: int, width: int,
                      height: int, radius: int, color: Color) -> None:
    """Draw a rounded rectangle directly into an image."""
    radius = min(radius, width // 2, height // 2)
    for row in range(height):
        for column in range(width):
            dx = max(radius - column - 0.5, 0,
                     column + 0.5 - (width - radius))
            dy = max(radius - row - 0.5, 0,
                     row + 0.5 - (height - radius))
            if dx * dx + dy * dy <= radius * radius:
                put_pixel(img, x + column, y + row, color)




# --- sprites: simple RGBA pixel arrays ----------------------------------

def load_image(path: str) -> Sprite:
    """XPM file -> 2D list of (r, g, b, a). Done once, never per frame."""
    backend = get_backend()
    handle, w, h = backend.load_xpm(path)
    data, bpp, line, fmt = backend.get_data_addr(handle)
    raw = data if data.format == "B" else data.cast("B")
    bp = bpp // 8
    probe = MlxImage.__new__(MlxImage)
    probe.bytespp, probe.fmt = bp, fmt
    pixels: List[List[Rgba]] = []
    for y in range(h):
        row_bytes = bytes(raw[y * line:y * line + w * bp])
        row: List[Rgba] = []
        for x in range(w):
            r, g, b = probe.unpack(row_bytes[x * bp:(x + 1) * bp])
            row.append((r, g, b, 0 if (r, g, b) == TRANSPARENT_KEY
                        else 255))
        pixels.append(row)
    backend.destroy_image(handle)
    return {"w": w, "h": h, "pixels": pixels}


def scale_image(img: Sprite, new_w: int, new_h: int) -> Sprite:
    """Nearest-neighbour resize (no smoothscale in MiniLibX)."""
    pixels: List[List[Any]] = []
    for y in range(new_h):
        src_row = img["pixels"][y * img["h"] // new_h]
        pixels.append([src_row[x * img["w"] // new_w]
                       for x in range(new_w)])
    return {"w": new_w, "h": new_h, "pixels": pixels}


def flip_image(img: Sprite) -> Sprite:
    """Mirror left <-> right."""
    return {"w": img["w"], "h": img["h"],
            "pixels": [row[::-1] for row in img["pixels"]]}


def draw_image(dst: MlxImage, img: Sprite, x: int, y: int) -> None:
    """Draw visible sprite pixels directly into the destination image."""
    for sy, row in enumerate(img["pixels"]):
        dy = y + sy
        if not 0 <= dy < dst.h:
            continue
        for sx, (red, green, blue, alpha) in enumerate(row):
            dx = x + sx
            if 0 <= dx < dst.w and alpha >= 128:
                put_pixel(dst, dx, dy, (red, green, blue))


