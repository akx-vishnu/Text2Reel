"""Run with: python -m unittest discover tests"""
import io
import os
import sys
import tempfile
import unittest

from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "server"))
import app as server  # noqa: E402


class AppTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        server.TEMP_DIR = folder.name
        self.client = server.app.test_client()

    def status(self, *args, **kwargs):
        with self.client.open(*args, **kwargs) as response:
            return response.status_code

    def test_removed_and_protected_routes(self):
        self.assertIn(self.status("/shutdown", method="POST"), (404, 405))
        for path in ("/download/..%5Cserver%5Capp.py", "/download/..%2Fserver%2Fapp.py", "/download/output.mp4"):
            self.assertEqual(self.status(path), 404, path)

    def test_bad_input(self):
        for body in ([1], {"text": 5}, {"text": ""}, {"text": "x" * 1001}, {"text": "a", "theme": []},
                     {"text": "a", "duration": 999}, {"text": "a", "duration": "18"}, {"text": "a\n\nb" * 300}):
            self.assertEqual(self.status("/generate-video", method="POST", json=body), 400, str(body)[:40])
        self.assertEqual(self.status("/generate-video", method="POST", data="text=a"), 400)
        self.assertEqual(self.status("/generate-video", method="POST", json={"text": "x" * 20000}), 413)

    def test_preview_handles_difficult_text(self):
        for text in ("a" * 1000, "first\nsecond", "emoji 🎬 ok", "word " * 200):
            with self.client.post("/preview", json={"text": text, "watermark": "@me", "theme": "paper"}) as response:
                self.assertEqual(response.status_code, 200, text[:20])
                self.assertEqual(Image.open(io.BytesIO(response.data)).size, (360, 640))

    def test_video_is_made_and_downloadable(self):
        urls = []
        for _ in range(2):
            with self.client.post("/generate-video", json={"text": "Hello", "duration": 5}) as response:
                self.assertEqual(response.status_code, 200, response.data)
                urls.append(response.json["videoUrl"])
        self.assertNotEqual(*urls)
        with self.client.get(urls[0]) as response:
            self.assertEqual(response.status_code, 200)
            self.assertIn(b"ftyp", response.data[:32])

    def test_page_has_security_headers(self):
        with self.client.get("/") as response:
            self.assertIn("default-src 'self'", response.headers["Content-Security-Policy"])


if __name__ == "__main__":
    unittest.main()
