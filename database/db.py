"""SQLite database initialization and query helpers for FoodShield AI."""

import json
import os
import sqlite3
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from config import DB_PATH, ensure_directories
from utils.security import hash_password


def utc_now_iso() -> str:
    """Return current UTC ISO-8601 timestamp string."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def get_connection() -> sqlite3.Connection:
    """Open a SQLite connection with row factory and foreign keys enabled."""
    ensure_directories()
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db() -> None:
    """Create database tables if missing and seed default admin account if absent."""
    conn = get_connection()
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'consumer' CHECK(role IN ('consumer', 'admin')),
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS scans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                product_name TEXT NOT NULL DEFAULT 'Unidentified Product',
                brand TEXT DEFAULT '',
                barcode TEXT DEFAULT '',
                image_paths_json TEXT NOT NULL DEFAULT '[]',
                raw_ocr_json TEXT NOT NULL DEFAULT '{}',
                extracted_json TEXT NOT NULL DEFAULT '{}',
                analysis_json TEXT NOT NULL DEFAULT '{}',
                rating_json TEXT NOT NULL DEFAULT '{}',
                needs_back_label INTEGER NOT NULL DEFAULT 0,
                overall_confidence REAL DEFAULT 0.0,
                ocr_engine TEXT DEFAULT '',
                label_verified INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS comparisons (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                title TEXT NOT NULL,
                scan_ids_json TEXT NOT NULL DEFAULT '[]',
                summary_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                reference_number TEXT NOT NULL UNIQUE,
                user_id INTEGER,
                scan_id INTEGER,
                product_name TEXT NOT NULL,
                brand TEXT DEFAULT '',
                batch_number TEXT DEFAULT '',
                category TEXT NOT NULL,
                description TEXT NOT NULL,
                issue_date TEXT NOT NULL,
                location_text TEXT DEFAULT '',
                public_location TEXT DEFAULT '',
                latitude REAL,
                longitude REAL,
                public_lat REAL,
                public_lng REAL,
                photos_json TEXT NOT NULL DEFAULT '[]',
                status TEXT NOT NULL DEFAULT 'Submitted',
                verification_label TEXT NOT NULL DEFAULT 'User-Reported (Unverified)',
                admin_notes TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL,
                FOREIGN KEY (scan_id) REFERENCES scans(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS barcode_registry (
                barcode TEXT PRIMARY KEY,
                scan_id INTEGER,
                product_name TEXT NOT NULL,
                brand TEXT DEFAULT '',
                extracted_json TEXT NOT NULL DEFAULT '{}',
                updated_at TEXT NOT NULL,
                FOREIGN KEY (scan_id) REFERENCES scans(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS hydration_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                log_date TEXT NOT NULL,
                target_ml INTEGER NOT NULL DEFAULT 2000,
                consumed_ml INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL,
                UNIQUE(user_id, log_date),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS habit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                log_date TEXT NOT NULL,
                completed_keys_json TEXT NOT NULL DEFAULT '[]',
                updated_at TEXT NOT NULL,
                UNIQUE(user_id, log_date),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS reminder_preferences (
                user_id INTEGER PRIMARY KEY,
                prefs_json TEXT NOT NULL DEFAULT '{}',
                updated_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );
            """
        )

        # Ensure default administrator account exists for Admin & Analytics verification
        admin_email = os.environ.get("FOODSHIELD_ADMIN_EMAIL", "admin@foodshield.ai")
        admin_password = os.environ.get("FOODSHIELD_ADMIN_PASSWORD", "Admin@FoodShield2026")
        existing_admin = conn.execute(
            "SELECT id FROM users WHERE email = ?", (admin_email,)
        ).fetchone()
        if not existing_admin:
            conn.execute(
                """
                INSERT INTO users (full_name, email, password_hash, role, created_at)
                VALUES (?, ?, ?, 'admin', ?)
                """,
                ("FoodShield Admin", admin_email, hash_password(admin_password), utc_now_iso()),
            )

        conn.commit()
    finally:
        conn.close()


# ---- User Queries ----

def create_user(full_name: str, email: str, password_hash: str, role: str = "consumer") -> int:
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO users (full_name, email, password_hash, role, created_at) VALUES (?, ?, ?, ?, ?)",
            (full_name, email.lower().strip(), password_hash, role, utc_now_iso()),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def get_user_by_email(email: str) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT id, full_name, email, password_hash, role, created_at FROM users WHERE email = ?",
            (email.lower().strip(),),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_user_by_id(user_id: int) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT id, full_name, email, role, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


