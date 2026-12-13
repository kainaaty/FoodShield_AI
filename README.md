# FoodShield AI

FoodShield AI is a full-stack consumer food label scanner, AI nutritional analyzer, product comparator, food-safety issue reporter, anonymized OpenStreetMap issue mapper, and admin analytics web application built with **Python Flask**, **OpenCV**, **Pillow**, **PaddleOCR**, **Tesseract OCR**, **Scikit-learn**, **Pandas**, **SQLite**, **Chart.js**, and **Leaflet**.

## Project Structure

- `app.py` — Flask application factory & blueprint registration
- `config.py` — Paths, allowed image types, Tesseract path lookup, secret key handling
- `database/db.py` — SQLite schema & queries for users, scans, comparisons, reports, and barcode registry
- `ocr/` — `preprocessor.py` (OpenCV + Pillow enhancement, blur scoring, skew correction, table grid removal, dietary symbol detection), `engine.py` (PaddleOCR primary + Tesseract fallback), `parser.py` (nutrition, ingredients, additives, allergens, dates, batch, FSSAI)
- `analysis/` — `analyzer.py` (explainable thresholds + Scikit-learn TF-IDF product category classifier) & `rating.py` (1–5 FoodShield Star Rating)
- `routes/` — Modular Flask blueprints (`auth.py`, `scanner.py`, `compare.py`, `reports.py`, `admin.py`)
- `templates/index.html`, `static/css/style.css`, `static/js/*.js` — 8-screen FoodShield AI UI + Admin Analytics panel
- `tests/` — Packet image generator (`generate_test_packets.py`) and end-to-end tests (`test_foodshield.py`)

## Running Locally (Windows PowerShell)

```powershell
cd c:\Users\91702\Desktop\ICMP_Ping_Simulation\foodshield_ai
pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000` in your browser.

### Default Admin Account
- **Email:** `admin@foodshield.ai`
- **Password:** `Admin@FoodShield2026` (override via `FOODSHIELD_ADMIN_EMAIL` / `FOODSHIELD_ADMIN_PASSWORD` environment variables)

## Running Tests

```powershell
cd c:\Users\91702\Desktop\ICMP_Ping_Simulation\foodshield_ai
python -m unittest discover -s tests -v
```
