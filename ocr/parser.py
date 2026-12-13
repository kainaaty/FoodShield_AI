"""Structured food-packet field parser for OCR text (never fabricates missing fields)."""

import re
from typing import Any, Dict, List, Optional, Tuple

KNOWN_ADDITIVE_PATTERNS = [
    (re.compile(r"\b(?:INS|E)\s*[-]?\s*(\d{3,4}[a-z]?)\b", re.I), "INS/E-Number"),
    (re.compile(r"\bsodium\s+benzoate\b", re.I), "Preservative (Sodium Benzoate)"),
    (re.compile(r"\bpotassium\s+sorbate\b", re.I), "Preservative (Potassium Sorbate)"),
    (re.compile(r"\bcalcium\s+propionate\b", re.I), "Preservative (Calcium Propionate)"),
    (re.compile(r"\b(?:monosodium\s+glutamate|msg|e\s*621|ins\s*621)\b", re.I), "Flavour Enhancer (MSG)"),
    (re.compile(r"\b(?:tbhq|bha|bht|tertiary\s+butyl\s+hydroquinone)\b", re.I), "Synthetic Antioxidant"),
    (re.compile(r"\b(?:tartrazine|sunset\s+yellow|allura\s+red|brilliant\s+blue|caramel\s+colou?r)\b", re.I), "Food Colour"),
    (re.compile(r"\b(?:artificial\s+flavou?r(?:ing)?|nature\s+identical\s+flavou?r(?:ing)?)\b", re.I), "Flavouring Agent"),
    (re.compile(r"\b(?:aspartame|sucralose|acesulfame|saccharin|neotame)\b", re.I), "Artificial Sweetener"),
    (re.compile(r"\b(?:emulsifier|lecithin|soy\s+lecithin|mono\s+and\s+diglycerides)\b", re.I), "Emulsifier"),
    (re.compile(r"\b(?:acidity\s+regulator|citric\s+acid|malic\s+acid|phosphoric\s+acid)\b", re.I), "Acidity Regulator"),
    (re.compile(r"\b(?:stabilizer|thickener|xanthan\s+gum|guar\s+gum|carrageenan)\b", re.I), "Stabilizer / Thickener"),
    (re.compile(r"\b(?:raising\s+agent|baking\s+powder|sodium\s+bicarbonate)\b", re.I), "Raising Agent"),
    (re.compile(r"\b(?:antioxidant|ascorbic\s+acid|tocopherol)\b", re.I), "Antioxidant"),
    (re.compile(r"\b(?:preservative|class\s+ii\s+preservative)\b", re.I), "Preservative"),
]

COMMON_ALLERGEN_KEYWORDS = [
    ("Milk", re.compile(r"\b(?:milk|dairy|milk\s+solids|whey|casein|lactose|butter|cheese|skimmed\s+milk)\b", re.I)),
    ("Wheat / Gluten", re.compile(r"\b(?:wheat|gluten|barley|rye|oats|refined\s+wheat\s+flour|maida)\b", re.I)),
    ("Soy", re.compile(r"\b(?:soy|soya|soybean|soyabean|soy\s+lecithin)\b", re.I)),
    ("Peanuts", re.compile(r"\b(?:peanut|peanuts|groundnut|groundnuts)\b", re.I)),
    ("Tree Nuts", re.compile(r"\b(?:almond|almonds|cashew|cashews|walnut|walnuts|hazelnut|pistachio|tree\s+nuts)\b", re.I)),
    ("Eggs", re.compile(r"\b(?:egg|eggs|egg\s+powder|albumen)\b", re.I)),
    ("Sesame", re.compile(r"\b(?:sesame|gingelly|til)\b", re.I)),
    ("Mustard", re.compile(r"\b(?:mustard)\b", re.I)),
    ("Fish / Shellfish", re.compile(r"\b(?:fish|shrimp|prawn|crab|lobster|shellfish|crustacean)\b", re.I)),
    ("Sulphites", re.compile(r"\b(?:sulphite|sulfite|metabisulphite|e\s*220|ins\s*220)\b", re.I)),
]


