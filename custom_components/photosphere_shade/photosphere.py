"""Load a local photosphere and stamp a sun marker (uses Pillow, already in HA)."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from .sphere import uv_to_pixel

_ALLOWED_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}
_DEBUG_MAX_WIDTH = 2048


def resolve_under_roots(raw: str, roots: list[Path]) -> Path:
    """Resolve ``raw`` (absolute or relative to the first root) and require it under a root."""
    text = (raw or "").strip()
    if not text:
        raise ValueError("empty photosphere path")
    path = Path(text).expanduser()
    if not path.is_absolute():
        path = (roots[0] / path).resolve()
    else:
        path = path.resolve()
    resolved_roots = [r.resolve() for r in roots if r]
    if not any(_is_under(path, root) for root in resolved_roots):
        raise ValueError("photosphere path is outside config/media")
    if path.suffix.lower() not in _ALLOWED_SUFFIXES:
        raise ValueError(f"unsupported image type: {path.suffix}")
    if not path.is_file():
        raise ValueError(f"photosphere not found: {path}")
    return path


def _is_under(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def image_size(path: Path) -> tuple[int, int]:
    from PIL import Image

    with Image.open(path) as im:
        return im.size


def render_debug_jpeg(
    path: Path,
    u: float,
    v: float,
    max_width: int = _DEBUG_MAX_WIDTH,
) -> bytes:
    """Downscale if needed and draw a sun reticle at (u, v)."""
    from PIL import Image, ImageDraw

    with Image.open(path) as src:
        im = src.convert("RGB")
    orig_w, orig_h = im.size
    if orig_w > max_width and orig_w > 0:
        ratio = max_width / orig_w
        im = im.resize((max_width, max(1, int(orig_h * ratio))))
    w, h = im.size
    x, y = uv_to_pixel(u, v, w, h)
    r = max(8, min(w, h) // 80)
    draw = ImageDraw.Draw(im)
    yellow = (255, 210, 0)
    draw.ellipse((x - r, y - r, x + r, y + r), outline=yellow, width=max(3, r // 5))
    draw.line((x - 2 * r, y, x + 2 * r, y), fill=yellow, width=2)
    draw.line((x, y - 2 * r, x, y + 2 * r), fill=yellow, width=2)
    buf = BytesIO()
    im.save(buf, format="JPEG", quality=85)
    return buf.getvalue()
