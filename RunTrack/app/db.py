from contextlib import contextmanager
import pymysql
from pymysql.cursors import DictCursor
from flask import current_app


def get_db_connection():
    """Membuka koneksi baru ke database MySQL menggunakan PyMySQL."""
    return pymysql.connect(
        host=current_app.config["MYSQL_HOST"],
        port=current_app.config["MYSQL_PORT"],
        user=current_app.config["MYSQL_USER"],
        password=current_app.config["MYSQL_PASSWORD"],
        database=current_app.config["MYSQL_DATABASE"],
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=False,
    )


@contextmanager
def db_cursor(commit=False):
    """Context manager untuk mengelola koneksi dan cursor secara aman."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        yield cursor
        if commit:
            conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


def ensure_schema():
    """Memastikan tabel users, activities, dan goals tersedia di database."""
    ddl_statements = [
        """
        CREATE TABLE IF NOT EXISTS users (
            id INT AUTO_INCREMENT PRIMARY KEY,
            nama VARCHAR(100) NOT NULL,
            email VARCHAR(150) NOT NULL UNIQUE,
            password_hash VARCHAR(255) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """,
        """
        CREATE TABLE IF NOT EXISTS activities (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            nama_aktivitas VARCHAR(150) NOT NULL,
            jenis_olahraga ENUM('Lari', 'Jalan Kaki', 'Bersepeda') NOT NULL,
            tanggal DATE NOT NULL,
            jarak_km DECIMAL(8, 2) NOT NULL,
            durasi_menit DECIMAL(8, 2) NOT NULL,
            catatan TEXT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            CONSTRAINT fk_activities_user
                FOREIGN KEY (user_id) REFERENCES users(id)
                ON DELETE CASCADE,
            INDEX idx_activities_user_date (user_id, tanggal),
            INDEX idx_activities_user_sport (user_id, jenis_olahraga)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """,
        """
        CREATE TABLE IF NOT EXISTS goals (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            judul VARCHAR(150) NOT NULL,
            periode ENUM('Harian', 'Mingguan') NOT NULL,
            tipe_target ENUM('Jarak', 'Jumlah Aktivitas', 'Durasi') NOT NULL,
            jenis_olahraga ENUM('Semua', 'Lari', 'Jalan Kaki', 'Bersepeda') NOT NULL DEFAULT 'Semua',
            nilai_target DECIMAL(10, 2) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            CONSTRAINT fk_goals_user
                FOREIGN KEY (user_id) REFERENCES users(id)
                ON DELETE CASCADE,
            INDEX idx_goals_user_periode (user_id, periode)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """,
    ]

    with db_cursor(commit=True) as cursor:
        for stmt in ddl_statements:
            cursor.execute(stmt)
