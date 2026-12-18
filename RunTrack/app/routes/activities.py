from datetime import date
from flask import Blueprint, flash, jsonify, redirect, render_template, request, session, url_for

from app.db import db_cursor
from app.utils import (
    VALID_SPORTS,
    enrich_activity,
    login_required,
    parse_date_input,
    parse_positive_float,
)

activities_bp = Blueprint("activities", __name__)


def _validate_activity_form(form):
    """Memvalidasi seluruh field input aktivitas olahraga."""
    nama_aktivitas = (form.get("nama_aktivitas") or "").strip()
    jenis_olahraga = (form.get("jenis_olahraga") or "").strip()
    tanggal_raw = form.get("tanggal")
    jarak_raw = form.get("jarak_km")
    durasi_raw = form.get("durasi_menit")
    catatan = (form.get("catatan") or "").strip()

    errors = []
    if not nama_aktivitas or len(nama_aktivitas) > 150:
        errors.append("Nama aktivitas wajib diisi (maksimal 150 karakter).")

    if jenis_olahraga not in VALID_SPORTS:
        errors.append("Jenis olahraga harus Lari, Jalan Kaki, atau Bersepeda.")

    tanggal_val, date_err = parse_date_input(tanggal_raw, "Tanggal aktivitas")
    if date_err:
        errors.append(date_err)

    jarak_val, jarak_err = parse_positive_float(jarak_raw, "Jarak tempuh (KM)", max_value=1000.0)
    if jarak_err:
        errors.append(jarak_err)

    durasi_val, durasi_err = parse_positive_float(durasi_raw, "Durasi (menit)", max_value=1440.0)
    if durasi_err:
        errors.append(durasi_err)

    if len(catatan) > 1000:
        errors.append("Catatan maksimal 1000 karakter.")

    if errors:
        return None, errors

    return {
        "nama_aktivitas": nama_aktivitas,
        "jenis_olahraga": jenis_olahraga,
        "tanggal": tanggal_val,
        "jarak_km": jarak_val,
        "durasi_menit": durasi_val,
        "catatan": catatan or None,
    }, []


@activities_bp.route("/activities")
@login_required
def index():
    """Halaman Aktivitas Olahraga untuk menambah, melihat detail, mengedit, dan menghapus."""
    user_id = session["user_id"]
    with db_cursor() as cursor:
        cursor.execute(
            """
            SELECT id, nama_aktivitas, jenis_olahraga, tanggal, jarak_km, durasi_menit, catatan, created_at
            FROM activities
            WHERE user_id = %s
            ORDER BY tanggal DESC, id DESC
            """,
            (user_id,),
        )
        activities = [enrich_activity(r) for r in cursor.fetchall()]

    return render_template(
        "activities/index.html",
        activities=activities,
        sports=VALID_SPORTS,
        today_str=date.today().strftime("%Y-%m-%d"),
    )


