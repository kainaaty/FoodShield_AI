"""Authentication, session management, and user dashboard routes."""

from datetime import datetime
from functools import wraps
from typing import Any, Callable, Dict

from flask import Blueprint, jsonify, request, session

from database.db import (
    create_user,
    get_habits_for_date,
    get_hydration_for_date,
    get_reminder_preferences,
    get_user_by_email,
    get_user_by_id,
    list_comparisons,
    list_hydration_history,
    list_scans,
    upsert_habits_for_date,
    upsert_hydration,
    upsert_reminder_preferences,
)
from utils.security import (
    hash_password,
    sanitize_text,
    validate_email,
    validate_password_strength,
    verify_password,
)

auth_bp = Blueprint("auth", __name__, url_prefix="/api")


def login_required(fn: Callable) -> Callable:
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            return jsonify({"error": "Authentication required. Please log in."}), 401
        return fn(*args, **kwargs)

    return wrapper


def admin_required(fn: Callable) -> Callable:
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            return jsonify({"error": "Authentication required."}), 401
        if session.get("role") != "admin":
            return jsonify({"error": "Administrator access required."}), 403
        return fn(*args, **kwargs)

    return wrapper


def _public_user(user: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": user["id"],
        "full_name": user["full_name"],
        "email": user["email"],
        "role": user["role"],
        "created_at": user.get("created_at"),
    }


@auth_bp.route("/auth/signup", methods=["POST"])
def signup():
    data = request.get_json(silent=True) or {}
    full_name = sanitize_text(data.get("full_name"), 80)
    email = sanitize_text(data.get("email"), 120).lower()
    password = data.get("password") or ""

    if len(full_name) < 2:
        return jsonify({"error": "Please enter your full name (at least 2 characters)."}), 400
    if not validate_email(email):
        return jsonify({"error": "Please enter a valid email address."}), 400
    ok, msg = validate_password_strength(password)
    if not ok:
        return jsonify({"error": msg}), 400

    if get_user_by_email(email):
        return jsonify({"error": "An account with this email already exists."}), 409

    pw_hash = hash_password(password)
    user_id = create_user(full_name=full_name, email=email, password_hash=pw_hash, role="consumer")
    user = get_user_by_id(user_id)

    session.clear()
    session["user_id"] = user["id"]
    session["role"] = user["role"]
    session["full_name"] = user["full_name"]
    session.permanent = True

    return jsonify({"message": "Account created successfully.", "user": _public_user(user)}), 201


@auth_bp.route("/auth/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    email = sanitize_text(data.get("email"), 120).lower()
    password = data.get("password") or ""

    if not validate_email(email) or not password:
        return jsonify({"error": "Email and password are required."}), 400

    user = get_user_by_email(email)
    if not user or not verify_password(user["password_hash"], password):
        return jsonify({"error": "Invalid email or password."}), 401

    session.clear()
    session["user_id"] = user["id"]
    session["role"] = user["role"]
    session["full_name"] = user["full_name"]
    session.permanent = True

    return jsonify({"message": "Logged in successfully.", "user": _public_user(user)})


@auth_bp.route("/auth/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"message": "Logged out successfully."})


@auth_bp.route("/auth/me", methods=["GET"])
def me():
    uid = session.get("user_id")
    if not uid:
        return jsonify({"authenticated": False, "user": None})
    user = get_user_by_id(uid)
    if not user:
        session.clear()
        return jsonify({"authenticated": False, "user": None})
    return jsonify({"authenticated": True, "user": _public_user(user)})


@auth_bp.route("/dashboard", methods=["GET"])
def dashboard():
    uid = session.get("user_id")
    if not uid:
        return jsonify({"authenticated": False, "error": "Please log in to view your personal dashboard."}), 401

    user = get_user_by_id(uid)
    if not user:
        session.clear()
        return jsonify({"authenticated": False, "error": "Session expired."}), 401

    scans = list_scans(user_id=uid, limit=50, include_public=True)
    comparisons = list_comparisons(user_id=uid, limit=30, include_public=True)

    return jsonify(
        {
            "authenticated": True,
            "user": _public_user(user),
            "stats": {
                "scans_count": len(scans),
                "comparisons_count": len(comparisons),
            },
            "recent_scans": scans[:10],
            "recent_comparisons": comparisons[:10],
        }
    )


def _today_str() -> str:
    return datetime.now().strftime("%Y-%m-%d")


@auth_bp.route("/dashboard/wellness", methods=["GET", "POST"])
@login_required
def dashboard_wellness():
    """Persist daily hydration tracker, healthy habits checklist, and reminder preferences."""
    uid = session["user_id"]
    today = _today_str()

    if request.method == "GET":
        hydration = get_hydration_for_date(uid, today)
        history = list_hydration_history(uid, limit=14)
        habits = get_habits_for_date(uid, today)
        reminders = get_reminder_preferences(uid)
        return jsonify(
            {
                "date": today,
                "hydration": hydration,
                "hydration_history": history,
                "completed_habits": habits,
                "reminders": reminders,
            }
        )

    payload = request.get_json(silent=True) or {}

    if "hydration" in payload:
        h = payload["hydration"] or {}
        current = get_hydration_for_date(uid, today)
        try:
            target_ml = int(h.get("target_ml", current["target_ml"]))
            add_ml = int(h.get("add_ml", 0))
            if "consumed_ml" in h and h["consumed_ml"] is not None:
                consumed_ml = int(h["consumed_ml"])
            else:
                consumed_ml = int(current["consumed_ml"]) + add_ml
        except (ValueError, TypeError):
            return jsonify({"error": "Invalid hydration numeric value."}), 400
        if target_ml < 250 or target_ml > 10000:
            return jsonify({"error": "Daily hydration goal should be between 250 ml and 10,000 ml."}), 400
        if consumed_ml < 0 or consumed_ml > 20000:
            return jsonify({"error": "Consumed water amount is out of range."}), 400
        upsert_hydration(uid, today, target_ml, consumed_ml)

    if "completed_habits" in payload and isinstance(payload["completed_habits"], list):
        upsert_habits_for_date(uid, today, payload["completed_habits"])

    if "reminders" in payload and isinstance(payload["reminders"], dict):
        r_in = payload["reminders"]
        current_prefs = get_reminder_preferences(uid)
        for bool_k in ("water_enabled", "produce_enabled", "habits_enabled", "browser_notifications"):
            if bool_k in r_in:
                current_prefs[bool_k] = bool(r_in[bool_k])
        for int_k in ("water_interval_min", "produce_interval_min", "habits_interval_min"):
            if int_k in r_in:
                try:
                    val = int(r_in[int_k])
                    current_prefs[int_k] = max(1, min(1440, val))
                except (ValueError, TypeError):
                    pass
        upsert_reminder_preferences(uid, current_prefs)

    return jsonify(
        {
            "date": today,
            "hydration": get_hydration_for_date(uid, today),
            "hydration_history": list_hydration_history(uid, limit=14),
            "completed_habits": get_habits_for_date(uid, today),
            "reminders": get_reminder_preferences(uid),
        }
    )
