"""Product scanner, multi-image OCR, barcode lookup, and manual correction routes."""

import os
from typing import Any, Dict, List, Tuple

from flask import Blueprint, jsonify, request, session

from analysis.analyzer import analyze_product_data
from analysis.insights import build_health_risks, build_ingredient_insights
from analysis.rating import calculate_star_rating
from config import SCAN_UPLOAD_DIR
from database.db import (
    get_scan_by_id,
    insert_scan,
    list_scans,
    lookup_barcode,
    update_scan,
)
from ocr.engine import run_ocr_on_images
from ocr.parser import parse_ocr_to_product_data
from utils.openfoodfacts import fetch_open_food_facts
from utils.security import sanitize_text, save_validated_image, validate_barcode

scanner_bp = Blueprint("scanner", __name__, url_prefix="/api")


def _collect_uploaded_images() -> Tuple[List[Tuple[str, str]], List[Dict[str, str]], str]:
    """Save uploaded front, back, and extra packet images securely."""
    saved_records: List[Dict[str, str]] = []
    ocr_inputs: List[Tuple[str, str]] = []

    field_role_map = [
        ("front_images", "front"),
        ("front_image", "front"),
        ("back_images", "back"),
        ("back_image", "back"),
        ("extra_images", "extra"),
        ("images", "packet"),
    ]

    for field_name, role in field_role_map:
        files = request.files.getlist(field_name)
        for f in files:
            if not f or not f.filename:
                continue
            fname, err = save_validated_image(f, SCAN_UPLOAD_DIR, prefix=f"scan_{role}")
            if err:
                return [], [], err
            abs_path = os.path.join(SCAN_UPLOAD_DIR, fname)
            ocr_inputs.append((abs_path, role))
            saved_records.append(
                {
                    "role": role,
                    "filename": fname,
                    "url": f"/static/uploads/scans/{fname}",
                }
            )

    return ocr_inputs, saved_records, ""


def _build_scan_warnings(ocr_summary: Dict[str, Any], extracted: Dict[str, Any]) -> List[Dict[str, str]]:
    warnings: List[Dict[str, str]] = []
    if ocr_summary.get("any_blurry"):
        warnings.append(
            {
                "type": "blurry_image",
                "message": "One or more uploaded images appear blurry or low-contrast. Please upload a sharper, well-lit photo for best OCR accuracy.",
            }
        )
    if extracted.get("needs_back_label"):
        warnings.append(
            {
                "type": "needs_back_label",
                "message": "Nutrition information is not clearly visible in the uploaded image(s). Please upload a clear photo of the back label.",
            }
        )
    if not ocr_summary.get("combined_text"):
        warnings.append(
            {
                "type": "no_text_detected",
                "message": "No readable text was detected. Ensure the packet label fills the frame and is not obscured by glare.",
            }
        )
    return warnings


@scanner_bp.route("/scan/analyze", methods=["POST"])
def analyze_scan():
    ocr_inputs, saved_records, err = _collect_uploaded_images()
    if err:
        return jsonify({"error": err}), 400
    if not ocr_inputs:
        return jsonify({"error": "Please upload at least one food packet image (JPG, JPEG, PNG, or WEBP)."}), 400

    barcode_raw = request.form.get("barcode")
    barcode = validate_barcode(barcode_raw) or ""

    ocr_summary = run_ocr_on_images(ocr_inputs)
    extracted = parse_ocr_to_product_data(ocr_summary, barcode=barcode)
    analysis = analyze_product_data(extracted)
    rating = calculate_star_rating(extracted, analysis)
    warnings = _build_scan_warnings(ocr_summary, extracted)

    user_id = session.get("user_id")
    scan_id = insert_scan(
        user_id=user_id,
        product_name=extracted["product_name"],
        brand=extracted["brand"],
        barcode=barcode,
        image_paths=saved_records,
        raw_ocr=ocr_summary,
        extracted=extracted,
        analysis=analysis,
        rating=rating,
        needs_back_label=extracted["needs_back_label"],
        overall_confidence=ocr_summary["overall_confidence"],
        ocr_engine=ocr_summary["ocr_engine"],
        label_verified=False,
    )

    scan = get_scan_by_id(scan_id)
    scan["warnings"] = warnings
    return jsonify({"scan": scan, "warnings": warnings}), 201