def _normalize_ocr_text(text: str) -> str:
    """Lightly normalize OCR whitespace while preserving line breaks."""
    lines = []
    for raw_line in (text or "").splitlines():
        cleaned = re.sub(r"[ \t]+", " ", raw_line).strip()
        if cleaned:
            lines.append(cleaned)
    return "\n".join(lines)


def _extract_numeric_from_line(line: str, unit_pattern: str = r"(?:kcal|cal|mg|g|mcg|ug)?") -> Optional[Tuple[float, str]]:
    """Extract first plausible nutrient number and unit following a nutrient label."""
    # Look for number + optional unit (e.g. 546 kcal, 6.2g, 0.8 g, 800 mg, <0.1g)
    m = re.search(
        rf"[:\-]?\s*([<~]?\s*\d+(?:[.,]\d+)?)\s*({unit_pattern})\b",
        line,
        re.I,
    )
    if not m:
        return None
    raw_num = m.group(1).replace("<", "").replace("~", "").replace(",", ".").strip()
    try:
        val = float(raw_num)
        unit = (m.group(2) or "").lower()
        return val, unit
    except ValueError:
        return None


def _find_nutrient(lines: List[str], patterns: List[str], default_unit: str, allow_mg_to_g: bool = False) -> Optional[Dict[str, Any]]:
    """
    Search OCR lines for any matching nutrient keyword and extract its numeric value + unit.
    Returns None if not visible (never guesses).
    """
    for line in lines:
        for pat in patterns:
            m = re.search(pat, line, re.I)
            if not m:
                continue
            tail = line[m.end() :]
            # Skip percentage-only trailing values like "12% RDA" if there's an earlier number
            parsed = _extract_numeric_from_line(tail, r"(?:kcal|cal|kj|mg|g)")
            if not parsed:
                # Sometimes value appears right before or inside same line without delimiter
                parsed = _extract_numeric_from_line(line, r"(?:kcal|cal|kj|mg|g)")
            if parsed:
                val, unit = parsed
                # Convert kJ to kcal if clearly labelled kJ and no kcal present
                if unit == "kj" and default_unit == "kcal":
                    val = round(val / 4.184, 1)
                    unit = "kcal"
                if not unit:
                    unit = default_unit
                if default_unit == "mg" and unit == "g":
                    val = round(val * 1000.0, 1)
                    unit = "mg"
                elif allow_mg_to_g and default_unit == "g" and unit == "mg":
                    val = round(val / 1000.0, 3)
                    unit = "g"
                return {"value": round(val, 2), "unit": unit, "raw_line": line}
    return None


def _extract_section_block(text: str, start_keywords: List[str], stop_keywords: List[str], max_chars: int = 700) -> str:
    """Extract multi-line paragraph section (such as Ingredients or Allergen statement)."""
    lower = text.lower()
    start_idx = -1
    matched_len = 0
    for kw in start_keywords:
        m = re.search(kw, lower, re.I)
        if m:
            start_idx = m.end()
            matched_len = m.end() - m.start()
            break
    if start_idx == -1:
        return ""

    snippet = text[start_idx : start_idx + max_chars]
    snippet = re.sub(r"^[\s:\-]+", "", snippet)
    earliest_stop = len(snippet)
    for skw in stop_keywords:
        sm = re.search(skw, snippet, re.I)
        if sm and sm.start() > 4:
            earliest_stop = min(earliest_stop, sm.start())
    result = snippet[:earliest_stop]
    result = re.sub(r"\s*\n\s*", " ", result).strip(" .;:")
    return result


