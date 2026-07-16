# 🤟 ISL Live Interpreter

A real-time **spoken language → Indian Sign Language (ISL)** interpreter. Type text, and the app fetches and plays the corresponding sign language animation on a connected display.

If a sign is not available in ISL, it automatically falls back to **ASL (American Sign Language)**.

---

## Setup

**Requirements:** Python 3.12+

```bash
# 1. Create and activate a virtual environment
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt
```

---

## Running

```bash
source venv/bin/activate
python3 app.py
```

The server starts at **http://0.0.0.0:8000** with auto-reload enabled.

---

## Pages

| Page | URL | Purpose |
|------|-----|---------|
| Input Console | http://127.0.0.1:8000/ | Type text to translate |
| Output Display | http://127.0.0.1:8000/output | Shows the sign language animation |

Open both in separate browser tabs. On a presentation setup, move the output tab to a second screen or projector.

---

## How It Works

1. Type a sentence in the **Input Console**.
2. Sentences are auto-detected (`.` `?` `!` + space) or sent manually with `Enter`.
3. The server fetches a `.pose` animation from the [sign-mt Cloud Function](https://sign.mt/).
4. If the sign isn't available in ISL, it falls back to ASL automatically.
5. The **Output Display** plays the animation with a live caption.

---

## Tech Stack

| Layer | Technology |
|-------|------------|
| Backend | Python 3.12, FastAPI, uvicorn, httpx |
| Frontend | Vanilla HTML + CSS + JavaScript |
| Sign rendering | `pose-viewer` web component (self-hosted) |
| Pose data | sign-mt Cloud Function |

---

## License

MIT
