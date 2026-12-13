"""OpenCV + Pillow image preprocessing pipeline for food packet OCR."""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ImageOps


@dataclass
class PreprocessedImage:
    """Container holding preprocessed variants and image quality metrics."""

    original_path: str
    enhanced_bgr: np.ndarray
    gray_sharpened: np.ndarray
    adaptive_binary: np.ndarray
    text_regions: List[Tuple[int, int, int, int]] = field(default_factory=list)
    table_regions: List[Tuple[int, int, int, int]] = field(default_factory=list)
    blur_score: float = 0.0
    is_blurry: bool = False
    skew_angle: float = 0.0
    width: int = 0
    height: int = 0
    diet_symbol_hint: Optional[str] = None
    quality_notes: List[str] = field(default_factory=list)


def load_exif_corrected_bgr(image_path: str) -> np.ndarray:
    """Load an image via Pillow with EXIF orientation applied and return OpenCV BGR array."""
    with Image.open(image_path) as pil_img:
        pil_img = ImageOps.exif_transpose(pil_img)
        if pil_img.mode != "RGB":
            pil_img = pil_img.convert("RGB")
        rgb = np.array(pil_img)
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)


def resize_for_ocr(img: np.ndarray, min_width: int = 1200, max_width: int = 2400) -> np.ndarray:
    """Scale small label images up for small-text legibility and cap oversized images."""
    h, w = img.shape[:2]
    if w == 0 or h == 0:
        return img
    if w < min_width:
        scale = min(2.5, min_width / float(w))
        return cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_CUBIC)
    if w > max_width:
        scale = max_width / float(w)
        return cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    return img