# ---- Scan Queries ----

def _decode_scan_row(row: sqlite3.Row) -> Dict[str, Any]:
    d = dict(row)
    for key, default in (
        ("image_paths_json", []),
        ("raw_ocr_json", {}),
        ("extracted_json", {}),
        ("analysis_json", {}),
        ("rating_json", {}),
    ):
        target_key = key[:-5]
        try:
            d[target_key] = json.loads(d.pop(key) or json.dumps(default))
        except json.JSONDecodeError:
            d[target_key] = default
    d["needs_back_label"] = bool(d.get("needs_back_label"))
    d["label_verified"] = bool(d.get("label_verified"))
    return d


def insert_scan(
    user_id: Optional[int],
    product_name: str,
    brand: str,
    barcode: str,
    image_paths: List[Dict[str, Any]],
    raw_ocr: Dict[str, Any],
    extracted: Dict[str, Any],
    analysis: Dict[str, Any],
    rating: Dict[str, Any],
    needs_back_label: bool,
    overall_confidence: float,
    ocr_engine: str,
    label_verified: bool = False,
) -> int:
    now = utc_now_iso()
    conn = get_connection()
    try:
        cur = conn.execute(
            """
            INSERT INTO scans (
                user_id, product_name, brand, barcode,
                image_paths_json, raw_ocr_json, extracted_json, analysis_json, rating_json,
                needs_back_label, overall_confidence, ocr_engine, label_verified,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                product_name,
                brand,
                barcode,
                json.dumps(image_paths),
                json.dumps(raw_ocr),
                json.dumps(extracted),
                json.dumps(analysis),
                json.dumps(rating),
                1 if needs_back_label else 0,
                float(overall_confidence or 0.0),
                ocr_engine,
                1 if label_verified else 0,
                now,
                now,
            ),
        )
        scan_id = cur.lastrowid
        if barcode:
            conn.execute(
                """
                INSERT INTO barcode_registry (barcode, scan_id, product_name, brand, extracted_json, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(barcode) DO UPDATE SET
                    scan_id = excluded.scan_id,
                    product_name = excluded.product_name,
                    brand = excluded.brand,
                    extracted_json = excluded.extracted_json,
                    updated_at = excluded.updated_at
                """,
                (barcode, scan_id, product_name, brand, json.dumps(extracted), now),
            )
        conn.commit()
        return scan_id
    finally:
        conn.close()


def update_scan(
    scan_id: int,
    product_name: str,
    brand: str,
    barcode: str,
    image_paths: List[Dict[str, Any]],
    raw_ocr: Dict[str, Any],
    extracted: Dict[str, Any],
    analysis: Dict[str, Any],
    rating: Dict[str, Any],
    needs_back_label: bool,
    overall_confidence: float,
    ocr_engine: str,
    label_verified: bool,
) -> None:
    now = utc_now_iso()
    conn = get_connection()
    try:
        conn.execute(
            """
            UPDATE scans SET
                product_name = ?, brand = ?, barcode = ?,
                image_paths_json = ?, raw_ocr_json = ?, extracted_json = ?,
                analysis_json = ?, rating_json = ?,
                needs_back_label = ?, overall_confidence = ?, ocr_engine = ?,
                label_verified = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                product_name,
                brand,
                barcode,
                json.dumps(image_paths),
                json.dumps(raw_ocr),
                json.dumps(extracted),
                json.dumps(analysis),
                json.dumps(rating),
                1 if needs_back_label else 0,
                float(overall_confidence or 0.0),
                ocr_engine,
                1 if label_verified else 0,
                now,
                scan_id,
            ),
        )
        if barcode:
            conn.execute(
                """
                INSERT INTO barcode_registry (barcode, scan_id, product_name, brand, extracted_json, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(barcode) DO UPDATE SET
                    scan_id = excluded.scan_id,
                    product_name = excluded.product_name,
                    brand = excluded.brand,
                    extracted_json = excluded.extracted_json,
                    updated_at = excluded.updated_at
                """,
                (barcode, scan_id, product_name, brand, json.dumps(extracted), now),
            )
        conn.commit()
    finally:
        conn.close()


def get_scan_by_id(scan_id: int) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM scans WHERE id = ?", (scan_id,)).fetchone()
        return _decode_scan_row(row) if row else None
    finally:
        conn.close()


