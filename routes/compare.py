"""Product comparison routes using real scanned/extracted product values."""

import re
from typing import Any, Dict, List, Optional

from flask import Blueprint, jsonify, request, session

from database.db import get_scan_by_id, insert_comparison, list_comparisons

compare_bp = Blueprint("compare", __name__, url_prefix="/api")


def _tokenize_ingredients(ingredients_text: str) -> List[str]:
    if not ingredients_text:
        return []
    parts = re.split(r"[,;()]+", ingredients_text.lower())
    return [re.sub(r"\s+", " ", p).strip() for p in parts if len(p.strip()) >= 2]


def _fmt_num(val: Optional[float], unit: str) -> str:
    if val is None:
        return "Not available"
    if float(val).is_integer():
        return f"{int(val)} {unit}".strip()
    return f"{val} {unit}".strip()


@compare_bp.route("/compare", methods=["POST"])
def compare_products():
    payload = request.get_json(silent=True) or {}
    scan_ids = payload.get("scan_ids") or []
    if not isinstance(scan_ids, list) or len(scan_ids) < 2:
        return jsonify({"error": "Please select at least 2 scanned products to compare."}), 400

    unique_ids: List[int] = []
    for sid in scan_ids:
        try:
            int_id = int(sid)
            if int_id not in unique_ids:
                unique_ids.append(int_id)
        except (ValueError, TypeError):
            continue

    if len(unique_ids) < 2:
        return jsonify({"error": "Please choose at least 2 distinct products to compare."}), 400

    scans: List[Dict[str, Any]] = []
    for sid in unique_ids[:5]:
        scan = get_scan_by_id(sid)
        if not scan:
            return jsonify({"error": f"Scanned product #{sid} was not found."}), 404
        scans.append(scan)

    products_summary: List[Dict[str, Any]] = []
    ingredient_sets: List[set] = []

    for s in scans:
        ext = s.get("extracted") or {}
        nut = ext.get("nutrition") or {}
        rat = s.get("rating") or {}
        ana = s.get("analysis") or {}
        ing_tokens = set(_tokenize_ingredients(ext.get("ingredients") or ""))
        ingredient_sets.append(ing_tokens)

        img_url = s["image_paths"][0]["url"] if s.get("image_paths") else ""
        products_summary.append(
            {
                "scan_id": s["id"],
                "product_name": s.get("product_name") or "Unidentified Product",
                "brand": s.get("brand") or "",
                "image_url": img_url,
                "stars": rat.get("stars"),
                "rating_label": rat.get("label") or "Not available",
                "basis": nut.get("basis") or "per 100g",
                "calories": nut.get("calories"),
                "sugar_g": nut.get("total_sugar_g"),
                "sodium_mg": nut.get("sodium_mg"),
                "total_fat_g": nut.get("total_fat_g"),
                "saturated_fat_g": nut.get("saturated_fat_g"),
                "protein_g": nut.get("protein_g"),
                "fibre_g": nut.get("dietary_fibre_g"),
                "additives": ext.get("additives") or [],
                "additives_count": len(ext.get("additives") or []) if ext.get("ingredients") else None,
                "allergens": ext.get("allergens") or [],
                "ingredients": ext.get("ingredients") or "",
                "label_verified": bool(s.get("label_verified")),
                "levels": ana.get("levels") or {},
            }
        )

    # Structured comparison rows (strictly displaying "Not available" if missing)
    metrics_spec = [
        ("Star Rating", lambda p: f"{p['stars']:.1f} / 5" if p["stars"] is not None else "Not available"),
        ("Calories", lambda p: _fmt_num(p["calories"], "kcal")),
        ("Sugar", lambda p: _fmt_num(p["sugar_g"], "g")),
        ("Sodium", lambda p: _fmt_num(p["sodium_mg"], "mg")),
        ("Total Fat", lambda p: _fmt_num(p["total_fat_g"], "g")),
        ("Saturated Fat", lambda p: _fmt_num(p["saturated_fat_g"], "g")),
        ("Protein", lambda p: _fmt_num(p["protein_g"], "g")),
        ("Dietary Fibre", lambda p: _fmt_num(p["fibre_g"], "g")),
        (
            "Additives",
            lambda p: "Not available"
            if p["additives_count"] is None
            else ("None detected" if p["additives_count"] == 0 else f"{p['additives_count']} ({', '.join(p['additives'][:2])})"),
        ),
        (
            "Allergens",
            lambda p: ", ".join(p["allergens"]) if p["allergens"] else ("None detected" if p["ingredients"] else "Not available"),
        ),
        ("Label Status", lambda p: "User Verified" if p["label_verified"] else "OCR Extracted"),
    ]

    comparison_table = [
        {"metric": label, "values": [getter(p) for p in products_summary]}
        for label, getter in metrics_spec
    ]

    # Ingredient differences
    common_ingredients = sorted(set.intersection(*ingredient_sets)) if all(ingredient_sets) else []
    unique_by_product = []
    for idx, p in enumerate(products_summary):
        others_union = set().union(*(ingredient_sets[:idx] + ingredient_sets[idx + 1 :]))
        unique_items = sorted(ingredient_sets[idx] - others_union) if ingredient_sets[idx] else []
        unique_by_product.append(
            {
                "product_name": p["product_name"],
                "unique_ingredients": unique_items[:12],
            }
        )

    # Determine better overall profile based strictly on available star ratings & nutrient data
    rated = [p for p in products_summary if p["stars"] is not None]
    differences_explanation: List[str] = []
    best_product = None

    if len(rated) >= 2:
        rated_sorted = sorted(
            rated,
            key=lambda p: (
                p["stars"],
                -(p["sugar_g"] if p["sugar_g"] is not None else 999),
                -(p["sodium_mg"] if p["sodium_mg"] is not None else 9999),
            ),
            reverse=True,
        )
        top = rated_sorted[0]
        runner = rated_sorted[1]
        if top["stars"] == runner["stars"] and len(rated_sorted) == 2:
            recommendation_text = (
                f"{top['product_name']} and {runner['product_name']} have an equal FoodShield rating ({top['stars']:.1f}/5). "
                "Compare sugar, sodium, and additive counts to choose based on your preference."
            )
        else:
            best_product = {"scan_id": top["scan_id"], "product_name": top["product_name"], "stars": top["stars"]}
            reasons = [f"higher FoodShield rating ({top['stars']:.1f}/5 vs {runner['stars']:.1f}/5)"]
            if top["sugar_g"] is not None and runner["sugar_g"] is not None and top["sugar_g"] < runner["sugar_g"]:
                reasons.append(f"lower sugar ({top['sugar_g']}g vs {runner['sugar_g']}g)")
            if top["sodium_mg"] is not None and runner["sodium_mg"] is not None and top["sodium_mg"] < runner["sodium_mg"]:
                reasons.append(f"lower sodium ({top['sodium_mg']}mg vs {runner['sodium_mg']}mg)")
            if top["additives_count"] is not None and runner["additives_count"] is not None and top["additives_count"] < runner["additives_count"]:
                reasons.append(f"fewer detected additives ({top['additives_count']} vs {runner['additives_count']})")
            recommendation_text = f"{top['product_name']} shows a better overall profile based on available data ({', '.join(reasons)})."
    else:
        recommendation_text = (
            "At least one selected product lacks sufficient nutrition label data for a full comparison. "
            "Upload back labels for missing products to enable a complete profile comparison."
        )

    # Specific numerical differences
    for metric_key, label, unit, lower_is_better in (
        ("sugar_g", "Sugar", "g", True),
        ("sodium_mg", "Sodium", "mg", True),
        ("saturated_fat_g", "Saturated Fat", "g", True),
        ("protein_g", "Protein", "g", False),
        ("fibre_g", "Dietary Fibre", "g", False),
    ):
        avail = [(p["product_name"], p[metric_key]) for p in products_summary if p[metric_key] is not None]
        if len(avail) >= 2:
            best = min(avail, key=lambda x: x[1]) if lower_is_better else max(avail, key=lambda x: x[1])
            worst = max(avail, key=lambda x: x[1]) if lower_is_better else min(avail, key=lambda x: x[1])
            if best[1] != worst[1]:
                comp_word = "lowest" if lower_is_better else "highest"
                differences_explanation.append(
                    f"{best[0]} has the {comp_word} {label.lower()} ({best[1]} {unit} vs {worst[1]} {unit})."
                )

    chart_data = {
        "labels": [p["product_name"][:18] for p in products_summary],
        "datasets": {
            "sugar_g": [p["sugar_g"] for p in products_summary],
            "sodium_mg": [p["sodium_mg"] for p in products_summary],
            "total_fat_g": [p["total_fat_g"] for p in products_summary],
            "protein_g": [p["protein_g"] for p in products_summary],
            "fibre_g": [p["fibre_g"] for p in products_summary],
            "calories": [p["calories"] for p in products_summary],
        },
    }

    summary = {
        "products": products_summary,
        "comparison_table": comparison_table,
        "ingredient_differences": {
            "common": common_ingredients[:15],
            "unique_by_product": unique_by_product,
        },
        "better_overall_profile": best_product,
        "recommendation": recommendation_text,
        "differences_explanation": differences_explanation,
        "chart_data": chart_data,
    }

    title = " vs ".join(p["product_name"][:24] for p in products_summary[:3])
    comp_id = insert_comparison(
        user_id=session.get("user_id"),
        title=title,
        scan_ids=[p["scan_id"] for p in products_summary],
        summary=summary,
    )
    summary["comparison_id"] = comp_id
    return jsonify(summary)


@compare_bp.route("/comparisons", methods=["GET"])
def get_comparisons():
    uid = session.get("user_id")
    items = list_comparisons(user_id=uid, limit=100, include_public=True) if uid else list_comparisons(limit=100)
    return jsonify({"comparisons": items})
