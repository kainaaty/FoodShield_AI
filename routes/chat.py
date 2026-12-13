"""Alexva/Alexa FoodShield AI Assistant route: project Q&A, motivation, diet picks, & recipes."""
from __future__ import annotations

import json
import os
import re
import ssl
import urllib.error
import urllib.request
from typing import Any

from flask import Blueprint, jsonify, request, session

from analysis.alexva_knowledge import (
    ALL_RECIPES,
    FLOATING_BUBBLES,
    JUICE_RECIPES,
    MOTIVATIONAL_LINES,
    RECIPE_ACTION_CHIPS,
    SALAD_RECIPES,
    answer_diet_question,
    answer_project_question,
    find_recipe_fuzzy,
    format_full_recipe,
    match_recipe_by_ingredients,
)
from analysis.alexva_prompts import (
    ALEXVA_DISCLAIMER,
    ALEXVA_GREETING,
    ALEXVA_SUGGESTED_QUESTIONS,
    ALEXVA_SYSTEM_PROMPT,
    build_user_data_context,
)
from database.db import get_scan_by_id, list_comparisons, list_scans


chat_bp = Blueprint("chat", __name__)

_OFF_TOPIC_HINTS: tuple[tuple[tuple[str, ...], str], ...] = (
    (("weather", "rain", "temperature"), "Weather changes quickly, so I can't check live forecasts here."),
    (("python", "javascript", "java ", "html", "css", "sql", "code", "programming", "debug", "github", "algorithm"), "Coding questions are outside my kitchen tools."),
    (("calculus", "algebra", "math", "equation", "homework"), "I don't solve school or math problems here."),
    (("cricket", "football", "soccer", "nba", "match score"), "I don't track live sports scores."),
    (("movie", "song", "lyrics", "music", "video game"), "Entertainment isn't my specialty."),
    (("bitcoin", "crypto", "stock market", "election", "politics"), "Finance and politics are outside my focus."),
)

_MEDICAL_KEYWORDS = (
    "diagnose", "diagnosis", "disease", "cure", "treat", "treatment", "medicine",
    "medication", "prescription", "pill", "tablet", "symptom", "chest pain",
    "diabetes", "diabetic", "hypertension", "blood pressure", "cancer", "ulcer",
    "infection", "fever", "allergic reaction", "anaphylaxis", "pregnant", "pregnancy",
    "doctor", "kidney disease", "liver disease", "pcod", "pcos", "thyroid",
)

_LOW_ENERGY_OR_MOTIVATION_KEYWORDS = (
    "lazy", "tired", "exhausted", "fatigued", "sleepy", "stressed", "stress",
    "overwhelmed", "anxious", "demotivated", "unmotivated", "low motivation",
    "give up", "giving up", "hard to stay", "junk", "fast food", "pizza",
    "burger", "chips", "fries", "craving", "cravings", "binge", "cheated", "guilty", "slipped",
    "motivate", "motivation", "encourage", "cheer", "inspire", "fitness goal", "health goal",
)

_DIET_GOAL_KEYWORDS = (
    "diet", "weight", "slim", "fat loss", "weight management", "immunity", "immune",
    "skin", "glow", "hair", "energy", "digestion", "digestive", "stomach", "gut",
    "detox", "bloat", "heart health", "blood health", "iron", "vitamin", "suggest juice",
    "suggest salad", "which juice", "which salad", "what juice", "what salad",
)

_RECIPE_INTENT_KEYWORDS = (
    "recipe", "recipes", "reciep", "smoothie", "smoothies", "cooler", "refresher",
    "how to make", "how do i make", "prepare", "i have ", "dinner idea", "chaat",
    "fresh juice recipes", "healthy salad ideas", "another juice", "another salad",
)


