import io
import re
import secrets
from datetime import date, datetime, timedelta
from functools import wraps

from flask import abort, flash, redirect, request, session, url_for
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.db import db_cursor

VALID_SPORTS = ("Lari", "Jalan Kaki", "Bersepeda")
VALID_GOAL_PERIODS = ("Harian", "Mingguan")
VALID_GOAL_TYPES = ("Jarak", "Jumlah Aktivitas", "Durasi")
VALID_GOAL_SPORTS = ("Semua", "Lari", "Jalan Kaki", "Bersepeda")

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")


def generate_csrf_token():
    """Menghasilkan dan menyimpan token CSRF di session."""
    if "_csrf_token" not in session:
        session["_csrf_token"] = secrets.token_urlsafe(32)
    return session["_csrf_token"]


def validate_csrf_token():
    """Memvalidasi token CSRF pada request POST."""
    token = request.form.get("csrf_token") or request.headers.get("X-CSRFToken")
    session_token = session.get("_csrf_token")
    if not token or not session_token or not secrets.compare_digest(token, session_token):
        abort(400, description="Token keamanan tidak valid atau kedaluwarsa. Silakan muat ulang halaman.")


def login_required(view_func):
    """Decorator untuk memastikan hanya pengguna terautentikasi yang dapat mengakses halaman."""

    @wraps(view_func)
    def wrapped_view(*args, **kwargs):
        if not session.get("user_id"):
            flash("Silakan login terlebih dahulu untuk mengakses halaman ini.", "warning")
            return redirect(url_for("auth.login"))
        return view_func(*args, **kwargs)

    return wrapped_view


def get_current_user():
    """Mengambil data pengguna yang sedang login dari database."""
    user_id = session.get("user_id")
    if not user_id:
        return None
    with db_cursor() as cursor:
        cursor.execute(
            "SELECT id, nama, email, created_at, updated_at FROM users WHERE id = %s",
            (user_id,),
        )
        return cursor.fetchone()


def validate_email(email):
    """Memeriksa format alamat email."""
    return bool(email and len(email) <= 150 and EMAIL_REGEX.match(email.strip()))


def parse_positive_float(value, field_name, max_value=10000.0):
    """Memvalidasi angka desimal positif."""
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None, f"{field_name} harus berupa angka yang valid."
    if parsed <= 0:
        return None, f"{field_name} harus lebih besar dari 0."
    if parsed > max_value:
        return None, f"{field_name} maksimal {max_value:g}."
    return round(parsed, 2), None


def parse_date_input(value, field_name="Tanggal"):
    """Memvalidasi input tanggal format YYYY-MM-DD."""
    if not value:
        return None, f"{field_name} wajib diisi."
    try:
        parsed = datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:
        return None, f"Format {field_name.lower()} tidak valid."
    return parsed, None


def enrich_activity(row):
    """Menambahkan kecepatan rata-rata (km/jam) dan pace (menit/km) ke baris aktivitas."""
    jarak = float(row["jarak_km"])
    durasi = float(row["durasi_menit"])
    kecepatan = round(jarak / (durasi / 60.0), 2) if durasi > 0 else 0.0
    pace_menit_float = (durasi / jarak) if jarak > 0 else 0.0
    pace_min = int(pace_menit_float)
    pace_sec = int(round((pace_menit_float - pace_min) * 60))
    if pace_sec == 60:
        pace_min += 1
        pace_sec = 0
    row["jarak_km"] = round(jarak, 2)
    row["durasi_menit"] = round(durasi, 2)
    row["kecepatan_kmj"] = kecepatan
    row["pace_label"] = f"{pace_min}:{pace_sec:02d} mnt/km" if jarak > 0 else "-"
    if isinstance(row["tanggal"], (date, datetime)):
        row["tanggal_str"] = row["tanggal"].strftime("%Y-%m-%d")
        row["tanggal_display"] = format_date_id(row["tanggal"])
    else:
        row["tanggal_str"] = str(row["tanggal"])
        row["tanggal_display"] = str(row["tanggal"])
    return row


def format_date_id(d):
    """Memformat objek date menjadi teks tanggal Bahasa Indonesia."""
    months = [
        "",
        "Jan",
        "Feb",
        "Mar",
        "Apr",
        "Mei",
        "Jun",
        "Jul",
        "Agu",
        "Sep",
        "Okt",
        "Nov",
        "Des",
    ]
    if isinstance(d, datetime):
        d = d.date()
    return f"{d.day:02d} {months[d.month]} {d.year}"


