import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from werkzeug.datastructures import FileStorage

import app as dashboard


class AdminAccessTests(unittest.TestCase):
    def setUp(self):
        dashboard.app.config["TESTING"] = True
        self.client = dashboard.app.test_client()

    def test_viewers_cannot_call_upload_apis(self):
        for method, endpoint in (
            ("post", "/api/aktivasi/process"),
            ("post", "/api/reward-merchant/process"),
            ("get", "/api/aktivasi/export"),
            ("get", "/api/reward-merchant/export"),
        ):
            with self.subTest(endpoint=endpoint):
                response = getattr(self.client, method)(endpoint)
                self.assertEqual(response.status_code, 401)

    def test_admin_login_grants_upload_access(self):
        with patch.dict(os.environ, {"BSN_ADMIN_PASSWORD": "test-password"}):
            response = self.client.post(
                "/admin/login",
                data={"password": "test-password"},
            )

        self.assertEqual(response.status_code, 302)
        response = self.client.post("/api/aktivasi/process")
        self.assertEqual(response.status_code, 400)
        self.assertIn("Pilih file", response.get_json()["error"])

    def test_viewer_page_does_not_render_upload_control(self):
        response = self.client.get("/fitur/aktivasi")

        self.assertEqual(response.status_code, 200)
        self.assertNotIn('id="file"', response.get_data(as_text=True))

    def test_new_upload_replaces_previous_persisted_upload(self):
        with tempfile.TemporaryDirectory() as temp_dir, patch.object(
            dashboard, "UPLOAD_DIR", Path(temp_dir)
        ):
            old_upload = FileStorage(
                stream=io.BytesIO(b"old"),
                filename="old.csv",
            )
            old_result = dashboard.persist_upload(
                "aktivasi", old_upload, lambda path: path.read_bytes()
            )
            old_path = dashboard.saved_upload_path("aktivasi")

            new_upload = FileStorage(
                stream=io.BytesIO(b"new"),
                filename="new.xlsx",
            )
            new_result = dashboard.persist_upload(
                "aktivasi", new_upload, lambda path: path.read_bytes()
            )
            new_path = dashboard.saved_upload_path("aktivasi")

            with (dashboard.UPLOAD_DIR / "aktivasi.json").open(encoding="utf-8") as f:
                manifest = json.load(f)

            self.assertEqual(old_result, b"old")
            self.assertEqual(new_result, b"new")
            self.assertNotEqual(old_path, new_path)
            self.assertFalse(old_path.exists())
            self.assertTrue(new_path.exists())
            self.assertEqual(manifest["filename"], new_path.name)

    def test_failed_replacement_keeps_previous_upload(self):
        with tempfile.TemporaryDirectory() as temp_dir, patch.object(
            dashboard, "UPLOAD_DIR", Path(temp_dir)
        ):
            previous = FileStorage(stream=io.BytesIO(b"old"), filename="old.csv")
            dashboard.persist_upload("aktivasi", previous, lambda path: path.read_bytes())
            previous_path = dashboard.saved_upload_path("aktivasi")

            rejected = FileStorage(stream=io.BytesIO(b"bad"), filename="bad.csv")
            with self.assertRaises(ValueError):
                dashboard.persist_upload(
                    "aktivasi",
                    rejected,
                    lambda path: (_ for _ in ()).throw(ValueError("invalid upload")),
                )

            self.assertEqual(dashboard.saved_upload_path("aktivasi"), previous_path)
            self.assertEqual(previous_path.read_bytes(), b"old")


if __name__ == "__main__":
    unittest.main()