def _safe_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _normalize_client_scans(raw_scans: Any) -> list[dict[str, Any]]:
    if not isinstance(raw_scans, list):
        return []
    out: list[dict[str, Any]] = []
    for item in raw_scans[:15]:
        if not isinstance(item, dict):
            continue
        ext = item.get("extracted") if isinstance(item.get("extracted"), dict) else {}
        rating = item.get("rating") if isinstance(item.get("rating"), dict) else {}
        nut = (
            item.get("nutrition")
            if isinstance(item.get("nutrition"), dict)
            else ext.get("nutrition")
            if isinstance(ext.get("nutrition"), dict)
            else {}
        )
        out.append(
            {
                "id": item.get("id"),
                "product_name": item.get("product_name") or ext.get("product_name") or "Unnamed Product",
                "brand": item.get("brand") or ext.get("brand") or "",
                "stars": item.get("stars") if item.get("stars") is not None else rating.get("stars"),
                "nutrition": nut,
                "additives": item.get("additives") or ext.get("additives") or [],
                "allergens": item.get("allergens") or ext.get("allergens") or [],
                "created_at": item.get("created_at") or "",
            }
        )
    return out


def _normalize_client_comparisons(raw_comps: Any) -> list[dict[str, Any]]:
    if not isinstance(raw_comps, list):
        return []
    return [item for item in raw_comps[:10] if isinstance(item, dict)]


def _load_merged_user_data(
    scan_id: int | None,
    client_ctx: dict[str, Any] | None,
) -> tuple[dict[str, Any] | None, list[dict[str, Any]], list[dict[str, Any]], float | None, int, int]:
    user_id = session.get("user_id")
    active_scan = get_scan_by_id(scan_id) if scan_id else None

    db_scans_raw = list_scans(user_id=user_id, limit=12) if user_id else list_scans(limit=12)
    db_scans: list[dict[str, Any]] = []
    for row in db_scans_raw or []:
        ext = row.get("extracted") or {}
        rating = row.get("rating") or {}
        db_scans.append(
            {
                "id": row.get("id"),
                "product_name": row.get("product_name") or ext.get("product_name") or "Unnamed Product",
                "brand": row.get("brand") or ext.get("brand") or "",
                "stars": rating.get("stars") if rating.get("stars") is not None else row.get("stars"),
                "nutrition": ext.get("nutrition") or {},
                "additives": ext.get("additives") or [],
                "allergens": ext.get("allergens") or [],
                "created_at": row.get("created_at") or "",
            }
        )

    db_comps_raw = (
        list_comparisons(user_id=user_id, limit=8) if user_id else list_comparisons(limit=8)
    )
    db_comps = list(db_comps_raw or [])

    client_ctx = client_ctx if isinstance(client_ctx, dict) else {}
    client_scans = _normalize_client_scans(client_ctx.get("scans"))
    client_comps = _normalize_client_comparisons(client_ctx.get("comparisons"))
    client_avg = _safe_float(client_ctx.get("avg_rating"))

    merged_scans = client_scans if len(client_scans) > len(db_scans) else (db_scans or client_scans)
    if active_scan and not any(s.get("id") == active_scan.get("id") for s in merged_scans):
        ext = active_scan.get("extracted") or {}
        rating = active_scan.get("rating") or {}
        merged_scans.insert(
            0,
            {
                "id": active_scan.get("id"),
                "product_name": active_scan.get("product_name") or ext.get("product_name") or "Unnamed Product",
                "brand": active_scan.get("brand") or ext.get("brand") or "",
                "stars": rating.get("stars"),
                "nutrition": ext.get("nutrition") or {},
                "additives": ext.get("additives") or [],
                "allergens": ext.get("allergens") or [],
                "created_at": active_scan.get("created_at") or "",
            },
        )
    elif not active_scan and db_scans_raw:
        active_scan = db_scans_raw[0]

    merged_comps = client_comps if len(client_comps) > len(db_comps) else (db_comps or client_comps)

    rated_vals = [v for v in (_safe_float(s.get("stars")) for s in merged_scans) if v is not None]
    avg_rating = round(sum(rated_vals) / len(rated_vals), 2) if rated_vals else client_avg

    total_scans = max(len(merged_scans), int(client_ctx.get("total_scans") or 0))
    total_comps = max(len(merged_comps), int(client_ctx.get("total_comparisons") or 0))

    return active_scan, merged_scans, merged_comps, avg_rating, total_scans, total_comps


