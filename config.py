"""Application configuration for FoodShield AI."""

import os
import secrets

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
UPLOAD_DIR = os.path.join(BASE_DIR, "static", "uploads")
SCAN_UPLOAD_DIR = os.path.join(UPLOAD_DIR, "scans")
DB_PATH = os.path.join(DATA_DIR, "foodshield.db")

ALLOWED_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB max request

# Tesseract binary path on Windows (fallback to PATH)
DEFAULT_TESSERACT_PATHS = [
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
]


def get_secret_key() -> str:
    """Return persistent secret key from env or local secret file."""
    env_key = os.environ.get("FOODSHIELD_SECRET_KEY")
    if env_key:
        return env_key
    os.makedirs(DATA_DIR, exist_ok=True)
    key_file = os.path.join(DATA_DIR, ".secret_key")
    if os.path.exists(key_file):
        with open(key_file, "r", encoding="utf-8") as fh:
            key = fh.read().strip()
            if key:
                return key
    key = secrets.token_hex(32)
    with open(key_file, "w", encoding="utf-8") as fh:
        fh.write(key)
    return key


def ensure_directories() -> None:
    """Ensure required runtime data and upload directories exist."""
    for path in (DATA_DIR, UPLOAD_DIR, SCAN_UPLOAD_DIR):
        os.makedirs(path, exist_ok=True)
