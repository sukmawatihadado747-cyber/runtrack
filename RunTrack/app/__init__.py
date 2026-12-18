import time
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request

from app.config import Config
from app.db import db_cursor, ensure_schema
from app.routes import activities_bp, auth_bp, goals_bp, main_bp
from app.utils import generate_csrf_token, get_current_user, validate_csrf_token

load_dotenv()


def _init_database_with_retry(app, max_attempts=10, delay_seconds=2):
    """Menginisialisasi skema database dengan retry jika MySQL baru siap."""
    if app.config.get("SKIP_DB_INIT"):
        return
    with app.app_context():
        for attempt in range(1, max_attempts + 1):
            try:
                ensure_schema()
                return
            except Exception as exc:
                if attempt == max_attempts:
                    app.logger.error("Gagal menginisialisasi database: %s", exc)
                    raise
                app.logger.warning(
                    "Database belum siap (percobaan %s/%s): %s",
                    attempt,
                    max_attempts,
                    exc,
                )
                time.sleep(delay_seconds)


def create_app(test_config=None):
    """Application factory untuk RunTrack."""
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config.from_object(Config)
    app.config.setdefault("CSRF_ENABLED", True)

    if test_config:
        app.config.update(test_config)

    _init_database_with_retry(app)

    @app.before_request
    def check_csrf():
        if app.config.get("CSRF_ENABLED", True) and request.method == "POST":
            validate_csrf_token()

    @app.context_processor
    def inject_globals():
        return {
            "csrf_token": generate_csrf_token,
            "current_user": get_current_user(),
            "current_endpoint": request.endpoint or "",
        }

    @app.route("/health")
    def health():
        try:
            with db_cursor() as cursor:
                cursor.execute("SELECT 1 AS ok")
                cursor.fetchone()
            return jsonify({"status": "healthy", "app": "RunTrack"}), 200
        except Exception as exc:
            return jsonify({"status": "unhealthy", "error": str(exc)}), 500

    @app.errorhandler(404)
    def page_not_found(error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(400)
    def bad_request(error):
        return render_template("errors/400.html", message=getattr(error, "description", "Permintaan tidak valid.")), 400

    @app.errorhandler(500)
    def internal_error(error):
        return render_template("errors/500.html"), 500

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(activities_bp)
    app.register_blueprint(goals_bp)

    return app
