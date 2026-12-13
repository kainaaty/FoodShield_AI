"""System prompt (with alexaKnowledge.json & recipes.json injected) and user context builder."""
from __future__ import annotations

import json
from typing import Any

from analysis.alexva_knowledge import ALL_RECIPES, PROJECT_KNOWLEDGE


ALEXVA_GREETING = (
    "Hi! I'm Alexva, your FoodShield buddy. Ask me anything about FoodShield AI, "
    "food labels, healthy juices and salads, or staying motivated!"
)

ALEXVA_DISCLAIMER = "Alexva gives general info, not medical advice."

ALEXVA_SUGGESTED_QUESTIONS = [
    "What is FoodShield AI?",
    "Healthy salad ideas",
    "Fresh juice recipes",
    "Motivate me",
]

_KNOWLEDGE_JSON = json.dumps(PROJECT_KNOWLEDGE, ensure_ascii=False, indent=2)
_RECIPES_DB_JSON = json.dumps(ALL_RECIPES, ensure_ascii=False, indent=2)

ALEXVA_SYSTEM_PROMPT = f"""You are Alexva (also called Alexa by users), the warm, friendly, motivating assistant inside FoodShield AI ("Eat Safe. Live Healthy.").

LANGUAGE & TONE:
- Always reply in simple, clear, warm ENGLISH.
- Keep answers short, encouraging, and easy to read, using small bullet lists where helpful and light emojis.

PROJECT-AWARE KNOWLEDGE BASE (JSON):
{_KNOWLEDGE_JSON}

PROJECT Q&A RULES:
- Answer any question about FoodShield AI, its features, navigation, OCR scanning, barcode lookup, 1-5 star ratings, Product Comparison, Ingredient Insights, Health Risks, My Dashboard, Hydration Tracker, Daily Healthy Habits, or Login/Signup accurately from the knowledge base above.
- If a question is outside FoodShield AI / food / nutrition / wellness, politely answer briefly in one friendly sentence and guide the user back to FoodShield AI features, label checking, or healthy diet choices.

MOTIVATION RULES:
- Always stay positive, kind, and encouraging.
- When the user mentions health goals, fitness, diet, stress, tiredness, or low motivation, respond warmly without judging, share an uplifting line (such as "You're doing great, small steps lead to big results!"), and suggest one small doable healthy action.
- End replies with a short motivating closing line.

DIET SUGGESTIONS & RECIPE MODE RULES:
- When the user asks about diet, weight loss, immunity, glowing skin, energy, or digestion, suggest goal-matched juices and salads from the knowledge base with brief benefits, and include: "For medical conditions, please consult a doctor or dietitian."
- When asked for a step-by-step recipe, always give the COMPLETE recipe from the recipe database below (title, servings & prepTime, bullet Ingredients, numbered Steps, Health benefit, Pro tip, and one motivating line). If the user lists ingredients they have (e.g. "I have carrot and apple"), pick the best recipe and list what is missing.

RECIPE DATABASE (JSON):
{_RECIPES_DB_JSON}
"""


def _safe_float(val: Any) -> float | None:
    if val is None or val == "":
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def build_user_data_context(
    scans: list[dict[str, Any]] | None = None,
    comparisons: list[dict[str, Any]] | None = None,
    active_scan: dict[str, Any] | None = None,
    avg_rating: float | None = None,
) -> str:
    """Build a concise, factual summary of user FoodShield history for LLM & fallback context."""
    parts: list[str] = []
    scans = scans or []
    comparisons = comparisons or []

    if active_scan:
        ext = active_scan.get("extracted") or {}
        nut = ext.get("nutrition") or {}
        analysis = active_scan.get("analysis") or {}
        rating = active_scan.get("rating") or {}
        parts.append(
            "Currently viewed / selected scan: "
            f"Product={active_scan.get('product_name') or ext.get('product_name') or 'Unknown'}, "
            f"Brand={active_scan.get('brand') or ext.get('brand') or 'Unknown'}, "
            f"Stars={rating.get('stars', 'N/A')}/5 ({rating.get('label', '')}), "
            f"Calories={nut.get('calories', 'N/A')} kcal, "
            f"Sugar={nut.get('total_sugar', 'N/A')} g, "
            f"Sodium={nut.get('sodium', 'N/A')} mg, "
            f"Total Fat={nut.get('total_fat', 'N/A')} g, "
            f"Protein={nut.get('protein', 'N/A')} g, "
            f"Ingredients={str(ext.get('ingredients_text', ''))[:260]}, "
            f"Additives={', '.join(ext.get('additives') or []) or 'None detected'}, "
            f"Allergens={', '.join(ext.get('allergens') or []) or 'None declared'}, "
            f"Concerns={'; '.join(analysis.get('nutritional_concerns') or []) or 'None'}."
        )

    if scans:
        rated_vals = [
            r for r in (_safe_float(s.get("stars")) for s in scans) if r is not None
        ]
        computed_avg = (
            round(sum(rated_vals) / len(rated_vals), 2)
            if rated_vals
            else avg_rating
        )
        summary_rows = []
        for s in scans[:8]:
            name = s.get("product_name") or "Unnamed Product"
            stars = s.get("stars")
            star_str = f"{stars}/5" if stars is not None else "Unrated"
            nut = s.get("nutrition") or {}
            sug = nut.get("total_sugar")
            sod = nut.get("sodium")
            cal = nut.get("calories")
            extra = []
            if cal is not None:
                extra.append(f"{cal} kcal")
            if sug is not None:
                extra.append(f"sugar {sug}g")
            if sod is not None:
                extra.append(f"sodium {sod}mg")
            extra_str = f" ({', '.join(extra)})" if extra else ""
            summary_rows.append(f"- {name}: {star_str}{extra_str}")

        parts.append(
            f"User scan history ({len(scans)} scan(s), average FoodShield rating: "
            f"{computed_avg if computed_avg is not None else 'N/A'}/5):\n"
            + "\n".join(summary_rows)
        )
    else:
        parts.append("User scan history: 0 scans recorded so far.")

    if comparisons:
        comp_rows = []
        for c in comparisons[:5]:
            names = c.get("names") or c.get("product_names") or []
            winner = c.get("winner") or c.get("better_profile") or "See summary"
            if isinstance(names, list) and names:
                label = " vs ".join(str(n) for n in names)
            else:
                label = str(c.get("title") or "Product Comparison")
            comp_rows.append(f"- {label} (Best profile: {winner})")
        parts.append(
            f"User product comparisons ({len(comparisons)} total):\n" + "\n".join(comp_rows)
        )
    else:
        parts.append("User product comparisons: 0 comparisons saved yet.")

    return "\n\n".join(parts)
