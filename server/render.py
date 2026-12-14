"""Draws the reel image with Pillow and turns it into an MP4 with FFmpeg."""
import os
import re
import subprocess
import tempfile

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 1080, 1920
FPS = 30
MAX_TEXT = 1000
MAX_WATERMARK = 60
MIN_SECONDS, MAX_SECONDS, DEFAULT_SECONDS = 5, 60, 18
FONT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "public", "fonts")

# name: (top colour, bottom colour, text colour)
THEMES = {
    "dark": ((30, 30, 30), (30, 30, 30), (255, 255, 255)),
    "midnight": ((13, 17, 40), (48, 25, 82), (240, 240, 255)),
    "sunset": ((255, 94, 98), (123, 67, 151), (255, 255, 255)),
    "ocean": ((0, 92, 151), (4, 30, 66), (235, 250, 255)),
    "paper": ((250, 246, 238), (238, 228, 210), (40, 34, 28)),
}

# The bundled font has no emoji glyphs; they would render as empty boxes.
UNSUPPORTED = re.compile("[\U00010000-\U0010ffff☀-➿️‍]")


class ReelError(ValueError):
    """Bad input that the user can fix."""


def clean(text, limit, what):
    if not isinstance(text, str):
        raise ReelError(f"{what} must be text.")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = UNSUPPORTED.sub("", text)
    text = re.sub(r"[^\S\n]+", " ", text)
    text = re.sub(r"[\x00-\x09\x0b-\x1f\x7f]", "", text)
    text = re.sub(r" ?\n ?", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) > limit:
        raise ReelError(f"{what} is too long ({limit} characters at most).")
    return text


def _font(size, weight="Regular"):
    return ImageFont.truetype(os.path.join(FONT_DIR, f"Poppins-{weight}.ttf"), size)


def _wrap(text, font, max_width):
    """Wraps to the width, keeping line breaks and splitting very long words."""
    lines = []
    for paragraph in text.split("\n"):
        current = ""
        for word in paragraph.split():
            candidate = f"{current} {word}" if current else word
            if font.getlength(candidate) <= max_width:
                current = candidate
                continue
            if current:
                lines.append(current)
            current = ""
            for char in word:
                if current and font.getlength(current + char) > max_width:
                    lines.append(current)
                    current = ""
                current += char
        lines.append(current)
    return lines


def make_image(text, theme="dark", watermark=""):
    text = clean(text, MAX_TEXT, "Text")
    watermark = " ".join(clean(watermark, MAX_WATERMARK, "Watermark").split())
    if not text:
        raise ReelError("Please enter some text.")
    if not isinstance(theme, str) or theme not in THEMES:
        raise ReelError("Unknown theme.")
    top, bottom, colour = THEMES[theme]

    fade = Image.linear_gradient("L").resize((WIDTH, HEIGHT))
    image = Image.composite(Image.new("RGB", fade.size, bottom), Image.new("RGB", fade.size, top), fade)
    draw = ImageDraw.Draw(image)

    for size in range(84, 23, -3):
        font = _font(size)
        lines = _wrap(text, font, WIDTH * 0.86)
        line_height = round(size * 1.45)
        if line_height * len(lines) <= HEIGHT * 0.74:
            break
    else:
        raise ReelError("That text does not fit on one screen. Remove some lines.")

    y = (HEIGHT - line_height * len(lines)) // 2
    for line in lines:
        draw.text((WIDTH // 2, y + line_height // 2), line, font=font, fill=colour, anchor="mm")
        y += line_height

    if watermark:
        size = 40
        font = _font(size, "SemiBold")
        while size > 16 and font.getlength(watermark) > WIDTH * 0.86:
            size -= 2
            font = _font(size, "SemiBold")
        draw.text((WIDTH // 2, HEIGHT - 130), watermark, font=font, fill=colour, anchor="mm")
    return image


def _ffmpeg(*args):
    command = [imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-nostdin", *args]
    subprocess.run(command, check=True, capture_output=True, timeout=100)


def make_video(image, path, seconds):
    """Encodes a still image as an MP4 with a silent audio track.

    Only one second of video is encoded; it is then repeated by copying, so long
    videos cost almost nothing extra on a small server.
    """
    with tempfile.TemporaryDirectory() as folder:
        frame = os.path.join(folder, "frame.png")
        second = os.path.join(folder, "second.mp4")
        image.save(frame)
        _ffmpeg("-loop", "1", "-framerate", str(FPS), "-i", frame, "-frames:v", str(FPS),
                "-c:v", "libx264", "-preset", "veryfast", "-tune", "stillimage", "-pix_fmt", "yuv420p",
                "-bf", "0", "-g", str(FPS), "-threads", "1", second)
        _ffmpeg("-stream_loop", str(seconds - 1), "-i", second,
                "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
                "-map", "0:v", "-map", "1:a", "-t", str(seconds),
                "-c:v", "copy", "-c:a", "aac", "-b:a", "64k", "-movflags", "+faststart", "-y", path)
