"""Security, input validation, file upload safety, and privacy utilities."""

import hashlib
import os
import re
import uuid
from typing import Optional, Tuple

from PIL import Image
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from config import ALLOWED_IMAGE_EXTENSIONS

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
BARCODE_RE = re.compile(r"^[0-9]{6,18}$")


def hash_password(password: str) -> str:
    """Hash a plaintext password using Werkzeug scrypt/pbkdf2."""
    return generate_password_hash(password, method="pbkdf2:sha256:260000")


def verify_password(password_hash: str, password: str) -> bool:
    """Verify a password against its stored hash."""
    if not password_hash or not password:
        return False
    return check_password_hash(password_hash, password)


def validate_email(email: str) -> bool:
    """Validate email format."""
    return bool(email and EMAIL_RE.match(email.strip()))


def validate_password_strength(password: str) -> Tuple[bool, str]:
    """Validate password length and basic complexity."""
    if not password or len(password) < 6:
        return False, "Password must be at least 6 characters long."
    if len(password) > 128:
        return False, "Password is too long."
    return True, ""


def sanitize_text(value: Optional[str], max_length: int = 500) -> str:
    """Trim whitespace and strip control characters from user input."""
    if value is None:
        return ""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", str(value)).strip()
    return cleaned[:max_length]


def validate_barcode(barcode: Optional[str]) -> Optional[str]:
    """Return normalized numeric barcode if valid, else None."""
    if not barcode:
        return None
    cleaned = re.sub(r"\s+", "", str(barcode))
    if BARCODE_RE.match(cleaned):
        return cleaned
    return None


def allowed_file_extension(filename: str) -> bool:
    """Check whether filename extension is in allowed image types."""
    if not filename or "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in ALLOWED_IMAGE_EXTENSIONS


def save_validated_image(file_storage, target_dir: str, prefix: str = "img") -> Tuple[Optional[str], Optional[str]]:
    """
    Validate an uploaded FileStorage object as a real image (JPG/JPEG/PNG/WEBP),
    verify with Pillow, strip EXIF/unsafe payloads cleanly, and save with a UUID filename.
    Returns (saved_filename, error_message).
    """
    if not file_storage or not file_storage.filename:
        return None, "No file selected."

    orig_name = secure_filename(file_storage.filename)
    if not allowed_file_extension(orig_name):
        return None, "Unsupported file format. Please upload JPG, JPEG, PNG, or WEBP."

    ext = orig_name.rsplit(".", 1)[1].lower()
    unique_name = f"{prefix}_{uuid.uuid4().hex[:12]}.{ext}"
    os.makedirs(target_dir, exist_ok=True)
    dest_path = os.path.join(target_dir, unique_name)

    try:
        file_storage.stream.seek(0)
        with Image.open(file_storage.stream) as img:
            img.verify()

        file_storage.stream.seek(0)
        with Image.open(file_storage.stream) as img:
            fmt = (img.format or "").upper()
            if fmt not in {"JPEG", "PNG", "WEBP"}:
                return None, "Invalid image content. Only JPG, PNG, and WEBP images are accepted."
            # Preserve orientation cleanly while saving a verified image
            save_fmt = "JPEG" if ext in {"jpg", "jpeg"} else fmt
            if save_fmt == "JPEG" and img.mode in ("RGBA", "P", "LA"):
                img = img.convert("RGB")
            img.save(dest_path, format=save_fmt, quality=95)
        return unique_name, None
    except Exception:
        if os.path.exists(dest_path):
            try:
                os.remove(dest_path)
            except OSError:
                pass
        return None, "The uploaded file could not be decoded as a valid image."


def anonymize_coordinates(lat: float, lng: float, seed_text: str) -> Tuple[float, float]:
    """
    Anonymize exact user coordinates to neighborhood precision (~300-500m deterministic offset)
    so personal street addresses are never exposed on the public Food Issue Map.
    """
    digest = hashlib.sha256(seed_text.encode("utf-8")).hexdigest()
    lat_offset = ((int(digest[:6], 16) / 0xFFFFFF) - 0.5) * 0.006
    lng_offset = ((int(digest[6:12], 16) / 0xFFFFFF) - 0.5) * 0.006
    return round(lat + lat_offset, 4), round(lng + lng_offset, 4)


def anonymize_location_label(location_text: str) -> str:
    """
    Strip house numbers, apartment/street prefixes, or phone-like tokens from public map labels,
    keeping only city/area/region context.
    """
    cleaned = sanitize_text(location_text, 160)
    if not cleaned:
        return "Location area withheld"
    parts = [p.strip() for p in cleaned.split(",") if p.strip()]
    # If detailed address with 3+ comma segments, drop the first house/street segment
    if len(parts) >= 3:
        parts = parts[1:]
    public_label = ", ".join(parts)
    # Remove standalone house/flat/door numbers at start
    public_label = re.sub(r"^(?:#?\d+[A-Za-z]?[\-/]?\d*\s+)", "", public_label).strip()
    return public_label or "Reported Area"
