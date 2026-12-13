"""Primary PaddleOCR + Fallback Tesseract OCR engine for FoodShield AI."""

import os
import re
import threading
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
import pytesseract

from config import DATA_DIR, DEFAULT_TESSERACT_PATHS
from ocr.preprocessor import PreprocessedImage, preprocess_image, remove_table_grid_lines

# Configure Tesseract executable path if not already on PATH
for _candidate in DEFAULT_TESSERACT_PATHS:
    if os.path.exists(_candidate):
        pytesseract.pytesseract.tesseract_cmd = _candidate
        break

_PADDLE_LOCK = threading.Lock()
_PADDLE_INSTANCE = None
_PADDLE_INIT_FAILED = False
_PADDLE_ERROR_MSG = ""


@dataclass
class OCRLine:
    """Single recognized text line with confidence and vertical coordinate."""

    text: str
    confidence: float
    bbox: List[List[float]] = field(default_factory=list)
    engine: str = "tesseract"
    source_role: str = "packet"
    y_center: float = 0.0
    x_left: float = 0.0


@dataclass
class OCRImageResult:
    """OCR result for one uploaded image."""

    image_path: str
    role: str
    lines: List[OCRLine]
    full_text: str
    avg_confidence: float
    engine_used: str
    is_blurry: bool
    blur_score: float
    diet_symbol_hint: Optional[str] = None
    quality_notes: List[str] = field(default_factory=list)
    error: Optional[str] = None


def _get_paddle_ocr():
    """Lazily initialize PaddleOCR singleton, supporting both 2.x and 3.x APIs."""
    global _PADDLE_INSTANCE, _PADDLE_INIT_FAILED, _PADDLE_ERROR_MSG
    if _PADDLE_INSTANCE is not None:
        return _PADDLE_INSTANCE
    if _PADDLE_INIT_FAILED:
        return None

    with _PADDLE_LOCK:
        if _PADDLE_INSTANCE is not None:
            return _PADDLE_INSTANCE
        if _PADDLE_INIT_FAILED:
            return None
        try:
            # Keep PaddleX cache inside project DATA_DIR and skip slow online source check
            paddlex_dir = os.path.join(DATA_DIR, "paddlex_cache")
            os.makedirs(paddlex_dir, exist_ok=True)
            os.environ.setdefault("PADDLE_PDX_CACHE_HOME", paddlex_dir)
            os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
            from paddleocr import PaddleOCR  # type: ignore

            # Try PaddleOCR 3.x constructor first, then 2.x fallback
            try:
                _PADDLE_INSTANCE = PaddleOCR(
                    use_doc_orientation_classify=False,
                    use_doc_unwarping=False,
                    use_textline_orientation=True,
                    lang="en",
                )
            except TypeError:
                _PADDLE_INSTANCE = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
            return _PADDLE_INSTANCE
        except Exception as exc:
            _PADDLE_INIT_FAILED = True
            _PADDLE_ERROR_MSG = str(exc)
            return None


def _correct_coarse_orientation(bgr: np.ndarray, gray: np.ndarray) -> Tuple[np.ndarray, np.ndarray, int]:
    """Use Tesseract OSD when reliable to fix 90/180/270 degree rotated photos."""
    try:
        osd = pytesseract.image_to_osd(gray, output_type=pytesseract.Output.DICT)
        rotate = int(osd.get("rotate", 0) or 0)
        conf = float(osd.get("orientation_conf", 0) or 0)
        if conf >= 2.0 and rotate in (90, 180, 270):
            if rotate == 90:
                return (
                    cv2.rotate(bgr, cv2.ROTATE_90_CLOCKWISE),
                    cv2.rotate(gray, cv2.ROTATE_90_CLOCKWISE),
                    90,
                )
            if rotate == 180:
                return (
                    cv2.rotate(bgr, cv2.ROTATE_180),
                    cv2.rotate(gray, cv2.ROTATE_180),
                    180,
                )
            if rotate == 270:
                return (
                    cv2.rotate(bgr, cv2.ROTATE_90_COUNTERCLOCKWISE),
                    cv2.rotate(gray, cv2.ROTATE_90_COUNTERCLOCKWISE),
                    270,
                )
    except Exception:
        pass
    return bgr, gray, 0