@scanner_bp.route("/scan/<int:scan_id>/add-images", methods=["POST"])
def add_images_to_scan(scan_id: int):
    existing = get_scan_by_id(scan_id)
    if not existing:
        return jsonify({"error": "Scan record not found."}), 404
    if existing.get("user_id") and session.get("user_id") != existing["user_id"] and session.get("role") != "admin":
        return jsonify({"error": "You do not have permission to modify this scan."}), 403

    _, new_records, err = _collect_uploaded_images()
    if err:
        return jsonify({"error": err}), 400
    if not new_records:
        return jsonify({"error": "No new images provided."}), 400

    all_records = list(existing.get("image_paths") or []) + new_records
    ocr_inputs = [
        (os.path.join(SCAN_UPLOAD_DIR, rec["filename"]), rec.get("role", "packet"))
        for rec in all_records
        if os.path.exists(os.path.join(SCAN_UPLOAD_DIR, rec["filename"]))
    ]

    ocr_summary = run_ocr_on_images(ocr_inputs)
    extracted = parse_ocr_to_product_data(ocr_summary, barcode=existing.get("barcode") or "")
    analysis = analyze_product_data(extracted)
    rating = calculate_star_rating(extracted, analysis)
    warnings = _build_scan_warnings(ocr_summary, extracted)

    update_scan(
        scan_id=scan_id,
        product_name=extracted["product_name"],
        brand=extracted["brand"],
        barcode=existing.get("barcode") or "",
        image_paths=all_records,
        raw_ocr=ocr_summary,
        extracted=extracted,
        analysis=analysis,
        rating=rating,
        needs_back_label=extracted["needs_back_label"],
        overall_confidence=ocr_summary["overall_confidence"],
        ocr_engine=ocr_summary["ocr_engine"],
        label_verified=existing.get("label_verified", False),
    )

    updated = get_scan_by_id(scan_id)
    updated["warnings"] = warnings
    return jsonify({"scan": updated, "warnings": warnings})


def _hydrate_scan_insights(scan: Dict[str, Any]) -> Dict[str, Any]:
    """Ensure older DB scans also expose ingredient_insights and health_risks."""
    if not scan:
        return scan
    ana = dict(scan.get("analysis") or {})
    ext = scan.get("extracted") or {}
    if "ingredient_insights" not in ana:
        ana["ingredient_insights"] = build_ingredient_insights(ext)
    if "health_risks" not in ana:
        ana["health_risks"] = build_health_risks(ext, ana)
    scan["analysis"] = ana
    return scan


@scanner_bp.route("/scan/<int:scan_id>", methods=["GET"])
def get_scan(scan_id: int):
    scan = get_scan_by_id(scan_id)
    if not scan:
        return jsonify({"error": "Scan not found."}), 404
    return jsonify({"scan": _hydrate_scan_insights(scan)})


@scanner_bp.route("/scan/<int:scan_id>/insights", methods=["GET"])
def get_scan_insights(scan_id: int):
    scan = get_scan_by_id(scan_id)
    if not scan:
        return jsonify({"error": "Scan not found."}), 404
    hydrated = _hydrate_scan_insights(scan)
    return jsonify(
        {
            "scan_id": hydrated["id"],
            "product_name": hydrated.get("product_name"),
            "brand": hydrated.get("brand"),
            "ingredient_insights": hydrated["analysis"]["ingredient_insights"],
            "health_risks": hydrated["analysis"]["health_risks"],
        }
    )