def _pick_motivational_line(question: str, history: list[dict[str, Any]]) -> str:
    seed = sum(ord(c) for c in (question or "")) + len(history) * 7
    recent_text = " ".join(str(h.get("text") or "") for h in history[-4:])
    n = len(MOTIVATIONAL_LINES)
    for offset in range(n):
        candidate = MOTIVATIONAL_LINES[(seed + offset) % n]
        if candidate not in recent_text:
            return candidate
    return MOTIVATIONAL_LINES[seed % n]


def _append_motivation(
    reply: str,
    question: str,
    history: list[dict[str, Any]],
    include_water_nudge: bool = False,
) -> str:
    line = _pick_motivational_line(question, history)
    parts = [reply]
    if include_water_nudge and (len(history) % 6 in (2, 3)) and "water" not in reply.lower():
        parts.append("💧 Friendly reminder: keep water nearby and take a sip!")
    if line not in reply:
        parts.append(f"💚 {line}")
    return "\n\n".join(parts)


def _append_medical_note(reply: str, q_lower: str) -> str:
    if any(k in q_lower for k in _MEDICAL_KEYWORDS):
        note = "\n\n🩺 For medical conditions, please consult a doctor or dietitian."
        if "consult a doctor" not in reply.lower() and "not a doctor" not in reply.lower():
            return reply + note
    return reply


def _pick_unseen_recipe(pool: list[dict[str, Any]], history: list[dict[str, Any]], seed_offset: int = 0) -> dict[str, Any]:
    last_bot_idx = -1
    for idx in range(len(history) - 1, -1, -1):
        item = history[idx]
        if not isinstance(item, dict):
            continue
        if item.get("role") in ("assistant", "model", "bot"):
            text_low = str(item.get("text") or item.get("content") or "").lower()
            for r_i, recipe in enumerate(pool):
                first_line = text_low.split("\n", 1)[0]
                if recipe["name"].lower() in first_line:
                    last_bot_idx = r_i
                    break
            if last_bot_idx != -1:
                break

    if last_bot_idx != -1:
        return pool[(last_bot_idx + 1) % len(pool)]

    recent_full_recipes = " ".join(
        str(h.get("text") or "").split("\n", 1)[0]
        for h in history[-8:]
        if isinstance(h, dict) and h.get("role") in ("assistant", "model", "bot")
    ).lower()
    for recipe in pool:
        if recipe["name"].lower() not in recent_full_recipes:
            return recipe
    idx = (len(history) + seed_offset) % len(pool)
    return pool[idx]


def _is_recipe_intent(question: str, active_scan: dict[str, Any] | None) -> bool:
    q_lower = question.lower().strip()
    # Keep FoodShield project / active-scan inspection questions out of Recipe Mode
    if active_scan and any(
        w in q_lower for w in ("last scan", "this product", "my scan", "scanned product")
    ):
        return False
    if any(
        w in q_lower
        for w in (
            "foodshield", "ingredient insights", "health risks", "compare",
            "star rating", "barcode", "blurry", "hydration tracker",
            "scanner", "dashboard", "login", "signup", "ocr", "project",
        )
    ) and "recipe" not in q_lower:
        return False
    if find_recipe_fuzzy(q_lower) is not None:
        return True
    if any(k in q_lower for k in _RECIPE_INTENT_KEYWORDS):
        return True
    if ("juice" in q_lower or "jucie" in q_lower or "salad" in q_lower) and not any(
        d in q_lower for d in _DIET_GOAL_KEYWORDS
    ):
        return True
    ing_hit = match_recipe_by_ingredients(q_lower)
    if ing_hit and len(ing_hit[1]) >= 2:
        return True
    if ing_hit and any(w in q_lower for w in ("i have", "got ", "what can i")):
        return True
    return False


