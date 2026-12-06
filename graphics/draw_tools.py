"""MLX image buffers and drawing primitives.

Every pixel lives in an image allocated with mlx_new_image(); it is read and
written through the buffer returned by mlx_get_data_addr(), respecting the
reported bits_per_pixel, size_line (row padding) and pixel format. Only the
final frame is shown, with one mlx_put_image_to_window() call.
"""

import math
from typing import Any, Dict, List, Optional, Tuple

from .mlx_backend import MlxBackend, MlxError

WIDTH = 1800
HEIGHT = 1020

Color = Tuple[int, int, int]
Rgba = Tuple[int, int, int, int]
Span = Tuple[int, bytes]
Sprite = Dict[str, Any]
Image = Sprite       # kept: sprites are still {"w","h","pixels",...} dicts

# XPM has no alpha channel semantics that are identical on every MLX build,
# so transparent pixels are stored in the XPM as this key color.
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
        self.width = width
        self.height = height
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
        self.spans: Optional[List[List[Span]]] = None

    def pack(self, color: Color, alpha: int = 255) -> bytes:
        """Encode one color as the bytes of one pixel."""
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

    def write_spans(self, rows: List[List[Span]]) -> None:
        """Write opaque runs (x, bytes) per row in the image buffer."""
        self.spans = rows
        for y, row in enumerate(rows):
            for x, data in row:
                start = self.offset(x, y)
                self.buf[start:start + len(data)] = data

    def destroy(self) -> None:
        """mlx_destroy_image()."""
        if self.handle is not None:
            get_backend().destroy_image(self.handle)
            self.handle = None


def new_image(width: int, height: int) -> MlxImage:
    """Allocate an MLX image."""
    return MlxImage(max(1, width), max(1, height))


def clear_image(img: MlxImage, color: Color) -> None:
    """Fill the whole image with one color (row by row)."""
    row = img.pack(color) * img.width
    if img.line == len(row):
        img.buf[:len(row) * img.height] = row * img.height
        return
    for y in range(img.height):
        start = y * img.line
        img.buf[start:start + len(row)] = row


def put_pixel(img: MlxImage, x: int, y: int, color: Color) -> None:
    """Write one pixel, with the bounds check MLX leaves to us."""
    if 0 <= x < img.width and 0 <= y < img.height:
        start = img.offset(x, y)
        img.buf[start:start + img.bytespp] = img.pack(color)


def get_pixel(img: MlxImage, x: int, y: int) -> Color:
    """Read one pixel."""
    start = img.offset(x, y)
    return img.unpack(bytes(img.buf[start:start + img.bytespp]))


def fill_rect(img: MlxImage, x: int, y: int, w: int, h: int,
              color: Color) -> None:
    """Fill a rectangle with the image buffer (clipped)."""
    x0, x1 = max(0, x), min(img.width, x + w)
    if x1 <= x0:
        return
    row = img.pack(color) * (x1 - x0)
    for j in range(max(0, y), min(img.height, y + h)):
        start = img.offset(x0, j)
        img.buf[start:start + len(row)] = row


def blit(dst: MlxImage, src: MlxImage, x: int, y: int) -> None:
    """(Block Image Transfer)Copy an image into another one (opaque, or only its visible runs).

    This is the buffer-level equivalent of putting an image on a canvas;
    the finished frame is later shown with mlx_put_image_to_window().
    """
    bp = dst.bytespp
    for src_y in range(src.height):
        dy = y + src_y
        if dy < 0 or dy >= dst.height:
            continue
        if src.spans is None:
            x0, x1 = max(0, x), min(dst.width, x + src.width)
            if x1 <= x0:
                continue
            so = src.offset(x0 - x, src_y)
            do = dst.offset(x0, dy)
            n = (x1 - x0) * bp
            dst.buf[do:do + n] = src.buf[so:so + n]
            continue
        for src_x, data in src.spans[src_y]:
            count = len(data) // bp
            px, first = x + src_x, 0
            if px < 0:
                first, px = -px, 0
            last = min(count, first + dst.width - px)
            if last <= first:
                continue
            do = dst.offset(px, dy)
            dst.buf[do:do + (last - first) * bp] = \
                data[first * bp:last * bp]


# --- sprites: pixel arrays (kept) + baked MLX image ----------------------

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


def bake_image(img: Sprite, brightness: int = 100,
               alpha_threshold: int = 128) -> Sprite:
    """Write the visible pixels of a sprite into an MLX image.

    Transparency is all-or-nothing: a pixel is drawn or skipped.
    brightness < 100 darkens the sprite (good for a background).
    """

    mlx_image = new_image(img["w"], img["h"])
    rows: List[List[Span]] = []
    for pixel_row in img["pixels"]:
        spans: List[Span] = []
        start: Optional[int] = None
        chunk = bytearray()
        for x, (r, g, b, a) in enumerate(pixel_row):
            if a >= alpha_threshold:
                if start is None:
                    start, chunk = x, bytearray()
                chunk += mlx_image.pack((r * brightness // 100,
                                    g * brightness // 100,
                                    b * brightness // 100))

            elif start is not None:
                spans.append((start, bytes(chunk)))
                start = None
        if start is not None:
            spans.append((start, bytes(chunk)))
        rows.append(spans)
    mlx_image.write_spans(rows)
    old = img.get("surface")
    if old is not None:
        old.destroy()
    img["surface"] = mlx_image
    return img


def draw_image(dst: MlxImage, img: Sprite, x: int, y: int) -> None:
    """Draw a baked sprite into an image."""
    blit(dst, img["surface"], x, y)


def release_sprite(img: Sprite) -> None:
    """Destroy the MLX image of a baked sprite."""
    surface = img.pop("surface", None)
    if surface is not None:
        surface.destroy()


def rounded_rect_image(width: int, height: int, color: Color,
                       radius: int = 20) -> MlxImage:
    """Render a rounded rectangle into a new image, row by row."""
    image = new_image(width, height)
    px = image.pack(color)
    radius = min(radius, width // 2, height // 2)
    rows: List[List[Span]] = []
    for i in range(height):
        if i < radius:
            dy = radius - (i + 0.5)
        elif i >= height - radius:
            dy = (i + 0.5) - (height - radius)
        else:
            dy = 0.0
        inset = 0
        if dy > 0:
            inset = round(radius - math.sqrt(radius * radius - dy * dy))
        rows.append([(inset, px * (width - 2 * inset))])
    image.write_spans(rows)
    return image
