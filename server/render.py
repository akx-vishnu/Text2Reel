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
MAX_SUBTEXT = 200
MAX_WATERMARK = 60
MIN_SECONDS, MAX_SECONDS, DEFAULT_SECONDS = 5, 60, 18
FONT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "public", "fonts")

# name: (top colour, bottom colour, text colour)
THEMES = {
    "dark": ("#1e1e1e", "#1e1e1e", "#ffffff"),
    "midnight": ("#0d1128", "#301952", "#f0f0ff"),
    "sunset": ("#ff5e62", "#7b4397", "#ffffff"),
    "ocean": ("#005c97", "#041e42", "#ebfaff"),
    "paper": ("#faf6ee", "#eee4d2", "#28221c"),
    "violet": ("#8569e4", "#8569e4", "#ffffff"),
}
FONTS = {
    "poppins": "Poppins-Regular",
    "poppins-semibold": "Poppins-SemiBold",
    "montserrat": "Montserrat-Regular",
    "montserrat-bold": "Montserrat-Bold",
    "montserrat-extrabold": "Montserrat-ExtraBold",
}
DIRECTIONS = ("vertical", "diagonal", "horizontal")
ALIGNMENTS = ("center", "left")
SIZES = {"small": 60, "medium": 84, "large": 112}  # largest point size tried

# The bundled fonts have no emoji glyphs; they would render as empty boxes.
UNSUPPORTED = re.compile("[\U00010000-\U0010ffff☀-➿️‍]")
DEVANAGARI = re.compile("[ऀ-ॿ]")
HEX_COLOUR = re.compile(r"#[0-9a-fA-F]{6}")
WORD_START = re.compile(r"(?<![^\W_])(?<![^\W_]['’])[^\W\d_]")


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


def capitalize_words(text):
    """Capitalises the first letter of each word and leaves the rest as typed."""
    return WORD_START.sub(lambda match: match.group().upper(), text)


def _choice(value, options, what):
    if not isinstance(value, str) or value not in options:
        raise ReelError(f"Unknown {what}.")
    return value


def _colour(value, fallback):
    if value in (None, ""):
        value = fallback
    if not isinstance(value, str) or not HEX_COLOUR.fullmatch(value):
        raise ReelError("Colours must look like #1a2b3c.")
    return tuple(int(value[i:i + 2], 16) for i in (1, 3, 5))


def _font(name, size):
    return ImageFont.truetype(os.path.join(FONT_DIR, f"{FONTS[name]}.ttf"), size)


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


def _background(top, bottom, direction):
    fade = Image.linear_gradient("L")  # 256x256, dark at the top
    if direction == "horizontal":
        fade = fade.transpose(Image.Transpose.ROTATE_90)
    elif direction == "diagonal":
        fade = Image.blend(fade, fade.transpose(Image.Transpose.ROTATE_90), 0.5)
    fade = fade.resize((WIDTH, HEIGHT), Image.Resampling.BILINEAR)
    size = (WIDTH, HEIGHT)
    return Image.composite(Image.new("RGB", size, bottom), Image.new("RGB", size, top), fade)


def make_image(text, theme="dark", watermark="", subtext="", background="", background2="",
               color="", direction="vertical", font="poppins", align="center", size="medium",
               capitalize=False):
    text = clean(text, MAX_TEXT, "Text")
    subtext = clean(subtext, MAX_SUBTEXT, "Subtext")
    watermark = " ".join(clean(watermark, MAX_WATERMARK, "Watermark").split())
    if not text:
        raise ReelError("Please enter some text.")
    if capitalize is True:
        text, subtext = capitalize_words(text), capitalize_words(subtext)

    preset = THEMES[_choice(theme, THEMES, "theme")]
    top = _colour(background, preset[0])
    bottom = _colour(background2, background or preset[1])
    colour = _colour(color, preset[2])
    _choice(direction, DIRECTIONS, "gradient direction")
    _choice(font, FONTS, "font")
    _choice(align, ALIGNMENTS, "alignment")
    largest = SIZES[_choice(size, SIZES, "text size")]
    if font.startswith("montserrat") and DEVANAGARI.search(text + subtext + watermark):
        font = "poppins"  # Montserrat has no Devanagari glyphs

    box = WIDTH * 0.84
    for points in range(largest, 23, -3):
        main_font = _font(font, points)
        lines = _wrap(text, main_font, box)
        line_height = round(points * 1.45)
        total = line_height * len(lines)
        sub_points, sub_lines, gap = 0, [], 0
        if subtext:
            sub_points = max(26, round(points * 0.6))
            sub_font = _font(font, sub_points)
            sub_lines = _wrap(subtext, sub_font, box)
            gap = round(points * 0.9)
            total += gap + round(sub_points * 1.45) * len(sub_lines)
        if total <= HEIGHT * 0.74:
            break
    else:
        raise ReelError("That text does not fit on one screen. Remove some lines.")

    image = _background(top, bottom, direction).convert("RGBA")
    layer = Image.new("RGBA", image.size, colour + (0,))
    draw = ImageDraw.Draw(layer)
    x, anchor = (WIDTH // 2, "mm") if align == "center" else (round(WIDTH * 0.08), "lm")

    y = (HEIGHT - total) // 2
    for line in lines:
        draw.text((x, y + line_height // 2), line, font=main_font, fill=colour + (255,), anchor=anchor)
        y += line_height
    y += gap
    for line in sub_lines:
        step = round(sub_points * 1.45)
        draw.text((x, y + step // 2), line, font=sub_font, fill=colour + (210,), anchor=anchor)
        y += step

    if watermark:
        points = 40
        mark_font = _font(font, points)
        while points > 16 and mark_font.getlength(watermark) > box:
            points -= 2
            mark_font = _font(font, points)
        draw.text((WIDTH // 2, HEIGHT - 130), watermark, font=mark_font, fill=colour + (190,), anchor="mm")

    return Image.alpha_composite(image, layer).convert("RGB")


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
