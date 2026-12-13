"""Alexva/Alexa knowledge loader: alexaKnowledge.json + recipes.json + smart matchers."""
from __future__ import annotations

import difflib
import json
import os
import re
from typing import Any


FLOATING_BUBBLES: tuple[str, ...] = (
    "Need a healthy recipe?",
    "Drink water!",
    "You're doing great!",
)

RECIPE_ACTION_CHIPS: list[str] = [
    "Another juice",
    "Another salad",
    "Motivate me",
]

_DIR = os.path.dirname(__file__)

with open(os.path.join(_DIR, "recipes.json"), "r", encoding="utf-8") as _rf:
    ALL_RECIPES: list[dict[str, Any]] = json.load(_rf)

with open(os.path.join(_DIR, "alexaKnowledge.json"), "r", encoding="utf-8") as _kf:
    PROJECT_KNOWLEDGE: dict[str, Any] = json.load(_kf)

JUICE_RECIPES: list[dict[str, Any]] = [r for r in ALL_RECIPES if r.get("type") == "juice"]
SALAD_RECIPES: list[dict[str, Any]] = [r for r in ALL_RECIPES if r.get("type") == "salad"]

DIET_MEDICAL_NOTE: str = PROJECT_KNOWLEDGE["diet_recommendations"]["medical_note"]

MOTIVATIONAL_LINES: tuple[str, ...] = tuple(
    list(PROJECT_KNOWLEDGE.get("motivation_messages") or [])
    + [
        "One mindful meal at a time builds lasting health!",
        "Keep moving forward — every positive habit adds up!",
        "Trust your healthy routine, you are doing wonderfully!",
        "A fresh salad or cool glass of water is always a great reset!",
        "Drink water, breathe deep, and shine bright today!",
        "Your heart and body appreciate every smart swap you make!",
        "Healthy eating isn't strict — it's joyful self-care!",
        "You have everything it takes to feel great in your body!",
        "Keep celebrating every little healthy decision!",
        "Fresh food fuels fresh energy — keep going!",
        "Stay hydrated, stay smiling, stay unstoppable!",
        "Your energy tomorrow thanks the choices you make today!",
        "Choosing whole foods is self-care in action!",
        "Consistency turns tiny healthy choices into big wins!",
        "You deserve food that makes you feel light and vibrant!",
        "Every nourishing meal is a gift to your future self!",
        "You're doing wonderfully — I'm always cheering for you!",
    ]
)

_RECIPE_ALIAS_MAP: dict[str, tuple[str, ...]] = {
    "Classic Orange Juice": ("classic orange juice", "orange juice", "santra juice"),
    "Watermelon Mint Cooler": ("watermelon mint cooler", "watermelon juice", "watermelon mint"),
    "Carrot Ginger Glow Juice": ("carrot ginger glow juice", "carrot ginger juice", "carrot-ginger juice", "carrot juice"),
    "ABC Juice (Apple, Beetroot, Carrot)": ("abc juice (apple, beetroot, carrot)", "abc juice", "apple beetroot carrot"),
    "Green Detox Juice": ("green detox juice", "green juice", "spinach cucumber juice"),
    "Pineapple Mint Refresher": ("pineapple mint refresher", "pineapple mint cooler", "pineapple juice"),
    "Fresh Pomegranate Juice": ("fresh pomegranate juice", "pomegranate juice", "anar juice"),
    "Banana Oats Smoothie": ("banana oats smoothie", "banana-oats smoothie", "oats smoothie", "banana smoothie"),
    "Greek Salad": ("greek salad",),
    "Chickpea Cucumber Salad": ("chickpea cucumber salad", "chickpea and cucumber salad", "chickpea salad", "chana salad"),
    "Sprouts Moong Salad": ("sprouts moong salad", "moong sprouts salad", "moong sprouts", "sprouts salad"),
    "Kachumber Salad": ("kachumber salad", "kachumber"),
    "Quinoa Veggie Bowl": ("quinoa veggie bowl", "quinoa salad", "quinoa bowl"),
    "Fruit Chaat Salad": ("fruit chaat salad", "fruit chaat", "fruit salad"),
    "Paneer Tikka Salad": ("paneer tikka salad", "paneer salad", "paneer tikka"),
    "Avocado Tomato Salad": ("avocado tomato salad", "avocado salad"),
}

