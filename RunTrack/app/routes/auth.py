from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from app.db import db_cursor
from app.utils import validate_email

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Halaman login pengguna RunTrack."""
    if session.get("user_id"):
        return redirect(url_for("main.dashboard"))

    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""

        if not validate_email(email):
            flash("Masukkan alamat email yang valid.", "danger")
            return render_template("auth/login.html", email=email)

        if not password:
            flash("Password wajib diisi.", "danger")
            return render_template("auth/login.html", email=email)

        with db_cursor() as cursor:
            cursor.execute(
                "SELECT id, nama, email, password_hash FROM users WHERE email = %s",
                (email,),
            )
            user = cursor.fetchone()

        if not user or not check_password_hash(user["password_hash"], password):
            flash("Email atau password salah. Silakan coba lagi.", "danger")
            return render_template("auth/login.html", email=email)

        session.clear()
        session.permanent = True
        session["user_id"] = user["id"]
        session["user_nama"] = user["nama"]
        flash(f"Selamat datang kembali, {user['nama']}!", "success")
        return redirect(url_for("main.dashboard"))

    return render_template("auth/login.html", email="")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """Halaman registrasi akun baru RunTrack."""
    if session.get("user_id"):
        return redirect(url_for("main.dashboard"))

    if request.method == "POST":
        nama = (request.form.get("nama") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""

        errors = []
        if not nama or len(nama) < 2 or len(nama) > 100:
            errors.append("Nama lengkap harus antara 2 hingga 100 karakter.")
        if not validate_email(email):
            errors.append("Format email tidak valid.")
        if len(password) < 6:
            errors.append("Password minimal terdiri dari 6 karakter.")
        if password != confirm_password:
            errors.append("Konfirmasi password tidak cocok.")

        if errors:
            for err in errors:
                flash(err, "danger")
            return render_template("auth/register.html", nama=nama, email=email)

        with db_cursor(commit=True) as cursor:
            cursor.execute("SELECT id FROM users WHERE email = %s", (email,))
            if cursor.fetchone():
                flash("Email tersebut sudah terdaftar. Silakan login atau gunakan email lain.", "danger")
                return render_template("auth/register.html", nama=nama, email=email)

            password_hash = generate_password_hash(password)
            cursor.execute(
                "INSERT INTO users (nama, email, password_hash) VALUES (%s, %s, %s)",
                (nama, email, password_hash),
            )

        flash("Registrasi berhasil! Silakan login dengan akun Anda.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/register.html", nama="", email="")


@auth_bp.route("/logout", methods=["POST", "GET"])
def logout():
    """Keluar dari sesi pengguna."""
    session.clear()
    flash("Anda telah berhasil logout dari RunTrack.", "info")
    return redirect(url_for("auth.login"))