def format_duration_human(minutes):
    """Mengubah total menit menjadi format jam dan menit yang ringkas."""
    total_mins = int(round(float(minutes or 0)))
    hours, rem = divmod(total_mins, 60)
    if hours > 0:
        return f"{hours} jam {rem} mnt"
    return f"{rem} menit"


def get_period_range(periode, ref_date=None):
    """Menentukan rentang tanggal awal dan akhir untuk periode Harian atau Mingguan."""
    today = ref_date or date.today()
    if periode == "Harian":
        return today, today, f"Hari ini ({format_date_id(today)})"
    monday = today - timedelta(days=today.weekday())
    sunday = monday + timedelta(days=6)
    return monday, sunday, f"{format_date_id(monday)} - {format_date_id(sunday)}"


def calculate_goals_progress(user_id, periode_filter=None):
    """Menghitung perkembangan otomatis seluruh target olahraga milik pengguna."""
    query = """
        SELECT id, user_id, judul, periode, tipe_target, jenis_olahraga, nilai_target, created_at
        FROM goals
        WHERE user_id = %s
    """
    params = [user_id]
    if periode_filter in VALID_GOAL_PERIODS:
        query += " AND periode = %s"
        params.append(periode_filter)
    query += " ORDER BY FIELD(periode, 'Mingguan', 'Harian'), id DESC"

    with db_cursor() as cursor:
        cursor.execute(query, params)
        goals = cursor.fetchall()

        today = date.today()
        results = []
        for goal in goals:
            start_date, end_date, periode_label = get_period_range(goal["periode"], today)
            act_query = """
                SELECT
                    COALESCE(SUM(jarak_km), 0) AS total_jarak,
                    COALESCE(SUM(durasi_menit), 0) AS total_durasi,
                    COUNT(*) AS total_aktivitas
                FROM activities
                WHERE user_id = %s AND tanggal BETWEEN %s AND %s
            """
            act_params = [user_id, start_date, end_date]
            if goal["jenis_olahraga"] != "Semua":
                act_query += " AND jenis_olahraga = %s"
                act_params.append(goal["jenis_olahraga"])

            cursor.execute(act_query, act_params)
            stats = cursor.fetchone()

            if goal["tipe_target"] == "Jarak":
                actual = float(stats["total_jarak"] or 0)
                satuan = "km"
            elif goal["tipe_target"] == "Durasi":
                actual = float(stats["total_durasi"] or 0)
                satuan = "menit"
            else:
                actual = float(stats["total_aktivitas"] or 0)
                satuan = "aktivitas"

            target_val = float(goal["nilai_target"])
            persentase_raw = (actual / target_val * 100.0) if target_val > 0 else 0.0
            persentase_display = round(persentase_raw, 1)
            persentase_bar = min(round(persentase_raw, 1), 100.0)

            goal["nilai_target"] = round(target_val, 2)
            goal["nilai_tercapai"] = round(actual, 2)
            goal["satuan"] = satuan
            goal["persentase"] = persentase_display
            goal["persentase_bar"] = persentase_bar
            goal["tercapai"] = persentase_raw >= 100.0
            goal["periode_label"] = periode_label
            results.append(goal)

    return results


def get_dashboard_summary(user_id):
    """Menghitung metrik ringkasan untuk halaman Dashboard dan Statistik."""
    with db_cursor() as cursor:
        cursor.execute(
            """
            SELECT
                COUNT(*) AS jumlah_aktivitas,
                COALESCE(SUM(jarak_km), 0) AS total_jarak_semua,
                COALESCE(SUM(CASE WHEN jenis_olahraga = 'Lari' THEN jarak_km ELSE 0 END), 0) AS total_jarak_lari,
                COALESCE(SUM(durasi_menit), 0) AS total_durasi_menit
            FROM activities
            WHERE user_id = %s
            """,
            (user_id,),
        )
        agg = cursor.fetchone()

        cursor.execute(
            """
            SELECT id, nama_aktivitas, jenis_olahraga, tanggal, jarak_km, durasi_menit, catatan
            FROM activities
            WHERE user_id = %s
            ORDER BY tanggal DESC, id DESC
            LIMIT 5
            """,
            (user_id,),
        )
        recent_rows = [enrich_activity(r) for r in cursor.fetchall()]

    jumlah_aktivitas = int(agg["jumlah_aktivitas"] or 0)
    total_jarak_semua = round(float(agg["total_jarak_semua"] or 0), 2)
    total_jarak_lari = round(float(agg["total_jarak_lari"] or 0), 2)
    total_durasi_menit = round(float(agg["total_durasi_menit"] or 0), 2)

    rata_rata_kecepatan = (
        round(total_jarak_semua / (total_durasi_menit / 60.0), 2)
        if total_durasi_menit > 0
        else 0.0
    )
    rata_rata_jarak = (
        round(total_jarak_semua / jumlah_aktivitas, 2) if jumlah_aktivitas > 0 else 0.0
    )

    return {
        "jumlah_aktivitas": jumlah_aktivitas,
        "total_jarak_semua": total_jarak_semua,
        "total_jarak_lari": total_jarak_lari,
        "total_durasi_menit": total_durasi_menit,
        "total_durasi_human": format_duration_human(total_durasi_menit),
        "rata_rata_kecepatan": rata_rata_kecepatan,
        "rata_rata_jarak": rata_rata_jarak,
        "recent_activities": recent_rows,
    }


