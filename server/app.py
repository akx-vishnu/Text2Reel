import io
import os
import re
import secrets
import sys
import threading
import time
import webbrowser

from flask import Flask, jsonify, request, send_file, send_from_directory
from PIL import Image
from werkzeug.exceptions import HTTPException

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limits import RateLimiter  # noqa: E402
from render import (DEFAULT_SECONDS, MAX_SECONDS, MIN_SECONDS, ReelError,  # noqa: E402
                    make_image, make_video)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMP_DIR = os.path.join(ROOT, "temp")
KEEP_SECONDS = 30 * 60
KEEP_FILES = 30
VIDEO_NAME = re.compile(r"[0-9a-f]{32}\.mp4")

app = Flask(__name__, static_folder=os.path.join(ROOT, "public"), static_url_path="")
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
rendering = threading.Semaphore(1)  # one encode at a time keeps small hosts alive
# A separate front end (the Vercel loading page) may call this server.
ALLOWED_ORIGINS = set(os.environ.get("ALLOWED_ORIGINS", "https://text2reels.vercel.app").split(","))
limits = {
    "preview": RateLimiter([(90, 60), (900, 3600)]),
    "generate_video": RateLimiter([(5, 60), (30, 3600)]),
}


def visitor():
    # On Render every request arrives through Cloudflare, which sets this header itself.
    if os.environ.get("RENDER"):
        return request.headers.get("CF-Connecting-IP") or request.remote_addr or "?"
    return request.remote_addr or "?"


@app.before_request
def limit_requests():
    limiter = limits.get(request.endpoint) if request.method == "POST" else None
    wait = limiter.retry_after(visitor()) if limiter else 0
    if wait:
        response = jsonify(error=f"Too many requests. Try again in {wait} seconds.")
        response.headers["Retry-After"] = str(wait)
        return response, 429


def remove_old_videos():
    now = time.time()
    videos = []
    for name in os.listdir(TEMP_DIR):
        if VIDEO_NAME.fullmatch(name):
            path = os.path.join(TEMP_DIR, name)
            try:
                videos.append((os.path.getmtime(path), path))
            except OSError:
                pass
    videos.sort(reverse=True)
    for position, (modified, path) in enumerate(videos):
        if position >= KEEP_FILES or now - modified > KEEP_SECONDS:
            try:
                os.remove(path)
            except OSError:
                pass  # still being downloaded


STYLE_FIELDS = ("theme", "watermark", "subtext", "background", "background2", "color", "direction",
                "font", "align", "size", "capitalize")


def image_from(data):
    return make_image(data.get("text", ""), **{key: data[key] for key in STYLE_FIELDS if key in data})


def read_request():
    # Requiring a JSON object also stops other sites from posting plain forms here.
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ReelError("Send the request as a JSON object.")
    return data


@app.after_request
def security_headers(response):
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    origin = request.headers.get("Origin")
    if origin in ALLOWED_ORIGINS:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Headers"] = "Content-Type"
        response.headers["Access-Control-Expose-Headers"] = "Retry-After"
        response.headers["Access-Control-Max-Age"] = "86400"
    response.headers.add("Vary", "Origin")
    return response


@app.errorhandler(ReelError)
def bad_input(error):
    return jsonify(error=str(error)), 400


@app.errorhandler(Exception)
def failure(error):
    if isinstance(error, HTTPException):
        return jsonify(error=error.description), error.code
    app.logger.exception("Request failed")
    return jsonify(error="Something went wrong on the server."), 500


@app.get("/")
def index():
    return app.send_static_file("index.html")


@app.get("/health")
def health():
    response = jsonify(ok=True)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.post("/preview")
def preview():
    data = read_request()
    image = image_from(data)
    if data.get("full") is not True:
        image = image.resize((360, 640), Image.Resampling.LANCZOS)
    output = io.BytesIO()
    image.save(output, "PNG")
    output.seek(0)
    return send_file(output, mimetype="image/png")


@app.post("/generate-video")
def generate_video():
    data = read_request()
    seconds = data.get("duration", DEFAULT_SECONDS)
    if type(seconds) is not int or not MIN_SECONDS <= seconds <= MAX_SECONDS:
        raise ReelError(f"Length must be {MIN_SECONDS} to {MAX_SECONDS} seconds.")
    image = image_from(data)

    if not rendering.acquire(timeout=20):
        return jsonify(error="The server is busy with another video. Try again in a moment."), 429
    try:
        os.makedirs(TEMP_DIR, exist_ok=True)
        remove_old_videos()
        name = secrets.token_hex(16) + ".mp4"  # unguessable, never collides
        make_video(image, os.path.join(TEMP_DIR, name), seconds)
    finally:
        rendering.release()
    return jsonify(videoUrl="/download/" + name)


@app.get("/download/<name>")
def download(name):
    if not VIDEO_NAME.fullmatch(name):
        return jsonify(error="File not found"), 404
    return send_from_directory(TEMP_DIR, name, as_attachment="play" not in request.args,
                               download_name="text2reel.mp4")


if __name__ == "__main__":
    hosted = bool(os.environ.get("RENDER"))
    host = os.environ.get("HOST") or ("0.0.0.0" if hosted else "127.0.0.1")
    port = int(os.environ.get("PORT", 10000))
    if not hosted and "--no-browser" not in sys.argv:
        threading.Timer(1, webbrowser.open, [f"http://127.0.0.1:{port}"]).start()
    app.run(host=host, port=port)
