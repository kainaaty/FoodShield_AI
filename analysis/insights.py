"""Ingredient Insights and Health Issues & Risks analysis builders."""

import re
from typing import Any, Dict, List, Set

# Comprehensive consumer knowledge base for detected ingredients & INS/E codes
INGREDIENT_KNOWLEDGE_BASE: List[Dict[str, Any]] = [
    {
        "pattern": re.compile(r"\b(?:ins|e)\s*[-]?\s*471\b|mono[\-\s]*and[\-\s]*diglycerides", re.I),
        "name": "Emulsifier (Mono- and Diglycerides of Fatty Acids)",
        "ins_code": "INS 471",
        "purpose": "Emulsifier & Stabilizer",
        "why_used": "Helps oil and water blend smoothly together and keeps baked goods, spreads, and snacks soft for longer.",
        "concerns": "Usually tolerated in small food amounts; high intake of emulsified ultra-processed foods may cause mild digestive sensitivity in some people.",
        "simple_summary": "Keeps fats and moisture evenly mixed so the texture stays smooth and uniform.",
        "icon": "droplet",
        "tag_type": "additive",
    },
    {
        "pattern": re.compile(r"\b(?:ins|e)\s*[-]?\s*322\b|soy\s+lecithin|lecithin", re.I),
        "name": "Lecithin (Emulsifier)",
        "ins_code": "INS 322",
        "purpose": "Emulsifier",
        "why_used": "Stops cocoa butter, oils, and sugars from separating in chocolates, biscuits, and bakery products.",
        "concerns": "Generally safe for most people; if derived from soy, it matters for individuals with a soy allergy.",
        "simple_summary": "A common plant-derived mixer that gives chocolates and biscuits a consistent texture.",
        "icon": "droplet",
        "tag_type": "additive",
    },
    {
        "pattern": re.compile(r"\b(?:ins|e)\s*[-]?\s*500(?:\s*\(?[ivx]+\)?)?\b|sodium\s+(?:bi)?carbonate|baking\s+soda", re.I),
        "name": "Raising Agent (Sodium Bicarbonate)",
        "ins_code": "INS 500",
        "purpose": "Raising / Leavening Agent",
        "why_used": "Releases tiny gas bubbles during baking so biscuits, cakes, and crackers rise and turn light and crisp.",
        "concerns": "Safe in standard baked quantities, though it adds a small amount of sodium; very large amounts can cause mild stomach gas or bloating.",
        "simple_summary": "Baking soda that makes biscuits and baked snacks airy and crunchy.",
        "icon": "sparkles",
        "tag_type": "additive",
    },
    {
        "pattern": re.compile(r"\b(?:ins|e)\s*[-]?\s*503(?:\s*\(?[ivx]+\)?)?\b|ammonium\s+(?:bi)?carbonate", re.I),
        "name": "Raising Agent (Ammonium Bicarbonate)",
        "ins_code": "INS 503",
        "purpose": "Raising Agent",
        "why_used": "Creates crispness and lift in thin biscuits and cookies during high-heat baking.",
        "concerns": "Evaporates mostly during baking; rarely causes concern in finished packaged biscuits.",
        "simple_summary": "A traditional biscuit-baking agent that helps create a light crunch.",
        "icon": "sparkles",
        "tag_type": "additive",
    },
    {
        "pattern": re.compile(r"\b(?:ins|e)\s*[-]?\s*450\b|diphosphates?|pyrophosphates?", re.I),
        "name": "Raising Agent / Stabilizer (Diphosphates)",
        "ins_code": "INS 450",
        "purpose": "Raising Agent & Texture Stabilizer",
        "why_used": "Works with baking soda to control when dough rises and helps retain moisture in processed foods.",
        "concerns": "People with kidney conditions are often advised to watch total added phosphate intake; occasional moderate intake is generally tolerated.",
        "simple_summary": "A phosphate helper used to control dough rising and texture.",
        "icon": "sparkles",
        "tag_type": "additive",
    },
    {
        "pattern": re.compile(r"\binvert\s+sugar(?:\s+syrup)?\b", re.I),
        "name": "Invert Sugar / Invert Sugar Syrup",
        "ins_code": "Not assigned (Sugar ingredient)",
        "purpose": "Sweetener & Moisture Retainer",
        "why_used": "Sweeter than regular table sugar and keeps biscuits, cakes, and confectioneries soft and golden-brown.",
        "concerns": "Acts as a fast-absorbing added sugar; frequent high intake can contribute to blood sugar spikes, tooth decay, and excess calorie intake.",
        "simple_summary": "A liquid form of simple sugar used to boost sweetness, browning, and shelf softness.",
        "icon": "cube",
        "tag_type": "sugar",
    },
    {
        "pattern": re.compile(r"\b(?:high\s+fructose\s+corn\s+syrup|hfcs|liquid\s+glucose|glucose\s+syrup|corn\s+syrup)\b", re.I),
        "name": "Liquid Glucose / Corn Syrup",
        "ins_code": "Not assigned (Sugar syrup)",
        "purpose": "Sweetener & Thickener",
        "why_used": "Adds sweetness, prevents sugar crystallization in candies/drinks, and gives chewy texture.",
        "concerns": "Concentrated added sugar that raises calorie density and glycemic load if consumed frequently.",
        "simple_summary": "A refined sugar syrup commonly found in sweets, biscuits, and sugary beverages.",
        "icon": "cube",
        "tag_type": "sugar",
    },
    {
        "pattern": re.compile(r"\b(?:ins|e)\s*[-]?\s*211\b|sodium\s+benzoate", re.I),
        "name": "Preservative (Sodium Benzoate)",
        "ins_code": "INS 211",
        "purpose": "Preservative",
        "why_used": "Prevents mould, yeast, and bacterial spoilage in acidic drinks, sauces, and packaged beverages.",
        "concerns": "May trigger mild skin, throat, or stomach sensitivity in sensitive individuals; frequently paired with acidic ingredients.",
        "simple_summary": "Keeps bottled drinks and tangy foods fresh on the shelf longer.",
        "icon": "shield",
        "tag_type": "preservative",
    },
    {
        "pattern": re.compile(r"\b(?:ins|e)\s*[-]?\s*202\b|potassium\s+sorbate", re.I),
        "name": "Preservative (Potassium Sorbate)",
        "ins_code": "INS 202",
        "purpose": "Preservative",
        "why_used": "Inhibits mould and yeast growth in baked goods, dairy snacks, and drinks.",
        "concerns": "Low toxicity in regulated amounts; rare mild sensitivity reported in sensitive consumers.",
        "simple_summary": "Protects packaged foods from growing mould during storage.",
        "icon": "shield",
        "tag_type": "preservative",
    },
    {
        "pattern": re.compile(r"\b(?:ins|e)\s*[-]?\s*319\b|\btbhq\b", re.I),
        "name": "Antioxidant / Preservative (TBHQ)",
        "ins_code": "INS 319",
        "purpose": "Synthetic Antioxidant",
        "why_used": "Prevents cooking oils in fried chips and snacks from turning rancid and losing crunch.",
        "concerns": "Strict regulatory limits apply; excessive intake above permitted limits is discouraged, so avoid over-relying on fried packaged snacks.",
        "simple_summary": "Keeps fried snack oils from spoiling on the shelf.",
        "icon": "shield",
        "tag_type": "preservative",
    },
    {
        "pattern": re.compile(r"\b(?:ins|e)\s*[-]?\s*102\b|tartrazine", re.I),
        "name": "Artificial Colour (Tartrazine)",
        "ins_code": "INS 102",
        "purpose": "Artificial Food Colour",
        "why_used": "Gives drinks, candies, and snacks a bright yellow or citrus appearance.",
        "concerns": "Can cause sensitivity reactions (such as hives or mild airway irritation) in a small number of sensitive people and is flagged on children's snacks in several regions.",
        "simple_summary": "A synthetic yellow food dye used purely for visual colour.",
        "icon": "palette",
        "tag_type": "colour",
    },
    {
        "pattern": re.compile(r"\b(?:ins|e)\s*[-]?\s*(110|129|133|122|124)\b|sunset\s+yellow|allura\s+red|brilliant\s+blue", re.I),
        "name": "Artificial Food Colour",
        "ins_code": "INS 110 / 129 / 133",
        "purpose": "Synthetic Colouring Agent",
        "why_used": "Makes candies, drinks, and flavoured snacks look vibrant and uniform.",
        "concerns": "Adds no nutritional value; some sensitive individuals or children may react to certain synthetic dyes.",
        "simple_summary": "A synthetic dye added solely to enhance colour.",
        "icon": "palette",
        "tag_type": "colour",
    },
    {
        "pattern": re.compile(r"\b(?:artificial|nature[\-\s]+identical|synthetic)\s+flavou?r(?:ing)?(?:\s+substances?)?\b", re.I),
        "name": "Artificial / Nature-Identical Flavours",
        "ins_code": "Flavouring (No INS required)",
        "purpose": "Flavouring Agent",
        "why_used": "Creates consistent chocolate, vanilla, fruit, or masala taste at low cost without spoiling.",
        "concerns": "Generally permitted in tiny quantities; exact chemical blends are rarely itemized, which may matter to consumers avoiding ultra-processed additives.",
        "simple_summary": "Lab-crafted aroma compounds used to give strong, consistent flavour.",
        "icon": "palette",
        "tag_type": "flavour",
    },
    {
        "pattern": re.compile(r"\b(?:ins|e)\s*[-]?\s*621\b|monosodium\s+glutamate|\bmsg\b", re.I),
        "name": "Flavour Enhancer (Monosodium Glutamate)",
        "ins_code": "INS 621",
        "purpose": "Flavour Enhancer",
        "why_used": "Boosts savoury umami taste in instant noodles, chips seasonings, and spice tastemakers.",
        "concerns": "Adds sodium and may cause temporary flushing, headache, or thirst in MSG-sensitive individuals when eaten in large amounts.",
        "simple_summary": "Intensifies savoury/umami flavour in noodle seasonings and salty snacks.",
        "icon": "sparkles",
        "tag_type": "additive",
    },
    {
        "pattern": re.compile(r"\b(?:ins|e)\s*[-]?\s*330\b|citric\s+acid", re.I),
        "name": "Acidity Regulator (Citric Acid)",
        "ins_code": "INS 330",
        "purpose": "Acidity Regulator & Preservative Helper",
        "why_used": "Adds tangy taste and helps keep pH balanced so drinks and sauces stay fresh.",
        "concerns": "Safe for most people; high acidity in frequent sour drinks can irritate sensitive stomachs or wear tooth enamel.",
        "simple_summary": "A mild food acid used for tanginess and freshness.",
        "icon": "leaf",
        "tag_type": "additive",
    },
    {
        "pattern": re.compile(r"\b(?:ins|e)\s*[-]?\s*412\b|guar\s+gum", re.I),
        "name": "Thickener / Stabilizer (Guar Gum)",
        "ins_code": "INS 412",
        "purpose": "Thickener & Stabilizer",
        "why_used": "Improves dough elasticity in noodles and adds body to sauces and drinks.",
        "concerns": "A plant-derived soluble fibre; large amounts may cause mild bloating or gas in people with sensitive digestion.",
        "simple_summary": "A plant gum that thickens texture and binds moisture.",
        "icon": "leaf",
        "tag_type": "additive",
    },
    {
        "pattern": re.compile(r"\b(?:ins|e)\s*[-]?\s*415\b|xanthan\s+gum", re.I),
        "name": "Thickener / Stabilizer (Xanthan Gum)",
        "ins_code": "INS 415",
        "purpose": "Thickener & Stabilizer",
        "why_used": "Keeps dressings, sauces, and gluten-free mixes thick and smooth without separating.",
        "concerns": "Generally safe; higher intakes can occasionally cause mild digestive bloating.",
        "simple_summary": "A fermented thickener that holds liquids and particles evenly together.",
        "icon": "leaf",
        "tag_type": "additive",
    },
    {
        "pattern": re.compile(r"\b(?:refined\s+wheat\s+flour|maida|enriched\s+wheat\s+flour)\b", re.I),
        "name": "Refined Wheat Flour (Maida)",
        "ins_code": "Base Grain Ingredient",
        "purpose": "Base Structure & Starch",
        "why_used": "Provides soft dough, crispness, and smooth texture in biscuits, noodles, and baked snacks.",
        "concerns": "Stripped of most natural wheat fibre and bran; digests quickly, contains gluten (wheat allergen), and offers less fullness than whole wheat.",
        "simple_summary": "Finely milled white wheat flour; low in natural fibre and contains gluten.",
        "icon": "grain",
        "tag_type": "base",
    },
    {
        "pattern": re.compile(r"\b(?:palm\s+oil|palmolein|refined\s+palm)\b", re.I),
        "name": "Refined Palm Oil / Palmolein",
        "ins_code": "Cooking Fat / Oil",
        "purpose": "Frying Medium & Texture Fat",
        "why_used": "Heat-stable oil that gives chips, noodles, and biscuits crispness and longer shelf life.",
        "concerns": "Relatively high in saturated fat (~45–50%), so frequent consumption of fried palm-oil snacks raises saturated fat intake.",
        "simple_summary": "A heat-stable vegetable oil high in saturated fat.",
        "icon": "droplet",
        "tag_type": "fat",
    },
    {
        "pattern": re.compile(r"\bmaltodextrin\b", re.I),
        "name": "Maltodextrin",
        "ins_code": "Starch Derivative",
        "purpose": "Bulking Agent & Flavour Carrier",
        "why_used": "Helps dry seasoning powders stick evenly to chips and adds body without strong sweetness.",
        "concerns": "High glycemic index carbohydrate that absorbs rapidly into the bloodstream.",
        "simple_summary": "A fast-digesting starch powder used to carry seasonings and add bulk.",
        "icon": "cube",
        "tag_type": "sugar",
    },
    {
        "pattern": re.compile(r"\b(?:whole\s+grain|rolled\s+oats|oats|whole\s+wheat|ragi|millets)\b", re.I),
        "name": "Whole Grains / Oats",
        "ins_code": "Whole Food Ingredient",
        "purpose": "Nutrient-Dense Base Ingredient",
        "why_used": "Supplies natural dietary fibre, plant protein, and steady energy.",
        "concerns": "Generally beneficial; oats/whole wheat may still be relevant if you have gluten or grain sensitivities.",
        "simple_summary": "Unrefined grains that retain natural fibre and nutrients.",
        "icon": "leaf",
        "tag_type": "positive",
    },
    {
        "pattern": re.compile(r"\b(?:milk\s+solids|whey|skimmed\s+milk|butter|cheese)\b", re.I),
        "name": "Milk Solids / Dairy Derivatives",
        "ins_code": "Dairy Ingredient",
        "purpose": "Creaminess, Flavour & Protein",
        "why_used": "Adds milky richness, browning, and protein to biscuits, chocolates, and snack seasonings.",
        "concerns": "Contains milk proteins and lactose; unsuitable for people with milk allergy or lactose intolerance.",
        "simple_summary": "Concentrated dairy powder providing rich taste and milk protein.",
        "icon": "droplet",
        "tag_type": "allergen",
    },
]

