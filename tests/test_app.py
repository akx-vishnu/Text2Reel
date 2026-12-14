"""Run with: python -m unittest discover tests"""
import io
import os
import sys
import tempfile
import unittest

import imageio_ffmpeg
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "server"))
import app as server  # noqa: E402
from limits import RateLimiter  # noqa: E402


class AppTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        server.TEMP_DIR = folder.name
        self.client = server.app.test_client()
        for limiter in server.limits.values():
            limiter.hits.clear()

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
            server.limits["generate_video"].hits.clear()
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

    def test_longest_video_has_the_right_length(self):
        path = os.path.join(server.TEMP_DIR, "long.mp4")
        server.make_video(server.make_image("Hi"), path, 60)
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        frames, seconds = imageio_ffmpeg.count_frames_and_secs(path)
        self.assertEqual(frames, 1800, ffmpeg)
        self.assertAlmostEqual(seconds, 60, delta=0.1)

    def test_rate_limit(self):
        statuses = [self.status("/generate-video", method="POST", json={"text": ""}) for _ in range(6)]
        self.assertEqual(statuses, [400] * 5 + [429])
        self.assertEqual(self.status("/health"), 200)

    def test_limiter_recovers(self):
        now = [0]
        limiter = RateLimiter([(2, 60)], clock=lambda: now[0])
        self.assertEqual([limiter.retry_after("a") for _ in range(2)], [0, 0])
        self.assertGreater(limiter.retry_after("a"), 0)
        self.assertEqual(limiter.retry_after("b"), 0)
        now[0] = 61
        self.assertEqual(limiter.retry_after("a"), 0)

    def test_only_the_vercel_page_may_call_from_outside(self):
        for origin, allowed in (('https://text2reels.vercel.app', True), ("https://evil.example", False)):
            with self.client.options("/generate-video", headers={"Origin": origin}) as response:
                self.assertEqual("Access-Control-Allow-Origin" in response.headers, allowed)

    def test_fonts_are_served(self):
        self.assertEqual(self.status("/fonts/Poppins-Regular.ttf"), 200)

    def test_page_has_security_headers(self):
        with self.client.get("/") as response:
            self.assertIn("default-src 'self'", response.headers["Content-Security-Policy"])


if __name__ == "__main__":
    unittest.main()
