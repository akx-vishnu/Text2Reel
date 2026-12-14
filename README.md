<div align="center">

# ✨ Text2Reel

**Turn any text into a 1080×1920 vertical video for Instagram Reels, YouTube Shorts and TikTok.**

[![Live demo](https://img.shields.io/badge/▶_Live_demo-text2reels.vercel.app-ff4d6d?style=for-the-badge)](https://text2reels.vercel.app)

[![tests](https://github.com/akx-vishnu/Text2Reel/actions/workflows/tests.yml/badge.svg)](https://github.com/akx-vishnu/Text2Reel/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Flask](https://img.shields.io/badge/Flask-3-black?logo=flask)
![FFmpeg](https://img.shields.io/badge/FFmpeg-bundled-green?logo=ffmpeg)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

![Text2Reel web interface](docs/web.jpg)

</div>

## Contents

[Features](#-features) · [How to use](#-how-to-use) · [Run locally](#-run-it-locally) · [How it works](#%EF%B8%8F-how-it-works) · [Deploy your own](#-deploy-your-own) · [API](#-api) · [Limits](#-limits)

## 🎯 Features

- **Live preview** that shows exactly what the video will look like
- **Five themes:** Dark, Midnight, Sunset, Ocean and Paper
- **5 to 60 seconds**, 30 FPS MP4 with a silent audio track
- **Your watermark:** add your handle, or leave it empty
- **Smart layout:** keeps your line breaks, wraps long words and shrinks text to fit
- **Fast:** only one second is encoded and then repeated, so long videos cost little extra
- **Friendly wake-up screen** while the free server starts
- Download button and in-page player

## 🪄 How to use

1. Open **[text2reels.vercel.app](https://text2reels.vercel.app)**. If the server is asleep, give it about a minute.
2. Paste your text.
3. Pick a theme and a length, and add your handle if you like.
4. Click **Create video**, then download the MP4.

## 💻 Run it locally

Needs **Python 3.10+**. FFmpeg comes with the `imageio-ffmpeg` package, so there is nothing else to install.

```bash
git clone https://github.com/akx-vishnu/Text2Reel.git
cd Text2Reel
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
| `ALLOWED_ORIGINS` | Other sites allowed to call the server, comma separated | `https://text2reels.vercel.app` |

## ⚙️ How it works

```mermaid
flowchart LR
    B[Browser] -->|page| V[Vercel<br>static front end]
    B -->|text, theme, length| R[Render<br>Flask + Gunicorn]
    R --> P[Pillow draws<br>the frame]
    P --> F[FFmpeg builds<br>the MP4]
    F -->|download link| B
```

```text
public/        Web page, fonts and Vercel headers
server/        app.py (routes), render.py (image and video), limits.py (rate limits)
tests/         Automated tests
render.yaml    Render Blueprint
```

## 🚀 Deploy your own

**Server on Render**

1. Fork this repository.
2. In Render, create a **Blueprint** from your fork. `render.yaml` sets everything up.

**Front end on Vercel** (optional; the Render address also serves the page)

1. Import your fork in Vercel and set the **root directory** to `public`.
2. Change the server address in `public/script.js` and `public/vercel.json`.
3. Set `ALLOWED_ORIGINS` on Render to your Vercel address.

## 🔌 API

Server: `https://text2reels.onrender.com`

| Request | Body | Returns |
|---|---|---|
| `GET /health` | | `{ "ok": true }` |
| `POST /preview` | `text`, `theme`, `watermark` | PNG, 360×640 |
| `POST /generate-video` | `text`, `theme`, `watermark`, `duration` | `{ "videoUrl": "/download/<id>.mp4" }` |

```bash
curl -X POST https://text2reels.onrender.com/generate-video \
  -H "Content-Type: application/json" \
  -d '{"text":"Stay curious.","theme":"sunset","duration":18,"watermark":"@yourname"}'
```

Themes are `dark`, `midnight`, `sunset`, `ocean` and `paper`. Videos are removed after about 30 minutes.

## 📏 Limits

- 1,000 characters of text
- Per visitor: 5 videos a minute and 30 an hour
- One video is encoded at a time
- No accounts or database
- The Poppins font covers Latin and Devanagari. Emoji are removed, and other scripts need another font
- The free server sleeps when unused, so the first visit can be slow

## ✅ Tests

```bash
python -m unittest discover tests
```

## 🤝 Contributing

Issues and pull requests are welcome.

## 📜 License

[MIT](LICENSE). The bundled Poppins font is licensed separately under the [SIL Open Font License](https://openfontlicense.org).

## 👤 Author

**Akshaj V Nair** · [Portfolio](https://akshajvnair.vercel.app) · [GitHub](https://github.com/akx-vishnu)

Also by me: [Movie2Reel](https://github.com/akx-vishnu/Movie2Reel), which splits long videos into vertical reels.
