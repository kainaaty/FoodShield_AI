"""Explainable AI food label analyzer using rule-based thresholds and Scikit-learn classification."""

import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

from analysis.insights import build_health_risks, build_ingredient_insights

# Lightweight transparent training corpus for Scikit-learn product category classification
_CATEGORY_TRAINING_SAMPLES = [
    ("cream biscuit cookies digestive wafer rusk wheat flour sugar baking", "Biscuit / Bakery"),
    ("marie biscuit crackers choco chip cookie butter biscuits maida", "Biscuit / Bakery"),
    ("potato chips salted masala crisps nachos extruded corn snack namkeen", "Chips / Savoury Snack"),
    ("tortilla chips spicy puff rings bhujia mixture fried potato", "Chips / Savoury Snack"),
    ("instant noodles masala cup noodles ramen wheat flour seasoning tastemaker", "Instant Noodles"),
    ("hakka noodles vermicelli pasta macaroni spice mix", "Instant Noodles"),
    ("milk chocolate dark chocolate cocoa butter wafer bar candy caramel", "Chocolate / Confectionery"),
    ("hazelnut truffle toffee sweets sugar confectionery cocoa solids", "Chocolate / Confectionery"),
    ("carbonated beverage cola fruit juice mango drink energy drink soda water", "Beverage / Drink"),
    ("iced tea lemonade flavoured milk syrup concentrate liquid beverage", "Beverage / Drink"),
    ("oatmeal breakfast cereal granola cornflakes muesli peanut butter snack", "Packaged Snack / Cereal"),
]

_VECTORIZER = TfidfVectorizer(ngram_range=(1, 2), stop_words="english")
_X_TRAIN = _VECTORIZER.fit_transform([s[0] for s in _CATEGORY_TRAINING_SAMPLES])
_Y_TRAIN = [s[1] for s in _CATEGORY_TRAINING_SAMPLES]
_CATEGORY_CLASSIFIER = LogisticRegression(max_iter=400, C=2.0)
_CATEGORY_CLASSIFIER.fit(_X_TRAIN, _Y_TRAIN)


INGREDIENT_EXPLANATIONS = [
    (
        re.compile(r"\b(?:refined\s+wheat\s+flour|maida|enriched\s+wheat\s+flour)\b", re.I),
        "Refined Wheat Flour (Maida)",
        "Processed wheat flour with most bran and natural fibre removed; commonly used in biscuits, snacks, and noodles.",
    ),
    (
        re.compile(r"\b(?:whole\s+wheat|whole\s+grain|oats|ragi|millets)\b", re.I),
        "Whole Grains / Oats",
        "Unrefined grain ingredients that naturally contribute dietary fibre and micronutrients.",
    ),
    (
        re.compile(r"\b(?:palm\s+oil|palmolein|refined\s+palm)\b", re.I),
        "Palm Oil / Palmolein",
        "Widely used cooking oil in packaged snacks that is relatively high in saturated fat.",
    ),
    (
        re.compile(r"\b(?:hydrogenated\s+vegetable\s+oil|vanaspati|partially\s+hydrogenated)\b", re.I),
        "Hydrogenated Vegetable Fat",
        "Processed solid fat that may contribute saturated or trans fats depending on processing.",
    ),
    (
        re.compile(r"\b(?:high\s+fructose\s+corn\s+syrup|liquid\s+glucose|invert\s+sugar|sugar|sucrose|dextrose)\b", re.I),
        "Added Sweeteners / Sugars",
        "Simple sugars used for sweetness, browning, or texture; high intake adds quick calories without fibre.",
    ),
    (
        re.compile(r"\b(?:maltodextrin)\b", re.I),
        "Maltodextrin",
        "A refined starch-derived carbohydrate used as a thickener, filler, or flavour carrier.",
    ),
    (
        re.compile(r"\b(?:milk\s+solids|whey|skimmed\s+milk|butter|cheese)\b", re.I),
        "Dairy / Milk Derivatives",
        "Milk-based ingredients providing protein and creaminess; also a major declared allergen.",
    ),
]


def classify_product_category(product_name: str, ingredients: str) -> Dict[str, Any]:
    """Use Scikit-learn TF-IDF + LogisticRegression to infer product category transparently."""
    text = f"{product_name or ''} {ingredients or ''}".strip()
    if len(text) < 3:
        return {"category": "Unclassified Packaged Food", "confidence": 0.0}
    vec = _VECTORIZER.transform([text])
    probs = _CATEGORY_CLASSIFIER.predict_proba(vec)[0]
    best_idx = int(probs.argmax())
    best_prob = float(probs[best_idx])
    category = _CATEGORY_CLASSIFIER.classes_[best_idx]
    if best_prob < 0.22:
        category = "Packaged Food / General"
    return {"category": category, "confidence": round(best_prob, 2)}


def _classify_level(value: Optional[float], low_max: float, mod_max: float) -> str:
    if value is None:
        return "unknown"
    if value <= low_max:
        return "low"
    if value <= mod_max:
        return "moderate"
    return "high"


