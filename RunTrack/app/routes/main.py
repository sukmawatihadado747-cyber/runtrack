from datetime import date
from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from app.db import db_cursor
from app.utils import (
    build_report_pdf,
    calculate_goals_progress,
    enrich_activity,
    get_charts_data,
    get_current_user,
    get_dashboard_summary,
    login_required,
    validate_email,
)

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    """Mengarahkan root URL ke dashboard jika login, atau ke halaman login."""
    if session.get("user_id"):
        return redirect(url_for("main.dashboard"))
    return redirect(url_for("auth.login"))


@main_bp.route("/dashboard")
@login_required
def dashboard():
    """Halaman utama Dashboard Modern Sporty RunTrack."""
    user_id = session["user_id"]
    summary = get_dashboard_summary(user_id)
    weekly_goals = calculate_goals_progress(user_id, periode_filter="Mingguan")
    daily_goals = calculate_goals_progress(user_id, periode_filter="Harian")
    charts = get_charts_data(user_id)

    return render_template(
        "dashboard.html",
        summary=summary,
        weekly_goals=weekly_goals,
        daily_goals=daily_goals,
        charts=charts,
        today_str=date.today().strftime("%Y-%m-%d"),
    )


@main_bp.route("/reports")
@login_required
def reports():
    """Halaman Statistik dan Laporan beserta grafik mingguan, bulanan, cetak, dan PDF."""
    user_id = session["user_id"]
    summary = get_dashboard_summary(user_id)
    charts = get_charts_data(user_id)
    goals = calculate_goals_progress(user_id)

    with db_cursor() as cursor:
        cursor.execute(
            """
            SELECT id, nama_aktivitas, jenis_olahraga, tanggal, jarak_km, durasi_menit, catatan
            FROM activities
            WHERE user_id = %s
            ORDER BY tanggal DESC, id DESC
            LIMIT 50
            """,
            (user_id,),
        )
        activities = [enrich_activity(r) for r in cursor.fetchall()]

    return render_template(
        "reports/index.html",
        summary=summary,
        charts=charts,
        goals=goals,
        activities=activities,
    )


@main_bp.route("/reports/export-pdf")
@login_required
def export_pdf():
    """Menghasilkan dan mengunduh laporan statistik & aktivitas dalam format PDF."""
    user_id = session["user_id"]
    user = get_current_user()
    summary = get_dashboard_summary(user_id)
    goals = calculate_goals_progress(user_id)

    with db_cursor() as cursor:
        cursor.execute(
            """
            SELECT id, nama_aktivitas, jenis_olahraga, tanggal, jarak_km, durasi_menit, catatan
            FROM activities
            WHERE user_id = %s
            ORDER BY tanggal DESC, id DESC
            """,
            (user_id,),
        )
        activities = [enrich_activity(r) for r in cursor.fetchall()]

    pdf_buffer = build_report_pdf(user, summary, goals, activities)
    filename = f"RunTrack_Laporan_{date.today().strftime('%Y%m%d')}.pdf"
    return send_file(
        pdf_buffer,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=filename,
    )


@main_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    """Halaman Profil Saya untuk melihat dan mengubah nama, email, dan password."""
    user_id = session["user_id"]
    user = get_current_user()

    if request.method == "POST":
        action = request.form.get("action")

        if action == "update_profile":
            nama = (request.form.get("nama") or "").strip()
            email = (request.form.get("email") or "").strip().lower()

            if not nama or len(nama) < 2 or len(nama) > 100:
                flash("Nama lengkap harus antara 2 hingga 100 karakter.", "danger")
                return redirect(url_for("main.profile"))

            if not validate_email(email):
                flash("Format email tidak valid.", "danger")
                return redirect(url_for("main.profile"))

            with db_cursor(commit=True) as cursor:
                cursor.execute(
                    "SELECT id FROM users WHERE email = %s AND id != %s",
                    (email, user_id),
                )
                if cursor.fetchone():
                    flash("Email sudah digunakan oleh akun lain.", "danger")
                    return redirect(url_for("main.profile"))

                cursor.execute(
                    "UPDATE users SET nama = %s, email = %s WHERE id = %s",
                    (nama, email, user_id),
                )

            session["user_nama"] = nama
            flash("Profil berhasil diperbarui.", "success")
            return redirect(url_for("main.profile"))

        if action == "update_password":
            current_password = request.form.get("current_password") or ""
            new_password = request.form.get("new_password") or ""
            confirm_password = request.form.get("confirm_password") or ""

            if not current_password or not new_password:
                flash("Password saat ini dan password baru wajib diisi.", "danger")
                return redirect(url_for("main.profile"))

            if len(new_password) < 6:
                flash("Password baru minimal terdiri dari 6 karakter.", "danger")
                return redirect(url_for("main.profile"))

            if new_password != confirm_password:
                flash("Konfirmasi password baru tidak cocok.", "danger")
                return redirect(url_for("main.profile"))

            with db_cursor(commit=True) as cursor:
                cursor.execute(
                    "SELECT password_hash FROM users WHERE id = %s", (user_id,)
                )
                row = cursor.fetchone()
                if not row or not check_password_hash(
                    row["password_hash"], current_password
                ):
                    flash("Password saat ini tidak sesuai.", "danger")
                    return redirect(url_for("main.profile"))

                new_hash = generate_password_hash(new_password)
                cursor.execute(
                    "UPDATE users SET password_hash = %s WHERE id = %s",
                    (new_hash, user_id),
                )

            flash("Password berhasil diperbarui.", "success")
            return redirect(url_for("main.profile"))

    summary = get_dashboard_summary(user_id)
    return render_template("profile/index.html", user=user, summary=summary)
