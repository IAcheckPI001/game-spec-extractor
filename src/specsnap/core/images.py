"""Nhận dạng định dạng ảnh bằng magic bytes (không tin Content-Type — ARCHITECTURE §6)."""

_HEIF_BRANDS = {b"heic", b"heix", b"hevc", b"hevx", b"mif1", b"msf1", b"heim", b"heis"}


def detect_image(data: bytes) -> tuple[str, str] | None:
    """Trả (content_type, đuôi file) hoặc None nếu không phải JPEG/PNG/WebP/HEIC."""
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg", "jpg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png", "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp", "webp"
    if data[4:8] == b"ftyp" and data[8:12] in _HEIF_BRANDS:
        return "image/heic", "heic"
    return None