def _handle_recipe_mode(
    question: str,
    history: list[dict[str, Any]],
) -> tuple[str, list[str]]:
    q_lower = question.lower().strip()

    if any(
        phrase in q_lower
        for phrase in (
            "fresh juice recipes", "juice recipes", "juice ideas", "juice list",
            "healthy salad ideas", "salad ideas", "salad recipes", "salad list",
        )
    ):
        is_juice = "juice" in q_lower or "smoothie" in q_lower
        pool = JUICE_RECIPES if is_juice else SALAD_RECIPES
        label = "fresh juices & smoothies" if is_juice else "healthy salads"
        picks = pool[:5]
        bullets = "\n".join(
            f"• **{r['name']}** ({r['servings']}, {r['prepTime']}) — {r['benefit']}"
            for r in picks
        )
        reply = (
            f"Here are 5 tasty **{label}** from our recipe book! {'🥤' if is_juice else '🥗'}\n\n"
            f"{bullets}\n\n"
            "Tap any recipe button below to see the complete ingredients & step-by-step instructions!"
        )
        chips = [r["name"] for r in picks]
        return _append_motivation(reply, question, history), chips

    matched = find_recipe_fuzzy(question)
    if matched:
        reply = format_full_recipe(matched)
        reply = _append_medical_note(reply, q_lower)
        return _append_motivation(reply, question, history, include_water_nudge=True), list(RECIPE_ACTION_CHIPS)

    pantry_match = match_recipe_by_ingredients(question)
    if pantry_match and not any(
        p in q_lower for p in ("another juice", "another salad", "low-calorie dinner", "low calorie dinner")
    ):
        recipe, have_list, missing_list = pantry_match
        reply = format_full_recipe(recipe, have_list=have_list, missing_list=missing_list)
        reply = _append_medical_note(reply, q_lower)
        return _append_motivation(reply, question, history, include_water_nudge=True), list(RECIPE_ACTION_CHIPS)

    if "juice" in q_lower or "jucie" in q_lower or "smoothie" in q_lower or "drink" in q_lower or "cooler" in q_lower:
        chosen = _pick_unseen_recipe(JUICE_RECIPES, history, seed_offset=1)
    elif "dinner" in q_lower or "low calorie" in q_lower or "low-calorie" in q_lower:
        dinner_pool = [
            r for r in SALAD_RECIPES
            if r["name"] in ("Paneer Tikka Salad", "Kachumber Salad", "Sprouts Moong Salad", "Chickpea Cucumber Salad")
        ] or SALAD_RECIPES
        chosen = _pick_unseen_recipe(dinner_pool, history, seed_offset=2)
    elif "salad" in q_lower:
        chosen = _pick_unseen_recipe(SALAD_RECIPES, history, seed_offset=3)
    else:
        chosen = _pick_unseen_recipe(ALL_RECIPES, history, seed_offset=0)

    reply = format_full_recipe(chosen)
    reply = _append_medical_note(reply, q_lower)
    return _append_motivation(reply, question, history, include_water_nudge=True), list(RECIPE_ACTION_CHIPS)


