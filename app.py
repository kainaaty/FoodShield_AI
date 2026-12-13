"""Main Flask application entry point for FoodShield AI."""

import os
from datetime import timedelta

from flask import Flask, jsonify, render_template

from config import MAX_CONTENT_LENGTH, ensure_directories, get_secret_key
from database.db import init_db
from routes.admin import admin_bp
from routes.auth import auth_bp
from routes.chat import chat_bp
from routes.compare import compare_bp
from routes.scanner import scanner_bp


def create_app() -> Flask:
    """Create and configure the FoodShield AI Flask application."""
    ensure_directories()
    init_db()

    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.secret_key = get_secret_key()
    app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_LENGTH
    app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0
    app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=7)
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

    app.register_blueprint(auth_bp)
    app.register_blueprint(scanner_bp)
    app.register_blueprint(compare_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(chat_bp)

    @app.route("/")
    def index():
        return render_template("index.html")

    @app.route("/health")
    def health():
        return jsonify({"status": "ok", "app": "FoodShield AI"})

    @app.errorhandler(413)
    def file_too_large(_err):
        return jsonify({"error": "Uploaded file exceeds the 16 MB size limit."}), 413

    return app


if __name__ == "__main__":
    application = create_app()
    port = int(os.environ.get("PORT", 5000))
    application.run(host="127.0.0.1", port=port, debug=False)