@activities_bp.route("/activities/create", methods=["POST"])
@login_required
def create():
    """Menambahkan catatan aktivitas olahraga baru."""
    user_id = session["user_id"]
    next_url = request.form.get("next") or url_for("activities.index")

    data, errors = _validate_activity_form(request.form)
    if errors:
        for err in errors:
            flash(err, "danger")
        return redirect(next_url)

    with db_cursor(commit=True) as cursor:
        cursor.execute(
            """
            INSERT INTO activities (user_id, nama_aktivitas, jenis_olahraga, tanggal, jarak_km, durasi_menit, catatan)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (
                user_id,
                data["nama_aktivitas"],
                data["jenis_olahraga"],
                data["tanggal"],
                data["jarak_km"],
                data["durasi_menit"],
                data["catatan"],
            ),
        )

    flash(f"Aktivitas '{data['nama_aktivitas']}' berhasil ditambahkan!", "success")
    return redirect(next_url)


@activities_bp.route("/activities/<int:activity_id>")
@login_required
def detail(activity_id):
    """Mengembalikan detail aktivitas milik pengguna dalam format JSON atau tampilan detail."""
    user_id = session["user_id"]
    with db_cursor() as cursor:
        cursor.execute(
            """
            SELECT id, nama_aktivitas, jenis_olahraga, tanggal, jarak_km, durasi_menit, catatan, created_at
            FROM activities
            WHERE id = %s AND user_id = %s
            """,
            (activity_id, user_id),
        )
        row = cursor.fetchone()

    if not row:
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return jsonify({"error": "Aktivitas tidak ditemukan."}), 404
        flash("Aktivitas tidak ditemukan atau bukan milik Anda.", "danger")
        return redirect(url_for("activities.index"))

    activity = enrich_activity(row)
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify(
            {
                "id": activity["id"],
                "nama_aktivitas": activity["nama_aktivitas"],
                "jenis_olahraga": activity["jenis_olahraga"],
                "tanggal": activity["tanggal_str"],
                "tanggal_display": activity["tanggal_display"],
                "jarak_km": activity["jarak_km"],
                "durasi_menit": activity["durasi_menit"],
                "kecepatan_kmj": activity["kecepatan_kmj"],
                "pace_label": activity["pace_label"],
                "catatan": activity["catatan"] or "-",
            }
        )

    return render_template("activities/detail.html", activity=activity)


@activities_bp.route("/activities/<int:activity_id>/edit", methods=["POST"])
@login_required
def edit(activity_id):
    """Memperbarui catatan aktivitas olahraga milik pengguna."""
    user_id = session["user_id"]
    next_url = request.form.get("next") or url_for("activities.index")

    data, errors = _validate_activity_form(request.form)
    if errors:
        for err in errors:
            flash(err, "danger")
        return redirect(next_url)

    with db_cursor(commit=True) as cursor:
        cursor.execute(
            """
            UPDATE activities
            SET nama_aktivitas = %s,
                jenis_olahraga = %s,
                tanggal = %s,
                jarak_km = %s,
                durasi_menit = %s,
                catatan = %s
            WHERE id = %s AND user_id = %s
            """,
            (
                data["nama_aktivitas"],
                data["jenis_olahraga"],
                data["tanggal"],
                data["jarak_km"],
                data["durasi_menit"],
                data["catatan"],
                activity_id,
                user_id,
            ),
        )
        if cursor.rowcount == 0:
            cursor.execute(
                "SELECT id FROM activities WHERE id = %s AND user_id = %s",
                (activity_id, user_id),
            )
            if not cursor.fetchone():
                flash("Aktivitas tidak ditemukan atau akses ditolak.", "danger")
                return redirect(next_url)

    flash(f"Aktivitas '{data['nama_aktivitas']}' berhasil diperbarui.", "success")
    return redirect(next_url)


@activities_bp.route("/activities/<int:activity_id>/delete", methods=["POST"])
@login_required
def delete(activity_id):
    """Menghapus catatan aktivitas olahraga milik pengguna."""
    user_id = session["user_id"]
    next_url = request.form.get("next") or url_for("activities.index")

    with db_cursor(commit=True) as cursor:
        cursor.execute(
            "DELETE FROM activities WHERE id = %s AND user_id = %s",
            (activity_id, user_id),
        )
        deleted = cursor.rowcount

    if deleted:
        flash("Aktivitas berhasil dihapus.", "success")
    else:
        flash("Aktivitas tidak ditemukan atau akses ditolak.", "danger")
    return redirect(next_url)


@activities_bp.route("/history")
@login_required
def history():
    """Halaman Riwayat Aktivitas dengan fitur pencarian dan filter tanggal serta jenis olahraga."""
    user_id = session["user_id"]
    q = (request.args.get("q") or "").strip()
    jenis = (request.args.get("jenis") or "").strip()
    tanggal_dari = (request.args.get("tanggal_dari") or "").strip()
    tanggal_sampai = (request.args.get("tanggal_sampai") or "").strip()

    query = """
        SELECT id, nama_aktivitas, jenis_olahraga, tanggal, jarak_km, durasi_menit, catatan
        FROM activities
        WHERE user_id = %s
    """
    params = [user_id]

    if q:
        query += " AND (nama_aktivitas LIKE %s OR COALESCE(catatan, '') LIKE %s)"
        like_term = f"%{q}%"
        params.extend([like_term, like_term])

    if jenis in VALID_SPORTS:
        query += " AND jenis_olahraga = %s"
        params.append(jenis)

    if tanggal_dari:
        parsed_from, err_from = parse_date_input(tanggal_dari, "Tanggal dari")
        if err_from:
            flash(err_from, "warning")
            tanggal_dari = ""
        else:
            query += " AND tanggal >= %s"
            params.append(parsed_from)

    if tanggal_sampai:
        parsed_to, err_to = parse_date_input(tanggal_sampai, "Tanggal sampai")
        if err_to:
            flash(err_to, "warning")
            tanggal_sampai = ""
        else:
            query += " AND tanggal <= %s"
            params.append(parsed_to)

    query += " ORDER BY tanggal DESC, id DESC"

    with db_cursor() as cursor:
        cursor.execute(query, params)
        activities = [enrich_activity(r) for r in cursor.fetchall()]

    total_jarak = round(sum(a["jarak_km"] for a in activities), 2)
    total_durasi = round(sum(a["durasi_menit"] for a in activities), 2)

    return render_template(
        "activities/history.html",
        activities=activities,
        sports=VALID_SPORTS,
        filters={
            "q": q,
            "jenis": jenis,
            "tanggal_dari": tanggal_dari,
            "tanggal_sampai": tanggal_sampai,
        },
        total_jarak=total_jarak,
        total_durasi=total_durasi,
    )