def _try_gemini_api(question: str, context: str, history: list[dict[str, Any]]) -> str | None:
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        return None

    model = os.environ.get("ALEXVA_GEMINI_MODEL", "gemini-2.0-flash")
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent?key={api_key}"
    )

    contents: list[dict[str, Any]] = []
    for item in history[-10:]:
        if not isinstance(item, dict):
            continue
        role = "model" if item.get("role") in ("assistant", "model", "bot") else "user"
        text = str(item.get("text") or item.get("content") or "").strip()
        if text:
            contents.append({"role": role, "parts": [{"text": text}]})

    user_prompt = question
    if context:
        user_prompt = f"[User FoodShield Context]\n{context}\n\n[User Question]\n{question}"
    contents.append({"role": "user", "parts": [{"text": user_prompt}]})

    payload = {
        "system_instruction": {"parts": [{"text": ALEXVA_SYSTEM_PROMPT}]},
        "contents": contents,
        "generationConfig": {"temperature": 0.4, "maxOutputTokens": 650},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(
            req, timeout=10, context=ssl.create_default_context()
        ) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        cands = data.get("candidates") or []
        if cands:
            parts = (cands[0].get("content") or {}).get("parts") or []
            if parts and parts[0].get("text"):
                return str(parts[0]["text"]).strip()
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return None
    return None


def _try_openai_api(question: str, context: str, history: list[dict[str, Any]]) -> str | None:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return None

    model = os.environ.get("ALEXVA_OPENAI_MODEL", "gpt-4o-mini")
    messages: list[dict[str, str]] = [
        {
            "role": "system",
            "content": ALEXVA_SYSTEM_PROMPT + (f"\n\n[User FoodShield Context]\n{context}" if context else ""),
        }
    ]
    for item in history[-10:]:
        if not isinstance(item, dict):
            continue
        role = "assistant" if item.get("role") in ("assistant", "model", "bot") else "user"
        text = str(item.get("text") or item.get("content") or "").strip()
        if text:
            messages.append({"role": role, "content": text})
    messages.append({"role": "user", "content": question})

    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=json.dumps(
            {"model": model, "messages": messages, "temperature": 0.4, "max_tokens": 650}
        ).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(
            req, timeout=10, context=ssl.create_default_context()
        ) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        choices = data.get("choices") or []
        if choices:
            content = (choices[0].get("message") or {}).get("content")
            if content:
                return str(content).strip()
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return None
    return None


def _try_ollama_local(question: str, context: str, history: list[dict[str, Any]]) -> str | None:
    if os.environ.get("ALEXVA_ENABLE_OLLAMA", "0") != "1":
        return None
    ollama_host = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
    model = os.environ.get("ALEXVA_OLLAMA_MODEL", "llama3.2")
    hist_lines = []
    for item in history[-10:]:
        if not isinstance(item, dict):
            continue
        who = "Alexva" if item.get("role") in ("assistant", "model", "bot") else "User"
        text = str(item.get("text") or item.get("content") or "").strip()
        if text:
            hist_lines.append(f"{who}: {text}")
    hist_block = ("\n\nRecent chat:\n" + "\n".join(hist_lines)) if hist_lines else ""
    prompt = (
        f"{ALEXVA_SYSTEM_PROMPT}\n\n"
        f"[User FoodShield Context]\n{context}{hist_block}\n\nUser: {question}\nAlexva:"
    )
    req = urllib.request.Request(
        f"{ollama_host}/api/generate",
        data=json.dumps({"model": model, "prompt": prompt, "stream": False}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if data.get("response"):
            return str(data["response"]).strip()
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return None
    return None


def _rule_based_fallback(
    question: str,
    active_scan: dict[str, Any] | None,
    scans: list[dict[str, Any]],
    comparisons: list[dict[str, Any]],
    avg_rating: float | None,
    total_scans: int,
    total_comps: int,
    history: list[dict[str, Any]],
) -> tuple[str, list[str]]:
    q = (question or "").strip()
    q_lower = q.lower()

    # 1. Greetings & thanks
    if re.fullmatch(r"(hi|hello|hey|hii+|good\s*(morning|afternoon|evening)|namaste)[!.\s]*", q_lower):
        return _append_motivation(f"{ALEXVA_GREETING} 🌿", q, history), ["What is FoodShield AI?", "Fresh juice recipes"]
    if any(w in q_lower for w in ("thank you", "thanks", "thankyou")):
        return _append_motivation(
            "You're so welcome! 😊 Keep making kind, healthy choices with FoodShield AI!",
            q,
            history,
        ), []

    # 2. Active scan details & user history
    if active_scan and any(
        w in q_lower for w in ("this product", "last scan", "additive", "ingredient", "allergen", "sugar", "sodium", "salt")
    ) and "healthy" not in q_lower and "healthiest" not in q_lower and "msg" not in q_lower and "insights" not in q_lower:
        ext = active_scan.get("extracted") or {}
        nut = ext.get("nutrition") or {}
        rating = active_scan.get("rating") or {}
        name = active_scan.get("product_name") or ext.get("product_name") or "your scanned product"
        additives = ext.get("additives") or []
        allergens = ext.get("allergens") or []
        stars = rating.get("stars", "N/A")
        reply = (
            f"Here is what FoodShield found for **{name}** ({stars}⭐): 🔍\n\n"
            f"• Calories: {nut.get('calories', 'N/A')} kcal | Sugar: {nut.get('total_sugar', 'N/A')} g | Sodium: {nut.get('sodium', 'N/A')} mg\n"
            f"• Additives: {', '.join(additives) if additives else 'None detected'}\n"
            f"• Allergens: {', '.join(allergens) if allergens else 'None listed'}"
        )
        return _append_motivation(reply, q, history), []

    if any(
        phrase in q_lower
        for phrase in (
            "recent", "what did i scan", "my scan", "scanned", "history",
            "healthiest", "best product", "riskiest", "worst product", "average rating",
        )
    ):
        if not scans:
            reply = (
                "You haven't scanned a product yet — today is a great day to start! 🔍 "
                "Tap **Scanner** to check any packet or barcode, and I'll celebrate your progress right here!"
            )
            return _append_motivation(reply, q, history), []
        recent_lines = [
            f"• **{s.get('product_name', 'Unnamed Product')}** — {s.get('stars')}/5 ⭐"
            if s.get("stars") is not None
            else f"• **{s.get('product_name', 'Unnamed Product')}** — Unrated"
            for s in scans[:4]
        ]
        rated = [s for s in scans if _safe_float(s.get("stars")) is not None]
        healthiest = max(rated, key=lambda x: float(x["stars"])) if rated else None
        extra = [f"You've scanned **{total_scans} product(s)** — that's awesome! 🎉"]
        if avg_rating is not None:
            extra.append(f"Average rating: **{avg_rating}/5 ⭐**.")
        if healthiest:
            extra.append(f"Healthiest pick: **{healthiest['product_name']}** ({healthiest['stars']}/5 ⭐) 🥗.")
        if total_comps > 0:
            extra.append(f"Saved comparisons: **{total_comps}**.")
        reply = "Here is your FoodShield activity:\n\n" + "\n".join(recent_lines) + "\n\n" + " ".join(extra)
        return _append_motivation(reply, q, history), []

    # 3. Project Knowledge Base Q&A (FoodShield pages, features, FAQs, navigation)
    project_reply = answer_project_question(q)
    if project_reply:
        return _append_motivation(project_reply, q, history), []

    # 4. Motivation & empathy for stress, fitness, diet struggles, fatigue
    if any(w in q_lower for w in _LOW_ENERGY_OR_MOTIVATION_KEYWORDS):
        if total_scans > 0 or total_comps > 0:
            comp_part = f" and compared **{total_comps} pair(s)**" if total_comps > 0 else ""
            cheer = f"You've already scanned **{total_scans} product(s)**{comp_part} on FoodShield AI — "
        else:
            cheer = ""
        reply = (
            "You're doing great, small steps lead to big results! 🌟\n\n"
            + cheer
            + "Everyone feels tired, stressed, or craves comfort snacks sometimes — don't be hard on yourself.\n\n"
            "Try **one small reset right now**: sip a cool glass of water, take a 10-minute gentle walk, "
            "or enjoy a refreshing cucumber-tomato salad or fresh fruit."
        )
        return _append_motivation(reply, q, history, include_water_nudge=True), ["Fresh juice recipes", "Healthy salad ideas"]

    # 5. Recipe Mode (5 clickable recipe buttons OR full step-by-step recipe / ingredient match)
    if _is_recipe_intent(q, active_scan):
        return _handle_recipe_mode(q, history)

    # 6. Goal-based Diet Suggestions (juices & salads + benefits + doctor/dietitian note)
    if any(w in q_lower for w in _DIET_GOAL_KEYWORDS):
        diet_hit = answer_diet_question(q)
        if diet_hit:
            diet_reply, diet_chips = diet_hit
            return _append_motivation(diet_reply, q, history), diet_chips

    # 7. Specific label/food topics: MSG & Hydration
    if "msg" in q_lower or "monosodium glutamate" in q_lower or "621" in q_lower:
        reply = (
            "MSG (Monosodium Glutamate, INS 621 / E621) is a savoury flavour enhancer. 🍜\n\n"
            "Food safety authorities consider it generally safe at normal levels, though a few sensitive people notice mild warmth or headaches after large servings.\n\n"
            "Packaged foods with MSG can also be high in **sodium**, so enjoy them occasionally alongside fresh salads!"
        )
        return _append_motivation(reply, q, history), []

    if any(w in q_lower for w in ("water", "hydrate", "hydration", "thirst", "litres", "liter")):
        reply = (
            "Staying hydrated powers your energy, digestion, and skin glow! 💧\n\n"
            "Most adults do well with **2 to 2.5 litres (around 8 glasses)** daily, adjusting for heat and exercise.\n\n"
            "You can log your daily intake in the **Dashboard Hydration Tracker**, or enjoy **Lemon-mint water**, **Cucumber-mint juice**, or **Watermelon juice**!"
        )
        return _append_motivation(reply, q, history), ["Watermelon Mint Cooler", "Healthy salad ideas"]

    # 8. Medical-specific general advice
    if any(k in q_lower for k in _MEDICAL_KEYWORDS):
        diet_hit = answer_diet_question(q)
        if diet_hit:
            return _append_motivation(diet_hit[0], q, history), diet_hit[1]
        reply = (
            "Choosing whole foods, plenty of fibre, balanced protein, and lower added sugar/salt on labels is a supportive everyday habit! 🥗"
        )
        reply = _append_medical_note(reply, q_lower)
        return _append_motivation(reply, q, history), []

    # 9. Out-of-scope polite brief answer + guide back to FoodShield AI
    brief_lead = "That's a little outside my usual area! 😊"
    for triggers, lead in _OFF_TOPIC_HINTS:
        if any(t in q_lower for t in triggers):
            brief_lead = f"{lead} 😊"
            break

    reply = (
        f"{brief_lead}\n\n"
        "I'm **Alexva**, your **FoodShield AI** buddy! You can ask me:\n"
        "• How **Scanner**, **Compare**, **Ingredient Insights**, **Health Risks**, or **Dashboard** work\n"
        "• For **juices and salads** tailored to weight, immunity, skin, energy, or digestion\n"
        "• For **step-by-step healthy recipes** or a boost of daily motivation! 🌿"
    )
    return _append_motivation(reply, q, history), ["What is FoodShield AI?", "Fresh juice recipes", "Healthy salad ideas"]


@chat_bp.route("/api/chat/alexva/config", methods=["GET"])
def alexva_config():
    return jsonify(
        {
            "greeting": ALEXVA_GREETING,
            "disclaimer": ALEXVA_DISCLAIMER,
            "suggestions": ALEXVA_SUGGESTED_QUESTIONS,
            "floating_bubbles": list(FLOATING_BUBBLES),
        }
    )


@chat_bp.route("/api/chat/alexva", methods=["POST"])
def ask_alexva():
    data = request.get_json(silent=True) or {}
    question = str(data.get("message") or data.get("question") or "").strip()
    if not question:
        return jsonify({"error": "Please enter a question for Alexva."}), 400

    scan_id = data.get("scan_id")
    try:
        scan_id_int = int(scan_id) if scan_id is not None else None
    except (TypeError, ValueError):
        scan_id_int = None

    history = data.get("history") if isinstance(data.get("history"), list) else []
    history = history[-10:]
    client_ctx = data.get("user_context") if isinstance(data.get("user_context"), dict) else None

    active_scan, scans, comparisons, avg_rating, total_scans, total_comps = _load_merged_user_data(
        scan_id_int, client_ctx
    )
    context = build_user_data_context(
        scans=scans,
        comparisons=comparisons,
        active_scan=active_scan,
        avg_rating=avg_rating,
    )

    if _is_recipe_intent(question, active_scan):
        reply, suggested_chips = _handle_recipe_mode(question, history)
        mode = "recipe_mode"
    else:
        suggested_chips = []
        reply = (
            _try_gemini_api(question, context, history)
            or _try_openai_api(question, context, history)
            or _try_ollama_local(question, context, history)
        )
        mode = "ai_api" if reply else "rule_fallback"
        if not reply:
            reply, suggested_chips = _rule_based_fallback(
                question,
                active_scan,
                scans,
                comparisons,
                avg_rating,
                total_scans,
                total_comps,
                history,
            )
        else:
            reply = _append_medical_note(reply, question.lower())
            reply = _append_motivation(reply, question, history)

    return jsonify(
        {
            "reply": reply,
            "mode": mode,
            "disclaimer": ALEXVA_DISCLAIMER,
            "suggested_chips": suggested_chips,
        }
    )