@scanner_bp.route("/scan/<int:scan_id>", methods=["PUT"])
def correct_scan(scan_id: int):
    """Allow users to verify/correct OCR extracted fields and recompute AI analysis + rating."""
    existing = get_scan_by_id(scan_id)
    if not existing:
        return jsonify({"error": "Scan not found."}), 404
    if existing.get("user_id") and session.get("user_id") != existing["user_id"] and session.get("role") != "admin":
        return jsonify({"error": "Permission denied."}), 403

    payload = request.get_json(silent=True) or {}
    extracted = dict(existing.get("extracted") or {})
    nutrition = dict(extracted.get("nutrition") or {})

    if "product_name" in payload:
        extracted["product_name"] = sanitize_text(payload["product_name"], 120) or "Unidentified Product"
    if "brand" in payload:
        extracted["brand"] = sanitize_text(payload["brand"], 80)
    if "barcode" in payload:
        extracted["barcode"] = validate_barcode(payload["barcode"]) or ""
    if "ingredients" in payload:
        extracted["ingredients"] = sanitize_text(payload["ingredients"], 1200)
    if "additives" in payload and isinstance(payload["additives"], list):
        extracted["additives"] = [sanitize_text(a, 100) for a in payload["additives"] if sanitize_text(a, 100)]
    if "allergens" in payload and isinstance(payload["allergens"], list):
        extracted["allergens"] = [sanitize_text(a, 100) for a in payload["allergens"] if sanitize_text(a, 100)]
    for meta_key in ("manufacturing_date", "expiry_date", "batch_number", "manufacturer", "fssai_license", "diet_symbol"):
        if meta_key in payload:
            val = sanitize_text(payload[meta_key], 200)
            extracted[meta_key] = val or None

    num_fields = (
        "calories",
        "total_fat_g",
        "saturated_fat_g",
        "trans_fat_g",
        "carbohydrates_g",
        "total_sugar_g",
        "added_sugar_g",
        "protein_g",
        "sodium_mg",
        "dietary_fibre_g",
    )
    in_nut = payload.get("nutrition") or {}
    if "basis" in in_nut:
        nutrition["basis"] = sanitize_text(in_nut["basis"], 40) or "per 100g"
    for nf in num_fields:
        if nf in in_nut:
            val = in_nut[nf]
            if val is None or val == "":
                nutrition[nf] = None
            else:
                try:
                    num = float(val)
                    if num < 0:
                        return jsonify({"error": f"{nf} cannot be negative."}), 400
                    nutrition[nf] = round(num, 2)
                except (ValueError, TypeError):
                    return jsonify({"error": f"Invalid numeric value for {nf}."}), 400

    extracted["nutrition"] = nutrition
    core_count = sum(
        1
        for k in ("calories", "total_fat_g", "total_sugar_g", "sodium_mg", "protein_g", "carbohydrates_g")
        if nutrition.get(k) is not None
    )
    extracted["core_nutrition_count"] = core_count
    extracted["needs_back_label"] = core_count < 2 and not extracted.get("ingredients")

    # Recompute missing fields list
    missing_fields = []
    checks = [
        ("Product Name", extracted["product_name"] != "Unidentified Product"),
        ("Calories", nutrition.get("calories") is not None),
        ("Total Fat", nutrition.get("total_fat_g") is not None),
        ("Saturated Fat", nutrition.get("saturated_fat_g") is not None),
        ("Carbohydrates", nutrition.get("carbohydrates_g") is not None),
        ("Total Sugar", nutrition.get("total_sugar_g") is not None),
        ("Protein", nutrition.get("protein_g") is not None),
        ("Sodium / Salt", nutrition.get("sodium_mg") is not None),
        ("Dietary Fibre", nutrition.get("dietary_fibre_g") is not None),
        ("Ingredients", bool(extracted.get("ingredients"))),
        ("Expiry / Best Before Date", bool(extracted.get("expiry_date"))),
        ("Batch Number", bool(extracted.get("batch_number"))),
        ("FSSAI Licence", bool(extracted.get("fssai_license"))),
    ]
    for label, present in checks:
        if not present:
            missing_fields.append(label)
    extracted["missing_fields"] = missing_fields

    analysis = analyze_product_data(extracted)
    rating = calculate_star_rating(extracted, analysis)

    update_scan(
        scan_id=scan_id,
        product_name=extracted["product_name"],
        brand=extracted.get("brand", ""),
        barcode=extracted.get("barcode", ""),
        image_paths=existing.get("image_paths") or [],
        raw_ocr=existing.get("raw_ocr") or {},
        extracted=extracted,
        analysis=analysis,
        rating=rating,
        needs_back_label=extracted["needs_back_label"],
        overall_confidence=existing.get("overall_confidence", 0.0),
        ocr_engine=existing.get("ocr_engine", ""),
        label_verified=True,
    )

    updated = get_scan_by_id(scan_id)
    return jsonify({"message": "Label details updated and re-analysed.", "scan": updated})


@scanner_bp.route("/scans", methods=["GET"])
def get_scans():
    uid = session.get("user_id")
    scope = request.args.get("scope", "auto")
    if scope == "all":
        scans = list_scans(limit=100)
    elif uid:
        scans = list_scans(user_id=uid, limit=100, include_public=True)
    else:
        scans = list_scans(limit=100)
    return jsonify({"scans": [_hydrate_scan_insights(s) for s in scans]})


