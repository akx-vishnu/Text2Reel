# ✨ Text2Reel (Basic)

[![tests](https://github.com/akx-vishnu/Text2Reel-Basic/actions/workflows/tests.yml/badge.svg)](https://github.com/akx-vishnu/Text2Reel-Basic/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

Turn any text into a **1080×1920 vertical video** for Instagram Reels, YouTube Shorts and TikTok, from a simple web page.

![Text2Reel web interface](docs/web.jpg)

## Features

- **Live preview** that shows exactly what the video will look like
- **Five themes:** Dark, Midnight, Sunset, Ocean and Paper
- **5 to 60 seconds**, 30 FPS MP4 with a silent audio track
- **Your watermark:** add your handle, or leave it empty
- **Smart layout:** keeps your line breaks, wraps long words and shrinks text to fit
- Download button and in-page player

## Quick start

Needs **Python 3.10+**. FFmpeg comes with the `imageio-ffmpeg` package, so there is nothing else to install.

```bash
git clone https://github.com/akx-vishnu/Text2Reel-Basic.git
cd Text2Reel-Basic
python -m venv venv
venv\Scripts\activate          # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
python server/app.py
```

The page opens at `http://127.0.0.1:10000`.

| Variable | Meaning | Default |
|---|---|---|
| `PORT` | Port to listen on | `10000` |
| `HOST` | Address to listen on | `127.0.0.1` (`0.0.0.0` on Render) |

## Deploy on Render

Create a **Blueprint** from this repository; `render.yaml` runs the app with Gunicorn.

If you already have a Render service that was set up by hand, `python server/app.py` still works as its start command.

## API

`POST /generate-video` with JSON:

```json
{ "text": "Stay curious.", "theme": "sunset", "duration": 18, "watermark": "@yourname" }
```

It returns `{ "videoUrl": "/download/<id>.mp4" }`. Videos are removed after 30 minutes.

## Limits

- 1,000 characters of text
- One video is encoded at a time; other requests get a "busy" reply
- There are no accounts or per-user rate limits. Add them before relying on a public deployment
- The Poppins font covers Latin and Devanagari. Emoji are removed, and other scripts need another font

## Tests

```bash
python -m unittest discover tests
```

## License

[MIT](LICENSE). The bundled Poppins font is licensed separately under the [SIL Open Font License](https://openfontlicense.org).