def get_charts_data(user_id):
    """Menyiapkan data grafik perkembangan mingguan, bulanan, dan distribusi jenis olahraga."""
    today = date.today()
    day_names = ["Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min"]
    month_names = [
        "",
        "Jan",
        "Feb",
        "Mar",
        "Apr",
        "Mei",
        "Jun",
        "Jul",
        "Agu",
        "Sep",
        "Okt",
        "Nov",
        "Des",
    ]

    with db_cursor() as cursor:
        # 1. Grafik Mingguan (7 hari terakhir)
        start_7d = today - timedelta(days=6)
        cursor.execute(
            """
            SELECT tanggal,
                   COALESCE(SUM(jarak_km), 0) AS jarak,
                   COALESCE(SUM(durasi_menit), 0) AS durasi
            FROM activities
            WHERE user_id = %s AND tanggal BETWEEN %s AND %s
            GROUP BY tanggal
            ORDER BY tanggal ASC
            """,
            (user_id, start_7d, today),
        )
        daily_map = {
            (r["tanggal"].strftime("%Y-%m-%d") if isinstance(r["tanggal"], date) else str(r["tanggal"])): r
            for r in cursor.fetchall()
        }

        weekly_labels = []
        weekly_distances = []
        weekly_durations = []
        for offset in range(7):
            d = start_7d + timedelta(days=offset)
            key = d.strftime("%Y-%m-%d")
            weekly_labels.append(f"{day_names[d.weekday()]} {d.day:02d}/{d.month:02d}")
            row = daily_map.get(key)
            weekly_distances.append(round(float(row["jarak"]), 2) if row else 0.0)
            weekly_durations.append(round(float(row["durasi"]), 2) if row else 0.0)

        # 2. Grafik Bulanan (6 bulan terakhir termasuk bulan ini)
        month_keys = []
        curr_year, curr_month = today.year, today.month
        for _ in range(6):
            month_keys.append((curr_year, curr_month))
            curr_month -= 1
            if curr_month == 0:
                curr_month = 12
                curr_year -= 1
        month_keys.reverse()

        first_month_date = date(month_keys[0][0], month_keys[0][1], 1)
        cursor.execute(
            """
            SELECT YEAR(tanggal) AS yr,
                   MONTH(tanggal) AS mo,
                   COALESCE(SUM(jarak_km), 0) AS jarak,
                   COALESCE(SUM(durasi_menit), 0) AS durasi,
                   COUNT(*) AS jumlah
            FROM activities
            WHERE user_id = %s AND tanggal >= %s
            GROUP BY YEAR(tanggal), MONTH(tanggal)
            """,
            (user_id, first_month_date),
        )
        monthly_map = {(int(r["yr"]), int(r["mo"])): r for r in cursor.fetchall()}

        monthly_labels = []
        monthly_distances = []
        monthly_durations = []
        monthly_counts = []
        for yr, mo in month_keys:
            monthly_labels.append(f"{month_names[mo]} {yr}")
            row = monthly_map.get((yr, mo))
            monthly_distances.append(round(float(row["jarak"]), 2) if row else 0.0)
            monthly_durations.append(round(float(row["durasi"]), 2) if row else 0.0)
            monthly_counts.append(int(row["jumlah"]) if row else 0)

        # 3. Distribusi jenis olahraga
        cursor.execute(
            """
            SELECT jenis_olahraga,
                   COUNT(*) AS jumlah,
                   COALESCE(SUM(jarak_km), 0) AS jarak
            FROM activities
            WHERE user_id = %s
            GROUP BY jenis_olahraga
            """,
            (user_id,),
        )
        sport_map = {r["jenis_olahraga"]: r for r in cursor.fetchall()}
        sport_labels = list(VALID_SPORTS)
        sport_counts = [int(sport_map[s]["jumlah"]) if s in sport_map else 0 for s in sport_labels]
        sport_distances = [
            round(float(sport_map[s]["jarak"]), 2) if s in sport_map else 0.0
            for s in sport_labels
        ]

    return {
        "weekly": {
            "labels": weekly_labels,
            "distances": weekly_distances,
            "durations": weekly_durations,
        },
        "monthly": {
            "labels": monthly_labels,
            "distances": monthly_distances,
            "durations": monthly_durations,
            "counts": monthly_counts,
        },
        "sports": {
            "labels": sport_labels,
            "counts": sport_counts,
            "distances": sport_distances,
        },
    }