_STOP_WORDS = {
    "i", "me", "my", "have", "got", "with", "some", "and", "or", "a", "an", "the",
    "what", "can", "make", "prepare", "cook", "recipe", "recipes", "how", "to",
    "in", "on", "at", "from", "using", "use", "for", "of", "fresh", "only", "is",
    "are", "please", "give", "suggest", "show", "idea", "ideas", "healthy",
    "want", "something", "good", "quick", "easy",
}

_NON_CORE_PANTRY = {"water", "ice", "ice cubes", "salt", "pinch", "black pepper", "pepper"}


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", " ", (text or "").lower())).strip()


def answer_project_question(query: str) -> str | None:
    """Answer any question about FoodShield AI pages, features, navigation, or FAQs."""
    q = _norm(query)
    if not q:
        return None

    # Identity / capability queries
    if any(
        p in q
        for p in (
            "who are you", "what can you do", "what can alexa do", "what can alexva do",
            "help me", "how can you help",
        )
    ):
        proj = PROJECT_KNOWLEDGE["project"]
        return (
            f"Hi! I'm your **FoodShield AI** assistant (Alexva) 🌿 — *\"{proj['tagline']}\"*.\n\n"
            "Here is what I can help you with:\n"
            "• **FoodShield AI Guide:** Ask how Scanner, Star Rating, Compare Products, Ingredient Insights, Health Risks, or Dashboard work.\n"
            "• **Your Scan Stats:** Ask about your recent scans, healthiest snack, or additives.\n"
            "• **Healthy Juices & Salads:** Ask for goal-based picks (weight loss, immunity, glowing skin, energy, digestion) or step-by-step recipes.\n"
            "• **Daily Motivation:** Tell me if you feel tired, stressed, or need encouragement!"
        )

    # Whole-project overview / navigation / tech stack
    if any(
        p in q
        for p in (
            "what is foodshield", "about foodshield", "about this app", "about this project",
            "purpose of this project", "what does this project do", "what does this app do",
            "pages in this", "all pages", "how to navigate", "navigation", "tech stack", "technologies",
        )
    ):
        proj = PROJECT_KNOWLEDGE["project"]
        if "tech stack" in q or "technologies" in q or "built with" in q:
            tech_list = "\n".join(f"• {t}" for t in proj["tech_stack"])
            return f"**FoodShield AI** is built with:\n\n{tech_list}"
        if "navigate" in q or "navigation" in q or "pages" in q:
            page_lines = "\n".join(
                f"• **{p['name']}**: {p['description']}"
                for p in PROJECT_KNOWLEDGE["pages"][:7]
            )
            return f"**Navigating FoodShield AI:**\n{proj['navigation']}\n\n{page_lines}"
        return (
            f"**{proj['name']}** — *\"{proj['tagline']}\"* 🌿\n\n"
            f"{proj['summary']}\n\n"
            f"**How to move around:** {proj['navigation']}"
        )

    # Match best FAQ or Page
    best_score = 0
    best_answer: str | None = None

    for faq in PROJECT_KNOWLEDGE.get("faqs", []):
        score = 0
        for kw in faq.get("keywords", []):
            if re.search(rf"\b{re.escape(kw)}\b", q):
                score += 2 + len(kw.split())
        if score > best_score:
            best_score = score
            best_answer = f"**{faq['question']}**\n\n{faq['answer']}"

    for page in PROJECT_KNOWLEDGE.get("pages", []):
        score = 0
        for kw in page.get("keywords", []):
            if re.search(rf"\b{re.escape(kw)}\b", q):
                score += 2 + len(kw.split())
        if page["name"].lower() in q:
            score += 4
        if score > best_score:
            best_score = score
            best_answer = f"**{page['name']} Page**\n\n{page['description']}"

    project_context_words = (
        "foodshield", "app", "website", "project", "page", "pages", "screen", "feature", "features",
        "scanner", "scan", "ocr", "barcode", "compare", "comparison",
        "ingredient insights", "insights", "health risks", "risks", "dashboard",
        "hydration tracker", "healthy habits", "notification", "bell", "login",
        "signup", "sign up", "admin", "star rating", "stars", "blurry", "fssai",
    )
    has_proj_ctx = any(re.search(rf"\b{re.escape(w)}\b", q) for w in project_context_words)
    if best_answer and (best_score >= 4 or (best_score >= 2 and has_proj_ctx)):
        return best_answer
    return None


