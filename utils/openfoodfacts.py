"""Open Food Facts API client and normalizer for real barcode product lookup."""

import json
import re
import ssl
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

from ocr.parser import COMMON_ALLERGEN_KEYWORDS, KNOWN_ADDITIVE_PATTERNS

_OFF_ENDPOINTS = (
    "https://world.openfoodfacts.org/api/v2/product/{barcode}.json",
    "https://in.openfoodfacts.org/api/v2/product/{barcode}.json",
    "https://world.openfoodfacts.org/api/v0/product/{barcode}.json",
)


def _to_float(val: Any) -> Optional[float]:
    if val is None or val == "":
        return None
    try:
        return round(float(val), 2)
    except (ValueError, TypeError):
        return None


def _clean_tag_label(tag: str) -> str:
    txt = str(tag or "").strip()
    if ":" in txt:
        txt = txt.split(":", 1)[1]
    return txt.replace("-", " ").strip()


def _parse_additives_from_off(product: Dict[str, Any], ingredients_text: str) -> List[str]:
    additives: List[str] = []
    seen = set()

    for tag in product.get("additives_tags") or []:
        clean = _clean_tag_label(tag).upper()
        if not clean:
            continue
        m = re.match(r"^E\s*(\d{3,4}[A-Z]?)$", clean)
        label = f"INS/E {m.group(1)}" if m else clean.title()
        if label.lower() not in seen:
            seen.add(label.lower())
            additives.append(label)

    for pat, label in KNOWN_ADDITIVE_PATTERNS:
        for match in pat.finditer(ingredients_text or ""):
            item = (
                f"INS/E {match.group(1).upper()}"
                if label == "INS/E-Number"
                else f"{label}: {match.group(0).strip().title()}"
            )
            if item.lower() not in seen:
                seen.add(item.lower())
                additives.append(item)

    return additives


def _parse_allergens_from_off(product: Dict[str, Any], ingredients_text: str) -> List[str]:
    allergens: List[str] = []
    seen = set()

    raw_tags = list(product.get("allergens_tags") or []) + list(product.get("traces_tags") or [])
    raw_str = " ".join(_clean_tag_label(t) for t in raw_tags) + " " + str(product.get("allergens") or "")
    combined = f"{raw_str} {ingredients_text}".strip()

    for allergen_name, pat in COMMON_ALLERGEN_KEYWORDS:
        if pat.search(combined) and allergen_name not in seen:
            seen.add(allergen_name)
            allergens.append(allergen_name)

    for t in product.get("allergens_tags") or []:
        label = _clean_tag_label(t).title()
        if label and label not in seen:
            lower_lbl = label.lower()
            if not any(lower_lbl in x.lower() or x.lower() in lower_lbl for x in allergens):
                seen.add(label)
                allergens.append(label)

    return allergens