def list_scans(user_id: Optional[int] = None, limit: int = 50, include_public: bool = False) -> List[Dict[str, Any]]:
    conn = get_connection()
    try:
        if user_id is not None and not include_public:
            rows = conn.execute(
                "SELECT * FROM scans WHERE user_id = ? ORDER BY id DESC LIMIT ?",
                (user_id, limit),
            ).fetchall()
        elif user_id is not None and include_public:
            rows = conn.execute(
                "SELECT * FROM scans WHERE user_id = ? OR user_id IS NULL ORDER BY id DESC LIMIT ?",
                (user_id, limit),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM scans ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [_decode_scan_row(r) for r in rows]
    finally:
        conn.close()


def lookup_barcode(barcode: str) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM barcode_registry WHERE barcode = ?", (barcode,)).fetchone()
        if not row:
            return None
        d = dict(row)
        try:
            d["extracted"] = json.loads(d.pop("extracted_json") or "{}")
        except json.JSONDecodeError:
            d["extracted"] = {}
        if d.get("scan_id"):
            scan = get_scan_by_id(d["scan_id"])
            if scan:
                d["scan"] = scan
        return d
    finally:
        conn.close()


# ---- Comparison Queries ----

def insert_comparison(user_id: Optional[int], title: str, scan_ids: List[int], summary: Dict[str, Any]) -> int:
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO comparisons (user_id, title, scan_ids_json, summary_json, created_at) VALUES (?, ?, ?, ?, ?)",
            (user_id, title, json.dumps(scan_ids), json.dumps(summary), utc_now_iso()),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def list_comparisons(user_id: Optional[int] = None, limit: int = 30, include_public: bool = False) -> List[Dict[str, Any]]:
    conn = get_connection()
    try:
        if user_id is not None and not include_public:
            rows = conn.execute(
                "SELECT * FROM comparisons WHERE user_id = ? ORDER BY id DESC LIMIT ?",
                (user_id, limit),
            ).fetchall()
        elif user_id is not None and include_public:
            rows = conn.execute(
                "SELECT * FROM comparisons WHERE user_id = ? OR user_id IS NULL ORDER BY id DESC LIMIT ?",
                (user_id, limit),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM comparisons ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        results = []
        for row in rows:
            d = dict(row)
            d["scan_ids"] = json.loads(d.pop("scan_ids_json") or "[]")
            d["summary"] = json.loads(d.pop("summary_json") or "{}")
            results.append(d)
        return results
    finally:
        conn.close()


# ---- Report Queries ----

def _decode_report_row(row: sqlite3.Row) -> Dict[str, Any]:
    d = dict(row)
    try:
        d["photos"] = json.loads(d.pop("photos_json") or "[]")
    except json.JSONDecodeError:
        d["photos"] = []
    return d


def insert_report(
    reference_number: str,
    user_id: Optional[int],
    scan_id: Optional[int],
    product_name: str,
    brand: str,
    batch_number: str,
    category: str,
    description: str,
    issue_date: str,
    location_text: str,
    public_location: str,
    latitude: Optional[float],
    longitude: Optional[float],
    public_lat: Optional[float],
    public_lng: Optional[float],
    photos: List[Dict[str, str]],
) -> int:
    now = utc_now_iso()
    conn = get_connection()
    try:
        cur = conn.execute(
            """
            INSERT INTO reports (
                reference_number, user_id, scan_id, product_name, brand, batch_number,
                category, description, issue_date, location_text, public_location,
                latitude, longitude, public_lat, public_lng, photos_json,
                status, verification_label, admin_notes, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Submitted', 'User-Reported (Unverified)', '', ?, ?)
            """,
            (
                reference_number,
                user_id,
                scan_id,
                product_name,
                brand,
                batch_number,
                category,
                description,
                issue_date,
                location_text,
                public_location,
                latitude,
                longitude,
                public_lat,
                public_lng,
                json.dumps(photos),
                now,
                now,
            ),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def get_report_by_ref(reference_number: str) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM reports WHERE reference_number = ?",
            (reference_number.strip().upper(),),
        ).fetchone()
        return _decode_report_row(row) if row else None
    finally:
        conn.close()


def get_report_by_id(report_id: int) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
        return _decode_report_row(row) if row else None
    finally:
        conn.close()


def list_reports(user_id: Optional[int] = None, category: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
    conn = get_connection()
    try:
        clauses = []
        params: List[Any] = []
        if user_id is not None:
            clauses.append("user_id = ?")
            params.append(user_id)
        if category and category.lower() != "all":
            clauses.append("category = ?")
            params.append(category)
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(limit)
        rows = conn.execute(
            f"SELECT * FROM reports {where_sql} ORDER BY id DESC LIMIT ?",
            tuple(params),
        ).fetchall()
        return [_decode_report_row(r) for r in rows]
    finally:
        conn.close()


def update_report_status(report_id: int, status: str, verification_label: str, admin_notes: str = "") -> bool:
    conn = get_connection()
    try:
        cur = conn.execute(
            """
            UPDATE reports
            SET status = ?, verification_label = ?, admin_notes = ?, updated_at = ?
            WHERE id = ?
            """,
            (status, verification_label, admin_notes, utc_now_iso(), report_id),
        )
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


# ---- Wellness (Hydration, Habits & Reminders) Queries ----

def get_hydration_for_date(user_id: int, log_date: str) -> Dict[str, Any]:
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT log_date, target_ml, consumed_ml, updated_at FROM hydration_logs WHERE user_id = ? AND log_date = ?",
            (user_id, log_date),
        ).fetchone()
        if row:
            return dict(row)
        # Carry forward user's most recent target_ml if available, default 2000 ml
        prev = conn.execute(
            "SELECT target_ml FROM hydration_logs WHERE user_id = ? ORDER BY log_date DESC LIMIT 1",
            (user_id,),
        ).fetchone()
        target_ml = int(prev["target_ml"]) if prev else 2000
        return {"log_date": log_date, "target_ml": target_ml, "consumed_ml": 0, "updated_at": utc_now_iso()}
    finally:
        conn.close()


def list_hydration_history(user_id: int, limit: int = 14) -> List[Dict[str, Any]]:
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT log_date, target_ml, consumed_ml FROM hydration_logs WHERE user_id = ? ORDER BY log_date DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def upsert_hydration(user_id: int, log_date: str, target_ml: int, consumed_ml: int) -> Dict[str, Any]:
    now = utc_now_iso()
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO hydration_logs (user_id, log_date, target_ml, consumed_ml, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(user_id, log_date) DO UPDATE SET
                target_ml = excluded.target_ml,
                consumed_ml = excluded.consumed_ml,
                updated_at = excluded.updated_at
            """,
            (user_id, log_date, int(target_ml), int(consumed_ml), now),
        )
        conn.commit()
        return {"log_date": log_date, "target_ml": int(target_ml), "consumed_ml": int(consumed_ml), "updated_at": now}
    finally:
        conn.close()


def get_habits_for_date(user_id: int, log_date: str) -> List[str]:
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT completed_keys_json FROM habit_logs WHERE user_id = ? AND log_date = ?",
            (user_id, log_date),
        ).fetchone()
        if not row:
            return []
        try:
            return json.loads(row["completed_keys_json"] or "[]")
        except json.JSONDecodeError:
            return []
    finally:
        conn.close()


def upsert_habits_for_date(user_id: int, log_date: str, completed_keys: List[str]) -> List[str]:
    now = utc_now_iso()
    clean_keys = list(dict.fromkeys(str(k) for k in completed_keys if k))
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO habit_logs (user_id, log_date, completed_keys_json, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id, log_date) DO UPDATE SET
                completed_keys_json = excluded.completed_keys_json,
                updated_at = excluded.updated_at
            """,
            (user_id, log_date, json.dumps(clean_keys), now),
        )
        conn.commit()
        return clean_keys
    finally:
        conn.close()


def get_reminder_preferences(user_id: int) -> Dict[str, Any]:
    defaults = {
        "water_enabled": True,
        "water_interval_min": 60,
        "produce_enabled": True,
        "produce_interval_min": 180,
        "habits_enabled": True,
        "habits_interval_min": 120,
        "browser_notifications": False,
    }
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT prefs_json FROM reminder_preferences WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        if not row:
            return defaults
        try:
            saved = json.loads(row["prefs_json"] or "{}")
            defaults.update(saved)
        except json.JSONDecodeError:
            pass
        return defaults
    finally:
        conn.close()


def upsert_reminder_preferences(user_id: int, prefs: Dict[str, Any]) -> Dict[str, Any]:
    now = utc_now_iso()
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO reminder_preferences (user_id, prefs_json, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                prefs_json = excluded.prefs_json,
                updated_at = excluded.updated_at
            """,
            (user_id, json.dumps(prefs), now),
        )
        conn.commit()
        return prefs
    finally:
        conn.close()