def _check_expiry_status(expiry_text: Optional[str]) -> Dict[str, Any]:
    """Check parsed expiry string against today's date when formatted as a calendar date."""
    if not expiry_text:
        return {"status": "missing", "message": "Expiry or best-before date was not clearly detected on the label."}

    # Try common numeric and month-year date formats
    cleaned = expiry_text.strip()
    formats = ["%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%d/%m/%y", "%d-%m-%y", "%d %b %Y", "%d %B %Y", "%b %Y", "%B %Y", "%m/%Y", "%m-%Y"]
    parsed_dt = None
    for fmt in formats:
        try:
            parsed_dt = datetime.strptime(cleaned, fmt)
            break
        except ValueError:
            continue

    if parsed_dt is not None:
        today = datetime.now()
        if parsed_dt.date() < today.date():
            return {
                "status": "expired",
                "message": f"Printed expiry date ({cleaned}) appears to be in the past. Verify the physical packet before consuming.",
            }
        return {"status": "valid", "message": f"Printed expiry/best-before date ({cleaned}) is within date."}

    return {"status": "present", "message": f"Expiry statement detected: '{cleaned}'. Confirm against manufacturing date on pack."}


def analyze_product_data(extracted: Dict[str, Any]) -> Dict[str, Any]:
    """
    Perform transparent, explainable consumer food analysis using actual extracted values.
    Never makes medical/disease claims and clearly flags missing information.
    """
    product_name = extracted.get("product_name") or "Unidentified Product"
    nutrition = extracted.get("nutrition") or {}
    ingredients = extracted.get("ingredients") or ""
    additives = extracted.get("additives") or []
    allergens = extracted.get("allergens") or []
    basis = nutrition.get("basis") or "per 100g"

    cat_info = classify_product_category(product_name, ingredients)
    is_beverage = "Beverage" in cat_info["category"] or "100ml" in basis.lower()

    calories = nutrition.get("calories")
    sugar = nutrition.get("total_sugar_g")
    added_sugar = nutrition.get("added_sugar_g")
    sodium = nutrition.get("sodium_mg")
    total_fat = nutrition.get("total_fat_g")
    sat_fat = nutrition.get("saturated_fat_g")
    trans_fat = nutrition.get("trans_fat_g")
    protein = nutrition.get("protein_g")
    fibre = nutrition.get("dietary_fibre_g")

    # Classify nutrient levels using consumer-friendly per-100g / per-100ml benchmarks
    sugar_level = _classify_level(sugar, 2.5 if is_beverage else 5.0, 8.0 if is_beverage else 15.0)
    sodium_level = _classify_level(sodium, 120.0, 500.0)
    sat_fat_level = _classify_level(sat_fat, 1.5, 5.0)
    fat_level = _classify_level(total_fat, 3.0, 17.5)
    calorie_level = _classify_level(calories, 150.0, 400.0)

    positive_observations: List[str] = []
    nutritional_concerns: List[str] = []
    allergen_warnings: List[str] = []
    ingredient_explanations: List[Dict[str, str]] = []
    recommendations: List[str] = []

    # Sugar checks
    if sugar is not None:
        if sugar_level == "high":
            nutritional_concerns.append(
                f"High in Sugar ({sugar}g {basis}): This product contains a relatively high amount of sugar."
            )
            recommendations.append("Check the serving size and compare sugar content with similar options before purchasing.")
        elif sugar_level == "moderate":
            nutritional_concerns.append(f"Moderate Sugar ({sugar}g {basis}): Watch portion size if tracking daily sugar intake.")
        else:
            positive_observations.append(f"Low in Sugar ({sugar}g {basis}).")

    if added_sugar is not None and added_sugar > 10.0:
        nutritional_concerns.append(f"Added Sugar is notable ({added_sugar}g {basis}).")

    # Sodium checks
    if sodium is not None:
        if sodium_level == "high":
            nutritional_concerns.append(
                f"High in Sodium ({sodium}mg {basis}): Consider consuming in moderation and balancing with lower-sodium foods."
            )
            recommendations.append("Keep portion sizes moderate if you are limiting daily salt or sodium intake.")
        elif sodium_level == "moderate":
            nutritional_concerns.append(f"Moderate Sodium ({sodium}mg {basis}).")
        else:
            positive_observations.append(f"Low Sodium ({sodium}mg {basis}).")

    # Saturated & Trans fat checks
    if sat_fat is not None:
        if sat_fat_level == "high":
            nutritional_concerns.append(f"High in Saturated Fat ({sat_fat}g {basis}).")
        elif sat_fat_level == "moderate":
            nutritional_concerns.append(f"Moderate Saturated Fat ({sat_fat}g {basis}).")
        else:
            positive_observations.append(f"Low in Saturated Fat ({sat_fat}g {basis}).")
    elif total_fat is not None and fat_level == "high":
        nutritional_concerns.append(f"High Total Fat ({total_fat}g {basis}).")

    if trans_fat is not None:
        if trans_fat > 0.2:
            nutritional_concerns.append(f"Trans Fat Detected ({trans_fat}g {basis}): Check ingredient oils carefully.")
        else:
            positive_observations.append(f"Minimal or zero declared Trans Fat ({trans_fat}g {basis}).")

    # Calories
    if calories is not None:
        if calorie_level == "high":
            nutritional_concerns.append(f"Calorie-Dense ({calories} kcal {basis}): Easy to consume excess energy in large servings.")

    # Protein & Fibre positives
    if protein is not None and protein >= 6.0:
        positive_observations.append(f"Good Protein Content ({protein}g {basis}).")
    if fibre is not None and fibre >= 3.0:
        positive_observations.append(f"Provides Dietary Fibre ({fibre}g {basis}).")

    # Additives & preservatives
    if additives:
        nutritional_concerns.append(
            f"Additives / Preservatives Detected ({len(additives)}): {', '.join(additives[:5])}{'...' if len(additives) > 5 else ''}."
        )
        recommendations.append("Review the listed additives and compare with minimally processed alternatives if preferred.")
    elif ingredients:
        positive_observations.append("No common synthetic INS/E-number additives or preservatives matched in readable ingredients.")

    # Allergens
    if allergens:
        for al in allergens:
            allergen_warnings.append(f"Declared or detected allergen: {al}. Verify the pack warning if you have food sensitivities.")
    elif ingredients:
        allergen_warnings.append("No common major allergens matched in readable text; always confirm the physical allergen box on the pack.")

    # Ingredient explanations
    for pat, title, desc in INGREDIENT_EXPLANATIONS:
        if pat.search(ingredients):
            ingredient_explanations.append({"ingredient": title, "explanation": desc})

    # Expiry check
    expiry_check = _check_expiry_status(extracted.get("expiry_date"))
    if expiry_check["status"] == "expired":
        nutritional_concerns.insert(0, expiry_check["message"])
        recommendations.insert(0, "Do not consume an expired product; check the date stamped on the physical package.")

    # Missing fields
    missing_info = list(extracted.get("missing_fields") or [])
    if extracted.get("needs_back_label"):
        recommendations.insert(
            0,
            "Nutrition facts and ingredients were not visible. Upload a clear photo of the back label for a complete analysis.",
        )

    if not recommendations:
        recommendations.append("Enjoy as part of a balanced diet and always verify serving size and physical pack dates.")

    # Pick most prominent headline alert for Screen 3
    primary_alert = {"severity": "info", "title": "Label Summary", "message": "Review the extracted values and serving size before purchase."}
    if expiry_check["status"] == "expired":
        primary_alert = {"severity": "high", "title": "Check Expiry Date", "message": expiry_check["message"]}
    elif sodium_level == "high":
        primary_alert = {"severity": "high", "title": "High in Sodium", "message": "Consider consuming in moderation."}
    elif sugar_level == "high":
        primary_alert = {"severity": "high", "title": "High in Sugar", "message": "Check the serving size and compare with similar products before purchasing."}
    elif sat_fat_level == "high":
        primary_alert = {"severity": "high", "title": "High in Saturated Fat", "message": "Consider moderation or lower-saturated-fat options."}
    elif extracted.get("needs_back_label"):
        primary_alert = {"severity": "warning", "title": "Back Label Needed", "message": "Upload the back nutrition & ingredients label for full analysis."}
    elif nutritional_concerns:
        primary_alert = {"severity": "warning", "title": "Moderate Concerns Found", "message": nutritional_concerns[0]}
    elif positive_observations:
        primary_alert = {"severity": "good", "title": "Balanced Nutrition Signals", "message": positive_observations[0]}

    # Build consumer-friendly summary paragraph
    summary_parts = []
    if primary_alert["severity"] == "high":
        summary_parts.append(f"{primary_alert['title']}. {primary_alert['message']}")
    elif extracted.get("needs_back_label"):
        summary_parts.append("Nutrition information is incomplete from the uploaded image(s); please upload the back label.")
    else:
        summary_parts.append("Analysis completed using the nutrition and ingredient details extracted from the uploaded packet.")
    if allergens:
        summary_parts.append(f"Allergens detected: {', '.join(allergens)}.")

    result = {
        "product_category": cat_info["category"],
        "category_confidence": cat_info["confidence"],
        "levels": {
            "calories": calorie_level,
            "sugar": sugar_level,
            "sodium": sodium_level,
            "total_fat": fat_level,
            "saturated_fat": sat_fat_level,
        },
        "primary_alert": primary_alert,
        "summary": " ".join(summary_parts),
        "positive_observations": positive_observations,
        "nutritional_concerns": nutritional_concerns,
        "allergen_warnings": allergen_warnings,
        "ingredient_explanations": ingredient_explanations,
        "expiry_check": expiry_check,
        "missing_information": missing_info,
        "recommendations": recommendations,
        "disclaimer": "FoodShield AI provides transparent label-based consumer summaries and does not make medical, diagnostic, or disease claims.",
    }
    result["ingredient_insights"] = build_ingredient_insights(extracted)
    result["health_risks"] = build_health_risks(extracted, result)
    return result