def fetch_open_food_facts(barcode: str, timeout: int = 18) -> Dict[str, Any]:
    """
    Query Open Food Facts API by barcode using system TLS trust store.
    Returns {found: bool, error?: str, extracted?: dict, image_url?: str, source: 'Open Food Facts'}.
    Never fabricates missing product values.
    """
    ctx = ssl.create_default_context()
    last_error = None
    payload = None

    for template in _OFF_ENDPOINTS:
        url = template.format(barcode=barcode)
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "FoodShieldAI/1.0 (https://github.com/foodshield-ai)",
                "Accept": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(req, context=ctx, timeout=timeout) as resp:
                if resp.status == 200:
                    payload = json.loads(resp.read().decode("utf-8"))
                    break
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return {"found": False, "barcode": barcode}
            last_error = f"HTTP {exc.code}"
        except Exception as exc:
            last_error = str(exc)

    if payload is None:
        return {
            "found": False,
            "barcode": barcode,
            "error": f"Could not reach Open Food Facts API ({last_error or 'network unavailable'}).",
        }

    if payload.get("status") != 1 or not payload.get("product"):
        return {"found": False, "barcode": barcode}

    p = payload["product"]
    product_name = (
        p.get("product_name_en")
        or p.get("product_name")
        or p.get("generic_name_en")
        or p.get("generic_name")
        or ""
    ).strip()
    brand = (p.get("brands") or "").split(",")[0].strip()

    if not product_name and not p.get("nutriments") and not p.get("ingredients_text"):
        return {"found": False, "barcode": barcode}

    if not product_name:
        product_name = f"{brand} Product ({barcode})".strip()

    ingredients = (
        p.get("ingredients_text_en")
        or p.get("ingredients_text")
        or ""
    ).strip()

    nutr = p.get("nutriments") or {}
    calories = _to_float(nutr.get("energy-kcal_100g"))
    if calories is None:
        kj = _to_float(nutr.get("energy-kj_100g") or nutr.get("energy_100g"))
        if kj is not None:
            calories = round(kj / 4.184, 1)

    total_fat = _to_float(nutr.get("fat_100g"))
    sat_fat = _to_float(nutr.get("saturated-fat_100g"))
    trans_fat = _to_float(nutr.get("trans-fat_100g"))
    carbs = _to_float(nutr.get("carbohydrates_100g"))
    total_sugar = _to_float(nutr.get("sugars_100g"))
    added_sugar = _to_float(nutr.get("added-sugars_100g"))
    protein = _to_float(nutr.get("proteins_100g"))
    fibre = _to_float(nutr.get("fiber_100g"))

    sodium_g = _to_float(nutr.get("sodium_100g"))
    salt_g = _to_float(nutr.get("salt_100g"))
    sodium_mg = round(sodium_g * 1000.0, 1) if sodium_g is not None else (
        round(salt_g * 400.0, 1) if salt_g is not None else None
    )

    nutrition = {
        "basis": "per 100g",
        "calories": calories,
        "total_fat_g": total_fat,
        "saturated_fat_g": sat_fat,
        "trans_fat_g": trans_fat,
        "carbohydrates_g": carbs,
        "total_sugar_g": total_sugar,
        "added_sugar_g": added_sugar,
        "protein_g": protein,
        "sodium_mg": sodium_mg,
        "salt_g": salt_g,
        "dietary_fibre_g": fibre,
    }

    additives = _parse_additives_from_off(p, ingredients)
    allergens = _parse_allergens_from_off(p, ingredients)

    core_nutrition_count = sum(
        1
        for k in ("calories", "total_fat_g", "total_sugar_g", "sodium_mg", "protein_g", "carbohydrates_g")
        if nutrition[k] is not None
    )

    missing_fields: List[str] = []
    for label, present in (
        ("Calories", calories is not None),
        ("Total Fat", total_fat is not None),
        ("Saturated Fat", sat_fat is not None),
        ("Carbohydrates", carbs is not None),
        ("Total Sugar", total_sugar is not None),
        ("Protein", protein is not None),
        ("Sodium / Salt", sodium_mg is not None),
        ("Dietary Fibre", fibre is not None),
        ("Ingredients", bool(ingredients)),
    ):
        if not present:
            missing_fields.append(label)

    image_url = (
        p.get("image_front_url")
        or p.get("image_url")
        or p.get("image_front_small_url")
        or ""
    ).strip()

    extracted = {
        "product_name": product_name[:120],
        "brand": brand[:80],
        "barcode": barcode,
        "nutrition": nutrition,
        "ingredients": ingredients,
        "additives": additives,
        "allergens": allergens,
        "manufacturing_date": None,
        "expiry_date": None,
        "batch_number": None,
        "manufacturer": (p.get("manufacturing_places") or "").strip() or None,
        "fssai_license": None,
        "diet_symbol": None,
        "missing_fields": missing_fields,
        "needs_back_label": core_nutrition_count < 2 and not ingredients,
        "core_nutrition_count": core_nutrition_count,
    }

    return {
        "found": True,
        "barcode": barcode,
        "source": "Open Food Facts",
        "image_url": image_url,
        "extracted": extracted,
    }