def answer_diet_question(query: str) -> tuple[str, list[str]] | None:
    """Suggest goal-matched juices and salads with benefits + doctor/dietitian note."""
    q = _norm(query)
    if not q:
        return None

    goal_rules = (
        (("weight", "slim", "fat loss", "lose weight", "calorie", "fit", "diet plan", "weight management"), "weight_loss", "weight management"),
        (("immunity", "immune", "cold", "sick", "vitamin c", "amla"), "immunity", "boosting immunity"),
        (("skin", "glow", "glowing", "acne", "hair", "radiance"), "glowing_skin", "glowing skin & hair"),
        (("energy", "tired", "weak", "stamina", "iron", "fatigue", "active", "workout", "fitness"), "energy", "steady energy"),
        (("digestion", "digestive", "stomach", "gut", "bloat", "detox", "constipation", "acidity", "fiber", "fibre"), "digestion", "light digestion"),
        (("hydrate", "hydration", "thirst", "summer", "cooling"), "hydration", "refreshing hydration"),
        (("heart", "blood pressure", "cholesterol", "pomegranate", "blood health"), "heart", "heart & blood health"),
    )

    matched_goal = "general"
    goal_label = "everyday wellness & balanced diet"
    for triggers, g_key, g_label in goal_rules:
        if any(t in q for t in triggers):
            matched_goal = g_key
            goal_label = g_label
            break

    diet_data = PROJECT_KNOWLEDGE["diet_recommendations"]
    all_juices = diet_data["juices"]
    all_salads = diet_data["salads"]

    juices = [j for j in all_juices if matched_goal in j["goals"]]
    for j in all_juices:
        if j not in juices:
            juices.append(j)
    salads = [s for s in all_salads if matched_goal in s["goals"]]
    for s in all_salads:
        if s not in salads:
            salads.append(s)

    picked_juices = juices[:3]
    picked_salads = salads[:3]

    juice_lines = "\n".join(f"• **{j['name']}** — {j['benefit']}." for j in picked_juices)
    salad_lines = "\n".join(f"• **{s['name']}** — {s['benefit']}." for s in picked_salads)

    reply = (
        f"Here are simple, nourishing choices for **{goal_label}**! 🌿\n\n"
        f"**Fresh Juices & Drinks:**\n{juice_lines}\n\n"
        f"**Healthy Salads:**\n{salad_lines}\n\n"
        f"🩺 *{diet_data['medical_note']}*"
    )
    chips = ["Fresh juice recipes", "Healthy salad ideas", "Motivate me"]
    return reply, chips


def find_recipe_fuzzy(query: str) -> dict[str, Any] | None:
    """Find the best matching recipe by alias or fuzzy name similarity."""
    clean_q = _norm(query)
    if not clean_q:
        return None

    hits: list[tuple[int, dict[str, Any]]] = []
    for recipe in ALL_RECIPES:
        aliases = _RECIPE_ALIAS_MAP.get(recipe["name"], (_norm(recipe["name"]),))
        for alias in aliases:
            clean_alias = _norm(alias)
            if clean_alias and re.search(rf"\b{re.escape(clean_alias)}\b", clean_q):
                hits.append((len(clean_alias), recipe))
        clean_name = _norm(recipe["name"])
        if clean_name and re.search(rf"\b{re.escape(clean_name)}\b", clean_q):
            hits.append((len(clean_name), recipe))
    if hits:
        hits.sort(key=lambda pair: pair[0], reverse=True)
        return hits[0][1]

    if re.search(r"\b(another|different|other|next|random|more)\b", clean_q):
        return None
    stripped = re.sub(
        r"\b(how to make|how do i make|make|prepare|recipe for|recipe of|recipe|please|give me)\b",
        " ",
        clean_q,
    )
    stripped = _norm(stripped)
    if len(stripped) >= 4 and stripped not in ("juice", "salad", "smoothie", "dinner", "drink"):
        best_ratio = 0.0
        best_recipe = None
        for recipe in ALL_RECIPES:
            candidates = [_norm(recipe["name"]), *(_norm(a) for a in _RECIPE_ALIAS_MAP.get(recipe["name"], ()))]
            for cand in candidates:
                ratio = difflib.SequenceMatcher(None, stripped, cand).ratio()
                if ratio > best_ratio:
                    best_ratio = ratio
                    best_recipe = recipe
        if best_ratio >= 0.78:
            return best_recipe
    return None


