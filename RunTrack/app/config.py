import os
from datetime import timedelta


class Config:
    """Konfigurasi aplikasi RunTrack berbasis environment variables."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "runtrack-dev-secret-key-change-me")
    MYSQL_HOST = os.environ.get("MYSQL_HOST", "db")
    MYSQL_PORT = int(os.environ.get("MYSQL_PORT", "3306"))
    MYSQL_DATABASE = os.environ.get("MYSQL_DATABASE", "runtrack_db")
    MYSQL_USER = os.environ.get("MYSQL_USER", "runtrack_user")
    MYSQL_PASSWORD = os.environ.get("MYSQL_PASSWORD", "runtrack_pass")

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = timedelta(days=7)