def _extract_product_and_brand(ocr_result: Dict[str, Any], text: str) -> Tuple[str, str]:
    """
    Extract product name and brand from explicit labels or front/header OCR lines.
    Falls back to 'Unidentified Product' if no clear name is readable.
    """
    lines = [l.strip() for l in text.splitlines() if l.strip() and not l.strip().startswith("[")]

    # Explicit "Product Name:" or "Brand:" tags if printed
    explicit_name = ""
    explicit_brand = ""
    for line in lines:
        m_name = re.match(r"^(?:product(?:\s+name)?|item)\s*[:\-]\s*(.+)$", line, re.I)
        if m_name and not explicit_name:
            explicit_name = m_name.group(1).strip()
        m_brand = re.match(r"^(?:brand|marketed\s+by|mfg\.?\s*by)\s*[:\-]\s*(.+)$", line, re.I)
        if m_brand and not explicit_brand:
            explicit_brand = m_brand.group(1).strip().split(",")[0].strip()

    if explicit_name:
        return explicit_name[:120], explicit_brand[:80]

    # Prefer lines from the front image if available
    front_candidates: List[str] = []
    other_candidates: List[str] = []
    skip_words = re.compile(
        r"^(?:nutrition|nutritional|facts|ingredients|allergen|contains|serving|per\s+\d+|energy|calories|protein|carbohydrate|sugar|fat|sodium|fssai|lic|batch|mfg|pkd|exp|best\s+before|net\s+w|mrp|manufactured|marketed|vegetarian|store\s+in|\[front\]|\[back\])",
        re.I,
    )

    for img_info in ocr_result.get("per_image", []):
        role = (img_info.get("role") or "").lower()
        for ln in (img_info.get("raw_text") or "").splitlines():
            clean = ln.strip()
            if len(clean) < 3 or len(clean) > 70:
                continue
            if skip_words.match(clean):
                continue
            if re.fullmatch(r"[\d\W]+", clean):
                continue
            if "front" in role:
                front_candidates.append(clean)
            else:
                other_candidates.append(clean)

    candidates = front_candidates or other_candidates
    if candidates:
        brand = explicit_brand or (candidates[0] if len(candidates) >= 2 and len(candidates[0]) <= 24 else "")
        if len(candidates) >= 2 and brand == candidates[0]:
            product_name = f"{candidates[0]} {candidates[1]}"
        else:
            product_name = candidates[0]
        return product_name[:120], brand[:80]

    return "Unidentified Product", explicit_brand[:80]


def _extract_dates_and_batch(text: str) -> Dict[str, Optional[str]]:
    """Extract Manufacturing Date, Expiry / Best Before, and Batch / Lot number."""
    mfg_date = None
    exp_date = None
    batch_no = None

    date_pat = r"(\d{1,2}[\/\-\.]\d{1,2}[\/\-\.]\d{2,4}|\d{1,2}\s+[A-Za-z]{3,9}\s+\d{2,4}|[A-Za-z]{3,9}[\/\-\s]+\d{2,4})"

    m_mfg = re.search(rf"(?:mfg\.?|mfd\.?|pkd\.?|packed|manufacturing)\s*(?:date|dt\.?)?\s*[:\-]?\s*{date_pat}", text, re.I)
    if m_mfg:
        mfg_date = m_mfg.group(1).strip()

    m_exp = re.search(
        rf"(?:exp\.?|expiry|use\s+by|best\s+before)\s*(?:date|dt\.?)?\s*[:\-]?\s*({date_pat[1:-1]}|\d+\s+(?:months?|days?|years?)\s+from\s+(?:mfg|mfd|pkd|packaging))",
        text,
        re.I,
    )
    if m_exp:
        exp_date = m_exp.group(1).strip()

    m_batch = re.search(r"(?:batch\s*(?:no\.?|number|#)?|lot\s*(?:no\.?|number|#)?)\s*[:\-]?\s*([A-Za-z0-9\-\/]{3,24})", text, re.I)
    if m_batch:
        batch_no = m_batch.group(1).strip()

    return {
        "manufacturing_date": mfg_date,
        "expiry_date": exp_date,
        "batch_number": batch_no,
    }


def _extract_fssai_and_manufacturer(text: str) -> Tuple[Optional[str], Optional[str]]:
    """Extract 14-digit FSSAI license number and manufacturer/marketer string."""
    fssai = None
    m_fssai = re.search(r"(?:fssai|lic\.?\s*no\.?)\s*[:\.\-#]*\s*(\d{14})\b", text, re.I)
    if not m_fssai:
        # Check standalone 14-digit number near fssai keyword
        m_near = re.search(r"fssai.{0,40}?(\d{14})", text, re.I | re.S)
        if m_near:
            fssai = m_near.group(1)
    else:
        fssai = m_fssai.group(1)

    manufacturer = _extract_section_block(
        text,
        [r"(?:manufactured\s+by|mfg\.?\s*by|marketed\s+by|manufacturer)\s*[:\-]?"],
        [r"\bfssai\b", r"\bbatch\b", r"\bexp\b", r"\bmrp\b", r"\bcustomer\s+care\b", r"\bnutrition\b"],
        max_chars=220,
    )
    return fssai, (manufacturer or None)