def _run_paddle_on_array(ocr_model, bgr: np.ndarray, role: str) -> List[OCRLine]:
    """Run PaddleOCR (supporting both v3 predict() and v2 ocr() output formats)."""
    lines: List[OCRLine] = []
    if hasattr(ocr_model, "predict"):
        results = ocr_model.predict(bgr)
        for res in results or []:
            # PaddleX/PaddleOCR 3.x result dict or object
            data = res if isinstance(res, dict) else getattr(res, "res", None) or {}
            if not data and hasattr(res, "json"):
                try:
                    data = res.json.get("res", {})
                except Exception:
                    data = {}
            texts = data.get("rec_texts") or []
            scores = data.get("rec_scores") or []
            polys = data.get("dt_polys") or data.get("rec_polys") or []
            for idx, txt in enumerate(texts):
                cleaned = str(txt).strip()
                if not cleaned:
                    continue
                score = float(scores[idx]) if idx < len(scores) else 0.85
                poly = polys[idx].tolist() if idx < len(polys) and hasattr(polys[idx], "tolist") else (polys[idx] if idx < len(polys) else [])
                y_center = float(np.mean([p[1] for p in poly])) if poly else float(idx * 20)
                x_left = float(min(p[0] for p in poly)) if poly else 0.0
                lines.append(
                    OCRLine(
                        text=cleaned,
                        confidence=round(score, 4),
                        bbox=poly,
                        engine="PaddleOCR",
                        source_role=role,
                        y_center=y_center,
                        x_left=x_left,
                    )
                )
        if lines:
            return lines

    # PaddleOCR 2.x fallback
    raw = ocr_model.ocr(bgr, cls=True)
    for page in raw or []:
        if not page:
            continue
        for item in page:
            if not item or len(item) < 2:
                continue
            poly = item[0]
            txt, score = item[1][0], float(item[1][1])
            cleaned = str(txt).strip()
            if not cleaned:
                continue
            y_center = float(np.mean([p[1] for p in poly])) if poly else 0.0
            x_left = float(min(p[0] for p in poly)) if poly else 0.0
            lines.append(
                OCRLine(
                    text=cleaned,
                    confidence=round(score, 4),
                    bbox=poly,
                    engine="PaddleOCR",
                    source_role=role,
                    y_center=y_center,
                    x_left=x_left,
                )
            )
    return lines


def _run_tesseract_on_array(gray_or_bin: np.ndarray, role: str, psm: int = 6) -> List[OCRLine]:
    """Run Tesseract OCR and group recognized words into ordered lines with confidences."""
    config = f"--oem 3 --psm {psm}"
    data = pytesseract.image_to_data(
        gray_or_bin, config=config, output_type=pytesseract.Output.DICT
    )
    grouped: Dict[Tuple[int, int, int], List[Tuple[str, float, int, int, int, int]]] = {}
    n = len(data.get("text", []))
    for i in range(n):
        txt = (data["text"][i] or "").strip()
        try:
            conf = float(data["conf"][i])
        except (ValueError, TypeError):
            conf = -1.0
        if not txt or conf < 10:
            continue
        key = (
            int(data["block_num"][i]),
            int(data["par_num"][i]),
            int(data["line_num"][i]),
        )
        grouped.setdefault(key, []).append(
            (
                txt,
                conf / 100.0,
                int(data["left"][i]),
                int(data["top"][i]),
                int(data["width"][i]),
                int(data["height"][i]),
            )
        )

    lines: List[OCRLine] = []
    for _, words in grouped.items():
        words.sort(key=lambda w: w[2])
        line_text = " ".join(w[0] for w in words).strip()
        if not line_text:
            continue
        avg_conf = sum(w[1] for w in words) / len(words)
        x0 = min(w[2] for w in words)
        y0 = min(w[3] for w in words)
        x1 = max(w[2] + w[4] for w in words)
        y1 = max(w[3] + w[5] for w in words)
        bbox = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
        lines.append(
            OCRLine(
                text=line_text,
                confidence=round(avg_conf, 4),
                bbox=bbox,
                engine="Tesseract",
                source_role=role,
                y_center=(y0 + y1) / 2.0,
                x_left=float(x0),
            )
        )
    return lines


