"""Small JPEG previews for uploaded photos, so folders load fast on phones."""
from io import BytesIO

THUMB_SIDE = 480
IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/heic"}


def make_thumb(blob: bytes) -> bytes | None:
    """Return a JPEG thumbnail, or None if the image can't be read (e.g. HEIC without a decoder)."""
    try:
        from PIL import Image, ImageOps
        img = Image.open(BytesIO(blob))
        img = ImageOps.exif_transpose(img)  # phone photos come rotated by EXIF
        img.thumbnail((THUMB_SIDE, THUMB_SIDE))
        if img.mode not in ("RGB", "L"):
            img = img.convert("RGB")
        out = BytesIO()
        img.save(out, "JPEG", quality=78, optimize=True)
        return out.getvalue()
    except Exception:  # noqa: BLE001
        return None
