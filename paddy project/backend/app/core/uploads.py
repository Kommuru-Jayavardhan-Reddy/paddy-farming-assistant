"""
Paddy Farming Assistant - Upload Validation Utilities
Centralizes image upload checks across inference, explainability, OCR GPS,
and advisory routes to enforce size caps, allowed extensions, and decoding.
"""

import io
import logging
from pathlib import Path
from typing import Tuple

from fastapi import HTTPException, UploadFile, status
from PIL import Image

from app import config
from app.exceptions import (
    CorruptedImageError,
    EmptyFileError,
    FileTooLargeError,
    UnsupportedFormatError,
)

logger = logging.getLogger(__name__)


async def read_and_validate_uploaded_image(
    upload_file: UploadFile,
    *,
    route_label: str = "Upload",
    verify_image: bool = True,
) -> bytes:
    """
    Validates filename, extension, size cap (config.MAX_UPLOAD_SIZE_BYTES),
    non-empty payload, and optional Pillow image integrity before returning bytes.
    """
    if upload_file is None or not upload_file.filename:
        logger.warning("%s rejected: No image file provided.", route_label)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing uploaded image. Please provide a valid paddy leaf image file.",
        )

    filename = upload_file.filename
    ext = Path(filename).suffix.lower()
    if ext not in config.ALLOWED_IMAGE_EXTENSIONS:
        logger.warning("%s rejected: Unsupported extension '%s'", route_label, ext)
        raise UnsupportedFormatError(
            f"Unsupported file format '{ext}'. Allowed image extensions are: {', '.join(config.ALLOWED_IMAGE_EXTENSIONS)}"
        )

    content = await upload_file.read(config.MAX_UPLOAD_SIZE_BYTES + 1)

    if len(content) == 0:
        logger.warning("%s rejected: Empty file uploaded ('%s')", route_label, filename)
        raise EmptyFileError("Uploaded image file is empty (0 bytes).")

    if len(content) > config.MAX_UPLOAD_SIZE_BYTES:
        logger.warning(
            "%s rejected: File size (%d bytes) exceeds %d MB limit",
            route_label,
            len(content),
            config.MAX_UPLOAD_SIZE_MB,
        )
        raise FileTooLargeError(
            f"Uploaded file exceeds the maximum allowed size of {config.MAX_UPLOAD_SIZE_MB}MB."
        )

    if verify_image:
        try:
            with Image.open(io.BytesIO(content)) as img_check:
                img_check.verify()
        except Exception as err:
            logger.warning("%s rejected: Corrupted image file '%s': %s", route_label, filename, err)
            raise CorruptedImageError("Uploaded file is corrupted or not a valid image format.") from err

    return content