_INS_GENERIC_RE = re.compile(r"\b(?:INS|E)\s*[-]?\s*(\d{3,4}[a-z]?)\b", re.I)


def build_ingredient_insights(extracted: Dict[str, Any]) -> Dict[str, Any]:
    """
    Build detailed Ingredient Insights cards from the scanned product's actual
    ingredients, additives, and INS/E codes. Never fabricates unprinted ingredients.
    """
    ingredients_text = (extracted.get("ingredients") or "").strip()
    additives_list = extracted.get("additives") or []
    search_space = f"{ingredients_text}\n{' '.join(additives_list)}".strip()

    if not search_space:
        return {
            "available": False,
            "product_name": extracted.get("product_name") or "Unidentified Product",
            "total_detected": 0,
            "items": [],
            "raw_ingredients": "",
            "note": "No ingredients list was readable in the uploaded image(s). Upload a clear back-label photo to inspect ingredient insights.",
        }

    items: List[Dict[str, Any]] = []
    matched_ins_codes: Set[str] = set()

    for entry in INGREDIENT_KNOWLEDGE_BASE:
        if entry["pattern"].search(search_space):
            items.append(
                {
                    "name": entry["name"],
                    "ins_code": entry["ins_code"],
                    "purpose": entry["purpose"],
                    "why_used": entry["why_used"],
                    "concerns": entry["concerns"],
                    "simple_summary": entry["simple_summary"],
                    "icon": entry["icon"],
                    "tag_type": entry["tag_type"],
                }
            )
            for m in _INS_GENERIC_RE.finditer(entry["ins_code"]):
                matched_ins_codes.add(m.group(1).upper())

    # Capture any additional INS/E code printed on the label not in the curated table above
    for m in _INS_GENERIC_RE.finditer(search_space):
        code = m.group(1).upper()
        base_digits = re.match(r"^\d+", code)
        base_str = base_digits.group(0) if base_digits else code
        if code in matched_ins_codes or base_str in matched_ins_codes:
            continue
        matched_ins_codes.add(code)
        num_val = int(base_str) if base_str.isdigit() else 0
        if 100 <= num_val <= 199:
            purpose = "Food Colouring Additive"
            why = "Used to restore or enhance visual colour in packaged foods."
        elif 200 <= num_val <= 299:
            purpose = "Preservative"
            why = "Helps prevent spoilage from microbes or mould during shelf storage."
        elif 300 <= num_val <= 399:
            purpose = "Antioxidant / Acidity Regulator"
            why = "Protects fats from rancidity and balances acidity."
        elif 400 <= num_val <= 499:
            purpose = "Thickener, Stabilizer, or Emulsifier"
            why = "Maintains smooth texture and stops ingredients from separating."
        elif 500 <= num_val <= 599:
            purpose = "Acidity Regulator / Anti-Caking / Raising Agent"
            why = "Helps baking rise, keeps powders free-flowing, or adjusts pH."
        elif 600 <= num_val <= 699:
            purpose = "Flavour Enhancer"
            why = "Amplifies savoury taste in seasoned foods."
        elif 900 <= num_val <= 999:
            purpose = "Sweetener / Glazing / Processing Agent"
            why = "Provides sweetness or surface finish."
        else:
            purpose = "Permitted Food Additive"
            why = "Included for texture, flavour, or shelf-life stability."

        items.append(
            {
                "name": f"Food Additive (INS {code})",
                "ins_code": f"INS {code}",
                "purpose": purpose,
                "why_used": why,
                "concerns": "Check overall additive count and consume ultra-processed foods in moderation if sensitive.",
                "simple_summary": f"Declared additive INS {code} ({purpose.lower()}) printed on the packet label.",
                "icon": "sparkles",
                "tag_type": "additive",
            }
        )

    # Also summarize any plain-text base ingredients if few structured matches were triggered
    if not items and ingredients_text:
        tokens = [t.strip() for t in re.split(r"[,;]+", ingredients_text) if len(t.strip()) >= 2]
        for tok in tokens[:8]:
            items.append(
                {
                    "name": tok.title(),
                    "ins_code": "Whole / Base Ingredient",
                    "purpose": "Recipe Ingredient",
                    "why_used": "Part of the product's core formulation listed on the packet.",
                    "concerns": "Check allergen declarations if you have specific dietary sensitivities.",
                    "simple_summary": f"Listed directly in the product's ingredients statement: {tok}.",
                    "icon": "leaf",
                    "tag_type": "base",
                }
            )

    return {
        "available": True,
        "product_name": extracted.get("product_name") or "Unidentified Product",
        "total_detected": len(items),
        "items": items,
        "raw_ingredients": ingredients_text,
        "note": f"Analysed {len(items)} detected ingredient(s) and additive(s) from the scanned label.",
    }