def compute_blur_score(gray: np.ndarray) -> float:
    """Compute Laplacian variance sharpness score."""
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def estimate_and_correct_skew(bgr: np.ndarray) -> Tuple[np.ndarray, float]:
    """Detect small text-line skew angle (-15 to +15 deg) and deskew cleanly."""
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    inv = cv2.bitwise_not(gray)
    thresh = cv2.threshold(inv, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1]
    coords = np.column_stack(np.where(thresh > 0))
    if len(coords) < 200:
        return bgr, 0.0

    # Sample coordinates for speed on large images
    if len(coords) > 25000:
        step = len(coords) // 25000
        coords = coords[::step]

    angle = cv2.minAreaRect(coords)[-1]
    if angle < -45:
        angle = -(90 + angle)
    elif angle > 45:
        angle = 90 - angle
    else:
        angle = -angle

    if abs(angle) < 0.7 or abs(angle) > 15.0:
        return bgr, 0.0

    h, w = bgr.shape[:2]
    center = (w // 2, h // 2)
    rot_mat = cv2.getRotationMatrix2D(center, angle, 1.0)
    rotated = cv2.warpAffine(
        bgr, rot_mat, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE
    )
    return rotated, round(float(angle), 2)


def enhance_contrast_and_denoise(bgr: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Remove surface noise on packet photos, apply CLAHE contrast enhancement,
    sharpen small printed text, and compute adaptive binary mask.
    """
    denoised = cv2.bilateralFilter(bgr, d=7, sigmaColor=45, sigmaSpace=45)

    lab = cv2.cvtColor(denoised, cv2.COLOR_BGR2LAB)
    l_ch, a_ch, b_ch = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8))
    l_enhanced = clahe.apply(l_ch)
    enhanced_bgr = cv2.cvtColor(cv2.merge((l_enhanced, a_ch, b_ch)), cv2.COLOR_LAB2BGR)

    gray = cv2.cvtColor(enhanced_bgr, cv2.COLOR_BGR2GRAY)
    # Unsharp mask for crisp small nutrition/ingredient typography
    gaussian = cv2.GaussianBlur(gray, (0, 0), sigmaX=1.4)
    gray_sharpened = cv2.addWeighted(gray, 1.45, gaussian, -0.45, 0)

    adaptive_binary = cv2.adaptiveThreshold(
        gray_sharpened,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        31,
        11,
    )
    return enhanced_bgr, gray_sharpened, adaptive_binary


def detect_text_and_table_regions(gray: np.ndarray) -> Tuple[List[Tuple[int, int, int, int]], List[Tuple[int, int, int, int]]]:
    """
    Detect candidate text blocks and rectangular nutrition-table regions
    using morphological dilation and line intersections.
    """
    h, w = gray.shape[:2]
    inv = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 25, 10
    )

    # 1. Detect boxed nutrition tables via horizontal + vertical line extraction
    horiz_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (max(25, w // 18), 1))
    vert_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(25, h // 18)))
    horiz = cv2.morphologyEx(inv, cv2.MORPH_OPEN, horiz_kernel, iterations=1)
    vert = cv2.morphologyEx(inv, cv2.MORPH_OPEN, vert_kernel, iterations=1)
    grid = cv2.add(horiz, vert)
    grid = cv2.dilate(grid, cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7)), iterations=2)

    table_boxes: List[Tuple[int, int, int, int]] = []
    contours, _ = cv2.findContours(grid, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    min_table_area = (w * h) * 0.03
    for cnt in contours:
        x, y, bw, bh = cv2.boundingRect(cnt)
        if bw * bh >= min_table_area and bw > 120 and bh > 100:
            pad = 12
            table_boxes.append(
                (max(0, x - pad), max(0, y - pad), min(w - x + pad, bw + 2 * pad), min(h - y + pad, bh + 2 * pad))
            )

    # 2. General text region detection using horizontal text-line dilation
    text_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (22, 5))
    dilated = cv2.dilate(inv, text_kernel, iterations=2)
    t_contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    text_boxes: List[Tuple[int, int, int, int]] = []
    for cnt in t_contours:
        x, y, bw, bh = cv2.boundingRect(cnt)
        if bw >= 50 and bh >= 16 and (bw * bh) >= 1200:
            text_boxes.append((x, y, bw, bh))

    text_boxes.sort(key=lambda b: (b[1], b[0]))
    table_boxes.sort(key=lambda b: b[2] * b[3], reverse=True)
    return text_boxes[:40], table_boxes[:4]


def remove_table_grid_lines(gray: np.ndarray) -> np.ndarray:
    """Remove dark horizontal/vertical table borders so Tesseract reads boxed cells cleanly."""
    h, w = gray.shape[:2]
    inv = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 25, 10
    )
    h_len = max(30, w // 6)
    v_len = max(30, h // 6)
    horiz = cv2.morphologyEx(inv, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (h_len, 1)))
    vert = cv2.morphologyEx(inv, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, v_len)))
    lines_mask = cv2.dilate(cv2.add(horiz, vert), cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3)), iterations=1)
    cleaned = gray.copy()
    cleaned[lines_mask > 0] = 255
    return cleaned


def detect_diet_symbol_hint(bgr: np.ndarray) -> Optional[str]:
    """
    Attempt visual detection of Indian FSSAI Veg (green square+dot) or Non-Veg (brown/red square+triangle) symbol.
    Returns 'Vegetarian', 'Non-Vegetarian', or None if not clearly detected.
    """
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    h_img, w_img = bgr.shape[:2]
    total_area = h_img * w_img

    # Green mask for vegetarian mark
    green_mask = cv2.inRange(hsv, np.array([38, 65, 55]), np.array([86, 255, 255]))
    # Brown/Red mask for non-veg mark
    red1 = cv2.inRange(hsv, np.array([0, 75, 55]), np.array([15, 255, 240]))
    red2 = cv2.inRange(hsv, np.array([165, 75, 55]), np.array([180, 255, 240]))
    brown_red_mask = cv2.bitwise_or(red1, red2)

    def _has_square_badge(mask: np.ndarray) -> bool:
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area < max(180, total_area * 0.00015) or area > total_area * 0.03:
                continue
            x, y, bw, bh = cv2.boundingRect(cnt)
            aspect = bw / float(max(bh, 1))
            if 0.78 <= aspect <= 1.28:
                peri = cv2.arcLength(cnt, True)
                approx = cv2.approxPolyDP(cnt, 0.05 * peri, True)
                if 4 <= len(approx) <= 8:
                    return True
        return False

    veg_found = _has_square_badge(green_mask)
    nonveg_found = _has_square_badge(brown_red_mask)
    if veg_found and not nonveg_found:
        return "Vegetarian"
    if nonveg_found and not veg_found:
        return "Non-Vegetarian"
    return None


def preprocess_image(image_path: str) -> PreprocessedImage:
    """Run full OpenCV + Pillow preprocessing pipeline on an uploaded food packet image."""
    raw_bgr = load_exif_corrected_bgr(image_path)
    raw_gray = cv2.cvtColor(raw_bgr, cv2.COLOR_BGR2GRAY)
    blur_score = compute_blur_score(raw_gray)

    resized_bgr = resize_for_ocr(raw_bgr)
    deskewed_bgr, skew_angle = estimate_and_correct_skew(resized_bgr)
    enhanced_bgr, gray_sharpened, adaptive_binary = enhance_contrast_and_denoise(deskewed_bgr)
    text_regions, table_regions = detect_text_and_table_regions(gray_sharpened)
    diet_hint = detect_diet_symbol_hint(deskewed_bgr)

    # Low Laplacian variance indicates blur/motion smear
    is_blurry = blur_score < 55.0
    notes: List[str] = []
    if is_blurry:
        notes.append(f"Image sharpness is low (blur score {blur_score:.1f}).")
    if abs(skew_angle) >= 0.7:
        notes.append(f"Corrected tilt of {skew_angle} degrees.")
    if table_regions:
        notes.append(f"Detected {len(table_regions)} structured table region(s).")

    h, w = enhanced_bgr.shape[:2]
    return PreprocessedImage(
        original_path=image_path,
        enhanced_bgr=enhanced_bgr,
        gray_sharpened=gray_sharpened,
        adaptive_binary=adaptive_binary,
        text_regions=text_regions,
        table_regions=table_regions,
        blur_score=round(blur_score, 2),
        is_blurry=is_blurry,
        skew_angle=skew_angle,
        width=w,
        height=h,
        diet_symbol_hint=diet_hint,
        quality_notes=notes,
    )
