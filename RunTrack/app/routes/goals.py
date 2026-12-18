from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from app.db import db_cursor
from app.utils import (
    VALID_GOAL_PERIODS,
    VALID_GOAL_SPORTS,
    VALID_GOAL_TYPES,
    calculate_goals_progress,
    login_required,
    parse_positive_float,
)

goals_bp = Blueprint("goals", __name__)


def _validate_goal_form(form):
    """Memvalidasi input form target olahraga."""
    judul = (form.get("judul") or "").strip()
    periode = (form.get("periode") or "").strip()
    tipe_target = (form.get("tipe_target") or "").strip()
    jenis_olahraga = (form.get("jenis_olahraga") or "Semua").strip()
    nilai_raw = form.get("nilai_target")

    errors = []
    if not judul or len(judul) > 150:
        errors.append("Judul target wajib diisi (maksimal 150 karakter).")
    if periode not in VALID_GOAL_PERIODS:
        errors.append("Periode target harus Harian atau Mingguan.")
    if tipe_target not in VALID_GOAL_TYPES:
        errors.append("Tipe target harus Jarak, Jumlah Aktivitas, atau Durasi.")
    if jenis_olahraga not in VALID_GOAL_SPORTS:
        errors.append("Jenis olahraga target tidak valid.")

    max_limit = 5000.0 if tipe_target == "Durasi" else 2000.0
    nilai_val, nilai_err = parse_positive_float(nilai_raw, "Nilai target", max_value=max_limit)
    if nilai_err:
        errors.append(nilai_err)

    if tipe_target == "Jumlah Aktivitas" and nilai_val is not None:
        nilai_val = float(int(round(nilai_val)))
        if nilai_val < 1:
            errors.append("Target jumlah aktivitas minimal 1.")

    if errors:
        return None, errors

    return {
        "judul": judul,
        "periode": periode,
        "tipe_target": tipe_target,
        "jenis_olahraga": jenis_olahraga,
        "nilai_target": nilai_val,
    }, []


@goals_bp.route("/goals")
@login_required
def index():
    """Halaman Target Olahraga dengan perhitungan progres otomatis."""
    user_id = session["user_id"]
    periode_filter = (request.args.get("periode") or "").strip()
    goals = calculate_goals_progress(
        user_id,
        periode_filter=periode_filter if periode_filter in VALID_GOAL_PERIODS else None,
    )

    return render_template(
        "goals/index.html",
        goals=goals,
        periods=VALID_GOAL_PERIODS,
        goal_types=VALID_GOAL_TYPES,
        goal_sports=VALID_GOAL_SPORTS,
        active_periode=periode_filter,
    )


@goals_bp.route("/goals/create", methods=["POST"])
@login_required
def create():
    """Membuat target olahraga harian atau mingguan baru."""
    user_id = session["user_id"]
    data, errors = _validate_goal_form(request.form)
    if errors:
        for err in errors:
            flash(err, "danger")
        return redirect(url_for("goals.index"))

    with db_cursor(commit=True) as cursor:
        cursor.execute(
            """
            INSERT INTO goals (user_id, judul, periode, tipe_target, jenis_olahraga, nilai_target)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                user_id,
                data["judul"],
                data["periode"],
                data["tipe_target"],
                data["jenis_olahraga"],
                data["nilai_target"],
            ),
        )

    flash(f"Target '{data['judul']}' berhasil dibuat!", "success")
    return redirect(url_for("goals.index"))


@goals_bp.route("/goals/<int:goal_id>/edit", methods=["POST"])
@login_required
def edit(goal_id):
    """Mengubah target olahraga milik pengguna."""
    user_id = session["user_id"]
    data, errors = _validate_goal_form(request.form)
    if errors:
        for err in errors:
            flash(err, "danger")
        return redirect(url_for("goals.index"))

    with db_cursor(commit=True) as cursor:
        cursor.execute(
            """
            UPDATE goals
            SET judul = %s,
                periode = %s,
                tipe_target = %s,
                jenis_olahraga = %s,
                nilai_target = %s
            WHERE id = %s AND user_id = %s
            """,
            (
                data["judul"],
                data["periode"],
                data["tipe_target"],
                data["jenis_olahraga"],
                data["nilai_target"],
                goal_id,
                user_id,
            ),
        )
        if cursor.rowcount == 0:
            cursor.execute(
                "SELECT id FROM goals WHERE id = %s AND user_id = %s",
                (goal_id, user_id),
            )
            if not cursor.fetchone():
                flash("Target tidak ditemukan atau akses ditolak.", "danger")
                return redirect(url_for("goals.index"))

    flash(f"Target '{data['judul']}' berhasil diperbarui.", "success")
    return redirect(url_for("goals.index"))


@goals_bp.route("/goals/<int:goal_id>/delete", methods=["POST"])
@login_required
def delete(goal_id):
    """Menghapus target olahraga milik pengguna."""
    user_id = session["user_id"]
    with db_cursor(commit=True) as cursor:
        cursor.execute(
            "DELETE FROM goals WHERE id = %s AND user_id = %s",
            (goal_id, user_id),
        )
        deleted = cursor.rowcount

    if deleted:
        flash("Target olahraga berhasil dihapus.", "success")
    else:
        flash("Target tidak ditemukan atau akses ditolak.", "danger")
    return redirect(url_for("goals.index"))
