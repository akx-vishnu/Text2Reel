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

**Design**
- Nine colour presets, your own background, fade and text colours, three fade directions and a **Surprise me** button
- A warning when the text would be hard to read
- Five fonts (Poppins and Montserrat), centre or left alignment, three text sizes
- Optional **subtext** for an author, source or tagline
- **Capitalise Each Word** option
- Your **watermark** or handle

**Video**
- 5 to 60 seconds, 1080×1920, 30 FPS MP4 with a silent audio track
- **Batch mode:** up to five reels in one go
- Keeps your line breaks, wraps long words and shrinks text to fit

**Comfort**
- Live preview that matches the video
- Download, **Share** to other apps on phones, or save the frame as a PNG
- Your text and settings are **remembered in your browser**
- Ctrl/⌘ + Enter to create
- A friendly wake-up screen while the free server starts

## 🪄 How to use

1. Open **[text2reels.vercel.app](https://text2reels.vercel.app)**. If the server is asleep, give it about a minute.
2. Paste your text and, if you like, a subtext.
3. Pick colours, a font, a length and add your handle.
4. Click **Create video**, then download or share the MP4.

**Several at once:** tick *Make several at once*, put a line with only `---` between reels, and start a line with `sub:` to give that reel its own subtext.

```text
Small steps every day beat one giant leap.
sub: monday note
---
Done is better than perfect.
```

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
    B -->|text, style, length| R[Render<br>Flask + Gunicorn]
    R --> P[Pillow draws<br>the frame]
    P --> F[FFmpeg builds<br>the MP4]
    F -->|download link| B
```

```text
public/        Web page, fonts, icons and Vercel headers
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
| `POST /preview` | style fields, `full` (true for 1080×1920) | PNG, 360×640 by default |
| `POST /generate-video` | style fields, `duration` | `{ "videoUrl": "/download/<id>.mp4" }` |

| Style field | Values | Default |
|---|---|---|
| `text` (required) | up to 1,000 characters | |
| `subtext` | up to 200 characters | |
| `watermark` | up to 60 characters | |
| `theme` | `dark`, `midnight`, `sunset`, `ocean`, `paper`, `violet` | `dark` |
| `background`, `background2`, `color` | `#rrggbb`, overrides the theme | theme colours |
| `direction` | `vertical`, `diagonal`, `horizontal` | `vertical` |
| `font` | `poppins`, `poppins-semibold`, `montserrat`, `montserrat-bold`, `montserrat-extrabold` | `poppins` |
| `align` | `center`, `left` | `center` |
| `size` | `small`, `medium`, `large` | `medium` |
| `capitalize` | `true`, `false` | `false` |

```bash
curl -X POST https://text2reels.onrender.com/generate-video \
  -H "Content-Type: application/json" \
  -d '{"text":"Stay curious.","subtext":"a reminder","background":"#8569e4","font":"montserrat-bold","duration":11}'
```

Videos are removed after about 30 minutes.

## 📏 Limits

- 1,000 characters of text and 200 of subtext
- Per visitor: 5 videos a minute and 30 an hour
- One video is encoded at a time
- No accounts or database; settings stay in your own browser
- Latin and Devanagari text are supported (Devanagari uses Poppins). Emoji are removed, and other scripts need another font
- Videos have no music: add it in Instagram, TikTok or YouTube when you post
- The free server sleeps when unused, so the first visit can be slow

## ✅ Tests

```bash
python -m unittest discover tests
```

## 🤝 Contributing

Issues and pull requests are welcome.

## 📜 License

[MIT](LICENSE). The bundled Poppins and Montserrat fonts are licensed separately under the [SIL Open Font License](https://openfontlicense.org).

## 👤 Author

**Akshaj V Nair** · [Portfolio](https://akshajvnair.vercel.app) · [GitHub](https://github.com/akx-vishnu)

Also by me: [Movie2Reel](https://github.com/akx-vishnu/Movie2Reel), which splits long videos into vertical reels.