def build_report_pdf(user, summary, goals, activities):
    """Membuat dokumen PDF laporan aktivitas olahraga pengguna."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=1.5 * cm,
        leftMargin=1.5 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
        title="Laporan Aktivitas Olahraga - RunTrack",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "RunTrackTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#065F46"),
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "RunTrackSubtitle",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#4B5563"),
        spaceAfter=14,
    )
    section_style = ParagraphStyle(
        "RunTrackSection",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#10B981"),
        spaceBefore=12,
        spaceAfter=6,
    )
    cell_style = ParagraphStyle(
        "RunTrackCell",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#1F2937"),
    )

    elements = []
    printed_at = datetime.now().strftime("%d-%m-%Y %H:%M")

    elements.append(Paragraph("RunTrack - Laporan Statistik & Aktivitas Olahraga", title_style))
    elements.append(
        Paragraph(
            f"Nama: <b>{user['nama']}</b> | Email: {user['email']} | Dicetak: {printed_at}",
            subtitle_style,
        )
    )

    # Ringkasan Statistik
    elements.append(Paragraph("Ringkasan Statistik Keseluruhan", section_style))
    summary_data = [
        ["Total Jarak Semua", "Total Jarak Lari", "Jumlah Aktivitas", "Total Durasi", "Rata-rata Jarak"],
        [
            f"{summary['total_jarak_semua']} km",
            f"{summary['total_jarak_lari']} km",
            f"{summary['jumlah_aktivitas']} aktivitas",
            f"{summary['total_durasi_menit']:g} mnt ({summary['total_durasi_human']})",
            f"{summary['rata_rata_jarak']} km/aktivitas",
        ],
    ]
    summary_table = Table(summary_data, colWidths=[3.4 * cm, 3.4 * cm, 3.3 * cm, 4.4 * cm, 3.5 * cm])
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#10B981")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#ECFDF5")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D1D5DB")),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(summary_table)
    elements.append(Spacer(1, 10))

    # Ringkasan Target Olahraga
    if goals:
        elements.append(Paragraph("Pencapaian Target Olahraga", section_style))
        goal_rows = [["Judul Target", "Periode", "Olahraga", "Pencapaian", "Persentase"]]
        for g in goals:
            goal_rows.append(
                [
                    Paragraph(str(g["judul"]), cell_style),
                    g["periode"],
                    g["jenis_olahraga"],
                    f"{g['nilai_tercapai']:g} / {g['nilai_target']:g} {g['satuan']}",
                    f"{g['persentase']}%",
                ]
            )
        goal_table = Table(goal_rows, colWidths=[5.6 * cm, 2.5 * cm, 2.8 * cm, 4.6 * cm, 2.5 * cm])
        goal_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#059669")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("ALIGN", (1, 0), (-1, -1), "CENTER"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F9FAFB")]),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E5E7EB")),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        elements.append(goal_table)
        elements.append(Spacer(1, 10))

    # Daftar Riwayat Aktivitas
    elements.append(Paragraph("Riwayat Aktivitas Olahraga", section_style))
    if activities:
        act_rows = [["Tanggal", "Nama Aktivitas", "Olahraga", "Jarak", "Durasi", "Kecepatan"]]
        for act in activities:
            act_rows.append(
                [
                    act["tanggal_display"],
                    Paragraph(str(act["nama_aktivitas"]), cell_style),
                    act["jenis_olahraga"],
                    f"{act['jarak_km']:g} km",
                    f"{act['durasi_menit']:g} mnt",
                    f"{act['kecepatan_kmj']} km/jam",
                ]
            )
        act_table = Table(
            act_rows,
            colWidths=[2.7 * cm, 5.5 * cm, 2.5 * cm, 2.2 * cm, 2.3 * cm, 2.8 * cm],
            repeatRows=1,
        )
        act_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#10B981")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("ALIGN", (0, 0), (0, -1), "CENTER"),
                    ("ALIGN", (2, 0), (-1, -1), "CENTER"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F9FAFB")]),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E5E7EB")),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        elements.append(act_table)
    else:
        elements.append(Paragraph("Belum ada aktivitas olahraga yang tercatat.", styles["Normal"]))

    doc.build(elements)
    buffer.seek(0)
    return buffer