@scanner_bp.route("/barcode/<barcode>", methods=["GET"])
def barcode_lookup(barcode: str):
    clean = validate_barcode(barcode)
    if not clean:
        return jsonify({"error": "Invalid barcode format. Enter 6 to 18 digits."}), 400

    record = lookup_barcode(clean)
    if record and record.get("scan"):
        scan = _hydrate_scan_insights(record["scan"])
        record["scan"] = scan
        ext = scan.get("extracted") or {}
        img_url = scan["image_paths"][0]["url"] if scan.get("image_paths") else ""
        return jsonify(
            {
                "found": True,
                "barcode": clean,
                "source": scan.get("ocr_engine") or "Saved Scan",
                "image_url": img_url,
                "product_preview": {
                    "product_name": scan.get("product_name"),
                    "brand": scan.get("brand"),
                    "barcode": clean,
                    "nutrition": ext.get("nutrition") or {},
                    "ingredients": ext.get("ingredients") or "",
                    "allergens": ext.get("allergens") or [],
                    "additives": ext.get("additives") or [],
                    "image_url": img_url,
                },
                "record": record,
            }
        )

    off_res = fetch_open_food_facts(clean)
    if not off_res.get("found"):
        return jsonify(
            {
                "found": False,
                "barcode": clean,
                "message": off_res.get("error")
                or "Barcode not found in Open Food Facts. Please upload front and back package photos to scan with OCR.",
            }
        )

    ext = off_res["extracted"]
    return jsonify(
        {
            "found": True,
            "barcode": clean,
            "source": off_res.get("source", "Open Food Facts"),
            "image_url": off_res.get("image_url", ""),
            "product_preview": {
                "product_name": ext.get("product_name"),
                "brand": ext.get("brand"),
                "barcode": clean,
                "nutrition": ext.get("nutrition") or {},
                "ingredients": ext.get("ingredients") or "",
                "allergens": ext.get("allergens") or [],
                "additives": ext.get("additives") or [],
                "image_url": off_res.get("image_url", ""),
            },
        }
    )


@scanner_bp.route("/barcode/analyze", methods=["POST"])
def barcode_analyze():
    """Analyze a barcode-detected product from local registry or Open Food Facts and save scan."""
    payload = request.get_json(silent=True) or {}
    clean = validate_barcode(payload.get("barcode"))
    if not clean:
        return jsonify({"error": "Invalid barcode format. Enter 6 to 18 digits."}), 400

    record = lookup_barcode(clean)
    if record and record.get("scan"):
        scan = _hydrate_scan_insights(record["scan"])
        return jsonify({"scan": scan, "warnings": []})

    off_res = fetch_open_food_facts(clean)
    if not off_res.get("found"):
        return (
            jsonify(
                {
                    "error": off_res.get("error")
                    or "Product not found in Open Food Facts. Please upload package photos to analyse via OCR."
                }
            ),
            404,
        )

    extracted = off_res["extracted"]
    analysis = analyze_product_data(extracted)
    rating = calculate_star_rating(extracted, analysis)
    image_url = off_res.get("image_url") or ""
    image_paths = [{"role": "front", "filename": "openfoodfacts", "url": image_url}] if image_url else []

    raw_summary = (
        f"Source: Open Food Facts API (Barcode {clean})\n"
        f"Product: {extracted.get('product_name', '')}\n"
        f"Brand: {extracted.get('brand', '')}\n"
        f"Ingredients: {extracted.get('ingredients', 'Not listed')}"
    )
    raw_ocr = {
        "combined_text": raw_summary,
        "overall_confidence": 1.0,
        "ocr_engine": "Open Food Facts API",
        "per_image": [],
    }

    warnings = []
    if extracted.get("needs_back_label"):
        warnings.append(
            {
                "type": "needs_back_label",
                "message": "Partial nutrition info returned for this barcode. You can upload the back label photo to add missing fields.",
            }
        )

    user_id = session.get("user_id")
    scan_id = insert_scan(
        user_id=user_id,
        product_name=extracted["product_name"],
        brand=extracted.get("brand", ""),
        barcode=clean,
        image_paths=image_paths,
        raw_ocr=raw_ocr,
        extracted=extracted,
        analysis=analysis,
        rating=rating,
        needs_back_label=extracted["needs_back_label"],
        overall_confidence=1.0,
        ocr_engine="Open Food Facts API",
        label_verified=False,
    )

    scan = _hydrate_scan_insights(get_scan_by_id(scan_id))
    return jsonify({"scan": scan, "warnings": warnings}), 201