def _stem_token(tok: str) -> str:
    if len(tok) > 4 and tok.endswith("es"):
        return tok[:-2]
    if len(tok) > 3 and tok.endswith("s"):
        return tok[:-1]
    return tok


def extract_user_ingredients(query: str) -> list[str]:
    clean = _norm(query)
    tokens = []
    for raw in clean.split():
        stem = _stem_token(raw)
        if raw in _STOP_WORDS or stem in _STOP_WORDS or len(stem) < 3:
            continue
        if stem in ("juice", "salad", "smoothie", "bowl", "cooler", "refresher"):
            continue
        if stem not in tokens:
            tokens.append(stem)
    return tokens


def match_recipe_by_ingredients(query: str) -> tuple[dict[str, Any], list[str], list[str]] | None:
    """Match the recipe containing the most user-listed ingredients and report missing ones."""
    user_ings = extract_user_ingredients(query)
    if not user_ings:
        return None

    clean_q = _norm(query)
    prefers_juice = any(w in clean_q for w in ("juice", "smoothie", "drink", "cooler"))
    prefers_salad = any(w in clean_q for w in ("salad", "bowl"))

    scored: list[tuple[tuple[int, int, int, int], dict[str, Any], list[str], list[str]]] = []
    for recipe in ALL_RECIPES:
        matched_user: list[str] = []
        missing_items: list[str] = []
        ing_texts = [_norm(item) for item in recipe["ingredients"]]

        for u in user_ings:
            if any(u in ing_txt or any(u == _stem_token(w) for w in ing_txt.split()) for ing_txt in ing_texts):
                matched_user.append(u)

        if not matched_user:
            continue

        for raw_ing, clean_ing in zip(recipe["ingredients"], ing_texts):
            covered = any(
                u in clean_ing or any(u == _stem_token(w) for w in clean_ing.split())
                for u in matched_user
            )
            if not covered:
                missing_items.append(raw_ing)

        type_bonus = 1 if (prefers_juice and recipe["type"] == "juice") or (prefers_salad and recipe["type"] == "salad") else 0
        core_missing = [m for m in missing_items if not any(p in _norm(m) for p in _NON_CORE_PANTRY)]
        score = (len(matched_user), type_bonus, -len(core_missing), -len(missing_items))
        scored.append((score, recipe, matched_user, missing_items))

    if not scored:
        return None
    scored.sort(key=lambda row: row[0], reverse=True)
    _, best_recipe, have_list, missing_list = scored[0]
    return best_recipe, have_list, missing_list


def format_full_recipe(
    recipe: dict[str, Any],
    have_list: list[str] | None = None,
    missing_list: list[str] | None = None,
) -> str:
    """Format a full recipe cleanly with title, servings & time, ingredients, numbered steps, benefit, and pro tip."""
    icon = "🥤" if recipe.get("type") == "juice" else "🥗"
    header = f"**{recipe['name']}** {icon}\n*{recipe['servings']} • {recipe['prepTime']}*"

    pantry_note = ""
    if have_list:
        missing_txt = ", ".join(missing_list) if missing_list else "Nothing else needed — you have everything!"
        pantry_note = (
            f"\n\n🧺 **Great match for your ingredients ({', '.join(have_list)})!**\n"
            f"**Still needed:** {missing_txt}"
        )

    ing_lines = "\n".join(f"• {item}" for item in recipe["ingredients"])
    step_lines = "\n".join(f"{idx}. {step}" for idx, step in enumerate(recipe["steps"], start=1))

    return (
        f"{header}{pantry_note}\n\n"
        f"**Ingredients:**\n{ing_lines}\n\n"
        f"**Steps:**\n{step_lines}\n\n"
        f"✨ **Health benefit:** {recipe['benefit']}\n"
        f"💡 **Pro tip:** {recipe['tip']}"
    )
