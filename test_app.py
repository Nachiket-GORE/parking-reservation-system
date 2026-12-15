import os
import re
import shutil
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

temp = tempfile.TemporaryDirectory()
os.environ.update(DATABASE_URL="sqlite:///" + Path(temp.name, "test.db").as_posix(),
                  MAIL_USERNAME="", MAIL_PASSWORD="", SECRET_KEY="test-only",
                  SECURITY_PASSWORD_SALT="test-only", MPLBACKEND="Agg")

from app import app, db, mail
from backend.models import ParkingReservation, Parking_lot, User
from backend.app_celery import celery_app, tasks


def tearDownModule():
    with app.app_context():
        db.engine.dispose()
    temp.cleanup()


class ParkingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.testing = True
        cls.client = app.test_client()
        admin = dict(email="admin@example.com", password="test-only-password")
        result = app.test_cli_runner().invoke(args=["create-admin", admin["email"]],
                                              input=(admin["password"] + "\n") * 2)
        assert result.exit_code == 0, (result.output, result.exception)
        cls.person = dict(email="driver@example.com", password="test-only-password")
        assert cls.client.post("/api/register", json=cls.person).status_code == 201

        def login(credentials):
            response = cls.client.post("/api/login", json=credentials)
            return {"Authentication-Token": response.json["token"]}

        cls.admin = login(admin)
        cls.user = login(cls.person)
        cls.bank = dict(account_no="123", bank_name="Test", holder_name="Driver", amount=2000)
        assert cls.client.post("/api/user/wallet/topup", headers=cls.user, json=cls.bank).status_code == 200

    def test_assets(self):
        html = self.client.get("/").text
        for page in Path("frontend/pages").glob("*.js"):
            self.assertEqual(html.count("/static/pages/" + page.name), 1, page)
        for asset in re.findall(r'(?:src|href)="(/[^"]+)"', self.client.get("/").text):
            with self.client.get(asset) as response:
                self.assertEqual(response.status_code, 200, asset)
                self.assertNotEqual(response.mimetype, "text/html", asset)

    def test_reports(self):
        query = dict(country="India", city="Delhi", address="Karol Bagh",
                     email=self.person["email"], lot_id=1)
        for rule in app.url_map.iter_rules():
            if not rule.rule.startswith("/api/") or "GET" not in rule.methods:
                continue
            path = rule.rule.replace("<int:spot_id>", "1")
            admin = path.startswith("/api/admin/")
            with self.subTest(path=path):
                response = self.client.get(path, headers=self.admin if admin else self.user,
                                           query_string=query)
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.cache_control.no_store)
                if admin:
                    for headers in ({}, self.user):
                        self.assertEqual(self.client.get(path, headers=headers, query_string=query).status_code, 403)

    def test_profile_access(self):
        response = self.client.get("/api/user/profile?email=admin@example.com", headers=self.user)
        self.assertEqual(response.status_code, 403)
        response = self.client.put("/api/user/profile/me", json={"city": "Delhi"}, headers=self.user)
        self.assertEqual(response.status_code, 200)

    def test_wallet(self):
        for action, headers in [("topup", self.user), ("withdraw", self.admin)]:
            for value in (0, -1, "NaN", "Infinity", "bad", 0.001):
                response = self.client.post("/api/user/wallet/" + action, headers=headers,
                                            json=dict(self.bank, amount=value))
                self.assertEqual(response.status_code, 400, value)

    def test_lot(self):
        lot = dict(country="India", city="Test", address="Example", pincode=123456,
                   number_of_spots=3, price=40, prime_location_name="Test")
        self.assertEqual(self.client.post("/api/parking-lot", headers=self.admin, json=lot).status_code, 201)
        with app.app_context():
            lot["id"] = Parking_lot.query.filter_by(city="Test").one().id
        lot["number_of_spots"] = 4
        for method in (self.client.put, self.client.delete):
            response = method("/api/admin/lot", headers=self.admin, json=lot)
            self.assertEqual(response.status_code, 200, response.json)

    def test_booking(self):
        booking = dict(lot_id=1, spot_id=1, vehicle_no="TEST1", vehicle_type="Car",
                       booking_time=datetime.now(timezone.utc).isoformat(), duration_hours=2)

        def book(data):
            return app.test_client().post("/api/parking/book", headers=self.user, json=data).status_code

        self.assertEqual(book(dict(booking, duration_hours=-1)), 400)
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(book, [booking, booking])), [201, 400])
        status = "/api/parking/update-status/1"
        self.assertEqual(self.client.post(status, headers=self.user, json={"status": "Occupied"}).status_code, 200)
        with app.app_context():
            row = db.session.get(ParkingReservation, 1)
            row.release_time = datetime.utcnow() - timedelta(minutes=2)
            db.session.commit()
        for expected in (200, 400):
            self.assertEqual(self.client.post("/api/parking/apply-penalty/1", headers=self.user).status_code, expected)
        with app.app_context():
            self.assertEqual(User.query.filter_by(email=self.person["email"]).one().wallet_balance, 1400)

    def test_schedule(self):
        for entry in celery_app.conf.beat_schedule.values():
            self.assertIn(entry["task"], celery_app.tasks)
        with patch.object(mail, "send") as send:
            tasks.send_daily_engagement_reminder()
            self.assertEqual(send.call_count, 2)
            tasks.send_parking_reminders()

    @unittest.skipUnless(shutil.which("wkhtmltopdf"), "Requires wkhtmltopdf")
    def test_pdf(self):
        with patch.object(mail, "send") as send:
            tasks.send_monthly_report()
            self.assertEqual(send.call_count, 2)
            self.assertTrue(send.call_args.args[0].attachments[0].data.startswith(b"%PDF"))


if __name__ == "__main__":
    unittest.main()