def _extract_additives(ingredients_text: str, full_text: str) -> List[str]:
    """Identify declared additives, INS/E numbers, and preservatives from actual text."""
    search_space = f"{ingredients_text}\n{full_text}"
    found: List[str] = []
    seen = set()
    for pat, label in KNOWN_ADDITIVE_PATTERNS:
        for match in pat.finditer(search_space):
            if "INS/E-Number" == label:
                item = f"INS/E {match.group(1).upper()}"
            else:
                item = f"{label}: {match.group(0).strip().title()}"
            norm = item.lower()
            if norm not in seen:
                seen.add(norm)
                found.append(item)
    return found


def _extract_allergens(text: str, ingredients_text: str) -> List[str]:
    """Extract declared allergen statements and common allergens present in ingredients."""
    allergens: List[str] = []
    seen = set()

    explicit_block = _extract_section_block(
        text,
        [r"(?:allergen\s*(?:information|advice|warning)?|contains\s+allergens?|may\s+contain)\s*[:\-]?"],
        [r"\bnutrition\b", r"\bstore\b", r"\bmfg\b", r"\bmanufactured\b", r"\bfssai\b", r"\bbest\s+before\b"],
        max_chars=240,
    )

    search_text = f"{explicit_block} {ingredients_text}".strip()
    for allergen_name, pat in COMMON_ALLERGEN_KEYWORDS:
        if pat.search(search_text):
            if allergen_name not in seen:
                seen.add(allergen_name)
                allergens.append(allergen_name)

    if explicit_block and not allergens:
        allergens.append(explicit_block)

    return allergens