def _group_lines_reading_order(lines: List[OCRLine]) -> List[OCRLine]:
    """Sort OCR lines top-to-bottom, merging tokens on the same visual row."""
    if not lines:
        return []
    sorted_lines = sorted(lines, key=lambda l: (round(l.y_center / 14.0), l.x_left))
    return sorted_lines


def _merge_row_tokens(lines: List[OCRLine]) -> str:
    """
    Join OCR tokens that share the same horizontal row (e.g., nutrition label name + value)
    into clean single-line strings for accurate table parsing.
    """
    if not lines:
        return ""
    ordered = sorted(lines, key=lambda l: (l.y_center, l.x_left))
    rows: List[List[OCRLine]] = []
    for ln in ordered:
        if not rows or abs(ln.y_center - rows[-1][0].y_center) > 16.0:
            rows.append([ln])
        else:
            rows[-1].append(ln)

    output_lines: List[str] = []
    for row in rows:
        row.sort(key=lambda l: l.x_left)
        joined = "  ".join(l.text for l in row)
        joined = re.sub(r"\s{3,}", "  ", joined).strip()
        if joined:
            output_lines.append(joined)
    return "\n".join(output_lines)


def run_ocr_on_image(image_path: str, role: str = "packet") -> OCRImageResult:
    """
    Preprocess an uploaded packet image with OpenCV + Pillow, run PaddleOCR primary
    (with Tesseract fallback and supplemental table-region extraction), and return structured OCR lines.
    """
    prep: PreprocessedImage = preprocess_image(image_path)
    bgr = prep.enhanced_bgr
    gray = prep.gray_sharpened
    notes = list(prep.quality_notes)

    bgr, gray, osd_rot = _correct_coarse_orientation(bgr, gray)
    if osd_rot:
        notes.append(f"Auto-rotated image by {osd_rot} degrees.")

    lines: List[OCRLine] = []
    engine_used = "None"

    # 1. Try PaddleOCR as primary engine
    paddle_model = _get_paddle_ocr()
    if paddle_model is not None:
        try:
            lines = _run_paddle_on_array(paddle_model, bgr, role=role)
            if lines:
                engine_used = "PaddleOCR"
        except Exception as exc:
            notes.append(f"PaddleOCR runtime fallback triggered: {type(exc).__name__}.")
            lines = []

    # 2. Fallback to Tesseract if PaddleOCR unavailable or yielded sparse output
    clean_gray = remove_table_grid_lines(gray)
    if len(lines) < 3:
        try:
            tess_lines = _run_tesseract_on_array(clean_gray, role=role, psm=4)
            if len(tess_lines) < 5:
                tess_psm6 = _run_tesseract_on_array(clean_gray, role=role, psm=6)
                existing_norm = {l.text.lower() for l in tess_lines}
                for tl in tess_psm6:
                    if tl.text.lower() not in existing_norm:
                        tess_lines.append(tl)
            if len(tess_lines) < 3:
                tess_bin = _run_tesseract_on_array(prep.adaptive_binary, role=role, psm=11)
                if len(tess_bin) > len(tess_lines):
                    tess_lines = tess_bin
            if tess_lines:
                if lines:
                    # Combine unique lines
                    existing_norm = {l.text.lower() for l in lines}
                    for tl in tess_lines:
                        if tl.text.lower() not in existing_norm:
                            lines.append(tl)
                    engine_used = "PaddleOCR+Tesseract"
                else:
                    lines = tess_lines
                    engine_used = "Tesseract (Fallback)"
        except Exception as exc:
            notes.append(f"Tesseract OCR error: {exc}")

    # 3. Extract cropped nutrition-table regions with border lines removed
    for tx, ty, tw, th in prep.table_regions[:2]:
        try:
            crop = clean_gray[ty : ty + th, tx : tx + tw]
            if crop.size > 0:
                upscaled = cv2.resize(crop, None, fx=1.5, fy=1.5, interpolation=cv2.INTER_CUBIC)
                crop_lines = _run_tesseract_on_array(upscaled, role=f"{role}_table", psm=4)
                existing_norm = {l.text.lower() for l in lines}
                for cl in crop_lines:
                    # Shift y_center back into parent image frame
                    cl.y_center = ty + (cl.y_center / 1.5)
                    cl.x_left = tx + (cl.x_left / 1.5)
                    if cl.text.lower() not in existing_norm and len(cl.text) >= 2:
                        lines.append(cl)
                        existing_norm.add(cl.text.lower())
        except Exception:
            pass

    ordered = _group_lines_reading_order(lines)
    full_text = _merge_row_tokens(ordered)
    avg_conf = round(sum(l.confidence for l in ordered) / len(ordered), 4) if ordered else 0.0

    # Refine blur warning: only warn if visually blurry AND OCR text is weak/scarce
    blurry_flag = prep.is_blurry and (len(full_text) < 40 or avg_conf < 0.6)
    if prep.is_blurry and not blurry_flag:
        notes.append("Image has slight softness, though text remained readable.")

    return OCRImageResult(
        image_path=image_path,
        role=role,
        lines=ordered,
        full_text=full_text,
        avg_confidence=avg_conf,
        engine_used=engine_used,
        is_blurry=blurry_flag,
        blur_score=prep.blur_score,
        diet_symbol_hint=prep.diet_symbol_hint,
        quality_notes=notes,
    )


