"""Local pixel work: source-matched sizes, hard masks, and transparency previews."""

from io import BytesIO
import math
from typing import Optional, Tuple

from PIL import Image, ImageChops, ImageDraw, ImageFilter

# Approximate megapixels of each model resolution tier.
_TIER_PIXELS = {"1K": 1024**2, "2K": 2048**2, "4K": 4096**2, "8K": 8192**2}


def image_size(data: bytes) -> Tuple[int, int]:
    with Image.open(BytesIO(data)) as img:
        return img.size


def resolution_for(width: int, height: int) -> str:
    """The resolution tier whose pixel count is closest to this size."""
    pixels = max(width * height, 1)
    return min(_TIER_PIXELS, key=lambda tier: abs(math.log(pixels / _TIER_PIXELS[tier])))


def _png(img: Image.Image) -> bytes:
    out = BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()


def resize_if_same_shape(data: bytes, size: Tuple[int, int]) -> Optional[bytes]:
    """Resample to `size` when the aspect ratio already matches to within 1.5%, else None."""
    with Image.open(BytesIO(data)) as img:
        if abs((img.width / img.height) / (size[0] / size[1]) - 1) > 0.015:
            return None
        return _png(img.resize(size, Image.LANCZOS))


def _binary(img: Image.Image) -> Image.Image:
    return img.convert("L").point(lambda p: 255 if p >= 128 else 0)


def build_mask(
    silhouette: bytes, size: Tuple[int, int], *, grow_px: int = 0, inverse: bool = False
) -> bytes:
    """Turn a rough black-and-white silhouette into a binary PNG mask at `size`.

    grow_px widens the selected object (at most 127 px). inverse selects everything else.
    """
    with Image.open(BytesIO(silhouette)) as img:
        mask = _binary(img.convert("L").resize(size, Image.BILINEAR))
    grow = max(0, min(int(grow_px), 127))
    if grow:
        # One axis at a time: a 2D box average of a single pixel would round down to zero.
        for radius in ((grow, 0), (0, grow)):
            mask = mask.filter(ImageFilter.BoxBlur(radius)).point(lambda p: 255 if p else 0)
    low, high = mask.getextrema()
    if low == high:
        raise ValueError(
            "The mask came out empty or covering the whole image. Name the target more precisely."
        )
    if inverse:
        mask = ImageChops.invert(mask)
    return _png(mask)


def composite_masked(base: bytes, edited: bytes, mask: bytes) -> bytes:
    """PNG with `edited` where the mask is white and the exact base pixels everywhere else."""
    with Image.open(BytesIO(base)) as b, Image.open(BytesIO(edited)) as e:
        mode = "RGBA" if "A" in b.getbands() or "A" in e.getbands() else "RGB"
        if mode == "RGB" and "transparency" in b.info:
            mode = "RGBA"
        base_img = b.convert(mode)
        edited_img = e.convert(mode).resize(base_img.size, Image.LANCZOS)
        with Image.open(BytesIO(mask)) as m:
            hard = _binary(m.convert("L").resize(base_img.size, Image.NEAREST))
        return _png(Image.composite(edited_img, base_img, hard))


def has_alpha(img: Image.Image) -> bool:
    return "A" in img.getbands() or "transparency" in img.info


def transparent_percent(img: Image.Image) -> float:
    """Share of fully transparent pixels, 0-100."""
    if not has_alpha(img):
        return 0.0
    histogram = img.convert("RGBA").getchannel("A").histogram()
    return round(100.0 * histogram[0] / (img.width * img.height), 1)


def preview_jpeg(data: bytes, size: int) -> bytes:
    """JPEG preview no larger than size x size; transparency shows as a checkerboard."""
    with Image.open(BytesIO(data)) as source:
        img = source.convert("RGBA")
    img.thumbnail((size, size), Image.LANCZOS)
    board = Image.new("RGBA", img.size, (255, 255, 255, 255))
    draw = ImageDraw.Draw(board)
    square = max(6, max(img.size) // 32)
    for y in range(0, img.height, square):
        for x in range((y // square % 2) * square, img.width, square * 2):
            draw.rectangle([x, y, x + square - 1, y + square - 1], fill=(200, 200, 200, 255))
    board.alpha_composite(img)
    out = BytesIO()
    board.convert("RGB").save(out, format="JPEG", quality=85)
    return out.getvalue()