def parse_ocr_to_product_data(ocr_result: Dict[str, Any], barcode: str = "") -> Dict[str, Any]:
    """
    Parse combined OCR text from 1+ packet images into structured nutrition,
    ingredient, allergen, and regulatory fields. Never fabricates missing values.
    """
    raw_text = _normalize_ocr_text(ocr_result.get("combined_text", ""))
    lines = [l for l in raw_text.splitlines() if not l.startswith("[")]

    product_name, brand = _extract_product_and_brand(ocr_result, raw_text)

    # Nutrition basis detection
    basis = "per 100g"
    if re.search(r"per\s*100\s*ml", raw_text, re.I):
        basis = "per 100ml"
    elif re.search(r"per\s*serving|serving\s*size", raw_text, re.I) and not re.search(r"per\s*100\s*[gm]l?", raw_text, re.I):
        basis = "per serving"

    calories = _find_nutrient(lines, [r"\b(?:energy|calories)\b"], "kcal")
    total_fat = _find_nutrient(lines, [r"\btotal\s+fat\b", r"\bfat\b(?!\s*(?:saturated|trans))"], "g", allow_mg_to_g=True)
    saturated_fat = _find_nutrient(lines, [r"\b(?:saturated\s+fat(?:ty\s+acids)?|sat\.?\s*fat)\b"], "g", allow_mg_to_g=True)
    trans_fat = _find_nutrient(lines, [r"\btrans\s+fat(?:ty\s+acids)?\b"], "g", allow_mg_to_g=True)
    carbohydrates = _find_nutrient(lines, [r"\b(?:total\s+)?carbohydrates?\b", r"\bcarbs?\b"], "g", allow_mg_to_g=True)
    total_sugar = _find_nutrient(lines, [r"\b(?:total\s+)?sugars?\b(?!\s*added)", r"\bof\s+which\s+sugars?\b"], "g", allow_mg_to_g=True)
    added_sugar = _find_nutrient(lines, [r"\badded\s+sugars?\b"], "g", allow_mg_to_g=True)
    protein = _find_nutrient(lines, [r"\bproteins?\b"], "g", allow_mg_to_g=True)
    dietary_fibre = _find_nutrient(lines, [r"\b(?:dietary\s+)?fibr[eo]s?\b"], "g", allow_mg_to_g=True)

    sodium = _find_nutrient(lines, [r"\bsodium\b"], "mg")
    salt = _find_nutrient(lines, [r"\bsalt\b"], "g", allow_mg_to_g=True)
    if sodium is None and salt is not None:
        # Convert salt (g) to approximate sodium (mg): 1g salt ~ 400mg sodium
        sodium = {
            "value": round(salt["value"] * 400.0, 1),
            "unit": "mg",
            "raw_line": f"Derived from {salt['raw_line']}",
            "derived_from_salt": True,
        }

    ingredients = _extract_section_block(
        raw_text,
        [r"\bingredients?\b\s*[:\-]?"],
        [r"\ballergen", r"\bnutrition", r"\bcontains\s+added", r"\bmfg\b", r"\bmanufactured", r"\bfssai", r"\bstore\s+in", r"\bbest\s+before"],
        max_chars=800,
    )
    additives = _extract_additives(ingredients, raw_text)
    allergens = _extract_allergens(raw_text, ingredients)

    dates_batch = _extract_dates_and_batch(raw_text)
    fssai, manufacturer = _extract_fssai_and_manufacturer(raw_text)

    # Veg / Non-Veg determination
    diet_symbol = None
    if re.search(r"\bnon[\-\s]?veg(?:etarian)?\b", raw_text, re.I):
        diet_symbol = "Non-Vegetarian"
    elif re.search(r"\bvegetarian\b|\b100%\s*veg\b", raw_text, re.I):
        diet_symbol = "Vegetarian"
    elif ocr_result.get("diet_symbol_hints"):
        diet_symbol = ocr_result["diet_symbol_hints"][0]

    nutrition = {
        "basis": basis,
        "calories": calories["value"] if calories else None,
        "total_fat_g": total_fat["value"] if total_fat else None,
        "saturated_fat_g": saturated_fat["value"] if saturated_fat else None,
        "trans_fat_g": trans_fat["value"] if trans_fat else None,
        "carbohydrates_g": carbohydrates["value"] if carbohydrates else None,
        "total_sugar_g": total_sugar["value"] if total_sugar else None,
        "added_sugar_g": added_sugar["value"] if added_sugar else None,
        "protein_g": protein["value"] if protein else None,
        "sodium_mg": sodium["value"] if sodium else None,
        "salt_g": salt["value"] if salt else None,
        "dietary_fibre_g": dietary_fibre["value"] if dietary_fibre else None,
    }

    # Check missing / unreadable fields transparently
    missing_fields: List[str] = []
    field_checks = [
        ("Product Name", product_name != "Unidentified Product"),
        ("Calories", nutrition["calories"] is not None),
        ("Total Fat", nutrition["total_fat_g"] is not None),
        ("Saturated Fat", nutrition["saturated_fat_g"] is not None),
        ("Carbohydrates", nutrition["carbohydrates_g"] is not None),
        ("Total Sugar", nutrition["total_sugar_g"] is not None),
        ("Protein", nutrition["protein_g"] is not None),
        ("Sodium / Salt", nutrition["sodium_mg"] is not None),
        ("Dietary Fibre", nutrition["dietary_fibre_g"] is not None),
        ("Ingredients", bool(ingredients)),
        ("Expiry / Best Before Date", bool(dates_batch["expiry_date"])),
        ("Batch Number", bool(dates_batch["batch_number"])),
        ("FSSAI Licence", bool(fssai)),
    ]
    for label, present in field_checks:
        if not present:
            missing_fields.append(label)

    core_nutrition_count = sum(
        1
        for k in ("calories", "total_fat_g", "total_sugar_g", "sodium_mg", "protein_g", "carbohydrates_g")
        if nutrition[k] is not None
    )
    needs_back_label = core_nutrition_count < 2 and not ingredients

    return {
        "product_name": product_name,
        "brand": brand,
        "barcode": barcode or "",
        "nutrition": nutrition,
        "ingredients": ingredients,
        "additives": additives,
        "allergens": allergens,
        "manufacturing_date": dates_batch["manufacturing_date"],
        "expiry_date": dates_batch["expiry_date"],
        "batch_number": dates_batch["batch_number"],
        "manufacturer": manufacturer,
        "fssai_license": fssai,
        "diet_symbol": diet_symbol,
        "missing_fields": missing_fields,
        "needs_back_label": needs_back_label,
        "core_nutrition_count": core_nutrition_count,
    }