def run_ocr_on_images(image_items: List[Tuple[str, str]]) -> Dict[str, Any]:
    """
    Run OCR across multiple uploaded images [(path, role), ...] for one product.
    Returns aggregated raw OCR metadata, per-image details, and combined text.
    """
    per_image: List[Dict[str, Any]] = []
    all_texts: List[str] = []
    engines: List[str] = []
    confidences: List[float] = []
    any_blurry = False
    diet_hints: List[str] = []
    quality_notes: List[str] = []

    for path, role in image_items:
        res = run_ocr_on_image(path, role=role)
        per_image.append(
            {
                "role": res.role,
                "filename": os.path.basename(res.image_path),
                "engine_used": res.engine_used,
                "avg_confidence": res.avg_confidence,
                "is_blurry": res.is_blurry,
                "blur_score": res.blur_score,
                "line_count": len(res.lines),
                "raw_text": res.full_text,
                "quality_notes": res.quality_notes,
                "diet_symbol_hint": res.diet_symbol_hint,
            }
        )
        if res.full_text:
            all_texts.append(f"[{role.upper()}]\n{res.full_text}")
        if res.engine_used and res.engine_used != "None":
            engines.append(res.engine_used)
        if res.avg_confidence > 0:
            confidences.append(res.avg_confidence)
        if res.is_blurry:
            any_blurry = True
        if res.diet_symbol_hint:
            diet_hints.append(res.diet_symbol_hint)
        quality_notes.extend(res.quality_notes)

    overall_conf = round(sum(confidences) / len(confidences), 4) if confidences else 0.0
    combined_engine = " + ".join(dict.fromkeys(engines)) if engines else "Unavailable"

    return {
        "combined_text": "\n\n".join(all_texts),
        "per_image": per_image,
        "overall_confidence": overall_conf,
        "ocr_engine": combined_engine,
        "any_blurry": any_blurry,
        "diet_symbol_hints": diet_hints,
        "quality_notes": list(dict.fromkeys(quality_notes)),
    }
