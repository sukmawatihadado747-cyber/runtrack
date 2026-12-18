import io
import re
import uuid
from datetime import date, timedelta
import unittest

from app import create_app
from app.db import db_cursor


def _extract_csrf(html_bytes):
    text = html_bytes.decode("utf-8", errors="ignore")
    match = re.search(r'name="csrf_token"\s+value="([^"]+)"', text)
    return match.group(1) if match else ""


class RunTrackIntegrationTest(unittest.TestCase):
    """Pengujian end-to-end seluruh fitur RunTrack terhadap database MySQL."""

    @classmethod
    def setUpClass(cls):
        cls.app = create_app({"TESTING": True})
        cls.test_tag = uuid.uuid4().hex[:8]
        cls.email_a = f"atlet_a_{cls.test_tag}@runtrack.test"
        cls.email_b = f"atlet_b_{cls.test_tag}@runtrack.test"
        cls.password = "Rahasia123!"

    @classmethod
    def tearDownClass(cls):
        with cls.app.app_context():
            with db_cursor(commit=True) as cursor:
                cursor.execute(
                    "DELETE FROM users WHERE email IN (%s, %s)",
                    (cls.email_a, cls.email_b),
                )

    def test_full_user_workflow_and_isolation(self):
        client_a = self.app.test_client()
        client_b = self.app.test_client()

        # 1. Healthcheck endpoint
        res = client_a.get("/health")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["status"], "healthy")

        # 2. Protected route redirects unauthenticated users
        res = client_a.get("/dashboard", follow_redirects=False)
        self.assertEqual(res.status_code, 302)

        # 3. Register User A & User B
        for client, nama, email in [
            (client_a, "Atlet Satu", self.email_a),
            (client_b, "Atlet Dua", self.email_b),
        ]:
            page = client.get("/register")
            self.assertEqual(page.status_code, 200)
            csrf = _extract_csrf(page.data)
            res = client.post(
                "/register",
                data={
                    "csrf_token": csrf,
                    "nama": nama,
                    "email": email,
                    "password": self.password,
                    "confirm_password": self.password,
                },
                follow_redirects=True,
            )
            self.assertEqual(res.status_code, 200)
            self.assertIn(b"Registrasi berhasil", res.data)

        # 4. Login User A & User B
        for client, email in [(client_a, self.email_a), (client_b, self.email_b)]:
            page = client.get("/login")
            csrf = _extract_csrf(page.data)
            res = client.post(
                "/login",
                data={"csrf_token": csrf, "email": email, "password": self.password},
                follow_redirects=True,
            )
            self.assertEqual(res.status_code, 200)
            self.assertIn(b"Dashboard", res.data)

        # 5. User A creates activities (today & 2 days ago)
        today = date.today().strftime("%Y-%m-%d")
        two_days_ago = (date.today() - timedelta(days=2)).strftime("%Y-%m-%d")
        act_page = client_a.get("/activities")
        csrf_a = _extract_csrf(act_page.data)

        res = client_a.post(
            "/activities/create",
            data={
                "csrf_token": csrf_a,
                "nama_aktivitas": "Lari Pagi 5K",
                "jenis_olahraga": "Lari",
                "tanggal": today,
                "jarak_km": "5.5",
                "durasi_menit": "30",
                "catatan": "Cuaca cerah di stadion",
            },
            follow_redirects=True,
        )
        self.assertIn(b"Lari Pagi 5K", res.data)

        res = client_a.post(
            "/activities/create",
            data={
                "csrf_token": csrf_a,
                "nama_aktivitas": "Gowes Santai",
                "jenis_olahraga": "Bersepeda",
                "tanggal": two_days_ago,
                "jarak_km": "12.0",
                "durasi_menit": "40",
                "catatan": "Rute pinggir kota",
            },
            follow_redirects=True,
        )
        self.assertIn(b"Gowes Santai", res.data)

        # Fetch created activity ID for User A
        with self.app.app_context():
            with db_cursor() as cursor:
                cursor.execute(
                    """
                    SELECT a.id FROM activities a
                    JOIN users u ON u.id = a.user_id
                    WHERE u.email = %s AND a.nama_aktivitas = %s
                    """,
                    (self.email_a, "Lari Pagi 5K"),
                )
                act_a_id = cursor.fetchone()["id"]

        # 6. Verify Detail JSON + Data Isolation (User B cannot access/edit/delete User A's activity)
        detail_a = client_a.get(
            f"/activities/{act_a_id}",
            headers={"X-Requested-With": "XMLHttpRequest"},
        )
        self.assertEqual(detail_a.status_code, 200)
        self.assertEqual(detail_a.get_json()["jarak_km"], 5.5)

        detail_b = client_b.get(
            f"/activities/{act_a_id}",
            headers={"X-Requested-With": "XMLHttpRequest"},
        )
        self.assertEqual(detail_b.status_code, 404)

        csrf_b = _extract_csrf(client_b.get("/activities").data)
        del_b = client_b.post(
            f"/activities/{act_a_id}/delete",
            data={"csrf_token": csrf_b},
            follow_redirects=True,
        )
        self.assertIn(b"tidak ditemukan", del_b.data)

        # 7. Edit Activity by User A
        res = client_a.post(
            f"/activities/{act_a_id}/edit",
            data={
                "csrf_token": csrf_a,
                "nama_aktivitas": "Lari Pagi 6K Update",
                "jenis_olahraga": "Lari",
                "tanggal": today,
                "jarak_km": "6.0",
                "durasi_menit": "36",
                "catatan": "Pace stabil",
            },
            follow_redirects=True,
        )
        self.assertIn(b"Lari Pagi 6K Update", res.data)

        # 8. History Search & Filter
        hist = client_a.get("/history?q=Gowes&jenis=Bersepeda")
        self.assertEqual(hist.status_code, 200)
        self.assertIn(b"Gowes Santai", hist.data)
        self.assertNotIn(b"Lari Pagi 6K Update", hist.data)

        # 9. Create Daily & Weekly Goals and verify auto progress
        goals_page = client_a.get("/goals")
        csrf_a = _extract_csrf(goals_page.data)
        res = client_a.post(
            "/goals/create",
            data={
                "csrf_token": csrf_a,
                "judul": "Target Lari Harian 5KM",
                "periode": "Harian",
                "tipe_target": "Jarak",
                "jenis_olahraga": "Lari",
                "nilai_target": "5",
            },
            follow_redirects=True,
        )
        self.assertIn(b"120.0%", res.data)

        res = client_a.post(
            "/goals/create",
            data={
                "csrf_token": csrf_a,
                "judul": "Target Mingguan 3 Sesi",
                "periode": "Mingguan",
                "tipe_target": "Jumlah Aktivitas",
                "jenis_olahraga": "Semua",
                "nilai_target": "3",
            },
            follow_redirects=True,
        )
        self.assertIn(b"66.7%", res.data)

        # 10. Dashboard & Reports & PDF Export
        dash = client_a.get("/dashboard")
        self.assertEqual(dash.status_code, 200)
        self.assertIn(b"6.0", dash.data)
        self.assertIn(b"18.0", dash.data)

        rep = client_a.get("/reports")
        self.assertEqual(rep.status_code, 200)
        self.assertIn(b"Perkembangan Mingguan", rep.data)

        pdf = client_a.get("/reports/export-pdf")
        self.assertEqual(pdf.status_code, 200)
        self.assertEqual(pdf.mimetype, "application/pdf")
        self.assertTrue(pdf.data.startswith(b"%PDF"))

        # 11. Profile Update (Nama & Password)
        prof_page = client_a.get("/profile")
        csrf_a = _extract_csrf(prof_page.data)
        res = client_a.post(
            "/profile",
            data={
                "csrf_token": csrf_a,
                "action": "update_profile",
                "nama": "Atlet Satu Updated",
                "email": self.email_a,
            },
            follow_redirects=True,
        )
        self.assertIn(b"Atlet Satu Updated", res.data)

        new_pass = "BaruRahasia456!"
        res = client_a.post(
            "/profile",
            data={
                "csrf_token": csrf_a,
                "action": "update_password",
                "current_password": self.password,
                "new_password": new_pass,
                "confirm_password": new_pass,
            },
            follow_redirects=True,
        )
        self.assertIn(b"Password berhasil diperbarui", res.data)

        # 12. Logout & Login with new password
        client_a.post("/logout", data={"csrf_token": csrf_a}, follow_redirects=True)
        login_page = client_a.get("/login")
        csrf_login = _extract_csrf(login_page.data)
        res = client_a.post(
            "/login",
            data={"csrf_token": csrf_login, "email": self.email_a, "password": new_pass},
            follow_redirects=True,
        )
        self.assertIn(b"Selamat datang kembali, Atlet Satu Updated!", res.data)


if __name__ == "__main__":
    unittest.main(verbosity=2)
