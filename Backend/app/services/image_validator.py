from fastapi import HTTPException, UploadFile, status

ALLOWED_MIME_TYPES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/webp",
}


def _has_valid_magic_bytes(data: bytes) -> bool:
    if len(data) < 12:
        return False
    is_jpeg = data.startswith(b"\xff\xd8\xff")
    is_png = data.startswith(b"\x89PNG\r\n\x1a\n")
    is_webp = data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    return is_jpeg or is_png or is_webp


async def validate_and_read_image(upload: UploadFile, max_bytes: int) -> bytes:
    """
    Validate image MIME type, size limit, and binary signature in memory.
    Does not persist uploaded photos or log sensitive client paths.
    """
    content_type = (upload.content_type or "").lower().split(";")[0].strip()
    if content_type and content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Unsupported image format. Please upload a JPEG, PNG, or WebP image.",
        )

    # Read 1 byte past max_bytes so oversized payloads fail fast without buffering unbounded data
    data = await upload.read(max_bytes + 1)
    if not data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded image file is empty.",
        )

    if len(data) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Image exceeds the maximum allowed upload size.",
        )

    if not _has_valid_magic_bytes(data):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or corrupted image file. Only JPEG, PNG, and WebP images are supported.",
        )

    return data
