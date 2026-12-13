"""Transparent 1-to-5 FoodShield Star Rating calculator using extracted product data."""

from typing import Any, Dict, List


def calculate_star_rating(extracted: Dict[str, Any], analysis: Dict[str, Any]) -> Dict[str, Any]:
    """
    Calculate a transparent 1.0 to 5.0 FoodShield Star Rating strictly from extracted values.
    Returns rating score, label, criteria breakdown, unavailable fields, and disclaimer.
    """
    nutrition = extracted.get("nutrition") or {}
    additives = extracted.get("additives") or []
    core_count = int(extracted.get("core_nutrition_count") or 0)

    # Do not give a misleading high rating when essential nutrition data is missing
    if core_count < 2:
        return {
            "stars": None,
            "score_100": None,
            "label": "Insufficient Label Data",
            "status": "incomplete",
            "explanation": (
                "Essential nutritional information could not be read from the uploaded image(s). "
                "Please upload a clear photo of the back nutrition label to calculate a FoodShield star rating."
            ),
            "criteria_breakdown": [],
            "unavailable_criteria": [
                "Calories",
                "Total Sugar",
                "Sodium / Salt",
                "Total & Saturated Fat",
                "Ingredients / Additives",
            ],
            "disclaimer": "FoodShield star rating is an informational consumer summary based on visible label values, not an official scientific safety certification.",
        }

    score = 80.0  # Baseline out of 100
    breakdown: List[Dict[str, Any]] = []
    unavailable: List[str] = []

    levels = analysis.get("levels") or {}
    sugar = nutrition.get("total_sugar_g")
    added_sugar = nutrition.get("added_sugar_g")
    sodium = nutrition.get("sodium_mg")
    sat_fat = nutrition.get("saturated_fat_g")
    total_fat = nutrition.get("total_fat_g")
    trans_fat = nutrition.get("trans_fat_g")
    calories = nutrition.get("calories")
    protein = nutrition.get("protein_g")
    fibre = nutrition.get("dietary_fibre_g")

    # 1. Sugar
    if sugar is not None:
        lvl = levels.get("sugar", "moderate")
        delta = 6 if lvl == "low" else (-6 if lvl == "moderate" else -18)
        score += delta
        breakdown.append({"criterion": "Total Sugar", "value": f"{sugar} g", "impact": delta, "note": f"{lvl.title()} sugar level"})
    else:
        unavailable.append("Total Sugar")

    if added_sugar is not None and added_sugar > 10.0:
        score -= 7
        breakdown.append({"criterion": "Added Sugar", "value": f"{added_sugar} g", "impact": -7, "note": "Elevated added sugar"})

    # 2. Sodium
    if sodium is not None:
        lvl = levels.get("sodium", "moderate")
        delta = 6 if lvl == "low" else (-5 if lvl == "moderate" else -16)
        score += delta
        breakdown.append({"criterion": "Sodium", "value": f"{sodium} mg", "impact": delta, "note": f"{lvl.title()} sodium level"})
    else:
        unavailable.append("Sodium / Salt")

    # 3. Saturated Fat / Total Fat
    if sat_fat is not None:
        lvl = levels.get("saturated_fat", "moderate")
        delta = 5 if lvl == "low" else (-4 if lvl == "moderate" else -14)
        score += delta
        breakdown.append({"criterion": "Saturated Fat", "value": f"{sat_fat} g", "impact": delta, "note": f"{lvl.title()} saturated fat"})
    elif total_fat is not None:
        lvl = levels.get("total_fat", "moderate")
        delta = 3 if lvl == "low" else (-3 if lvl == "moderate" else -10)
        score += delta
        breakdown.append({"criterion": "Total Fat", "value": f"{total_fat} g", "impact": delta, "note": f"{lvl.title()} total fat (saturated fat not visible)"})
        unavailable.append("Saturated Fat")
    else:
        unavailable.append("Fat Content")

    # 4. Trans Fat
    if trans_fat is not None:
        if trans_fat > 0.2:
            score -= 15
            breakdown.append({"criterion": "Trans Fat", "value": f"{trans_fat} g", "impact": -15, "note": "Trans fat above 0.2g"})
        else:
            score += 2
            breakdown.append({"criterion": "Trans Fat", "value": f"{trans_fat} g", "impact": 2, "note": "Minimal/zero trans fat"})

    # 5. Calorie Density
    if calories is not None:
        if calories > 480:
            score -= 6
            breakdown.append({"criterion": "Calorie Density", "value": f"{calories} kcal", "impact": -6, "note": "Energy-dense profile"})
        elif calories <= 180:
            score += 4
            breakdown.append({"criterion": "Calorie Density", "value": f"{calories} kcal", "impact": 4, "note": "Moderate/low calorie density"})
    else:
        unavailable.append("Calories")

    # 6. Protein & Fibre positives
    if protein is not None:
        if protein >= 8.0:
            score += 6
            breakdown.append({"criterion": "Protein", "value": f"{protein} g", "impact": 6, "note": "Good protein contribution"})
    else:
        unavailable.append("Protein")

    if fibre is not None:
        if fibre >= 3.5:
            score += 6
            breakdown.append({"criterion": "Dietary Fibre", "value": f"{fibre} g", "impact": 6, "note": "Helpful fibre content"})
    else:
        unavailable.append("Dietary Fibre")

    # 7. Additives & Preservatives
    if extracted.get("ingredients"):
        n_add = len(additives)
        if n_add == 0:
            score += 5
            breakdown.append({"criterion": "Additives & Preservatives", "value": "None detected", "impact": 5, "note": "Simple ingredient profile"})
        elif n_add <= 2:
            score -= 4
            breakdown.append({"criterion": "Additives & Preservatives", "value": f"{n_add} detected", "impact": -4, "note": "Minor additives detected"})
        else:
            penalty = min(14, 4 + (n_add - 2) * 3)
            score -= penalty
            breakdown.append({"criterion": "Additives & Preservatives", "value": f"{n_add} detected", "impact": -penalty, "note": "Multiple additives/preservatives listed"})
    else:
        unavailable.append("Ingredients / Additives")

    # Clamp score 10..100 and map to 1.0..5.0 in 0.5 increments
    clamped = max(10.0, min(100.0, score))
    raw_stars = 1.0 + (clamped - 10.0) / 90.0 * 4.0
    # If core data is partial (2-3 fields only), cap at 4.0 to avoid misleading 5-star scores
    if core_count < 4 and raw_stars > 4.0:
        raw_stars = 4.0
    stars = round(raw_stars * 2.0) / 2.0
    stars = max(1.0, min(5.0, stars))

    if stars >= 4.5:
        label = "Better overall profile"
    elif stars >= 3.5:
        label = "Generally good"
    elif stars >= 2.5:
        label = "Moderate; check specific concerns"
    elif stars >= 1.5:
        label = "Several concerns identified"
    else:
        label = "Significant concerns identified; verify before purchase"

    negatives = [b["criterion"] for b in breakdown if b["impact"] < 0]
    positives = [b["criterion"] for b in breakdown if b["impact"] > 0]
    explanation_parts = [f"Assigned {stars:.1f}/5 ({label}) based on {len(breakdown)} evaluated label criteria."]
    if negatives:
        explanation_parts.append(f"Factors lowering the score: {', '.join(negatives)}.")
    if positives:
        explanation_parts.append(f"Positive contributors: {', '.join(positives)}.")
    if unavailable:
        explanation_parts.append(f"Unavailable on scanned label: {', '.join(unavailable)}.")

    return {
        "stars": stars,
        "score_100": round(clamped, 1),
        "label": label,
        "status": "complete" if core_count >= 4 else "partial",
        "explanation": " ".join(explanation_parts),
        "criteria_breakdown": breakdown,
        "unavailable_criteria": unavailable,
        "disclaimer": "FoodShield star rating is an informational consumer summary based on visible label values, not an official scientific safety certification.",
    }