def build_health_risks(extracted: Dict[str, Any], analysis: Dict[str, Any]) -> Dict[str, Any]:
    """
    Generate potential consumer health concerns supported strictly by extracted
    nutrition and ingredient data. Never presents risks as medical diagnoses.
    """
    nutrition = extracted.get("nutrition") or {}
    basis = nutrition.get("basis") or "per 100g"
    levels = analysis.get("levels") or {}
    ingredients = (extracted.get("ingredients") or "").lower()
    allergens = extracted.get("allergens") or []
    additives = extracted.get("additives") or []
    expiry_check = analysis.get("expiry_check") or {}

    core_count = int(extracted.get("core_nutrition_count") or 0)
    if core_count < 1 and not ingredients and not allergens:
        return {
            "available": False,
            "product_name": extracted.get("product_name") or "Unidentified Product",
            "risks": [],
            "summary": "Insufficient nutrition and ingredient data to evaluate potential health concerns. Upload the back label for a full check.",
            "disclaimer": "Informational consumer summary only — not a medical diagnosis.",
        }

    risks: List[Dict[str, Any]] = []

    sodium = nutrition.get("sodium_mg")
    sugar = nutrition.get("total_sugar_g")
    added_sugar = nutrition.get("added_sugar_g")
    calories = nutrition.get("calories")
    sat_fat = nutrition.get("saturated_fat_g")
    trans_fat = nutrition.get("trans_fat_g")
    fibre = nutrition.get("dietary_fibre_g")

    # 1. High Blood Pressure / Cardiovascular Strain Risk (Sodium & Saturated/Trans Fat)
    sodium_level = levels.get("sodium", "unknown")
    if sodium is not None and sodium_level in ("high", "moderate"):
        is_high = sodium_level == "high"
        risks.append(
            {
                "title": "High Blood Pressure & Water Retention Risk",
                "risk_level": "High" if is_high else "Moderate",
                "icon": "heart",
                "evidence": f"Sodium: {sodium} mg ({basis})",
                "explanation": (
                    "High sodium intake can contribute to elevated blood pressure and fluid retention over time. "
                    "Consider smaller portions or lower-sodium alternatives."
                    if is_high
                    else "Contains a moderate amount of sodium; keep track of total salty foods eaten in the same day."
                ),
            }
        )

    sat_level = levels.get("saturated_fat", "unknown")
    if (sat_fat is not None and sat_level == "high") or (trans_fat is not None and trans_fat > 0.2):
        ev_parts = []
        if sat_fat is not None and sat_level == "high":
            ev_parts.append(f"Saturated Fat: {sat_fat}g ({basis})")
        if trans_fat is not None and trans_fat > 0.2:
            ev_parts.append(f"Trans Fat: {trans_fat}g ({basis})")
        risks.append(
            {
                "title": "Cholesterol & Heart Health Strain",
                "risk_level": "High" if (trans_fat and trans_fat > 0.2) or (sat_fat and sat_fat >= 10) else "Moderate",
                "icon": "heart",
                "evidence": " • ".join(ev_parts),
                "explanation": "Frequent intake of saturated or trans fats can raise LDL ('bad') cholesterol levels. Enjoy sparingly as part of a balanced diet.",
            }
        )

    # 2. Possible Weight Gain & Blood Sugar Spikes (Sugar & Calories)
    sugar_level = levels.get("sugar", "unknown")
    cal_level = levels.get("calories", "unknown")
    if (sugar is not None and sugar_level in ("high", "moderate")) or (added_sugar is not None and added_sugar > 10) or (calories is not None and cal_level == "high"):
        ev_parts = []
        if sugar is not None and sugar_level in ("high", "moderate"):
            ev_parts.append(f"Total Sugar: {sugar}g ({basis})")
        if added_sugar is not None and added_sugar > 10:
            ev_parts.append(f"Added Sugar: {added_sugar}g ({basis})")
        if calories is not None and cal_level == "high":
            ev_parts.append(f"Calories: {calories} kcal ({basis})")
        is_high_risk = sugar_level == "high" or (added_sugar is not None and added_sugar >= 15) or (calories is not None and calories >= 480)
        risks.append(
            {
                "title": "Possible Weight Gain & Blood Sugar Spikes",
                "risk_level": "High" if is_high_risk else "Moderate",
                "icon": "scale",
                "evidence": " • ".join(ev_parts),
                "explanation": (
                    "High sugar and calorie density provide concentrated energy with little fullness, which may contribute to weight gain, energy crashes, or rapid blood sugar rises when eaten frequently."
                ),
            }
        )

    # 3. Digestive Discomfort (Emulsifiers, Gums, Refined Flour / Low Fibre, Dairy/Lactose, Sweeteners)
    digestive_triggers = []
    if re.search(r"\b(?:ins\s*471|e\s*471|mono[\-\s]*and[\-\s]*diglycerides|emulsifier|guar\s+gum|xanthan\s+gum|carrageenan|ins\s*412|ins\s*415|ins\s*407)\b", ingredients):
        digestive_triggers.append("Emulsifiers / Thickeners")
    if re.search(r"\b(?:aspartame|sucralose|acesulfame|sorbitol|maltitol)\b", ingredients):
        digestive_triggers.append("Artificial Sweeteners / Polyols")
    if re.search(r"\b(?:milk\s+solids|whey|lactose|skimmed\s+milk)\b", ingredients):
        digestive_triggers.append("Dairy / Lactose")
    if re.search(r"\b(?:refined\s+wheat\s+flour|maida)\b", ingredients) and (fibre is None or fibre < 2.5):
        digestive_triggers.append("Low-Fibre Refined Flour (Maida)")

    if digestive_triggers:
        risks.append(
            {
                "title": "Potential Digestive Discomfort",
                "risk_level": "Moderate" if len(digestive_triggers) >= 2 else "Low / Watch",
                "icon": "stomach",
                "evidence": f"Detected: {', '.join(digestive_triggers)}",
                "explanation": "Certain thickeners, emulsifiers, dairy solids, or low-fibre refined flours may cause mild bloating, gas, or digestive discomfort in sensitive individuals.",
            }
        )

    # 4. Potential Allergic Reactions
    if allergens:
        risks.append(
            {
                "title": "Potential Allergic Reactions",
                "risk_level": "High",
                "icon": "alert",
                "evidence": f"Allergens: {', '.join(allergens)}",
                "explanation": (
                    f"Contains or may contain {', '.join(allergens)}. People with food allergies or intolerances to these ingredients should avoid or verify the pack warning carefully."
                ),
            }
        )

    # 5. Other Ingredient-Related Concerns (Synthetic Colours, Preservatives, MSG, Expiry)
    other_triggers = []
    if re.search(r"\b(?:tartrazine|ins\s*102|sunset\s+yellow|ins\s*110|allura\s+red|ins\s*129|brilliant\s+blue|ins\s*133)\b", ingredients):
        other_triggers.append("Artificial Food Colours")
    if re.search(r"\b(?:sodium\s+benzoate|ins\s*211|tbhq|ins\s*319|bha|bht|sulphite|sulfite)\b", ingredients):
        other_triggers.append("Synthetic Preservatives / Antioxidants")
    if re.search(r"\b(?:monosodium\s+glutamate|msg|ins\s*621)\b", ingredients):
        other_triggers.append("MSG (INS 621)")

    if other_triggers or len(additives) >= 3:
        ev = ", ".join(other_triggers) if other_triggers else f"{len(additives)} additives detected"
        risks.append(
            {
                "title": "Additive & Chemical Sensitivity Concerns",
                "risk_level": "Moderate" if other_triggers else "Low / Watch",
                "icon": "flask",
                "evidence": ev,
                "explanation": "Contains synthetic colours, preservatives, or flavour enhancers that some sensitive consumers prefer to limit, especially in children's snacks and frequent beverages.",
            }
        )

    if expiry_check.get("status") == "expired":
        risks.insert(
            0,
            {
                "title": "Expired Product Safety Risk",
                "risk_level": "High",
                "icon": "alert",
                "evidence": f"Expiry Date: {extracted.get('expiry_date')}",
                "explanation": "The scanned expiry date appears to be in the past. Consuming expired packaged food increases food-spoilage risk.",
            },
        )

    if not risks:
        summary = "No elevated nutritional or additive health risks were identified from the currently readable label data. Still check serving sizes and physical pack dates."
    else:
        summary = f"Identified {len(risks)} potential health or sensitivity consideration(s) based on the scanned product's label values."

    return {
        "available": True,
        "product_name": extracted.get("product_name") or "Unidentified Product",
        "risks": risks,
        "summary": summary,
        "disclaimer": (
            "These potential health issues are informational possibilities derived strictly from label nutrition and ingredients — "
            "they are not confirmed medical diagnoses or personalized medical advice."
        ),
    }
